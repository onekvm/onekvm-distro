# Common OneKVM kernel-module IPKs. Every virtual/kernel provider must
# produce these names so extension recipes can RDEPEND on them without
# machine overrides. Device-specific leftovers stay in
# ONEKVM_EXTRA_KERNEL_MODULE_PACKAGES (appended last so the catch-all
# does not steal grouped files).

ONEKVM_EXTRA_KERNEL_MODULE_PACKAGES ?= ""

PACKAGES =+ " \
    onekvm-kernel-module-tun \
    onekvm-kernel-module-container \
    onekvm-kernel-module-wireguard \
    onekvm-kernel-module-zram \
    onekvm-kernel-module-cifs \
    onekvm-kernel-module-crypto-aes \
    onekvm-kernel-modules-base \
    onekvm-kernel-module-ip-tunnels \
    onekvm-kernel-module-ppp \
    onekvm-kernel-module-netfilter-core \
    onekvm-kernel-module-firewall \
    onekvm-kernel-module-netfilter \
    ${ONEKVM_EXTRA_KERNEL_MODULE_PACKAGES} \
"

SUMMARY:onekvm-kernel-module-tun = "OneKVM TUN/TAP kernel module"
FILES:onekvm-kernel-module-tun = "${nonarch_base_libdir}/modules/*/updates/onekvm-tun"
RDEPENDS:onekvm-kernel-module-tun = "kmod"
RPROVIDES:onekvm-kernel-module-tun = "kernel-module-tun"

SUMMARY:onekvm-kernel-module-container = "OneKVM nspawn/OCI kernel modules"
FILES:onekvm-kernel-module-container = "${nonarch_base_libdir}/modules/*/updates/onekvm-container"
RDEPENDS:onekvm-kernel-module-container = "kmod"
RPROVIDES:onekvm-kernel-module-container = " \
    kernel-module-bridge kernel-module-macvlan kernel-module-veth \
    kernel-module-llc kernel-module-stp \
"

SUMMARY:onekvm-kernel-module-zram = "OneKVM compressed RAM block device"
FILES:onekvm-kernel-module-zram = "${nonarch_base_libdir}/modules/*/updates/onekvm-zram"
RDEPENDS:onekvm-kernel-module-zram = "kmod onekvm-kernel-modules-base (= ${EXTENDPKGV})"
RPROVIDES:onekvm-kernel-module-zram = "kernel-module-zram kernel-module-zsmalloc"
ALLOW_EMPTY:onekvm-kernel-module-zram = "1"

SUMMARY:onekvm-kernel-module-wireguard = "OneKVM WireGuard kernel module and crypto dependencies"
FILES:onekvm-kernel-module-wireguard = "${nonarch_base_libdir}/modules/*/updates/onekvm-wireguard"
RDEPENDS:onekvm-kernel-module-wireguard = " \
    kmod \
    onekvm-kernel-module-ip-tunnels (= ${EXTENDPKGV}) \
"
RPROVIDES:onekvm-kernel-module-wireguard = "kernel-module-wireguard"

SUMMARY:onekvm-kernel-module-cifs = "OneKVM SMB2/SMB3 client kernel module"
FILES:onekvm-kernel-module-cifs = "${nonarch_base_libdir}/modules/*/updates/onekvm-cifs"
RDEPENDS:onekvm-kernel-module-cifs = " \
    kmod \
    onekvm-kernel-modules-base (= ${EXTENDPKGV}) \
    onekvm-kernel-module-crypto-aes (= ${EXTENDPKGV}) \
"
RPROVIDES:onekvm-kernel-module-cifs = " \
    kernel-module-cifs kernel-module-cifs-md4 kernel-module-cifs-arc4 \
    kernel-module-netfs kernel-module-dns-resolver \
    kernel-module-nls-ucs2-utils kernel-module-nls-utf8 \
    kernel-module-libmd5 kernel-module-libarc4 kernel-module-ccm \
    kernel-module-md4 kernel-module-md5 kernel-module-arc4 \
"
ALLOW_EMPTY:onekvm-kernel-module-cifs = "1"

SUMMARY:onekvm-kernel-module-crypto-aes = "OneKVM AES cipher and library kernel modules"
FILES:onekvm-kernel-module-crypto-aes = "${nonarch_base_libdir}/modules/*/updates/onekvm-crypto-aes"
RDEPENDS:onekvm-kernel-module-crypto-aes = "kmod onekvm-kernel-modules-base (= ${EXTENDPKGV})"
RPROVIDES:onekvm-kernel-module-crypto-aes = "kernel-module-libaes kernel-module-aes-generic"
ALLOW_EMPTY:onekvm-kernel-module-crypto-aes = "1"

