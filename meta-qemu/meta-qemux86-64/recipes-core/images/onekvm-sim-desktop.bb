SUMMARY = "nspawn desktop root filesystem for the OneKVM x86 test image"
LICENSE = "GPL-3.0-only"

COMPATIBLE_MACHINE = "^onekvm-qemux86-64$"

# nspawn starts the session directly. The image has no boot packages or
# runtime package manager.
IMAGE_FEATURES = "read-only-rootfs stateless-rootfs"
EXTRA_IMAGE_FEATURES = ""
ROOTFS_BOOTSTRAP_INSTALL = ""
USE_DEPMOD = "0"
KERNELDEPMODDEPEND = ""
NO_RECOMMENDATIONS = "1"
IMAGE_LINGUAS = ""

IMAGE_INSTALL = " \
    base-files base-passwd busybox os-release onekvm-sim-session \
    xserver-xorg-xvfb xserver-xorg xf86-video-modesetting xserver-xorg-extension-glx \
    xkbcomp xkeyboard-config xsetroot xrandr \
    font-alias font-misc-misc font-cursor-misc ttf-dejavu-sans ttf-dejavu-sans-mono \
    openbox-core openbox-config openbox-theme-clearlooks xterm htop \
    libgl-mesa libegl-mesa libgbm mesa-megadriver mesa-demos-info \
"

IMAGE_FSTYPES = "tar.xz"
IMAGE_LINK_NAME = "${PN}-${MACHINE}"

inherit image
