FILESEXTRAPATHS:prepend:class-target := "${THISDIR}/files:"

PV:class-target = "8.23.0"
# Both backports are already present in 8.23.0 (per-request cookie host and
# mbedTLS detection). Keep the other OE build/ptest integration patches.
SRC_URI:remove:class-target = "file://CVE-2026-6276.patch file://mbedtls.patch"

# These protocols and their configure switches were removed upstream.
PACKAGECONFIG:remove:class-target = "rtmpdump smb"
PACKAGECONFIG_CONFARGS:remove:class-target = "--without-librtmp --disable-smb"

# Preserve the OE-native build toolchain; only device packages are upgraded.
python __anonymous() {
    if not bb.data.inherits_class("native", d) and not bb.data.inherits_class("nativesdk", d):
        d.setVarFlag("SRC_URI", "sha256sum", "8dadd7d2536a314f982ad05a651b713f426bf7d02cc2c76cffb9796f2218e6c5")
}
