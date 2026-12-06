SUMMARY = "OneKVM development package feed public key"
LICENSE = "MIT"
PR = "r2"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file:///work/signing/feed-public.asc"
S = "${UNPACKDIR}"

DEPENDS = "gnupg-native"
FEED_PUBLIC_KEY = "${UNPACKDIR}/work/signing/feed-public.asc"
# GnuPG creates Unix sockets below GNUPGHOME. Yocto's recipe work directory
# can exceed sockaddr_un's path limit, so keep this task-private home directly
# below the short build tmp directory.
FEED_GNUPGHOME = "${TMPDIR}/gpg-${PN}-${MACHINE}"

do_compile() {
    rm -rf ${FEED_GNUPGHOME}
    install -d -m0700 ${FEED_GNUPGHOME}
    export GNUPGHOME=${FEED_GNUPGHOME}
    gpg --batch --import ${FEED_PUBLIC_KEY}
    fingerprint=$(gpg --batch --with-colons --fingerprint \
        "OneKVM Development Feed <dev-feed@onekvm.local>" \
        | awk -F: '$1 == "fpr" { print $10; exit }')
    test -n "$fingerprint"
    printf '%s:6:\n' "$fingerprint" | gpg --batch --import-ownertrust
    gpgconf --kill all || true
}

do_install() {
    install -d -m0700 ${D}${sysconfdir}/opkg/gpg
    for keyring_file in pubring.kbx trustdb.gpg; do
        test -f ${FEED_GNUPGHOME}/$keyring_file
        install -m0600 ${FEED_GNUPGHOME}/$keyring_file \
            ${D}${sysconfdir}/opkg/gpg/$keyring_file
    done
    install -m0644 ${FEED_PUBLIC_KEY} \
        ${D}${sysconfdir}/opkg/gpg/feed-public.asc
}

FILES:${PN} = "${sysconfdir}/opkg/gpg"
