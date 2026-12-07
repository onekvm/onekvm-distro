SUMMARY = "Optional OneKVM network and diagnostic feed packages"
DESCRIPTION = "Build entry point for optional feed packages; not installed in images."
LICENSE = "GPL-3.0-only"
PR = "r2"

# Kernel module dependencies and extension backends vary by machine.
PACKAGE_ARCH = "${MACHINE_ARCH}"

inherit packagegroup

# Emit IPKs for the complete runtime dependency closure.
do_build[recrdeptask] += "do_package_write_ipk"

RDEPENDS:${PN} = " \
    packagegroup-onekvm-cli-tools \
    packagegroup-onekvm-network-diagnostics \
    alsa-utils \
    iproute2 \
    ipset \
    iptables \
    nftables \
    wireguard-tools \
    onekvm-extension-firewall \
    onekvm-extension-ip-tunnels \
    onekvm-extension-wireguard \
    onekvm-network-tools \
    gcompat \
"
