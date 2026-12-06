# Stay on the OpenSSL 3.5 LTS ABI while taking the current patch release.
PV:class-target = "3.5.9"
SRC_URI:remove:class-target = "http://www.openssl.org/source/openssl-${PV}.tar.gz"
SRC_URI:prepend:class-target = "https://github.com/openssl/openssl/releases/download/openssl-${PV}/openssl-${PV}.tar.gz "

# Preserve the OE-native build toolchain; only device packages are upgraded.
python __anonymous() {
    if not bb.data.inherits_class("native", d) and not bb.data.inherits_class("nativesdk", d):
        d.setVarFlag("SRC_URI", "sha256sum", "603f5602e2eef00d77fbd429d34dcd5822bb301757a1bc9cdb24c670f1eb859a")
}
