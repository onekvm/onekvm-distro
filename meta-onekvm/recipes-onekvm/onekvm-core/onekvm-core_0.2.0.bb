require onekvm-core-common.inc
require onekvm-core-binaries.inc

# Prebuilt Core. With meta-onekvm-private in BBLAYERS, its source recipe of
# the same name and version replaces this one.
ONEKVM_CORE_BIN_TAG = "v${ONEKVM_CORE_BIN_VERSION}"
ONEKVM_CORE_BIN_ASSET = "${ONEKVM_CORE_BIN_NAME}"
ONEKVM_CORE_BIN_ROOT = "${ONEKVM_CORE_BIN_NAME}"
ONEKVM_CORE_BIN_DOWNLOAD = "${ONEKVM_CORE_BIN_ROOT}.tar.xz"
ONEKVM_CORE_BIN_URL ?= "https://github.com/onekvm/onekvm-core-binaries/releases/download/${ONEKVM_CORE_BIN_TAG}"
SRC_URI += "${ONEKVM_CORE_BIN_URL}/${ONEKVM_CORE_BIN_ASSET}.tar.xz;downloadfilename=${ONEKVM_CORE_BIN_DOWNLOAD};name=bin"
S = "${UNPACKDIR}/${ONEKVM_CORE_BIN_ROOT}"

python () {
    name = d.getVar('ONEKVM_CORE_BIN_NAME')
    checksum = d.getVarFlag('ONEKVM_CORE_BIN_SHA256', name)
    if not checksum:
        raise bb.parse.SkipRecipe('no prebuilt Core %s; add meta-onekvm-private to build Core from source' % name)
    if bb.utils.contains('PACKAGECONFIG', 'crypto-diag', True, False, d):
        raise bb.parse.SkipRecipe('the prebuilt Core has no crypto-diag tools')
    preview_tag = d.getVarFlag('ONEKVM_CORE_BIN_PREVIEW_TAG', name)
    if preview_tag:
        asset = d.getVarFlag('ONEKVM_CORE_BIN_PREVIEW_ASSET', name)
        root = d.getVarFlag('ONEKVM_CORE_BIN_PREVIEW_ROOT', name)
        d.setVar('ONEKVM_CORE_BIN_TAG', preview_tag)
        d.setVar('ONEKVM_CORE_BIN_ASSET', asset or 'onekvm-core-${PV}-${MACHINE}')
        d.setVar('ONEKVM_CORE_BIN_ROOT', root or name)
        # Architecture roots are reused across revisions and preview releases.
        if root and root == asset:
            d.setVar('ONEKVM_CORE_BIN_DOWNLOAD', '${ONEKVM_CORE_BIN_ROOT}-${ONEKVM_CORE_BIN_TAG}.tar.xz')
    d.setVarFlag('SRC_URI', 'bin.sha256sum', checksum)
}

do_configure[noexec] = "1"
do_compile[noexec] = "1"

onekvm_core_has() {
	grep -qx "$1" ${S}/features
}

do_install() {
	onekvm_core_install_binaries ${S}/bin
	onekvm_core_install_files
}

# The release holds the executables exactly as the source build packaged them.
INHIBIT_PACKAGE_STRIP = "1"
INHIBIT_PACKAGE_DEBUG_SPLIT = "1"
