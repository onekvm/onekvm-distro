# Full GNU Wget is an optional CLI package; keep it out of the base image.
# Use OpenSSL with async DNS, IPv6, IRI, PSL, UUID, regex and compression.
PR:append = ".onekvm1"
PACKAGECONFIG = "ares ipv6 iri libpsl libuuid openssl pcre2 zlib"

FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI += "file://0001-remove-recipe-sysroot-from-version-information.patch"
EXTRA_OEMAKE += 'RECIPE_SYSROOT="${RECIPE_SYSROOT}"'
