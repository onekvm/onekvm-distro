SUMMARY = "Secure utmp/wtmp implementation for musl"
HOMEPAGE = "https://skarnet.org/software/utmps/"
LICENSE = "ISC"
LIC_FILES_CHKSUM = "file://COPYING;md5=bf2e714ed36534bb7976bdbae107223b"
PR = "r5"

SRC_URI = "\
    git://github.com/skarnet/utmps.git;protocol=https;branch=main \
    file://0001-daemons-read-peer-credentials-from-socket.patch \
    file://0002-daemons-reuse-socket-activated-listeners.patch \
    file://0003-utmpd-reuse-dead-session-slots.patch \
    file://0004-utmpd-trim-dead-session-tails.patch \
    file://utmps-utmpd.socket \
    file://utmps-wtmpd.socket \
    file://utmps-utmpd.service \
    file://utmps-wtmpd.service \
    file://utmps.target \
    file://system-utmps.slice \
    file://utmps.conf \
"
SRCREV = "265fe16ed241814778102d22ed4d5e57daed6bde"

# Do not inherit useradd: it DEPENDS on shadow, and musl clients of
# libutmps include shadow login. The utmp user is in base-passwd (uid 43).
inherit skaware systemd

DEPENDS = "skalibs"
RDEPENDS:${PN} = "skalibs"

# --enable-utmp: Linux utmp.h next to utmpx.h under includedir/utmps.
# Consumers add -I${includedir}/utmps so musl stubs are not used.
EXTRA_OECONF = "\
    --with-sysdeps=${STAGING_DIR_HOST}${libdir}/skalibs/sysdeps \
    --with-include=${STAGING_INCDIR} \
    --with-lib=${STAGING_LIBDIR} \
    --with-dynlib=${STAGING_DIR_HOST}${libdir} \
    --enable-utmp \
"

SYSTEMD_SERVICE:${PN} = "utmps.target"
SYSTEMD_AUTO_ENABLE:${PN} = "enable"

do_install:append() {
    install -d ${D}${systemd_system_unitdir}
    for unit in utmps-utmpd.socket utmps-wtmpd.socket \
                utmps-utmpd.service utmps-wtmpd.service; do
        install -m 0644 ${UNPACKDIR}/$unit ${D}${systemd_system_unitdir}/$unit
    done
    install -m 0644 ${UNPACKDIR}/utmps.target \
        ${D}${systemd_system_unitdir}/utmps.target
    install -m 0644 ${UNPACKDIR}/system-utmps.slice \
        ${D}${systemd_system_unitdir}/system-utmps.slice
    sed -i \
        -e 's,@BINDIR@,${bindir},g' \
        ${D}${systemd_system_unitdir}/utmps-utmpd.service \
        ${D}${systemd_system_unitdir}/utmps-wtmpd.service

    install -d ${D}${nonarch_libdir}/tmpfiles.d
    install -m 0644 ${UNPACKDIR}/utmps.conf ${D}${nonarch_libdir}/tmpfiles.d/utmps.conf

    # Consumers need <utmpx.h> from utmps without -I.../utmps, which would
    # shadow Dropbear's config.h with utmps/config.h.
    install -d ${D}${includedir}/utmps-compat
    install -m 0644 ${D}${includedir}/utmps/utmpx.h \
        ${D}${includedir}/utmps-compat/utmpx.h
    if [ -f ${D}${includedir}/utmps/utmp.h ]; then
        install -m 0644 ${D}${includedir}/utmps/utmp.h \
            ${D}${includedir}/utmps-compat/utmp.h
    fi
}

pkg_preinst:${PN}:append () {
    if [ -z "$D" ]; then
        # Stop the old socket owners before systemd binds the same paths.
        systemctl stop utmps.target utmps-utmpd.service utmps-wtmpd.service >/dev/null 2>&1 || true
        systemctl disable utmps-utmpd.service utmps-wtmpd.service >/dev/null 2>&1 || true
    fi
}

pkg_postinst:${PN}:append () {
    if [ -z "$D" ]; then
        systemd-tmpfiles --create ${nonarch_libdir}/tmpfiles.d/utmps.conf >/dev/null 2>&1 || true
        systemctl daemon-reload >/dev/null 2>&1 || true
        systemctl enable utmps.target >/dev/null 2>&1 || true
        systemctl restart utmps.target >/dev/null 2>&1 || true
    fi
}

FILES:${PN} += "\
    ${nonarch_libdir}/tmpfiles.d/utmps.conf \
    ${systemd_system_unitdir}/utmps-utmpd.socket \
    ${systemd_system_unitdir}/utmps-wtmpd.socket \
    ${systemd_system_unitdir}/utmps-utmpd.service \
    ${systemd_system_unitdir}/utmps-wtmpd.service \
    ${systemd_system_unitdir}/system-utmps.slice \
"
FILES:${PN}-dev += "${includedir}/utmps ${includedir}/utmps-compat"
