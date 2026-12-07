SUMMARY = "OneKVM extension lifecycle smoke test"
LICENSE = "GPL-3.0-only"
PR = "r1"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"

SRC_URI = "\
    file://manifest.json \
    file://onekvm-extension-smoke \
"
S = "${UNPACKDIR}"

ONEKVM_EXTENSION_ID = "smoke"
inherit onekvm-extension

do_install() {
    install -Dm0755 ${UNPACKDIR}/onekvm-extension-smoke \
        ${D}${ONEKVM_EXTENSION_ROOT}/bin/onekvm-extension-smoke
    install -Dm0644 ${UNPACKDIR}/manifest.json \
        ${D}${ONEKVM_EXTENSION_ROOT}/manifest.json
}
