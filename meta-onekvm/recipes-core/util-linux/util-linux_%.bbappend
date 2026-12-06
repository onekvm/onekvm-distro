FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

inherit utmps-client

SRC_URI:append:libc-musl = " file://0001-pathnames-use-utmps-utmp-wtmp-paths.patch"

PR:append:libc-musl = ".utmps0"
RDEPENDS:${PN}-last:append:libc-musl = " utmps"
