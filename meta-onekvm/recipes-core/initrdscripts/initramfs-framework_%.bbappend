FILESEXTRAPATHS:prepend := "${THISDIR}/initramfs-framework:"

PR = "r1"

SRC_URI += "\
    file://0001-overlayroot-bind-persistent-storage.patch \
    file://0002-overlayroot-switch-root.patch \
    file://0003-overlayroot-accept-ext4-or-f2fs.patch \
    file://0004-overlayroot-isolate-pro-sd-slots.patch \
    file://0005-overlayroot-hide-immutable-root-mount.patch \
    file://0006-init-use-shell-builtins-for-boot-parameters.patch \
    file://0007-overlayroot-preserve-runtime-tmpfs.patch \
    file://0008-overlayroot-check-kernel-magic-before-mount.patch \
    file://onekvm-bootparams \
    file://onekvm-kernel-overlay \
    file://onekvm-image-overlay \
"

do_install:append() {
    install -Dm0755 ${UNPACKDIR}/onekvm-image-overlay \
        ${D}${nonarch_libdir}/onekvm/initramfs-image-overlay
    install -Dm0644 ${UNPACKDIR}/onekvm-bootparams \
        ${D}${nonarch_libdir}/onekvm/initramfs-bootparams
    install -Dm0755 ${UNPACKDIR}/onekvm-kernel-overlay \
        ${D}${nonarch_libdir}/onekvm/initramfs-kernel-overlay
}

FILES:${PN}-base:append = " ${nonarch_libdir}/onekvm/initramfs-bootparams"
FILES:${PN}-base:append = " ${nonarch_libdir}/onekvm/initramfs-kernel-overlay"

FILES:${PN}-base:append = " ${nonarch_libdir}/onekvm/initramfs-image-overlay"
