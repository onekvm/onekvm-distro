SUMMARY = "Source-built SD boot firmware for OneKVM NanoKVM Pro"
DESCRIPTION = "Packages OE-built ROM-SD SPL, isolated SD U-Boot and SD ATF into the vendor boot format"
LICENSE = "GPL-2.0-or-later & BSD-3-Clause & CLOSED"
LIC_FILES_CHKSUM = " \
    file://${COMMON_LICENSE_DIR}/GPL-2.0-or-later;md5=fed54355545ffd980b814dab4a3b312c \
    file://${COMMON_LICENSE_DIR}/BSD-3-Clause;md5=550794465ba0ec5312d6919e203a55f9 \
"
COMPATIBLE_MACHINE = "^onekvm-nanokvm-pro$"
SRC_URI = " \
    git://github.com/onekvm/ax620e_sdk.git;protocol=https;branch=main;subpath=boot/bl1;destsuffix=sdk/boot/bl1;name=bl1 \
    git://github.com/onekvm/ax620e_sdk.git;protocol=https;branch=main;subpath=build/tools/imgsign;destsuffix=sdk/build/tools/imgsign;name=signer \
    git://github.com/onekvm/ax620e_sdk.git;protocol=https;branch=main;subpath=tools/imgsign;destsuffix=sdk/tools/imgsign;name=keys \
    git://github.com/onekvm/ax620e_sdk.git;protocol=https;branch=main;subpath=tools/ax_gzip_tool;destsuffix=sdk/tools/ax_gzip_tool;name=gzip \
"
SRCREV_FORMAT = "bl1_signer_keys_gzip"
SRCREV = "354956cffac774a01f71d0f6f7838c2a8b43bf7f"
S = "${UNPACKDIR}/sdk"
B = "${WORKDIR}/build"
inherit deploy python3native

do_configure[noexec] = "1"
do_compile[depends] += "ax620e-spl:do_deploy ax620e-uboot:do_deploy ax620e-atf:do_deploy"

do_compile() {
    ${PYTHON} ${S}/boot/bl1/tools/package-sd-firmware.py \
        --sdk ${S} \
        --spl-dir ${DEPLOY_DIR_IMAGE}/ax620e-spl \
        --uboot-dir ${DEPLOY_DIR_IMAGE}/ax620e-uboot \
        --atf-dir ${DEPLOY_DIR_IMAGE}/ax620e-atf \
        --out ${B}/sd-firmware
}

do_deploy() {
    install -d ${DEPLOYDIR}/onekvm-pro-sd-firmware
    for name in boot.bin uboot.bin atf.img firmware.json; do
        install -m0644 ${B}/sd-firmware/$name ${DEPLOYDIR}/onekvm-pro-sd-firmware/$name
    done
}
addtask deploy after do_compile before do_build
