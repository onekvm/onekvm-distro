SUMMARY = "Optional OneKVM network administration tools"
DESCRIPTION = "Installs IP tunnel, Netfilter, IPTables, NFTables, IPSet and WireGuard support"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"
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
