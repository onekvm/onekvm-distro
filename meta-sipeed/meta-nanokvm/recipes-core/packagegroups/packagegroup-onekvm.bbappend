# Runtime packages for this machine; other machines keep the distro defaults.
RDEPENDS:${PN}:append:onekvm-nanokvm = " \
    onekvm-machine-nanokvm \
    onekvm-video-soph-mmf \
    onekvm-device-nanokvm-boot-tuning \
	onekvm-extension-nanokvm-oled \
    onekvm-device-nanokvm-kernel-modules \
    onekvm-device-nanokvm-kernel-module-cryptodma \
    onekvm-device-nanokvm-optional-modules \
    ${@'onekvm-device-nanokvm-kernel-module-lazy-cma' if (d.getVar('ONEKVM_LAZY_CMA_POOL_MIB') or '0') != '0' else ''} \
"
