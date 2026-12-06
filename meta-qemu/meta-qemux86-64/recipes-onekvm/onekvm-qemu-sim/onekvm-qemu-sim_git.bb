SUMMARY = "Simulated controlled host services for the OneKVM x86 test image"
DESCRIPTION = "Container desktop video backend, container-backed power control provider and keyboard/mouse bridge."
require onekvm-virtual-target.inc

PR = "r6"

inherit cmake pkgconfig systemd

DEPENDS += "x264 systemd lz4"
RDEPENDS:${PN} += "systemd-container"

PACKAGE_ARCH = "${MACHINE_ARCH}"

# Replaces the V4L2 backend: Core accepts one provider per capability.
RPROVIDES:${PN} += "onekvm-video-backend"
RCONFLICTS:${PN} += "onekvm-generic-v4l2 onekvm-plugins-generic onekvm-video-soph-mmf onekvm-device-nanokvm onekvm-video-rk-mpp"

SYSTEMD_SERVICE:${PN} = "onekvm-sim-desktop.service onekvm-sim-power.service onekvm-sim-input.service"
SYSTEMD_AUTO_ENABLE = "enable"

SOLIBS = ".so"
FILES_SOLIBSDEV = ""
FILES:${PN} += " \
    ${libdir}/onekvm/video-backends/*.so \
    ${datadir}/onekvm/device-backends \
    ${datadir}/dbus-1 \
"
INSANE_SKIP:${PN} += "dev-so"