SUMMARY:onekvm-kernel-modules-base = "OneKVM kernel module dependency metadata"
FILES:onekvm-kernel-modules-base = " \
    ${nonarch_base_libdir}/modules/*/modules.alias \
    ${nonarch_base_libdir}/modules/*/modules.alias.bin \
    ${nonarch_base_libdir}/modules/*/modules.dep \
    ${nonarch_base_libdir}/modules/*/modules.dep.bin \
    ${nonarch_base_libdir}/modules/*/modules.devname \
    ${nonarch_base_libdir}/modules/*/modules.softdep \
    ${nonarch_base_libdir}/modules/*/modules.symbols \
    ${nonarch_base_libdir}/modules/*/modules.symbols.bin \
    ${nonarch_base_libdir}/modules/*/onekvm-build-id \
    ${nonarch_base_libdir}/modules/*/onekvm-kernel.json \
    ${nonarch_base_libdir}/modules/*/onekvm-kernel-magic \
"

SUMMARY:onekvm-kernel-module-ip-tunnels = "Optional OneKVM IP tunnel kernel modules"
DESCRIPTION:onekvm-kernel-module-ip-tunnels = "Debian-style modular IP tunnels (GRE, IPIP, FOU, SIT, VXLAN, GENEVE, BareUDP) plus shared IP/UDP tunnel helpers used by WireGuard."
FILES:onekvm-kernel-module-ip-tunnels = "${nonarch_base_libdir}/modules/*/updates/onekvm-ip-tunnels"
RDEPENDS:onekvm-kernel-module-ip-tunnels = " \
    kmod \
    onekvm-kernel-modules-base (= ${EXTENDPKGV}) \
"
RPROVIDES:onekvm-kernel-module-ip-tunnels = " \
    onekvm-kernel-modules-ip-tunnels \
    kernel-module-ip-tunnel kernel-module-ip6-tunnel \
    kernel-module-udp-tunnel kernel-module-ip6-udp-tunnel \
    kernel-module-ipip kernel-module-ip-gre kernel-module-gre \
    kernel-module-fou kernel-module-sit kernel-module-ip6-gre \
    kernel-module-vxlan kernel-module-geneve kernel-module-bareudp \
"
RREPLACES:onekvm-kernel-module-ip-tunnels = "onekvm-kernel-modules-ip-tunnels"
RCONFLICTS:onekvm-kernel-module-ip-tunnels = "onekvm-kernel-modules-ip-tunnels"
ALLOW_EMPTY:onekvm-kernel-module-ip-tunnels = "1"

SUMMARY:onekvm-kernel-module-ppp = "Optional OneKVM PPP/L2TP kernel modules"
DESCRIPTION:onekvm-kernel-module-ppp = "Modular PPP, PPPoE, PPTP and L2TP drivers for OpenVPN/PPTP/L2TP/PPPoE userspace clients."
FILES:onekvm-kernel-module-ppp = "${nonarch_base_libdir}/modules/*/updates/onekvm-ppp"
RDEPENDS:onekvm-kernel-module-ppp = " \
    kmod \
    onekvm-kernel-modules-base (= ${EXTENDPKGV}) \
"
RPROVIDES:onekvm-kernel-module-ppp = " \
    kernel-module-ppp-generic kernel-module-ppp-async kernel-module-ppp-synctty \
    kernel-module-ppp-deflate kernel-module-bsd-comp kernel-module-ppp-mppe \
    kernel-module-pppoe kernel-module-pppox kernel-module-pptp \
    kernel-module-l2tp-core kernel-module-l2tp-netlink kernel-module-l2tp-ppp \
    kernel-module-l2tp-ip kernel-module-l2tp-eth \
"
ALLOW_EMPTY:onekvm-kernel-module-ppp = "1"

SUMMARY:onekvm-kernel-module-netfilter-core = "Shared OneKVM packet filtering and connection tracking modules"
FILES:onekvm-kernel-module-netfilter-core = "${nonarch_base_libdir}/modules/*/updates/onekvm-netfilter-core"
RDEPENDS:onekvm-kernel-module-netfilter-core = "kmod onekvm-kernel-modules-base (= ${EXTENDPKGV})"
RPROVIDES:onekvm-kernel-module-netfilter-core = " \
    kernel-module-x-tables kernel-module-ip-tables kernel-module-ip6-tables \
    kernel-module-iptable-filter kernel-module-ip6table-filter \
    kernel-module-nf-conntrack kernel-module-nf-conntrack-ipv4 kernel-module-nf-conntrack-ipv6 \
    kernel-module-nf-defrag-ipv4 kernel-module-nf-defrag-ipv6 \
    kernel-module-nf-reject-ipv4 kernel-module-nf-reject-ipv6 \
    kernel-module-xt-conntrack kernel-module-xt-comment kernel-module-xt-multiport kernel-module-xt-tcpudp \
"
ALLOW_EMPTY:onekvm-kernel-module-netfilter-core = "1"

