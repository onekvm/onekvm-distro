#!/usr/bin/env python3
"""Write a SHA-256 Packages index for a local test feed."""

import argparse
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile


CONTROL_ARCHIVES = ("control.tar.gz", "control.tar.xz", "control.tar.zst")


def read_control(package: Path) -> str:
    members = subprocess.check_output(["ar", "t", package], text=True).splitlines()
    member = next((name for name in CONTROL_ARCHIVES if name in members), None)
    if member is None:
        raise ValueError(f"{package}: missing control archive")
    data = subprocess.check_output(["ar", "p", package, member])
    if member.endswith(".zst"):
        data = subprocess.check_output(["zstd", "-dc"], input=data)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as archive:
        for entry in archive:
            if entry.name in ("control", "./control") and entry.isfile():
                with archive.extractfile(entry) as control:
                    return control.read().decode("utf-8").rstrip("\r\n")
    raise ValueError(f"{package}: missing control file")


def make_index(feed_dir: Path, output: Path) -> None:
    if not feed_dir.is_dir():
        raise ValueError(f"{feed_dir}: feed directory does not exist")
    records = []
    for package in sorted(feed_dir.glob("*.ipk")):
        control = read_control(package)
        with package.open("rb") as ipk:
            digest = hashlib.file_digest(ipk, "sha256").hexdigest()
        records.append(
            f"{control}\nFilename: {package.name}\nSize: {package.stat().st_size}\n"
            f"SHA256sum: {digest}\n\n"
        )
    output.write_text("".join(records), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("feed_dir", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        make_index(args.feed_dir, args.output)
    except (OSError, ValueError, subprocess.CalledProcessError, tarfile.TarError) as error:
        parser.exit(1, f"error: {error}\n")


if __name__ == "__main__":
    main()
