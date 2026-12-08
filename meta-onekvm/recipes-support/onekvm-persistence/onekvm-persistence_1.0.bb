SUMMARY = "OneKVM persistent partition and slot state setup"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=8a5a0a588995e3e2c2bfa68f5413df57"
PR = "r11"

SRC_URI = "git://github.com/onekvm/onekvm-system-lifecycle.git;protocol=https;branch=main;name=lifecycle"
SRCREV_lifecycle = "224ab6e6ec43e6512886d08d4253fceefccdd1e3"
SRCREV_FORMAT = "lifecycle"

inherit systemd

PACKAGE_ARCH = "${MACHINE_ARCH}"

# The depmod cache needs stat's nanosecond mtime/ctime output.
RDEPENDS:${PN} += "coreutils kmod util-linux-flock"

do_install() {
    install -Dm0755 ${S}/persistence/prepare-persistence \
        ${D}${libexecdir}/onekvm/prepare-persistence
    install -Dm0755 ${S}/persistence/prepare-persistence-modules \
        ${D}${libexecdir}/onekvm/prepare-persistence-modules
    install -Dm0644 ${S}/persistence/onekvm-persistence.service \
        ${D}${systemd_system_unitdir}/onekvm-persistence.service
    install -Dm0644 ${S}/persistence/onekvm-persistence-modules.service \
        ${D}${systemd_system_unitdir}/onekvm-persistence-modules.service
    install -Dm0644 ${S}/persistence/feeds.conf \
        ${D}${sysconfdir}/opkg/onekvm-feed.conf
    if [ -n "${ONEKVM_FEED_VERSION_URL}" ]; then
        printf '\n%s\n' \
            'src onekvm-metadata ${ONEKVM_FEED_VERSION_URL}/packages/all' \
            'src onekvm-all ${ONEKVM_FEED_VERSION_URL}/packages/all' \
            'src onekvm-main ${ONEKVM_FEED_VERSION_URL}/packages/${ONEKVM_FEED_ARCH}/main' \
            'src onekvm-extensions ${ONEKVM_FEED_VERSION_URL}/packages/${ONEKVM_FEED_ARCH}/extensions' \
            'src onekvm-target ${ONEKVM_FEED_VERSION_URL}/targets/${ONEKVM_FEED_PRODUCT}' \
            >> ${D}${sysconfdir}/opkg/onekvm-feed.conf
    fi
    install -Dm0644 ${D}${sysconfdir}/opkg/onekvm-feed.conf \
        ${D}${datadir}/onekvm/defaults/opkg/feeds.conf
    install -Dm0644 ${S}/persistence/systemd-nspawn@.service.d/20-onekvm-persistence.conf \
        ${D}${systemd_system_unitdir}/systemd-nspawn@.service.d/20-onekvm-persistence.conf

    install -d \
        ${D}${localstatedir}/lib/onekvm \
        ${D}${localstatedir}/lib/onekvm/extensions/config \
        ${D}${localstatedir}/lib/onekvm/extensions/state \
        ${D}/data/onekvm/apps \
        ${D}/data/onekvm/app-data/core \
        ${D}/data/pkg-state/slots/A/opkg \
        ${D}/data/pkg-state/slots/B/opkg \
        ${D}/data/pkg-state/opkg/lists \
        ${D}/data/pkg-state/opkg/cache \
        ${D}/data/rauc \
        ${D}/mnt/storage
}

SYSTEMD_SERVICE:${PN} = "onekvm-persistence.service onekvm-persistence-modules.service"
SYSTEMD_AUTO_ENABLE:${PN} = "enable"

FILES:${PN} += "${sysconfdir}/opkg/onekvm-feed.conf ${localstatedir}/lib/onekvm /data /mnt/storage ${libexecdir}/onekvm ${datadir}/onekvm/defaults \
                ${systemd_system_unitdir}/systemd-nspawn@.service.d/20-onekvm-persistence.conf"
CONFFILES:${PN} += "/etc/opkg/onekvm-feed.conf"
