SUMMARY = "CVI model FlatBuffers schema headers"
HOMEPAGE = "https://github.com/sophgo/cvibuilder"
# The pinned upstream tree has no LICENSE file (sources say "All rights
# reserved"); OneKVM ships it as published open source (decision 2026-11-06).
LICENSE = "CLOSED"

SRC_URI = "git://github.com/sophgo/cvibuilder.git;protocol=https;branch=master"
SRCREV = "4309f2a649fc7cfe7160389d52a81c469dbdd7bc"
PV = "0.1+git${SRCPV}"

inherit cmake

DEPENDS = "flatbuffers-native"
EXTRA_OECMAKE = "-DFLATBUFFERS_PATH=${STAGING_DIR_NATIVE}${prefix} -DCMAKE_POLICY_VERSION_MINIMUM=3.5"

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"
