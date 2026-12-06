# Workspace kernel sources can contain host tools from an earlier in-tree
# build. kernel-devsrc copies scripts/ from S after cleaning B's objects, so
# these would otherwise leak host executables, linked for the build host's C
# library, into development IPKs. Keep sources and generated headers;
# `make scripts` rebuilds tools on target.
ONEKVM_KERNEL_DEVSRC_CLEAN_TOOLS ?= "1"

python onekvm_clean_kernel_devsrc_tools() {
    import os
    from pathlib import Path

    modules = Path(d.getVar("D") + d.getVar("KERNEL_BUILD_ROOT"))
    for build in modules.glob("*/build"):
        for directory in (build / "scripts", build / "tools"):
            for root, _, files in os.walk(directory):
                for name in files:
                    path = Path(root) / name
                    if path.is_symlink():
                        continue
                    with path.open("rb") as stream:
                        magic = stream.read(8)
                    if magic.startswith(b"\x7fELF") or magic == b"!<arch>\n" or name.endswith((".o", ".a", ".cmd")):
                        bb.note("Removing kernel build tool artifact: %s" % path.relative_to(build))
                        path.unlink()
}
do_install[postfuncs] += "${@bb.utils.contains('ONEKVM_KERNEL_DEVSRC_CLEAN_TOOLS', '1', 'onekvm_clean_kernel_devsrc_tools', '', d)}"
