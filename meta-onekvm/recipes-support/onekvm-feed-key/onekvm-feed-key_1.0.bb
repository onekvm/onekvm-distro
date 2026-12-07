SUMMARY = "OneKVM package feed public keys"
LICENSE = "GPL-3.0-only"
PR = "r2"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"

SRC_URI = " \
    file:///work/signing/feed-public.asc \
    file://release-feed-public.asc \
"
S = "${UNPACKDIR}"

DEPENDS = "gnupg-native"
FEED_PUBLIC_KEY = "${UNPACKDIR}/work/signing/feed-public.asc"
RELEASE_FEED_PUBLIC_KEY = "${UNPACKDIR}/release-feed-public.asc"
# GnuPG creates Unix sockets below GNUPGHOME. Yocto's recipe work directory
# can exceed sockaddr_un's path limit, so keep this task-private home directly
# below the short build tmp directory.
FEED_GNUPGHOME = "${TMPDIR}/gpg-${PN}-${MACHINE}"

do_compile() {
    rm -rf ${FEED_GNUPGHOME}
    install -d -m0700 ${FEED_GNUPGHOME}
    export GNUPGHOME=${FEED_GNUPGHOME}
    gpg --batch --import ${RELEASE_FEED_PUBLIC_KEY}
    gpg --batch --import ${FEED_PUBLIC_KEY}
    fingerprints=$(gpg --batch --with-colons --fingerprint \
        | awk -F: '$1 == "pub" { want=1; next } want && $1 == "fpr" { print $10; want=0 }')
    test -n "$fingerprints"
    for fingerprint in $fingerprints; do
        printf '%s:6:\n' "$fingerprint" | gpg --batch --import-ownertrust
    done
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
    install -m0644 ${RELEASE_FEED_PUBLIC_KEY} \
        ${D}${sysconfdir}/opkg/gpg/release-feed-public.asc
}

FILES:${PN} = "${sysconfdir}/opkg/gpg"
