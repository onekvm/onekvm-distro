LICENSE = "CLOSED"
COMPATIBLE_MACHINE = "^onekvm-nanokvm-go$"
SRCREV = "63d81df48872a2dbebc14acc56f0a7cc543e8273"
PACKAGE_ARCH = "${MACHINE_ARCH}"
S = "${UNPACKDIR}/sdk"
B = "${WORKDIR}/build"
SECURITY_CFLAGS = ""
CFLAGS = ""
CPPFLAGS = ""
ASFLAGS = ""
inherit deploy

do_configure[noexec] = "1"
