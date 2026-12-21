SUMMARY = "Create the read-only OneKVM slot mapping in early userspace"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"
SRC_URI = "file://onekvm-root-verity.c file://89-verity"
S = "${UNPACKDIR}"
do_compile() {
    ${CC} ${CPPFLAGS} ${CFLAGS} -Wall -Wextra -Werror ${S}/onekvm-root-verity.c ${LDFLAGS} -o onekvm-root-verity
}

do_install() {
    install -Dm0755 onekvm-root-verity ${D}${sbindir}/onekvm-root-verity
    install -Dm0755 ${S}/89-verity ${D}/init.d/89-verity
}
FILES:${PN} += "/init.d/89-verity"
