FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI:append:class-target:libc-musl = " file://0001-pyudev-load-libudev-soname-without-ldconfig.patch"
PR:append:class-target:libc-musl = ".musl1"
