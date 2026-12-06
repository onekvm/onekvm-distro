FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI += "file://0001-per-request-verification-keyring.patch"

# OneKVM marks a slot good only after its own health check, so images leave
# out rauc-mark-good. Drop the recommendation too, or an opkg upgrade on the
# device installs it and marks every boot good early.
RRECOMMENDS:${PN}:remove = "${PN}-mark-good"
