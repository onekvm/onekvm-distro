PR = "r5"

FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

# SSH is an opt-in management service. Keep Dropbear installed so the Web UI
# can enable it later, but do not expose port 22 on a fresh image.
SYSTEMD_AUTO_ENABLE:${PN} = "disable"

inherit utmps-client

SRC_URI += "file://0003-keep-the-pty-open-after-client-eof.patch"

SRC_URI:append:libc-musl = " \
    file://0001-loginrec-use-updwtmpx-for-utmps.patch \
    file://0002-record-command-sessions-without-a-pty.patch \
"

# Keep OE's --disable-wtmp/--disable-lastlog (raw files). Record via utmpx
# pututxline/updwtmpx linked to libutmps. Disable the utmp file API too.
EXTRA_OECONF:append:libc-musl = " --disable-utmp"

# Host keys are device identity. Keep them across package upgrades and
# removal/reinstallation; OE's default postrm deletes the RSA key on upgrade.
pkg_postrm:${PN} () {
    :
}
