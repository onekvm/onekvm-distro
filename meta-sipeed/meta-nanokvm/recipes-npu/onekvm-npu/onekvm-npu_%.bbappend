do_install:append:onekvm-nanokvm() {
    # The TPU driver is loaded on demand by the machine's NPU unit.
    install -d ${D}${systemd_system_unitdir}/onekvm-npu.service.d
    printf '[Unit]\nWants=onekvm-device-nanokvm-npu.service\nAfter=onekvm-device-nanokvm-npu.service\n' \
        > ${D}${systemd_system_unitdir}/onekvm-npu.service.d/10-nanokvm-tpu.conf
}

# soph_tpu.ko and onekvm-device-nanokvm-npu.service come from
# onekvm-kernel-module-npu (onekvm-video-soph-mmf 6042447). The pinned MMF in
# kas/components.lock predates that package; depend on it once the lock moves.
RDEPENDS:${PN}:append:onekvm-nanokvm = " ${PN}-backend-cvi"
