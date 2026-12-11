# Group in-tree modules into stable OneKVM-owned directories so every
# virtual/kernel provider can ship the same onekvm-kernel-module-* IPKs.

FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

inherit onekvm-kernel-identity

# Module.symvers is complete only after in-tree module compilation. External
# modules depend on this task too, so their identity cannot race that build.
python do_onekvm_kernel_identity() {
    bb.build.exec_func("onekvm_generate_kernel_identity", d)
}
addtask onekvm_kernel_identity after do_shared_workdir do_compile_kernelmodules before do_strip do_install do_deploy
do_install[postfuncs] += "onekvm_install_kernel_identity"

# Kernel outputs must not depend on ONEKVM_BUILD_ID: every preview timestamp
# would otherwise invalidate the kernel and all external modules in sstate.
# The package ships a placeholder; image rootfs postprocessing writes the
# real build ID, which is what check-slot-health compares on the device.
ONEKVM_KERNEL_PACKAGE_BUILD_ID = "unassigned"

onekvm_find_ko() {
    _prefix="$1"
    for _ext in ko ko.gz ko.xz ko.zst; do
        if [ -f "${_prefix}.${_ext}" ]; then
            printf '%s\n' "${_prefix}.${_ext}"
            return 0
        fi
    done
    return 1
}

onekvm_mv_ko() {
    _src_prefix="$1"
    _dest_dir="$2"
    _required="$3"
    _src=""
    if _src="$(onekvm_find_ko "$_src_prefix")"; then
        case "$_src" in
            *.ko) ;;
            *)
                bbfatal "compressed kernel module is not allowed in OneKVM IPKs: $_src"
                ;;
        esac
        install -d "$_dest_dir"
        mv "$_src" "$_dest_dir/"
        return 0
    fi
    if [ "$_required" = "yes" ]; then
        bbfatal "required OneKVM kernel module missing: ${_src_prefix}.ko (keep CONFIG_*=m, uncompressed)"
    fi
    return 1
}

