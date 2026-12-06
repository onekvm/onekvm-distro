FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

inherit utmps-client

SRC_URI:append:libc-musl = " \
    file://0001-w-copy-ut_line-for-session-tty.patch \
    file://0002-w-show-ipv4-mapped-from.patch \
"

# FROM on by default (SSH client IP). -f still toggles it off.
EXTRA_OECONF:append = " --enable-w-from"

PR:append:libc-musl = ".utmps2"
