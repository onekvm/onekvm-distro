FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

# zstd is the default writer. Enable the other decompressors so journal
# files and imported tar/OCI images can be read regardless of format.
# journal-upload is the PACKAGECONFIG that turns on -Dlibcurl (importd
# HTTPS pull). openssl covers TLS certificate verification.
# libarchive is required at runtime for importctl pull-oci / import-tar
# (HAVE_LIBARCHIVE; otherwise systemd returns EOPNOTSUPP).
PACKAGECONFIG:append = " \
    xz \
    lz4 \
    zlib \
    bzip2 \
    journal-upload \
    openssl \
    importd \
    libarchive \
"

# Image recommendation filtering can drop dlopen dependencies. Pin libarchive so
# pull-oci can extract tar layers.
RDEPENDS:${PN}-container += "libarchive"

# OneKVM does not run the journal HTTP gateway helpers. Keep curl enabled
# through journal-upload for container image imports.
RRECOMMENDS:${PN}-container:remove = " \
    ${PN}-journal-gatewayd \
    ${PN}-journal-remote \
    ${PN}-journal-upload \
"

SRC_URI += " \
    file://10-onekvm-volatile-ordering.conf \
    file://20-onekvm-show-status.conf \
"

do_install:append() {
    install -d ${D}${sysconfdir}/systemd/system.conf.d
    install -m 0644 ${UNPACKDIR}/20-onekvm-show-status.conf \
        ${D}${sysconfdir}/systemd/system.conf.d/20-onekvm-show-status.conf

    for unit in \
        systemd-networkd-persistent-storage.service \
        systemd-resolved.service \
        systemd-timesyncd.service; do
        install -d ${D}${systemd_system_unitdir}/$unit.d
        install -m 0644 \
            ${UNPACKDIR}/10-onekvm-volatile-ordering.conf \
            ${D}${systemd_system_unitdir}/$unit.d/
    done
}

FILES:${PN}:append = " \
    ${sysconfdir}/systemd/system.conf.d/20-onekvm-show-status.conf \
"
