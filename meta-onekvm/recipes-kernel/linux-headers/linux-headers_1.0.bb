SUMMARY = "Build headers for the OneKVM machine kernel"
DESCRIPTION = "Installs the configured kernel build tree for external modules. Linux userspace UAPI headers are provided separately by linux-libc-headers-dev."
LICENSE = "GPL-3.0-only"

PACKAGE_ARCH = "${MACHINE_ARCH}"

inherit packagegroup

RDEPENDS:${PN} = "kernel-devsrc"
