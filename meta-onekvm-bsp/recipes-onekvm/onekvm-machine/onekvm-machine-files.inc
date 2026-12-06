FILESEXTRAPATHS:prepend := "${THISDIR}/machine:"

# Each list maps source paths to installed basenames. The RK628 kernel driver
# loads a byte-identical copy of the shared factory EDID at probe.
def onekvm_edid_source_uris(path):
    with open(path, encoding="ascii") as manifest:
        sources = dict.fromkeys(line.split()[0] for line in manifest)
    return " ".join("file://edid/" + source for source in sources)

ONEKVM_EDID_MANIFEST := "${THISDIR}/machine/edid/${ONEKVM_EDID_MACHINE}.list"
ONEKVM_EDID_SOURCE_URIS := "${@onekvm_edid_source_uris(d.getVar('ONEKVM_EDID_MANIFEST'))}"
SRC_URI:append = " file://edid/${ONEKVM_EDID_MACHINE}.list ${ONEKVM_EDID_SOURCE_URIS}"

python () {
    # Reparse when a list adds or removes a source URI.
    bb.parse.mark_dependency(d, d.getVar("ONEKVM_EDID_MANIFEST"))
}

do_install:append() {
    install -d "${D}${datadir}/onekvm/edid/presets"
    while read -r source name; do
        install -m 0644 "${UNPACKDIR}/edid/$source" "${D}${datadir}/onekvm/edid/presets/$name"
    done < "${UNPACKDIR}/edid/${ONEKVM_EDID_MACHINE}.list"
}

FILES:${PN}:append = " ${datadir}/onekvm/edid/presets"
