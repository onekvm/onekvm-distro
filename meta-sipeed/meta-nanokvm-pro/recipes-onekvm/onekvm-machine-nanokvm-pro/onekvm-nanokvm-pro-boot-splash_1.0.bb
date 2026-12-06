SUMMARY = "NanoKVM Pro Desk boot logo and boot bar"
DESCRIPTION = "Draws the logo and boot progress from the initramfs until the screen service takes over"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSES/MIT.txt;md5=8a5a0a588995e3e2c2bfa68f5413df57"
# Keeps the package versions of the firstboot recipe that built them before.
PR = "r10"

require pro-source.inc

require recipes-onekvm/onekvm-boot-splash/onekvm-boot-splash.inc

# The early draw needs no userspace libraries, and the root system loads it
# while boot I/O is busy.
ONEKVM_BOOT_SPLASH_LDFLAGS = "-static -s"

do_install() {
    onekvm_boot_splash_install
    # After Recovery, before the root mount: keeps the boot bar moving.
    install -Dm0755 ${S}/boot-splash/initramfs/80-bootprogress ${D}/init.d/80-bootprogress
    # Firstboot draws before recovery.zip on the boot filesystem is readable.
    for module in fbtft fb_jd9853; do
        install -Dm0644 ${DEPLOY_DIR_IMAGE}/pro-recovery-$module.ko \
            ${D}${libdir}/onekvm-initramfs/$module.ko
    done
}
do_install[depends] += "virtual/kernel:do_deploy"

INHIBIT_PACKAGE_STRIP = "1"
INHIBIT_PACKAGE_DEBUG_SPLIT = "1"

# The initramfs part: the boot bar animator and the panel modules.
FILES:${PN} = "/init.d/80-bootprogress ${libdir}/onekvm-initramfs/fbtft.ko ${libdir}/onekvm-initramfs/fb_jd9853.ko"
RDEPENDS:${PN} = "onekvm-boot-splash"
