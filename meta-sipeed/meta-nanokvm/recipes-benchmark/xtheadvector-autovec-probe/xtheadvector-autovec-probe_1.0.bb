SUMMARY = "C906 XTheadVector loop autovec smoke test"
DESCRIPTION = "Compiles a pair of integer/float add loops at -O3 and fails \
the build if GCC did not emit th.v* instructions.  The binary also checks \
results on device."
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-2.0-only;md5=801f80980d171dd6425610833a22dbe6"

SRC_URI = "file://probe.c"
S = "${UNPACKDIR}"
B = "${WORKDIR}/build"

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

PROBE_CFLAGS = "-O3 -ftree-vectorize -fno-vect-cost-model"
INHIBIT_PACKAGE_DEBUG_SPLIT = "1"

do_configure[noexec] = "1"

do_compile() {
    mkdir -p ${B}
    ${CC} ${CFLAGS} ${PROBE_CFLAGS} ${LDFLAGS} \
        -o ${B}/xtheadvector-autovec-probe ${UNPACKDIR}/probe.c \
        -fopt-info-vec-optimized=${B}/vec.log

    if ! ${OBJDUMP} -d ${B}/xtheadvector-autovec-probe | grep -E -q 'th\.v(add|le|se)'; then
        ${OBJDUMP} -d ${B}/xtheadvector-autovec-probe | tail -n 80 >&2
        bbfatal "GCC did not emit XTheadVector ops for the autovec probe"
    fi
}

do_install() {
    install -d ${D}${bindir}
    install -m 0755 ${B}/xtheadvector-autovec-probe ${D}${bindir}/xtheadvector-autovec-probe
}
