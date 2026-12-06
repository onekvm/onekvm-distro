SUMMARY = "Explicit temporary OneKVM USB ADB debugging"
PR = "r2"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=8a5a0a588995e3e2c2bfa68f5413df57"
SRC_URI = "git://github.com/onekvm/onekvm-system-lifecycle.git;protocol=https;branch=main;name=lifecycle"
SRCREV_lifecycle = "b06e9e06cd1c2b9f26e28c642627bb021d5bcf62"
SRCREV_FORMAT = "lifecycle"

do_install() {
    install -Dm0755 ${S}/adb/usb-adb-debug ${D}${libexecdir}/onekvm/usb-adb-debug
    install -Dm0644 ${S}/adb/onekvm-adb-debug.service ${D}${systemd_system_unitdir}/onekvm-adb-debug.service
}

# Static service: no install hook, boot target or automatic activation.
RDEPENDS:${PN} = "onekvm-adbd coreutils util-linux-flock util-linux-mount util-linux-mountpoint util-linux-umount systemd"
FILES:${PN} = "${libexecdir}/onekvm/usb-adb-debug ${systemd_system_unitdir}/onekvm-adb-debug.service"
