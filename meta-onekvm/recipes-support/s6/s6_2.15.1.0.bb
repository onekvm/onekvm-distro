SUMMARY = "skarnet.org small supervision suite"
HOMEPAGE = "https://skarnet.org/software/s6/"
LICENSE = "ISC"
LIC_FILES_CHKSUM = "file://COPYING;md5=ea5b4b9a81f21793db1a769bee7302f3"

SRC_URI = "git://github.com/skarnet/s6.git;protocol=https;branch=main"
SRCREV = "23d265243887dd549f6806f985a07473a22120dc"

inherit skaware

DEPENDS = "skalibs"

# Keep the optional Unix socket superserver independent of execline.
# utmps uses systemd socket activation and no longer depends on this package.
EXTRA_OECONF = "\
    --with-sysdeps=${STAGING_DIR_HOST}${libdir}/skalibs/sysdeps \
    --with-include=${STAGING_INCDIR} \
    --with-lib=${STAGING_LIBDIR} \
    --with-dynlib=${STAGING_DIR_HOST}${libdir} \
    --disable-execline \
"

PACKAGES =+ "${PN}-ipcserver"

FILES:${PN}-ipcserver = "\
    ${bindir}/s6-ipcserver \
    ${bindir}/s6-ipcserver-socketbinder \
    ${bindir}/s6-ipcserverd \
    ${bindir}/s6-applyuidgid \
"

RDEPENDS:${PN}-ipcserver = "skalibs"
RDEPENDS:${PN} += "${PN}-ipcserver skalibs"
