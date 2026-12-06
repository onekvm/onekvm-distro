SUMMARY = "OneKVM extension lifecycle smoke test"
LICENSE = "MIT"
PR = "r1"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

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
