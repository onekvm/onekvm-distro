SUMMARY = "Signed OneKVM package feed expiration metadata"
LICENSE = "GPL-3.0-only"
PR = "r2"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-3.0-only;md5=c79ff39f19dfec6d293b95dea7b07891"

inherit allarch

# Release automation must override this with the channel expiration. The
# field is copied into Packages and covered by the detached feed signature.
ONEKVM_FEED_VALID_UNTIL ?= "2038-01-01T00:00:00Z"
PACKAGE_ADD_METADATA_IPK:${PN} = "X-OneKVM-Feed-Valid-Until: ${ONEKVM_FEED_VALID_UNTIL}"
FILES:${PN} += "${datadir}/onekvm"

do_install() {
    install -d ${D}${datadir}/onekvm
    printf '%s\n' "${ONEKVM_FEED_VALID_UNTIL}" \
        >${D}${datadir}/onekvm/feed-valid-until
}
