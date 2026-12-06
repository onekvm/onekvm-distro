# Runtime packages for this machine; the AX620E ones are in meta-sipeed.
RDEPENDS:${PN}:append:onekvm-nanokvm-go = " \
    onekvm-machine-nanokvm-go \
    onekvm-device-nanokvm-go-wireless-modules \
    onekvm-device-nanokvm-go-wireless-firmware \
    iproute2 \
    onekvm-nanokvm-go-boot \
"
