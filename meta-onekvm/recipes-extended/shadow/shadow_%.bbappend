FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

inherit utmps-client

SRC_URI:append:libc-musl = " file://0001-utmp-use-utmps-and-always-write-wtmp.patch"

PR:append:libc-musl = ".utmps0"
RDEPENDS:${PN}-base:append:libc-musl = " utmps"
