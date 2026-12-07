SUMMARY = "OneKVM base runtime"
DESCRIPTION = "OneKVM server, CLI, web UI and shared runtime; machine appends add the video backend"
LICENSE = "GPL-3.0-only"
PR = "r19"

# BSP appends select different machine packages and video backends.
PACKAGE_ARCH = "${MACHINE_ARCH}"

inherit packagegroup

# Keep incremental builds from racing the SPDX document for this layer-local
# package when it is first added to an existing pkgdata cache.
do_create_package_spdx[depends] += "onekvm-feed-metadata:do_create_package_spdx"

RDEPENDS:${PN} = "\
    onekvm-persistence \
    onekvm-watchdog \
    onekvm-adb-debug \
    onekvm-feed-key \
    onekvm-extension-host \
    onekvm-extension-firewall \
    onekvm-feed-metadata \
    onekvm-core \
    onekvm-discovery \
    onekvm-cli \
    onekvm-kernel-module-zram \
    onekvm-zram \
    onekvm-ui \
    screenfetch \
    curl \
    wget \
    iptables \
    nftables \
    onekvm-extension-plugin-marketplace \
    zip \
    e2fsprogs-tune2fs \
    systemd-container \
    util-linux-nsenter \
    locale-base-en-us \
    musl-locales \
    ${@bb.utils.contains('DISTRO_FEATURES', 'rauc', 'onekvm-rauc-health rauc', '', d)} \
"

RRECOMMENDS:${PN} += "onekvm-l10n-zh onekvm-l10n-zh-tw"

# Samba stays out of the default image. `make build extension samba` builds
# onekvm-extension-samba and onekvm-samba-runtime for the package feed.
# CoreMark and WireGuard stay out too. `make build extension wireguard` builds
# onekvm-extension-wireguard, which installs wireguard-tools and
# onekvm-kernel-module-wireguard (and that module's IP-tunnel dependency).
