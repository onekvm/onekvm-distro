# The daemon loads the open AX630C NPU driver.
do_install:append:onekvm-nanokvm-go() {
    install -d ${D}${systemd_system_unitdir}/onekvm-npu.service.d
    printf "[Service]\nExecStartPre=/sbin/modprobe onekvm_ax630c_npu\n" \
        > ${D}${systemd_system_unitdir}/onekvm-npu.service.d/10-nanokvm-go-ax.conf
}

RDEPENDS:${PN}-backend-ax:append:onekvm-nanokvm-go = " onekvm-npu-kernel-module-ax630c"
