# A release string is not an ABI identity. Bind image metadata and optional
# module IPKs to the actual kernel build, including same-release rebuilds.
python onekvm_generate_kernel_identity() {
    import hashlib
    import json
    from pathlib import Path

    build = Path(d.getVar("B"))
    release = (build / "include/config/kernel.release").read_text().strip()
    components = {}
    for name in ("vmlinux", ".config", "System.map", "Module.symvers"):
        path = build / name
        if not path.is_file() or path.stat().st_size == 0:
            bb.fatal("Cannot identify the kernel: missing %s" % path)
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
        components[name] = digest.hexdigest()
    identity = {"schema": 1, "machine": d.getVar("MACHINE"),
                "release": release, "components": components}
    canonical = json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()
    identity["magic"] = "sha256:" + hashlib.sha256(canonical).hexdigest()
    shared = Path(d.getVar("STAGING_KERNEL_BUILDDIR"))
    (shared / "onekvm-kernel.json").write_text(json.dumps(identity, sort_keys=True) + "\n")
    (shared / "onekvm-kernel-magic").write_text(identity["magic"] + "\n")
}

python onekvm_install_kernel_identity() {
    import json
    import shutil
    from pathlib import Path

    shared = Path(d.getVar("STAGING_KERNEL_BUILDDIR"))
    identity = json.loads((shared / "onekvm-kernel.json").read_text())
    target = Path(d.getVar("D") + d.getVar("nonarch_base_libdir")) / "modules" / identity["release"]
    target.mkdir(parents=True, exist_ok=True)
    for name in ("onekvm-kernel.json", "onekvm-kernel-magic"):
        shutil.copyfile(shared / name, target / name)
}

python onekvm_kernel_ipk_metadata() {
    import json
    from pathlib import Path

    identity = json.loads((Path(d.getVar("STAGING_KERNEL_BUILDDIR")) / "onekvm-kernel.json").read_text())
    root = Path(d.getVar("PKGDEST"))
    for package in (d.getVar("PACKAGES") or "").split():
        payload = root / package
        # Built-in drivers can leave an ALLOW_EMPTY module package behind.
        # It still participates in kernel dependency resolution and needs an
        # identity, even though there is no .ko payload to discover.
        module_package = "kernel-module" in package or package == d.getVar("PN")
        if not module_package and not any(
                path.is_file() and ".debug" not in path.parts
                for pattern in ("*.ko", "*.ko.*") for path in payload.rglob(pattern)):
            continue
        d.appendVar("PACKAGE_ADD_METADATA_IPK:" + package,
                    "\nX-OneKVM-Kernel-Release: %s\nX-OneKVM-Kernel-Magic: %s\n" %
                    (identity["release"], identity["magic"]))
}

# kernel-module-split creates per-driver packages during do_package. Stamp
# them after splitting, before emit_pkgdata serializes package metadata.
# A write_ipk prefunc only sees the recipe's original PACKAGES, and its
# changes can also be replaced by read_subpackage_metadata in the writer.
PACKAGEFUNCS:prepend = "onekvm_kernel_ipk_metadata "
PKGDATA_VARS:append = " PACKAGE_ADD_METADATA_IPK"
PACKAGEVARS:append = " PACKAGE_ADD_METADATA_IPK"
