SUMMARY = "Terminal system information"
DESCRIPTION = "screenFetch with OneKVM Linux detection. Prints an ASCII logo and the current system information."
HOMEPAGE = "https://github.com/onekvm/screenFetch"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://COPYING;md5=d32239bcb673463ab874e80d47fae504"
PR = "r0"

SRC_URI = "git://github.com/onekvm/screenFetch.git;protocol=https;branch=master"
SRCREV = "59623c5ac30970e75c0cdc410995b98bccda4e2e"

inherit allarch

RDEPENDS:${PN} = "bash"

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    install -Dm0755 ${S}/screenfetch-dev ${D}${bindir}/screenfetch
}
