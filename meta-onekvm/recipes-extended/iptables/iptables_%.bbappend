# OneKVM ships only the nftables backend: iptables and ip6tables are
# iptables-nft, and the legacy multi-call binary is left out.
PACKAGECONFIG:append = " libnftnl"

do_install:append() {
    for name in iptables iptables-save iptables-restore \
            ip6tables ip6tables-save ip6tables-restore; do
        ln -sf xtables-nft-multi ${D}${sbindir}/$name
    done
    rm -f ${D}${sbindir}/xtables-legacy-multi \
        ${D}${sbindir}/iptables-legacy ${D}${sbindir}/iptables-legacy-save \
        ${D}${sbindir}/iptables-legacy-restore \
        ${D}${sbindir}/ip6tables-legacy ${D}${sbindir}/ip6tables-legacy-save \
        ${D}${sbindir}/ip6tables-legacy-restore \
        ${D}${bindir}/iptables-xml
    rmdir --ignore-fail-on-non-empty ${D}${bindir}
}

RRECOMMENDS:${PN} += "kernel-module-nf-tables kernel-module-nft-compat"

# Network extensions manage their own policy. Installing their shared tools
# must not restore a second set of rules during boot.
SYSTEMD_AUTO_ENABLE:${PN} = "disable"
