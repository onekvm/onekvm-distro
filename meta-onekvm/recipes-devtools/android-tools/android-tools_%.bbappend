# OneKVM starts adbd only after local confirmation. Keep the daemon separate
# from Android's automatically enabled gadget configuration service.
PACKAGES =+ "onekvm-adbd"
FILES:onekvm-adbd = "${bindir}/adbd"
RDEPENDS:onekvm-adbd = "bash"

FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI:append = " file://0001-adbd-default-to-bash.patch;patchdir=system/core"
