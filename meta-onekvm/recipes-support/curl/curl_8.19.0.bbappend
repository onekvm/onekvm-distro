FILESEXTRAPATHS:prepend:class-target := "${THISDIR}/files:"

PV:class-target = "8.23.0"
# These backport commits are in the 8.23.0 release. Keep the OE build and
# ptest integration on the target and all backports on native and SDK builds.
SRC_URI:remove:class-target = " \
    file://CVE-2026-6276.patch \
    file://CVE-2026-5773.patch \
    file://mbedtls.patch \
    file://CVE-2026-5545.patch \
    file://CVE-2026-6253.patch \
    file://CVE-2026-6429-dependent.patch \
    file://CVE-2026-6429.patch \
    file://CVE-2026-7168.patch \
    file://CVE-2026-4873.patch \
    file://CVE-2026-8286.patch \
    file://CVE-2026-8927.patch \
    file://CVE-2026-8932-dependent.patch \
    file://CVE-2026-8932.patch \
    file://CVE-2026-11352.patch \
    file://CVE-2026-11586.patch \
    file://CVE-2026-7009.patch \
    file://CVE-2026-8925.patch \
    file://CVE-2026-9080.patch \
    file://CVE-2026-9545-01.patch \
    file://CVE-2026-9545-02.patch \
    file://CVE-2026-9079.patch \
    file://CVE-2026-13608.patch \
    file://CVE-2026-80229.patch \
    file://CVE-2026-9546-01.patch \
    file://CVE-2026-9546-02.patch \
    file://CVE-2026-18924.patch \
    file://CVE-2026-82208.patch \
    file://CVE-2026-80230.patch \
    file://CVE-2026-87864.patch \
    file://CVE-2026-92388-1.patch \
    file://CVE-2026-92388-2.patch \
    file://CVE-2026-92389.patch \
    file://CVE-2026-86409.patch \
"

# These protocols and their configure switches were removed upstream.
PACKAGECONFIG:remove:class-target = "rtmpdump smb"
PACKAGECONFIG_CONFARGS:remove:class-target = "--without-librtmp --disable-smb"

# Preserve the OE-native build toolchain; only device packages are upgraded.
python __anonymous() {
    if not bb.data.inherits_class("native", d) and not bb.data.inherits_class("nativesdk", d):
        d.setVarFlag("SRC_URI", "sha256sum", "8dadd7d2536a314f982ad05a651b713f426bf7d02cc2c76cffb9796f2218e6c5")
}
