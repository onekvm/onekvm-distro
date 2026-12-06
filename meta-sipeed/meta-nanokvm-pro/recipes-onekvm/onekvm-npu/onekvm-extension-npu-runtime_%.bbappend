# NPU Runtime also installs the open AX630C NPU driver.
RRECOMMENDS:${PN}:append:onekvm-nanokvm-pro = " onekvm-npu-kernel-module-ax630c"
