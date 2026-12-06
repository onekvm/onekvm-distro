"""Check the built CIFS IPK's ELF dependencies and runtime-selected modules."""

import argparse
import io
import re
import subprocess
import tarfile
from pathlib import PurePosixPath


def module_field(payload, name):
    values = re.findall(rb"(?:^|\x00)" + name.encode() + rb"=([^\x00]*)", payload)
    assert len(values) == 1, f"expected one {name} module field"
    return values[0].decode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ipk")
    parser.add_argument("config", help="the matching kernel .config")
    args = parser.parse_args()
    compressed = subprocess.check_output(["ar", "p", args.ipk, "data.tar.gz"])
    modules = {}
    releases = set()
    with tarfile.open(fileobj=io.BytesIO(compressed), mode="r:gz") as archive:
        for entry in archive:
            if not entry.isfile():
                continue
            path = PurePosixPath(entry.name)
            assert path.suffix == ".ko", f"unexpected CIFS payload: {path}"
            assert "/updates/onekvm-cifs/" in str(path), path
            payload = archive.extractfile(entry).read()
            name = module_field(payload, "name")
            assert name not in modules, f"duplicate module: {name}"
            modules[name] = set(filter(None, module_field(payload, "depends").split(",")))
            releases.add(module_field(payload, "vermagic"))
    assert "cifs" in modules, "the CIFS package is empty or lacks cifs.ko"
    assert len(releases) == 1, f"mixed kernel ABIs: {releases}"
    for name, dependencies in modules.items():
        missing = dependencies - modules.keys()
        assert not missing, f"{name} requires unbundled modules: {sorted(missing)}"

    # These are requested at runtime, so they do not appear in cifs.ko's
    # depends field. Built-in implementations need no module in this IPK.
    config = set(open(args.config).read().splitlines())
    for option, name in {
        "CONFIG_NLS_UTF8": "nls_utf8",
        "CONFIG_CRYPTO_AES": "aes_generic",
        "CONFIG_CRYPTO_LIB_AES": "libaes",
        "CONFIG_CRYPTO_CCM": "ccm",
    }.items():
        if f"{option}=m" in config:
            assert name in modules, f"missing runtime-selected module: {name}"
    print(f"CIFS package: {len(modules)} modules, complete dependencies, one ABI")


if __name__ == "__main__":
    main()
