# Runtime packages for this machine; the AX620E ones are in meta-sipeed.
RDEPENDS:${PN}:append:onekvm-nanokvm-pro = " \
    onekvm-machine-nanokvm-pro \
    onekvm-extension-nanokvm-pro-hdmi-loopout \
    onekvm-device-nanokvm-pro-wireless-modules \
    onekvm-device-nanokvm-pro-wireless-firmware \
"
