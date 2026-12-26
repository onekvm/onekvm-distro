# Board storage initialization and independent recovery environment.
PACKAGE_INSTALL:append:onekvm-nanokvm = " \
    onekvm-nanokvm-firstboot \
    onekvm-recovery-initramfs \
"

# Rebuilding the FIT can rerun do_image_cpio with a current do_rootfs
# stamp. Keep the input tree across do_image_complete for that case.
RM_WORK_EXCLUDE:append:onekvm-nanokvm = " ${PN}"

ROOTFS_POSTPROCESS_COMMAND:append:onekvm-nanokvm = " onekvm_check_nano_init; "

# A cpio-only repack can also skip do_image and its preprocess hooks.
IMAGE_CMD:cpio:prepend:onekvm-nanokvm() {
    onekvm_check_nano_init
}

onekvm_check_nano_init() {
    local file path
    for file in init init.d/15-nanokvm-firstboot init.d/20-recovery; do
        path="${IMAGE_ROOTFS}/$file"
        if [ ! -f "$path" ] || [ ! -s "$path" ] || [ ! -x "$path" ]; then
            bbfatal "NanoKVM initramfs requires a nonempty executable /$file"
        fi
    done
}
