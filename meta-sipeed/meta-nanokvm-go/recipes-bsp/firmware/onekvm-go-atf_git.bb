SUMMARY = "NanoKVM Go BL31 with UART3 and 256 MiB DRAM"
require go-sdk.inc
require recipes-bsp/atf/onekvm-ax620e-atf.inc
LICENSE = "BSD-3-Clause"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/BSD-3-Clause;md5=550794465ba0ec5312d6919e203a55f9"
SRC_URI = "git://github.com/onekvm/ax620e_sdk.git;protocol=https;branch=go/vendor-uboot;subpath=boot/atf/arm-trusted-firmware-2.7;destsuffix=sdk/boot/atf/arm-trusted-firmware-2.7"
ONEKVM_ATF_SOURCE = "${S}/boot/atf/arm-trusted-firmware-2.7"
ONEKVM_ATF_EXT_CFLAGS:prepend = "-DONEKVM_NANOKVM_GO "
ONEKVM_ATF_DEPLOY_SUBDIR = "onekvm-go-firmware"
