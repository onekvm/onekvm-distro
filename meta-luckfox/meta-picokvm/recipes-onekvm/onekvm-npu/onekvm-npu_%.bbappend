# RKNPU bring-up tools (driver check, conv sweep, compilers, model runner,
# register access): debug package only.
do_compile:append:onekvm-picokvm() {
    oe_runmake -C ${S} B=${B} rknpu-tools
}

do_install:append:onekvm-picokvm() {
    oe_runmake -C ${S} B=${B} install-rknpu-tools DESTDIR=${D}
    # The open NPU driver is loaded with the daemon. Inference runs CPU
    # operators on the single core: below live video. Video and NPU share
    # one 88 MiB buffer pool; models hold at most 40 MiB of it (one OCR
    # model at a time) so 1080p video always finds its buffers.
    install -d ${D}${systemd_system_unitdir}/onekvm-npu.service.d
    printf '[Service]\nExecStartPre=-/sbin/modprobe onekvm_rknpu\nExecStart=\nExecStart=/usr/bin/onekvm-npud --options max_device_memory=40M\nNice=19\n' \
        > ${D}${systemd_system_unitdir}/onekvm-npu.service.d/10-picokvm-rknpu.conf
}