onekvm_package_grouped_kernel_modules() {
    module_dir="$1"

    printf '%s\n' "${ONEKVM_KERNEL_PACKAGE_BUILD_ID}" >"$module_dir/onekvm-build-id"
    if [ ! -f "$module_dir/modules.dep" ]; then
        touch "$module_dir/modules.dep"
    fi

    # Keep the network modules in stable OneKVM-owned locations.  This
    # avoids package ownership changing when the vendor kernel layout is
    # updated and preserves the package names used by existing feeds.
    onekvm_mv_ko "$module_dir/kernel/drivers/net/tun" \
        "$module_dir/updates/onekvm-tun" yes

    install -d "$module_dir/updates/onekvm-container"
    for module_prefix in \
        "$module_dir/kernel/net/bridge/bridge" \
        "$module_dir/kernel/drivers/net/macvlan" \
        "$module_dir/kernel/drivers/net/veth"; do
        onekvm_mv_ko "$module_prefix" "$module_dir/updates/onekvm-container" yes
    done
    for module_prefix in \
        "$module_dir/kernel/net/llc/llc" \
        "$module_dir/kernel/net/802/stp"; do
        onekvm_mv_ko "$module_prefix" "$module_dir/updates/onekvm-container" no || true
    done

    # Debian-style: shared IP/UDP tunnel helpers ship in ip-tunnels; WireGuard
    # only carries wireguard.ko plus its crypto helpers and Depends on tunnels.
    install -d "$module_dir/updates/onekvm-ip-tunnels"
    for module_prefix in \
        "$module_dir/kernel/net/ipv4/ip_tunnel" \
        "$module_dir/kernel/net/ipv4/udp_tunnel" \
        "$module_dir/kernel/net/ipv4/tunnel4" \
        "$module_dir/kernel/net/ipv4/ipip" \
        "$module_dir/kernel/net/ipv4/ip_gre" \
        "$module_dir/kernel/net/ipv4/gre" \
        "$module_dir/kernel/net/ipv4/fou" \
        "$module_dir/kernel/net/ipv6/tunnel6" \
        "$module_dir/kernel/net/ipv6/ip6_udp_tunnel" \
        "$module_dir/kernel/net/ipv6/ip6_tunnel" \
        "$module_dir/kernel/net/ipv6/ip6_gre" \
        "$module_dir/kernel/net/ipv6/sit" \
        "$module_dir/kernel/drivers/net/vxlan" \
        "$module_dir/kernel/drivers/net/geneve" \
        "$module_dir/kernel/drivers/net/bareudp"; do
        onekvm_mv_ko "$module_prefix" "$module_dir/updates/onekvm-ip-tunnels" no || true
    done
    # VXLAN may land under drivers/net/vxlan/ on newer kernels.
    onekvm_mv_ko "$module_dir/kernel/drivers/net/vxlan/vxlan" \
        "$module_dir/updates/onekvm-ip-tunnels" no || true

    install -d "$module_dir/updates/onekvm-ppp"
    for module_prefix in \
        "$module_dir/kernel/drivers/net/slip/slhc" \
        "$module_dir/kernel/lib/crc/crc-ccitt" \
        "$module_dir/kernel/lib/crc-ccitt" \
        "$module_dir/kernel/drivers/net/ppp/ppp_generic" \
        "$module_dir/kernel/drivers/net/ppp/ppp_async" \
        "$module_dir/kernel/drivers/net/ppp/ppp_synctty" \
        "$module_dir/kernel/drivers/net/ppp/ppp_deflate" \
        "$module_dir/kernel/drivers/net/ppp/bsd_comp" \
        "$module_dir/kernel/drivers/net/ppp/ppp_mppe" \
        "$module_dir/kernel/drivers/net/ppp/pppoe" \
        "$module_dir/kernel/drivers/net/ppp/pppox" \
        "$module_dir/kernel/drivers/net/ppp/pptp" \
        "$module_dir/kernel/net/l2tp/l2tp_core" \
        "$module_dir/kernel/net/l2tp/l2tp_netlink" \
        "$module_dir/kernel/net/l2tp/l2tp_ppp" \
        "$module_dir/kernel/net/l2tp/l2tp_ip" \
        "$module_dir/kernel/net/l2tp/l2tp_eth"; do
        onekvm_mv_ko "$module_prefix" "$module_dir/updates/onekvm-ppp" no || true
    done

    install -d "$module_dir/updates/onekvm-zram"
    onekvm_mv_ko "$module_dir/kernel/drivers/block/zram/zram" \
        "$module_dir/updates/onekvm-zram" yes
    for module_prefix in \
        "$module_dir/kernel/mm/zsmalloc" \
        "$module_dir/kernel/drivers/block/zram" \
        "$module_dir/kernel/lib/lzo/lzo_compress" \
        "$module_dir/kernel/lib/lzo/lzo_decompress" \
        "$module_dir/kernel/crypto/lzo" \
        "$module_dir/kernel/crypto/lzo-rle"; do
        onekvm_mv_ko "$module_prefix" "$module_dir/updates/onekvm-zram" no || true
    done

    onekvm_mv_ko "$module_dir/kernel/drivers/net/wireguard/wireguard" \
        "$module_dir/updates/onekvm-wireguard" yes
    for module_prefix in \
        "$module_dir/kernel/lib/crypto/libblake2s" \
        "$module_dir/kernel/lib/crypto/libblake2s-generic" \
        "$module_dir/kernel/lib/crypto/libchacha" \
        "$module_dir/kernel/lib/crypto/libchacha20poly1305" \
        "$module_dir/kernel/lib/crypto/libcurve25519" \
        "$module_dir/kernel/lib/crypto/libcurve25519-generic" \
        "$module_dir/kernel/lib/crypto/libpoly1305"; do
        onekvm_mv_ko "$module_prefix" "$module_dir/updates/onekvm-wireguard" no || true
    done

    # CIFS also needs SMB helpers, netfs, DNS, UTF-8 and crypto modules. Keep
    # them together so installing the Samba plugin works without the optional
    # catch-all device module package. Older kernels use crypto/md[45].ko.
    for module_prefix in \
        "$module_dir/kernel/fs/cifs/cifs" \
        "$module_dir/kernel/fs/smb/client/cifs" \
        "$module_dir/kernel/fs/smb/common/cifs_md4" \
        "$module_dir/kernel/fs/smb/common/cifs_arc4" \
        "$module_dir/kernel/fs/netfs/netfs" \
        "$module_dir/kernel/net/dns_resolver/dns_resolver" \
        "$module_dir/kernel/fs/nls/nls_ucs2_utils" \
        "$module_dir/kernel/fs/nls/nls_utf8" \
        "$module_dir/kernel/lib/crypto/libmd5" \
        "$module_dir/kernel/lib/crypto/libarc4" \
        "$module_dir/kernel/crypto/ccm" \
        "$module_dir/kernel/crypto/md4" \
        "$module_dir/kernel/crypto/md5" \
        "$module_dir/kernel/crypto/arc4"; do
        onekvm_mv_ko "$module_prefix" "$module_dir/updates/onekvm-cifs" no || true
    done

    # AES is also needed by the native crypto backend. Keep it independent of
    # CIFS so offload session creation never depends on installing Samba.
    for module_prefix in \
        "$module_dir/kernel/lib/crypto/libaes" \
        "$module_dir/kernel/crypto/aes_generic"; do
        onekvm_mv_ko "$module_prefix" "$module_dir/updates/onekvm-crypto-aes" no || true
    done

    # Filter tables, conntrack and common matches are shared with NetBird and
    # other network extensions. nf_tables stays in the image's netfilter tree
    # with the rest of nftables: USB sharing, the network policy and the
    # firewall load it before any optional module tree is prepared.
    for module_prefix in \
        "$module_dir/kernel/net/netfilter/x_tables" \
        "$module_dir/kernel/net/netfilter/nf_conntrack" \
        "$module_dir/kernel/net/netfilter/xt_conntrack" \
        "$module_dir/kernel/net/netfilter/xt_comment" \
        "$module_dir/kernel/net/netfilter/xt_multiport" \
        "$module_dir/kernel/net/netfilter/xt_tcpudp" \
        "$module_dir/kernel/net/ipv4/netfilter/ip_tables" \
        "$module_dir/kernel/net/ipv4/netfilter/iptable_filter" \
        "$module_dir/kernel/net/ipv4/netfilter/nf_defrag_ipv4" \
        "$module_dir/kernel/net/ipv4/netfilter/nf_conntrack_ipv4" \
        "$module_dir/kernel/net/ipv4/netfilter/nf_reject_ipv4" \
        "$module_dir/kernel/net/ipv6/netfilter/ip6_tables" \
        "$module_dir/kernel/net/ipv6/netfilter/ip6table_filter" \
        "$module_dir/kernel/net/ipv6/netfilter/nf_defrag_ipv6" \
        "$module_dir/kernel/net/ipv6/netfilter/nf_conntrack_ipv6" \
        "$module_dir/kernel/net/ipv6/netfilter/nf_reject_ipv6"; do
        onekvm_mv_ko "$module_prefix" "$module_dir/updates/onekvm-netfilter-core" no || true
    done

    # Optional modules may become visible only after persistent slot storage
    # and staged updates are prepared. Do not ask systemd-modules-load to
    # load them before the current slot's persistent updates tree is mounted;
    # onekvm-persistence-modules prepares it once for all optional modules.
    # onekvm-core adds the condition that skips this unit at boot while the
    # firewall is off, so the condition always matches the installed CLI.
    install -d ${D}${systemd_system_unitdir}/onekvm-pre.target.wants
    cat >${D}${systemd_system_unitdir}/onekvm-firewall-modules.service <<EOF
[Unit]
Description=Prepare optional OneKVM firewall kernel modules
Requires=onekvm-persistence.service
Wants=onekvm-persistence-modules.service
After=onekvm-persistence.service onekvm-plugin-update.service onekvm-persistence-modules.service
Before=onekvm-pre.target onekvm.service

[Service]
Type=oneshot
ExecStart=${sbindir}/modprobe -a ${ONEKVM_FIREWALL_MODULES}
RemainAfterExit=yes
EOF
    ln -s ../onekvm-firewall-modules.service \
        ${D}${systemd_system_unitdir}/onekvm-pre.target.wants/onekvm-firewall-modules.service

    # Relocating .ko files leaves empty kernel/ trees that OE QA treats as
    # installed-but-not-shipped (slip/ppp/vxlan/llc/wireguard dirs).
    find "$module_dir/kernel" -type d -empty -delete 2>/dev/null || true
}

