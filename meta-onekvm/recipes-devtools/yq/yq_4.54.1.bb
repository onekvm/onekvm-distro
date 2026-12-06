SUMMARY = "Portable command-line YAML, JSON, XML and TOML processor"
HOMEPAGE = "https://github.com/mikefarah/yq"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://src/${GO_IMPORT}/LICENSE;md5=e40a0dcd62f8269b9bff37fe9aa7dcc2"

GO_IMPORT = "github.com/mikefarah/yq/v4"
GO_INSTALL = "${GO_IMPORT}"
SRC_URI = "git://github.com/mikefarah/yq.git;protocol=https;nobranch=1;destsuffix=${GO_SRCURI_DESTSUFFIX}"
SRCREV = "59f7969b49b1d9608a37f7db006ce78f0610263e"
S = "${UNPACKDIR}/source"

inherit go-mod go-mod-update-modules

include yq-go-mods.inc
include yq-licenses.inc

# go-cty and hcl link go-textseg/v15 before Go 1.27 and v17 from Go 1.27, and
# update_modules only lists the one its Go links. Fetch and unpack both so the
# official Go and OE's older Go (ONEKVM_GO_TOOLCHAIN = "source") both build.
SRC_URI += "gomod://github.com/apparentlymart/go-textseg/v15;version=v15.0.0;sha256sum=4886c2e43b8cd2f6ffbd3a78ef436bd7bc8da7825ab7426257969f346e7bb7eb"
LIC_FILES_CHKSUM += "file://pkg/mod/github.com/apparentlymart/go-textseg/v15@v15.0.0/LICENSE;md5=71da33b1e7ba5b34e6e9f27c509931db;spdx=MIT"

# The build extracts only the version its Go links, and LIC_FILES_CHKSUM reads
# both. Extract them from the fetched zips: the module cache has no .info
# files, so go mod download would query the proxy, and compile has no network.
do_compile:append() {
    for module in v15@v15.0.0 v17@v17.0.1; do
        dir=${GOMODCACHE}/github.com/apparentlymart/go-textseg/$module
        [ -d "$dir" ] && continue
        python3 -c 'import sys, zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' \
            ${GOMODCACHE}/cache/download/github.com/apparentlymart/go-textseg/${module%@*}/@v/${module#*@}.zip \
            ${GOMODCACHE}
    done
}

do_install() {
    install -d ${D}${bindir}
    install -m 0755 ${B}/${GO_BUILD_BINDIR}/yq ${D}${bindir}/yq
}
