SUMMARY = "OneKVM web interface"
HOMEPAGE = "https://github.com/onekvm/onekvm-ui"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://LICENSE;md5=1ebbd3e34237af26da5dc08a4e440464"
PR = "r76"

ONEKVM_COMPONENT_GIT_URI ??= "git://github.com/onekvm/onekvm-ui.git;protocol=https;branch=master"
SRC_URI = "${ONEKVM_COMPONENT_GIT_URI}"
SRCREV = "82846b1ba506f3c94124cd113956b1ce0e273c65"

DEPENDS = "python3-pillow-native"
inherit python3native deploy onekvm-web

# Layers that add a product layer override this. It gets the UI tree
# that is built next.
onekvm_ui_product() {
    :
}

do_compile() {
    ui_build=${WORKDIR}/ui-build
    # Keep node_modules from the previous build: pnpm install --frozen-lockfile
    # brings it in line with the lockfile instead of linking every package again.
    mkdir -p "$ui_build"
    find "$ui_build" -mindepth 1 -maxdepth 1 ! -name node_modules -exec rm -rf {} +
    tar -C ${S} \
        --exclude=.git \
        --exclude=node_modules \
        --exclude=dist \
        --exclude=dist-recovery \
        --exclude=l10n-out \
        -cf - . | tar -C "$ui_build" -xf -
    onekvm_ui_product "$ui_build"

    export HOME=${WORKDIR}/home
    onekvm_web_use_shared_cache
    export CI=1
    mkdir -p "${HOME}"

    cd "$ui_build"
    corepack ${ONEKVM_WEB_PNPM} install --frozen-lockfile
    corepack ${ONEKVM_WEB_PNPM} run build

    test -f "$ui_build/dist/index.html"
    test -f "$ui_build/dist-recovery/index.html"
    test -f "$ui_build/l10n-out/en/messages.json"
    test -f "$ui_build/l10n-out/en/manifest.json"
    test -f "$ui_build/l10n-out/en/no-signal/1920x1080.png"
    test -f "$ui_build/l10n-out/zh/no-signal/1280x720.png"
    test -f "$ui_build/l10n-out/zh_tw/no-signal/640x480.png"
}

do_install() {
    install -d ${D}${datadir}/onekvm/web
    cp -R --no-preserve=ownership ${WORKDIR}/ui-build/dist/. \
        ${D}${datadir}/onekvm/web/
    install -d ${D}${datadir}/onekvm/l10n
    cp -R --no-preserve=ownership ${WORKDIR}/ui-build/l10n-out/. \
        ${D}${datadir}/onekvm/l10n/
}

do_deploy() {
    install -d ${DEPLOYDIR}
    tar --sort=name --format=gnu --mtime='UTC 1970-01-01' \
        --owner=0 --group=0 --numeric-owner \
        -C ${WORKDIR}/ui-build/dist-recovery -czf \
        ${DEPLOYDIR}/onekvm-ui-recovery-dist.tar.gz .
}

addtask deploy after do_compile before do_build

FILES:${PN} = "${datadir}/onekvm/web"
PACKAGES =+ "onekvm-l10n-en onekvm-l10n-zh onekvm-l10n-zh-tw"
FILES:onekvm-l10n-en = "${datadir}/onekvm/l10n/en"
FILES:onekvm-l10n-zh = "${datadir}/onekvm/l10n/zh"
FILES:onekvm-l10n-zh-tw = "${datadir}/onekvm/l10n/zh_tw"
RDEPENDS:${PN} += "onekvm-l10n-en"
