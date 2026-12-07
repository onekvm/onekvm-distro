SUMMARY = "Optional debugging and development tools for OneKVM"
DESCRIPTION = "Feed-only C/C++ toolchain, GDB, strace, CMake/Ninja, Git and kernel module development tools. Not installed in the default image."
LICENSE = "GPL-3.0-only"

# The kernel header dependency is specific to the selected machine.
PACKAGE_ARCH = "${MACHINE_ARCH}"

inherit packagegroup

# This is also a feed build entry point: emit IPKs for nested dependencies,
# rather than stopping at their package metadata (for example kernel-devsrc).
do_build[recrdeptask] += "do_package_write_ipk"
RDEPENDS:${PN} = "\
    packagegroup-onekvm-buildessential \
    gdb \
    gdbserver \
    strace \
    cmake \
    ninja \
    dkms \
    linux-headers \
"
