SUMMARY = "Query and transform JSON, YAML, TOML, XML and CSV"
HOMEPAGE = "https://github.com/TomWright/dasel"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://src/${GO_IMPORT}/LICENSE;md5=c5ec673ed729ef673a39134ae6d24510"

GO_IMPORT = "github.com/tomwright/dasel/v3"
GO_INSTALL = "${GO_IMPORT}/cmd/dasel"
SRC_URI = "git://github.com/TomWright/dasel.git;protocol=https;nobranch=1;destsuffix=${GO_SRCURI_DESTSUFFIX}"
SRCREV = "008b0ed9cae7d5d5b0c72e23c84836c5b2f0338b"
S = "${UNPACKDIR}/source"

inherit go-mod go-mod-update-modules

include dasel-go-mods.inc
include dasel-licenses.inc

do_install() {
    install -d ${D}${bindir}
    install -m 0755 ${B}/${GO_BUILD_BINDIR}/dasel ${D}${bindir}/dasel
}
