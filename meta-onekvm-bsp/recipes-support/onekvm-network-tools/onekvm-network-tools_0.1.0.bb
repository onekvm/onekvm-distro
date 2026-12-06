SUMMARY = "Optional OneKVM network administration tools"
DESCRIPTION = "Installs IP tunnel, Netfilter, IPTables, NFTables, IPSet and WireGuard support"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"
PR = "r4"

COMPATIBLE_MACHINE = "^onekvm-"
PACKAGE_ARCH = "${MACHINE_ARCH}"

ALLOW_EMPTY:${PN} = "1"
RDEPENDS:${PN} = " \
    iproute2 \
    ipset \
    iptables \
    iptables-modules \
    nftables \
    wireguard-tools \
    onekvm-kernel-module-wireguard \
    onekvm-kernel-module-ip-tunnels \
    onekvm-kernel-module-netfilter \
    onekvm-kernel-module-firewall \
"
RRECOMMENDS:${PN} = " \
    onekvm-kernel-module-tun \
    onekvm-kernel-module-ppp \
    openvpn \
    ppp \
    ppp-oe \
    pptp-linux \
    xl2tpd \
"
