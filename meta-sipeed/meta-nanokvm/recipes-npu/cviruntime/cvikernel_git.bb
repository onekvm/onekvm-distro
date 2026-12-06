SUMMARY = "CVI CV18xx TPU kernel command builder"
HOMEPAGE = "https://github.com/sophgo/cvikernel"
# The pinned upstream tree has no LICENSE file (sources say "All rights
# reserved"); OneKVM ships it as published open source (decision 2026-11-06).
LICENSE = "CLOSED"

SRC_URI = "git://github.com/sophgo/cvikernel.git;protocol=https;branch=master"
SRCREV = "0b37e46607be203bf9d4d29995f6fa4bbab69435"
PV = "0.1+git${SRCPV}"

inherit cmake

EXTRA_OECMAKE = "-DCHIP=cv181x -DCMAKE_POLICY_VERSION_MINIMUM=3.5"

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"
SOLIBS = ".so"
FILES_SOLIBSDEV = ""
