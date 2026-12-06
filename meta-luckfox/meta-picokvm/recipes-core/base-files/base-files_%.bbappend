require recipes-core/base-files/onekvm-base-files-nfs.inc

SRC_URI:append:onekvm-picokvm = " file://fstab-nfs"

do_install:append:onekvm-picokvm() {
    install -m 0644 ${UNPACKDIR}/fstab-nfs ${D}${sysconfdir}/fstab
}
