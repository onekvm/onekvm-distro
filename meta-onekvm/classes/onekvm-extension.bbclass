# OneKVM runtime extensions are data payloads, not base-system packages.

ONEKVM_EXTENSION_ID ??= ""
ONEKVM_EXTENSION_VERSION ??= "${PV}"
ONEKVM_EXTENSION_API_VERSION ??= "1"
ONEKVM_EXTENSION_ROOT = "/data/onekvm/apps/${ONEKVM_EXTENSION_ID}/${ONEKVM_EXTENSION_VERSION}"
ONEKVM_EXTENSION_MANIFEST_TEMPLATE ??= ""

python onekvm_extension_prepare_ipk_metadata() {
    import onekvm.extension

    onekvm.extension.prepare_ipk_metadata(d)
}

do_package_write_ipk[prefuncs] += "onekvm_extension_prepare_ipk_metadata"

# The runtime manager inspects extension payloads before installation. Keep
# extension IPKs on the stdlib-readable gzip format while base packages retain
# OE-Core's default zstd compression.
OPKGBUILDCMD = 'opkg-build -Z gzip'

PACKAGES = "${PN}-dbg ${PN}"
FILES:${PN}-dbg = "${ONEKVM_EXTENSION_ROOT}/bin/.debug"
FILES:${PN} = "${ONEKVM_EXTENSION_ROOT}"
RDEPENDS:${PN} += "onekvm-extension-host"

python onekvm_extension_storage_dependency() {
    import onekvm.extension

    onekvm.extension.storage_dependency(d)
}

PACKAGEFUNCS:prepend = "onekvm_extension_storage_dependency "

python do_onekvm_extension_qa() {
    import onekvm.extension

    onekvm.extension.qa(d)
}

# The QA reads only do_package output and recipe metadata, so a normal stamp
# reruns it whenever the payload changes. A nostamp task would taint
# do_package_write_ipk and keep extension IPKs out of sstate.
addtask onekvm_extension_qa after do_package before do_package_qa do_package_write_ipk

# BitBake discovers literal reads through BBIMPORTS. The recipe-qualified
# keys are constructed at runtime and need explicit dependencies.
do_onekvm_extension_qa[vardeps] += "\
    pkg_preinst:${PN} pkg_postinst:${PN} pkg_prerm:${PN} pkg_postrm:${PN} \
    RDEPENDS:${PN} \
"
