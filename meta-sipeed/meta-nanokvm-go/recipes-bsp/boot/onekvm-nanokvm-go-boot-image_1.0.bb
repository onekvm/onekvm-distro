SUMMARY = "NanoKVM Go slot FIT with the kernel, initramfs and DTB for the mainline U-Boot"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"
COMPATIBLE_MACHINE = "^onekvm-nanokvm-go$"
DEPENDS = "u-boot-tools-native dtc-native"
B = "${WORKDIR}/build"
inherit deploy python3native
# Compose current deployed files, including debug kernel rebuilds whose task
# signatures can repeat. Never restore a FIT for a different raw Image.
do_compile[nostamp] = "1"
SSTATE_SKIP_CREATION:task-deploy = "1"
do_fetch[noexec] = "1"
do_unpack[noexec] = "1"
do_configure[noexec] = "1"
do_compile[depends] += "virtual/kernel:do_deploy onekvm-ax620e-media-modules:do_deploy onekvm-npu-kernel-module-ax630c:do_deploy onekvm-machine-nanokvm-go:do_deploy"
do_compile[vardeps] += "ONEKVM_LAZY_CMA_POOL_MIB ONEKVM_BUILD_ID"
inherit onekvm-verity-dtb
do_compile[depends] += "${@d.getVar('ONEKVM_VERITY_ROOT') + ':do_image_complete' if d.getVar('ONEKVM_ROOT_VERITY') == '1' else ''}"

do_compile() {
    # Replace the VIN and VENC frame-buffer carveouts with one shared lazy
    # CMA pool that Linux uses while no stream holds video buffers.
    install -d ${B}/boot
    ${PYTHON} ${DEPLOY_DIR_IMAGE}/ax620e-media-dtb.py \
        --lazy-pool-mib ${ONEKVM_LAZY_CMA_POOL_MIB} \
        ${DEPLOY_DIR_IMAGE}/ax620q-nanokvm-go.dtb ${B}/boot/go.dtb
    ${PYTHON} ${DEPLOY_DIR_IMAGE}/onekvm-ax630c-npu-dtb.py ${B}/boot/go.dtb ${B}/boot/go.dtb
    rm -f ${B}/boot/boot.itb ${B}/boot/manifest.json
    onekvm_verity_dtb ${B}/boot/go.dtb
    # U-Boot passes the build ID to Linux, where slot health checks it.
    ${PYTHON} ${DEPLOY_DIR_IMAGE}/onekvm-go-scripts/package-fit.py \
        --kernel ${DEPLOY_DIR_IMAGE}/Image-initramfs-${MACHINE}.bin \
        --dtb ${B}/boot/go.dtb --out ${B}/boot --build-id ${ONEKVM_BUILD_ID}
    echo ${ONEKVM_BUILD_ID} >${B}/boot/build-id
}
do_deploy() {
    install -d ${DEPLOYDIR}/onekvm-go-boot
    # go.dtb is the plain DTB inside boot.itb, for chain booting.
    install -m0644 ${B}/boot/boot.itb ${B}/boot/manifest.json ${B}/boot/go.dtb \
        ${B}/boot/build-id ${DEPLOYDIR}/onekvm-go-boot/
}
addtask deploy after do_compile before do_build