# kernel.bbclass splits each .ko into kernel-module-*. After we relocate
# grouped modules, drop those split packages so they do not stay empty
# RDEPENDS of kernel-modules or dual-provide kernel-module-tun.
python onekvm_drop_claimed_split_modules() {
    owned = {
        "/updates/onekvm-tun/": "onekvm-kernel-module-tun",
        "/updates/onekvm-container/": "onekvm-kernel-module-container",
        "/updates/onekvm-wireguard/": "onekvm-kernel-module-wireguard",
        "/updates/onekvm-zram/": "onekvm-kernel-module-zram",
        "/updates/onekvm-ip-tunnels/": "onekvm-kernel-module-ip-tunnels",
        "/updates/onekvm-ppp/": "onekvm-kernel-module-ppp",
        "/updates/onekvm-cifs/": "onekvm-kernel-module-cifs",
        "/updates/onekvm-storage-core/": "onekvm-kernel-module-storage-core",
        "/updates/onekvm-filesystems/": "onekvm-kernel-module-filesystems",
        "/updates/onekvm-iscsi/": "onekvm-kernel-module-iscsi",
        "/updates/onekvm-netfilter-core/": "onekvm-kernel-module-netfilter-core",
        "/kernel/net/netfilter/": "onekvm-kernel-module-netfilter",
        "/kernel/net/ipv4/netfilter/": "onekvm-kernel-module-netfilter",
        "/kernel/net/ipv6/netfilter/": "onekvm-kernel-module-netfilter",
        "/kernel/net/bridge/netfilter/": "onekvm-kernel-module-netfilter",
        "/kernel/fs/cifs/": "onekvm-kernel-module-cifs",
        "/kernel/fs/smb/client/": "onekvm-kernel-module-cifs",
    }
    packages = (d.getVar("PACKAGES") or "").split()
    drop = []
    for pkg in packages:
        if pkg.startswith("onekvm-"):
            continue
        files = d.getVar("FILES:" + pkg) or ""
        for token, owner in owned.items():
            if token in files:
                drop.append(pkg)
                # Preserve both the ABI-suffixed package name and its plain
                # aliases. Machine dependencies use names such as
                # kernel-module-sd-mod even after its .ko moves into a group.
                provides = d.getVar("RPROVIDES:" + pkg) or ""
                d.appendVar("RPROVIDES:" + owner, " " + pkg + " " + provides)
                break
    if not drop:
        return
    d.setVar("PACKAGES", " ".join(pkg for pkg in packages if pkg not in drop))
    metapkg = d.getVar("KERNEL_MODULES_META_PACKAGE")
    if metapkg:
        rdepends = (d.getVar("RDEPENDS:" + metapkg) or "").split()
        d.setVar(
            "RDEPENDS:" + metapkg,
            " ".join(dep for dep in rdepends if dep not in drop),
        )
}

PACKAGESPLITFUNCS:append = " onekvm_drop_claimed_split_modules"
