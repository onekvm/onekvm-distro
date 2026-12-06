FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

SRC_URI:append = " file://0001-passwd-add-utmp-user.patch"
PR:append = ".utmp0"
