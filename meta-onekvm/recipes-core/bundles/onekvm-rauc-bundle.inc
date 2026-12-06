# Settings every signed OneKVM RAUC update bundle shares. The bundle recipe
# names its compatible string, slots, hooks and extra files.
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

inherit bundle

RAUC_BUNDLE_VERSION = "${ONEKVM_BUILD_ID}"
RAUC_BUNDLE_FORMAT = "verity"
BUNDLE_EXTENSION = ".fwup"

RAUC_KEY_FILE = "${ONEKVM_RAUC_KEY_FILE}"
RAUC_CERT_FILE = "${ONEKVM_RAUC_CERT_FILE}"
