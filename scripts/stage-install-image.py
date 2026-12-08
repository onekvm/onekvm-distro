#!/usr/bin/env python3
"""Stage one publisher-signed, optionally compressed installation image."""

import argparse
import contextlib
import gzip
import hashlib
import lzma
from pathlib import Path
import re
import struct
import subprocess
import tempfile


PROFILES = {
    "onekvm-nanokvm": {"nanokvm": 1},
    "onekvm-nanokvm-pro": {"pro-sd": 2, "pro-emmc": 3},
    "onekvm-nanokvm-go": {"nanokvm-go-sd": 4},
    "onekvm-picokvm": {"picokvm-sd": 5},
}
PREFIX = {"nanokvm": "onekvm-nanokvm", "pro-sd": "onekvm-nanokvm-pro-sd",
          "pro-emmc": "onekvm-nanokvm-pro-emmc", "nanokvm-go-sd": "onekvm-nanokvm-go-sd",
          "picokvm-sd": "onekvm-picokvm-sd"}
MAGIC = b"ONEKVM-IMG-SIG\0\0"
RELEASE_IMAGE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\.img$")


def openssl(*args, **kwargs):
    return subprocess.run(["openssl", *map(str, args)], check=True,
                          stdout=subprocess.PIPE, **kwargs).stdout


def sign_header(header, key, cert, trust, work):
    public = openssl("x509", "-in", cert, "-pubkey", "-noout")
    description = openssl("pkey", "-pubin", "-text", "-noout", input=public)
    if b"ASN1 OID: prime256v1" not in description:
        raise ValueError("image publisher certificate must use P-256")
    if trust:
        pins = re.findall(rb"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----",
                          trust.read_bytes(), flags=re.DOTALL)
        if not any(openssl("x509", "-pubkey", "-noout", input=pin) == public for pin in pins):
            raise ValueError("signing key is absent from the trusted publisher certificate bundle")
    signature = openssl("dgst", "-sha256", "-sign", key, input=header)
    public_path, signature_path = work / "publisher.pem", work / "signature"
    public_path.write_bytes(public)
    signature_path.write_bytes(signature)
    openssl("dgst", "-sha256", "-verify", public_path, "-signature", signature_path, input=header)
    if len(signature) > 72:
        raise ValueError("unexpected P-256 signature length")
    return (header + struct.pack("<H", len(signature)) + signature).ljust(512, b"\0")


def stage(args):
    expected_profile = PROFILES[args.machine].get(args.profile, False)
    if expected_profile is False:
        raise ValueError("profile does not match the selected Make machine")
    if not RELEASE_IMAGE_NAME.fullmatch(args.image.name):
        raise ValueError("the input must be a raw .img with a release filename")
    prefix = PREFIX[args.profile]
    if not (args.image.name == prefix + ".img" or args.image.name.startswith(prefix + "-")):
        raise ValueError("image filename does not match the selected release profile")
    name = args.image.name + ("" if args.compression == "raw" else "." + args.compression)
    args.output.mkdir(parents=True, exist_ok=True)
    output = args.output / name
    checksum = args.output / (name + ".sha256")
    if output.exists() or checksum.exists():
        raise ValueError(f"release asset already exists: {name}")

    with tempfile.TemporaryDirectory(prefix=".image-", dir=args.output) as directory:
        work = Path(directory)
        artifact = work / name
        with args.image.open("rb") as source, artifact.open("wb") as target:
            size = source.seek(0, 2)
            if size < 1024 or size >= 4 * 1024**3 or size % 512:
                raise ValueError("raw image size must be sector-aligned and less than 4 GiB")
            source.seek(size - 512)
            trailer = source.read(512)
            if trailer.startswith(MAGIC):
                raise ValueError("image already has a publisher signature")
            if (trailer[:16] != b"ONEKVM-IMG-META\0" or trailer[20] != expected_profile
                    or trailer[168:232].split(b"\0", 1)[0] != args.machine.encode("ascii")
                    or struct.unpack_from("<Q", trailer, 24)[0] != size - 512):
                raise ValueError("OneKVM image metadata does not match the release profile")
            source.seek(0)
            if args.compression == "gz":
                encoder = gzip.GzipFile(filename="", mode="wb", fileobj=target, mtime=0)
            elif args.compression == "xz":
                encoder = lzma.LZMAFile(target, "wb", filters=[
                    {"id": lzma.FILTER_LZMA2, "dict_size": 1024**2},
                ])
            else:
                encoder = contextlib.nullcontext(target)
            with encoder as encoded:
                digest = hashlib.sha256()
                remaining = size - 512
                while remaining:
                    chunk = source.read(min(remaining, 1024**2))
                    if not chunk:
                        raise ValueError("input image changed while staging")
                    remaining -= len(chunk)
                    digest.update(chunk)
                    encoded.write(chunk)
                actual_trailer = source.read(512)
                if actual_trailer != trailer or digest.digest() != trailer[36:68]:
                    raise ValueError("raw image payload or metadata changed")
                digest.update(trailer[:480])
                if digest.digest() != trailer[480:]:
                    raise ValueError("raw image metadata checksum does not match")
                digest.update(trailer[480:])
                encoded.write(trailer)
                if source.read(1):
                    raise ValueError("input image changed while staging")
                header = struct.pack("<16sQ32s32s", MAGIC, size, digest.digest(),
                                     args.profile.encode("ascii"))
                encoded.write(sign_header(header, args.key, args.cert, args.trust, work))
        with artifact.open("rb") as source:
            release_digest = hashlib.file_digest(source, "sha256").hexdigest()
        (work / checksum.name).write_text(f"{release_digest}  {name}\n")
        # Link into place without overwriting another release.
        output.hardlink_to(artifact)
        try:
            checksum.hardlink_to(work / checksum.name)
        except OSError:
            output.unlink()
            raise
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--machine", choices=PROFILES, required=True)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--compression", choices=["raw", "gz", "xz"], default="raw")
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--cert", type=Path, required=True)
    parser.add_argument("--trust", type=Path)
    parser.add_argument("--release-repo")
    parser.add_argument("--release-tag")
    args = parser.parse_args()
    if bool(args.release_repo) != bool(args.release_tag):
        parser.error("publishing requires both repository and tag")
    if args.release_repo and not args.trust:
        parser.error("publishing requires the provisioned publisher trust bundle")
    try:
        artifact = stage(args)
        print(artifact)
        if args.release_repo:
            subprocess.run(["gh", "release", "upload", args.release_tag, "--repo", args.release_repo,
                            str(artifact), str(artifact) + ".sha256"], check=True)
    except (ValueError, OSError, subprocess.CalledProcessError) as err:
        parser.exit(1, f"{err}\n")


if __name__ == "__main__":
    main()
