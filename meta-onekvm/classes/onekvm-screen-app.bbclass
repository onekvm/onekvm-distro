# Compile extension-owned TSX and resources in the recipe build directory.
# Generated JS/PAK files are package payloads; source repositories keep only
# readable modules. This also applies to the non-screen NanoKVM machines, as
# the architecture-independent App belongs to the contributing extension.
DEPENDS += "pocketjs-native onekvm-screen-ui-native"

ONEKVM_EXTENSION_SOURCE ?= "${S}"
ONEKVM_SCREEN_APP_SOURCE ?= "${ONEKVM_EXTENSION_SOURCE}/screen-app"
ONEKVM_SCREEN_APP_BUILD ?= "${B}/screen-app"

EXTRA_OEMAKE += "SCREEN_APP_DIR=${ONEKVM_SCREEN_APP_BUILD}"
EXTRA_OECMAKE += "-DONEKVM_SCREEN_APP_DIR=${ONEKVM_SCREEN_APP_BUILD}"

do_compile_screen_app() {
    oe_runmake -C ${ONEKVM_SCREEN_APP_SOURCE} \
        OUT_DIR=${ONEKVM_SCREEN_APP_BUILD} \
        BUN=${STAGING_BINDIR_NATIVE}/bun \
        POCKETJS=${STAGING_DATADIR_NATIVE}/pocketjs \
        SCREEN_UI=${STAGING_DATADIR_NATIVE}/onekvm-screen-ui \
        FONT_REG=${STAGING_DATADIR_NATIVE}/pocketjs/fonts/NotoSansCJKsc-Regular.otf \
        FONT_BOLD=${STAGING_DATADIR_NATIVE}/pocketjs/fonts/NotoSansCJKsc-Bold.otf
    test -s ${ONEKVM_SCREEN_APP_BUILD}/main.vue-vapor.js
    test -s ${ONEKVM_SCREEN_APP_BUILD}/main.vue-vapor.pak
}

# externalsrc normally tracks do_compile only; include screen source changes
# in this separate task as well when building a development working tree.
python __anonymous() {
    if d.getVar("EXTERNALSRC"):
        d.appendVarFlag("do_compile_screen_app", "file-checksums",
                       " %s:True" % d.getVar("ONEKVM_SCREEN_APP_SOURCE"))
}
do_compile_screen_app[vardeps] += "ONEKVM_EXTENSION_SOURCE_REV"
addtask compile_screen_app after do_configure before do_compile
