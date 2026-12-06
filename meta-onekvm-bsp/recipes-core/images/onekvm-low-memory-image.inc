# Fixed appliances do not need the multi-platform hardware database or
# journal HTTP helpers. Keep the compiler and rootfs policies aligned.
BAD_RECOMMENDATIONS:append:onekvm-low-memory = " \
    systemd-mime \
    systemd-vconsole-setup \
    udev-hwdb \
    systemd-journal-gatewayd \
    systemd-journal-remote \
    systemd-journal-upload \
"
