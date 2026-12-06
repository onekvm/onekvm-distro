# NanoKVM's vendor-layout provider stages kernel artifacts itself, while
# kernel-devsrc expects the versioned System.map exported by kernel.bbclass.
do_shared_workdir:append:onekvm-nanokvm() {
    kernel_release=$(cat "${SOPHGO_KERNEL_BUILD}/include/config/kernel.release")
    install -m0644 "${SOPHGO_KERNEL_BUILD}/System.map" \
        "${SOPHGO_KERNEL_BUILD}/System.map-$kernel_release"
}
require recipes-kernel/linux/onekvm-storage-modules.inc
ONEKVM_STORAGE_KERNEL_SOURCE = "${SOPHGO_KERNEL_SOURCE}"
