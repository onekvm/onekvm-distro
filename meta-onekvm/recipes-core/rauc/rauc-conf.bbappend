FILESEXTRAPATHS:prepend := "${THISDIR}/files:/work/signing/rauc:"
PR:append = ".onekvm1"

RAUC_KEYRING_FILE = "ca.cert.pem"
RAUC_KEYRING_URI = "file://ca.cert.pem"
SRC_URI:append = " file://release-rauc-ca.cert.pem"

# files/system.conf is the x86-64 test machine's, read from /usr/lib/rauc.
# Every board installs its own as /etc/rauc/system.conf and leaves it out.
ONEKVM_RAUC_LIB_SYSTEM_CONF ??= "0"
do_install:append() {
    # Trust both the unified OneKVM Release RAUC CA and the machine's existing
    # development/legacy CA certificates so devices transition in one upgrade.
    cat ${UNPACKDIR}/release-rauc-ca.cert.pem ${UNPACKDIR}/${RAUC_KEYRING_FILE} \
        >${D}${nonarch_libdir}/rauc/${RAUC_KEYRING_FILE}
    chmod 0644 ${D}${nonarch_libdir}/rauc/${RAUC_KEYRING_FILE}
    if [ "${ONEKVM_RAUC_LIB_SYSTEM_CONF}" != 1 ]; then
        rm ${D}${nonarch_libdir}/rauc/system.conf
    fi
}
