SUMMARY = "OneKVM NPU inference daemon and vendor backends"
HOMEPAGE = "https://github.com/onekvm/onekvm-npu"
LICENSE = "MIT & Apache-2.0"
PR = "r3"

require onekvm-npu.inc

inherit systemd useradd

# onekvm-npu.socket is group onekvm-npu; extensions with the npu permission join it.
USERADD_PACKAGES = "${PN}"
GROUPADD_PARAM:${PN} = "--system onekvm-npu"

# Backends follow ONEKVM_NPU_BACKENDS from the machine configuration. The AX
# backend builds against the header its driver recipe stages.
DEPENDS += "${@bb.utils.contains('ONEKVM_NPU_BACKENDS', 'cvi', 'cviruntime', '', d)}"
DEPENDS += "${@bb.utils.contains('ONEKVM_NPU_BACKENDS', 'ax', 'onekvm-npu-kernel-module-ax630c', '', d)}"
PACKAGE_ARCH = "${MACHINE_ARCH}"

# AXNPU_INC for compile and install alike: install checks the backend's
# prerequisites, among them the driver header.
EXTRA_OEMAKE = "CC='${CC}' CFLAGS='${CFLAGS} -Wall -Wextra -Werror' CXX='${CXX}' CXXFLAGS='${CXXFLAGS} -Wall -Wextra -Werror' LDFLAGS='${LDFLAGS}' PREFIX=${prefix} AXNPU_INC=${STAGING_INCDIR}"

do_compile() {
    oe_runmake -C ${S} B=${B} ${B}/onekvm-npud ${B}/onekvm-npu
    for backend in ${ONEKVM_NPU_BACKENDS}; do
        oe_runmake -C ${S} B=${B} ${B}/onekvm-npu-$backend.so CVI_INC=-I${STAGING_INCDIR} CVI_LIB=-L${STAGING_LIBDIR}
    done
}

do_install() {
    oe_runmake -C ${S} B=${B} install DESTDIR=${D}
    for backend in ${ONEKVM_NPU_BACKENDS}; do
        oe_runmake -C ${S} B=${B} install-backend-$backend DESTDIR=${D}
    done
    install -d ${D}${datadir}/onekvm-npu/models
}

# Board layers add how their driver is loaded (onekvm-npu.service.d) and
# backend bring-up tools.

# The runtime has no models or tasks: callers (Recall's OCR) bring their own
# and pass model files to the daemon. Installed from Plugin Marketplace
# through onekvm-extension-npu-runtime, not part of the system image.
PACKAGES =+ "${PN}-backend-cvi ${PN}-backend-ax ${PN}-backend-rknpu ${PN}-rknpu-tools"
SYSTEMD_SERVICE:${PN} = "onekvm-npu.socket"
FILES:${PN} += "${systemd_system_unitdir} ${datadir}/onekvm-npu ${nonarch_libdir}/tmpfiles.d"

# Create /data/onekvm/npu-models (uploaded models) without waiting for a reboot.
pkg_postinst_ontarget:${PN}() {
    systemd-tmpfiles --create ${nonarch_libdir}/tmpfiles.d/onekvm-npu.conf || true
}
FILES:${PN}-backend-cvi = "${libdir}/onekvm-npu/backends/onekvm-npu-cvi.so"
RDEPENDS:${PN}-backend-cvi = "${PN} ${@bb.utils.contains('ONEKVM_NPU_BACKENDS', 'cvi', 'cviruntime', '', d)}"
FILES:${PN}-backend-ax = "${libdir}/onekvm-npu/backends/onekvm-npu-ax.so"
RDEPENDS:${PN}-backend-ax = "${PN}"
FILES:${PN}-backend-rknpu = "${libdir}/onekvm-npu/backends/onekvm-npu-rknpu.so"
RDEPENDS:${PN}-backend-rknpu = "${PN}"
FILES:${PN}-rknpu-tools = "${bindir}/rknpu-o1 ${bindir}/rknpu-sweep ${bindir}/rknpu-compile \
    ${bindir}/rknpu-graph ${bindir}/rknpu-run ${bindir}/rknpu-regs ${bindir}/rknpu-ops16-simd \
    ${bindir}/rknpu-opsf"
FILES:${PN}-dev += "${includedir}/onekvm"
