# Runtime packages for this machine; other machines keep the distro defaults.
# onekvm-recovery and onekvm-storage-layout (onekvm-low-memory.inc) stay: the
# PicoKVM initramfs runs the shared Recovery.
RDEPENDS:${PN}:remove:onekvm-picokvm = "onekvm-extension-plugin-marketplace tzdata"

RDEPENDS:${PN}:append:onekvm-picokvm = " \
    onekvm-machine-picokvm \
    onekvm-picokvm-boot-tuning \
    onekvm-boot-progress \
    onekvm-video-rk-mpp \
    onekvm-device-nanokvm-kernel-module-lazy-cma \
    kernel-module-onekvm-rknpu \
    tzdata-core \
    tzdata-africa \
    tzdata-americas \
    tzdata-antarctica \
    tzdata-arctic \
    tzdata-asia \
    tzdata-atlantic \
    tzdata-australia \
    tzdata-europe \
    tzdata-misc \
    tzdata-pacific \
"
