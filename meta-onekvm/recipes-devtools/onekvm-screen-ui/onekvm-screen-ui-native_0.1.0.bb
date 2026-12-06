SUMMARY = "OneKVM shared screen App components and build support"
# The screen service is GPL-3.0; the two packages installed here keep their
# own MIT License files.
LICENSE = "MIT"
PR = "r2"
LIC_FILES_CHKSUM = "\
    file://packages/screen-ui/LICENSE;md5=94709c9b19d549c49355fc4fafb70d1a \
    file://packages/screen-sdk/LICENSE;md5=94709c9b19d549c49355fc4fafb70d1a \
"

# Source ownership stays with the screen service. Only this small SDK enters
# extension build sysroots; neither the framebuffer host nor its Rust graph
# is needed to build contributed Apps.
ONEKVM_COMPONENT_GIT_URI ??= "git://github.com/onekvm/onekvm-screen-display.git;protocol=https;branch=main"
# Keep this fallback in sync with kas/components-machines.lock.
ONEKVM_COMPONENT_SRCREV ??= "823430ab75a5d1b99602bab0d5bdccf465557a8b"
SRC_URI = "${ONEKVM_COMPONENT_GIT_URI}"
SRCREV = "${ONEKVM_COMPONENT_SRCREV}"

inherit native

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    install -d ${D}${datadir}/onekvm-screen-ui
    cp -R --no-preserve=ownership ${S}/packages/screen-ui/. \
        ${D}${datadir}/onekvm-screen-ui/
    install -d ${D}${datadir}/onekvm-screen-sdk
    cp -R --no-preserve=ownership ${S}/packages/screen-sdk/. \
        ${D}${datadir}/onekvm-screen-sdk/
}
