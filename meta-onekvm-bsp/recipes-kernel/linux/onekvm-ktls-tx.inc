# Include only on boards with a private AES-GCM TX provider.
FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI += "file://onekvm-ktls-tx.patch"
