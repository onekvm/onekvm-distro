# A board's own initramfs entrypoint (/init), with the boot splash and the
# root system's boot bar that continues it. The board recipe requires its
# source first, then sets its boot splash options and RDEPENDS:${PN}.
# The init refreshes the shared upper with the NanoKVM Pro initramfs scripts.
FILESEXTRAPATHS:prepend := "${LAYERDIR_onekvm}/recipes-core/initrdscripts/initramfs-framework:"
SRC_URI += "file://onekvm-kernel-overlay file://onekvm-image-overlay"

require recipes-onekvm/onekvm-boot-splash/onekvm-boot-splash.inc

do_install() {
    install -Dm0755 ${S}/init ${D}/init
    install -Dm0755 ${UNPACKDIR}/onekvm-kernel-overlay \
        ${D}${nonarch_libdir}/onekvm/initramfs-kernel-overlay
    install -Dm0755 ${UNPACKDIR}/onekvm-image-overlay \
        ${D}${nonarch_libdir}/onekvm/initramfs-image-overlay
    # The root system continues the boot bar the initramfs started.
    onekvm_boot_splash_install
}

FILES:${PN} = "/init ${nonarch_libdir}/onekvm/initramfs-kernel-overlay ${nonarch_libdir}/onekvm/initramfs-image-overlay"
