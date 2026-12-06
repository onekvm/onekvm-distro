SUMMARY = "NPU Runtime: the NPU driver and inference service from Plugin Marketplace"
DESCRIPTION = "Environment package whose dependencies install onekvm-npu, the \
machine's NPU backend and the NPU kernel module. It carries no models: apps \
that use the NPU (Recall) bring their own and pass the model files to the \
daemon. Not part of the system image."
HOMEPAGE = "https://github.com/onekvm/onekvm-npu"
LICENSE = "MIT"
PR = "r1"

require onekvm-npu.inc

inherit onekvm-extension

ONEKVM_EXTENSION_ID = "npu-runtime"
ONEKVM_EXTENSION_API_VERSION = "2"
ONEKVM_EXTENSION_MANIFEST_TEMPLATE = "${S}/extension/manifest.json.in"

# Only machines with an NPU backend (ONEKVM_NPU_BACKENDS).
COMPATIBLE_MACHINE = "${@'${MACHINE}' if d.getVar('ONEKVM_NPU_BACKENDS').split() else '^$'}"
PACKAGE_ARCH = "${MACHINE_ARCH}"

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    oe_runmake -C ${S} install-extension DESTDIR=${D} EXT_PREFIX=${ONEKVM_EXTENSION_ROOT} \
        VERSION=${PV} ARCH=${TARGET_ARCH}
}

# The health check script has no debug symbols.
ALLOW_EMPTY:${PN}-dbg = "1"

# Recommends, not Depends: the installed extension host accepts only its
# platform dependency list on a single IPK. opkg still installs these with
# the plugin. The NPU kernel module is built by the current MMF tree; the
# pinned MMF revision does not ship onekvm-kernel-module-npu, so it is not
# listed here. Install that module package alongside this one when the build
# provides it.
RRECOMMENDS:${PN} += "onekvm-npu ${@' '.join('onekvm-npu-backend-' + b for b in d.getVar('ONEKVM_NPU_BACKENDS').split())}"
