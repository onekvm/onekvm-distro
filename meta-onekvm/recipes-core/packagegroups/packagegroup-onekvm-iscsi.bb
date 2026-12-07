SUMMARY = "Optional iSCSI initiator and target tools and modules for OneKVM"
LICENSE = "GPL-3.0-only"
PACKAGE_ARCH = "${MACHINE_ARCH}"

inherit packagegroup

do_build[recrdeptask] += "do_package_write_ipk"
RDEPENDS:${PN} = "iscsi-initiator-utils targetcli-fb python3-rtslib-fb onekvm-kernel-module-iscsi"
