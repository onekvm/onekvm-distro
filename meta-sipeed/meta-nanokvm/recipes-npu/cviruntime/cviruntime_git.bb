SUMMARY = "CVI CV181x userspace TPU runtime"
HOMEPAGE = "https://github.com/sophgo/cviruntime"
# The pinned upstream tree has no LICENSE file (sources say "All rights
# reserved"); OneKVM ships it as published open source (decision 2026-11-06).
LICENSE = "CLOSED"

SRC_URI = "git://github.com/sophgo/cviruntime.git;protocol=https;branch=master \
    file://0001-prefer-lazy-cma-ion-heap.patch \
"
SRCREV = "ef8044988c2b4a5d491125d13e6f048b5f8a1389"
PV = "0.1+git${SRCPV}"
PR = "r1"

inherit cmake

DEPENDS = "cvikernel cvibuilder flatbuffers-native"
EXTRA_OECMAKE = " \
    -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
    -DCHIP=cv181x \
    -DRUNTIME=SOC \
    -DENABLE_CPU_FUNC=ON \
    -DENABLE_COMPRESS_CMDBUF=OFF \
    -DENABLE_PMU=OFF \
    -DENABLE_TEST=OFF \
    -DENABLE_PYRUNTIME=OFF \
    -DCVIKERNEL_PATH=${STAGING_DIR_TARGET}${prefix} \
    -DCVIBUILDER_PATH=${STAGING_DIR_TARGET}${prefix} \
    -DFLATBUFFERS_PATH=${STAGING_DIR_NATIVE}${prefix} \
"

do_configure:prepend() {
    sed -i -e 's/-Werror //' -e 's/-ftree-vectorize/-fno-tree-vectorize/g' \
        ${S}/CMakeLists.txt
    sed -i '/add_subdirectory(tool)/d' ${S}/CMakeLists.txt
}

do_install:append() {
    rm -f ${D}${prefix}/regression_samples.sh \
          ${D}${prefix}/regression_models.sh \
          ${D}${prefix}/regression_models_e2e.sh \
          ${D}${prefix}/envs_tpu_sdk.sh
}

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"
SOLIBS = ".so"
FILES_SOLIBSDEV = ""
