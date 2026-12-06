# Runtime packages both AX620E boards share; each board layer adds its own.
RDEPENDS:${PN}:append:ax620e = " \
    onekvm-video-ax630c \
    onekvm-device-screen-display \
    onekvm-boot-progress \
    iw \
    hostapd \
    wpa-supplicant \
    wpa-supplicant-cli \
    bluez5 \
"