SUMMARY:onekvm-kernel-module-firewall = "Loads the kernel modules for OneKVM firewall settings"
DESCRIPTION:onekvm-kernel-module-firewall = "Loads nf_tables, connection state and reject support for the firewall before Core starts. The modules are in onekvm-kernel-module-netfilter and onekvm-kernel-module-netfilter-core."
ONEKVM_FIREWALL_MODULES = "nf_tables nft_ct nft_reject_inet"
FILES:onekvm-kernel-module-firewall = " \
    ${systemd_system_unitdir}/onekvm-firewall-modules.service \
    ${systemd_system_unitdir}/onekvm-pre.target.wants/onekvm-firewall-modules.service \
"
RDEPENDS:onekvm-kernel-module-firewall = "kmod onekvm-persistence onekvm-kernel-module-netfilter (= ${EXTENDPKGV}) onekvm-kernel-module-netfilter-core (= ${EXTENDPKGV})"
ALLOW_EMPTY:onekvm-kernel-module-firewall = "1"

# Core can administer rules but deliberately cannot insert kernel modules.
# Prepare the optional runtime on install and before Core starts on later boots.
pkg_postinst:onekvm-kernel-module-firewall() {
    if [ -z "$D" ]; then
        depmod -a
        modprobe -a ${ONEKVM_FIREWALL_MODULES}
        if [ -d /run/systemd/system ]; then
            systemctl daemon-reload
        fi
    fi
}

pkg_postrm:onekvm-kernel-module-firewall() {
    if [ -z "$D" ]; then
        depmod -a
        if [ -d /run/systemd/system ]; then
            systemctl stop onekvm-firewall-modules.service || true
            systemctl daemon-reload
        fi
    fi
}

SUMMARY:onekvm-kernel-module-netfilter = "Optional OneKVM Netfilter, IPSet and IPTables kernel modules"
FILES:onekvm-kernel-module-netfilter = " \
    ${nonarch_base_libdir}/modules/*/kernel/net/netfilter \
    ${nonarch_base_libdir}/modules/*/kernel/net/ipv4/netfilter \
    ${nonarch_base_libdir}/modules/*/kernel/net/ipv6/netfilter \
    ${nonarch_base_libdir}/modules/*/kernel/net/bridge/netfilter \
"
RDEPENDS:onekvm-kernel-module-netfilter = "onekvm-kernel-module-netfilter-core (= ${EXTENDPKGV})"
RREPLACES:onekvm-kernel-module-netfilter = "onekvm-kernel-modules-netfilter"
RCONFLICTS:onekvm-kernel-module-netfilter = "onekvm-kernel-modules-netfilter"
RPROVIDES:onekvm-kernel-module-netfilter = " \
    kernel-module-ip-set kernel-module-ipt-masquerade \
    kernel-module-iptable-nat kernel-module-nf-nat \
    kernel-module-nf-tables kernel-module-nft-compat kernel-module-nft-ct \
    kernel-module-nft-reject kernel-module-nft-reject-inet \
"
ALLOW_EMPTY:onekvm-kernel-module-netfilter = "1"

# modules.dep is generated for the image rootfs. A later opkg install of one
# of these packages adds .ko files that modprobe cannot see until depmod runs.
# During rootfs creation $D is set and the image postprocess runs depmod.
python () {
    script = 'if [ -z "$D" ]; then\n    depmod -a\nfi\n'
    for pkg in (d.getVar("PACKAGES") or "").split():
        if "kernel-module" not in pkg and pkg != "onekvm-kernel-modules-base":
            continue
        postinst = d.getVar("pkg_postinst:%s" % pkg) or ""
        if "depmod" not in postinst:
            d.setVar("pkg_postinst:%s" % pkg, script)
        postrm = d.getVar("pkg_postrm:%s" % pkg) or ""
        if "depmod" not in postrm:
            d.setVar("pkg_postrm:%s" % pkg, script)
        rdepends = (d.getVar("RDEPENDS:%s" % pkg) or "").split()
        if "kmod" not in rdepends:
            d.appendVar("RDEPENDS:%s" % pkg, " kmod")
}
