SUMMARY = "PocketJS screen App compiler and CJK font sources"
LICENSE = "MIT & OFL-1.1"
LIC_FILES_CHKSUM = "\
    file://LICENSE;md5=4b3472327cf9c5af6ab0ea0557be95a9 \
    file://${UNPACKDIR}/fonts/NotoSansCJK-LICENSE;md5=55719faa0112708e946b820b24b14097 \
"

SRC_URI = "\
    git://github.com/pocket-nexus/pocketjs.git;protocol=https;branch=main;destsuffix=pocketjs \
    file://0001-compile-quickjs-bytecode.patch \
    file://0002-smooth-arc-coverage.patch \
    file://0003-retain-font-descenders.patch \
    file://0004-retain-only-streamed-tiles.patch \
    file://0005-share-dom-and-defer-images.patch \
    https://github.com/oven-sh/bun/releases/download/bun-v1.4.2/bun-linux-x64-baseline.zip;name=bun;subdir=toolchain \
    https://raw.githubusercontent.com/notofonts/noto-cjk/Sans2.004/Sans/OTF/SimplifiedChinese/NotoSansCJKsc-Regular.otf;name=regular;subdir=fonts \
    https://raw.githubusercontent.com/notofonts/noto-cjk/Sans2.004/Sans/OTF/SimplifiedChinese/NotoSansCJKsc-Bold.otf;name=bold;subdir=fonts \
    https://raw.githubusercontent.com/notofonts/noto-cjk/Sans2.004/LICENSE;name=fontlicense;downloadfilename=NotoSansCJK-LICENSE;subdir=fonts \
"
SRCREV = "9123a1d48f3e640efea65293760ee92a2ee2e627"
SRC_URI[bun.sha256sum] = "c678040f14fe0440eb839d37cbd0ce4c051a32da72806ac97de6a6aab6bf728f"
SRC_URI[regular.sha256sum] = "2c76254f6fc379fddfce0a7e84fb5385bb135d3e399294f6eeb6680d0365b74b"
SRC_URI[bold.sha256sum] = "b5f0d1a190a7f9b43c310a8850630af12553df32c4c050543f9059732d9b4c0a"
SRC_URI[fontlicense.sha256sum] = "6a73f9541c2de74158c0e7cf6b0a58ef774f5a780bf191f2d7ec9cc53efe2bf2"
S = "${UNPACKDIR}/pocketjs"
inherit native

DEPENDS = "unzip-native"
COMPATIBLE_HOST = "x86_64.*"
POCKETJS_BUN = "${UNPACKDIR}/toolchain/bun-linux-x64-baseline/bun"

do_configure[noexec] = "1"
do_compile[network] = "1"

do_compile() {
    export BUN_INSTALL_CACHE_DIR=${WORKDIR}/bun-cache
    cd ${S}
    ${POCKETJS_BUN} install --frozen-lockfile --ignore-scripts
}

do_install() {
    install -Dm0755 ${POCKETJS_BUN} ${D}${bindir}/bun
    install -d ${D}${datadir}/pocketjs/fonts
    for source in framework contracts tools assets node_modules package.json bun.lock LICENSE; do
        cp -R --no-preserve=ownership ${S}/$source ${D}${datadir}/pocketjs/
    done
    # Stage the Rust crates from the same patched checkout as the compiler.
    install -Dm0644 ${S}/engine/Cargo.toml ${D}${datadir}/pocketjs/engine/Cargo.toml
    install -d ${D}${datadir}/pocketjs/engine/crates
    cp -R --no-preserve=ownership ${S}/engine/core ${D}${datadir}/pocketjs/engine/
    for crate in pocket-mod pocket-ui-surface; do
        cp -R --no-preserve=ownership ${S}/engine/crates/$crate ${D}${datadir}/pocketjs/engine/crates/
    done
    install -m0644 ${UNPACKDIR}/fonts/NotoSansCJKsc-*.otf \
        ${D}${datadir}/pocketjs/fonts/
    install -m0644 ${UNPACKDIR}/fonts/NotoSansCJK-LICENSE \
        ${D}${datadir}/pocketjs/fonts/LICENSE
}
