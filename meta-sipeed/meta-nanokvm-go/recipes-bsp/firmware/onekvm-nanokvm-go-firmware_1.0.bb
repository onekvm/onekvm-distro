SUMMARY = "NanoKVM Go ARM64 signed SD boot firmware"
require go-sdk.inc
LICENSE = "GPL-2.0-or-later & BSD-3-Clause & CLOSED"
LIC_FILES_CHKSUM = " \
    file://${COMMON_LICENSE_DIR}/GPL-2.0-or-later;md5=fed54355545ffd980b814dab4a3b312c \
    file://${COMMON_LICENSE_DIR}/BSD-3-Clause;md5=550794465ba0ec5312d6919e203a55f9 \
"
inherit python3native
SRC_URI = " \
    git://github.com/onekvm/ax620e_sdk.git;protocol=https;branch=go/vendor-uboot;subpath=build/tools/imgsign;destsuffix=sdk/build/tools/imgsign;name=signer \
    git://github.com/onekvm/ax620e_sdk.git;protocol=https;branch=go/vendor-uboot;subpath=tools/imgsign;destsuffix=sdk/tools/imgsign;name=keys \
"
SRCREV_FORMAT = "signer_keys"
do_compile[depends] += "onekvm-go-spl:do_deploy onekvm-go-atf:do_deploy onekvm-go-uboot:do_deploy onekvm-go-chain:do_deploy onekvm-machine-nanokvm-go:do_deploy"
do_compile[nostamp] = "1"
# do_compile runs on every build. rm_work would delete the unpacked signer and
# its stamps after each image, so the next image fetched and unpacked the SDK
# again. Keep the work directory and start each run with an empty output.
RM_WORK_EXCLUDE += "${PN}"
do_compile[cleandirs] = "${B}/boot"
SSTATE_SKIP_CREATION:task-deploy = "1"
do_compile() {
    ${PYTHON} ${DEPLOY_DIR_IMAGE}/onekvm-go-scripts/package-firmware.py \
        --sdk ${S} --firmware ${DEPLOY_DIR_IMAGE}/onekvm-go-firmware --out ${B}/boot
}
do_deploy() {
    install -d ${DEPLOYDIR}/onekvm-go-firmware-boot
    install -m0644 ${B}/boot/boot.bin ${B}/boot/uboot.bin ${B}/boot/atf.img \
        ${B}/boot/manifest.json ${DEPLOYDIR}/onekvm-go-firmware-boot/
}
addtask deploy after do_compile before do_build
