FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

SRC_URI += "file://0001-gpgme-use-configured-keyring-directly.patch \
            file://0002-cmake-export-sha256-option.patch \
            file://0003-download-preserve-package-cache-suffix.patch"
PR:append = ".onekvm4"

PACKAGECONFIG:append = " gpg sha256"

do_install:append() {
    sed -i 's/^# option check_signature 1/option check_signature 1/' \
        ${D}${sysconfdir}/opkg/opkg.conf
    echo "option gpg_dir /run/onekvm/opkg-gpg" \
        >>${D}${sysconfdir}/opkg/opkg.conf
    # Every key in this immutable, image-owned keyring is a distribution
    # trust anchor. Do not depend on a build-host GnuPG ownertrust database.
    echo "option gpg_trust_level TrustAny" \
        >>${D}${sysconfdir}/opkg/opkg.conf
    echo "option signature_type gpg-asc" \
        >>${D}${sysconfdir}/opkg/opkg.conf
    echo "option cache_dir /data/pkg-state/opkg/cache" \
        >>${D}${sysconfdir}/opkg/opkg.conf
}
