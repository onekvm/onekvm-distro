FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

# Retain the public roots previously embedded by Core's webpki-roots 1.0.10
# but missing from ca-certificates 20260601. All TLS clients share this store.
SRC_URI:append:class-target = " \
    file://SECOM_TLS_RSA_Root_CA_2024.crt \
    file://SECOM_TLS_ECC_Root_CA_2024.crt \
    file://Telia_EC_TLS_Root_CA_v3.crt \
    file://Telia_RSA_TLS_Root_CA_v3.crt \
"

do_install:append:class-target() {
    install -d ${D}${datadir}/ca-certificates/onekvm
    for root in \
        SECOM_TLS_RSA_Root_CA_2024 \
        SECOM_TLS_ECC_Root_CA_2024 \
        Telia_EC_TLS_Root_CA_v3 \
        Telia_RSA_TLS_Root_CA_v3; do
        install -m0644 ${UNPACKDIR}/$root.crt \
            ${D}${datadir}/ca-certificates/onekvm/$root.crt
        printf 'onekvm/%s.crt\n' "$root" >>${D}${sysconfdir}/ca-certificates.conf
    done
}
