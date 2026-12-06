# The x86 test machine captures a container desktop instead of an HDMI input.
RDEPENDS:${PN}:append:qemux86-64 = " onekvm-qemu-sim"
RDEPENDS:${PN}:append:qemux86-64 = " tzdata"
