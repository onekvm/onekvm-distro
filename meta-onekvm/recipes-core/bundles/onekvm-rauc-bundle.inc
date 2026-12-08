# Settings every signed OneKVM RAUC update bundle shares. The bundle recipe
# names its compatible string, slots, hooks and extra files.
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"

inherit bundle

RAUC_BUNDLE_VERSION = "${ONEKVM_BUILD_ID}"
do_bundle[vardeps] += "ONEKVM_BUILD_ID"
RAUC_BUNDLE_FORMAT = "verity"
BUNDLE_EXTENSION = ".fwup"

RAUC_KEY_FILE = "${ONEKVM_RAUC_KEY_FILE}"
RAUC_CERT_FILE = "${ONEKVM_RAUC_CERT_FILE}"
