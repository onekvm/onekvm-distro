# Keep the decoder's media framework separate from unrelated device modules.
ONEKVM_EXTRA_KERNEL_MODULE_PACKAGES:prepend:onekvm-nanokvm = "onekvm-device-nanokvm-kernel-module-video-decoder "
SUMMARY:onekvm-device-nanokvm-kernel-module-video-decoder = "SG2002 V4L2 decoder and media framework"
FILES:onekvm-device-nanokvm-kernel-module-video-decoder = " \
    ${nonarch_base_libdir}/modules/*/kernel/drivers/media \
    ${nonarch_base_libdir}/modules/*/kernel/lib/math/rational.ko \
"
RDEPENDS:onekvm-device-nanokvm-kernel-module-video-decoder = "kmod onekvm-kernel-modules-base (= ${EXTENDPKGV})"
ALLOW_EMPTY:onekvm-device-nanokvm-kernel-module-video-decoder = "1"
