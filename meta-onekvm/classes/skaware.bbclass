# Shared build glue for skarnet.org packages. Their configure scripts are
# not autotools and do not support out-of-tree builds.

inherit pkgconfig

B = "${S}"

# Distro no-static-libs.inc appends --disable-static to EXTRA_OECONF.
# Consumers need libutmps.a / libskarnet.a so musl stubs are not used.
DISABLE_STATIC = ""

export CC
export CFLAGS
export CPPFLAGS
export LDFLAGS
export AR
export RANLIB
export STRIP

# disable-allstatic: package binaries link shared libs; static .a still built.
# Do not pass STAGING_* paths here: configure embeds the command line in
# config.h and extra -I/-L flags in .pc files.
SKAWARE_CONF_OPTS = "\
    --host=${HOST_SYS} \
    --build=${BUILD_SYS} \
    --prefix=${prefix} \
    --exec-prefix=${exec_prefix} \
    --bindir=${bindir} \
    --dynlibdir=${libdir} \
    --libdir=${libdir} \
    --includedir=${includedir} \
    --libexecdir=${libexecdir}/${BPN} \
    --sysconfdir=${sysconfdir} \
    --pkgconfdir=${libdir}/pkgconfig \
    --enable-shared \
    --enable-static \
    --disable-allstatic \
    --disable-rpath \
    --enable-pkgconfig \
"

do_configure() {
    ./configure ${SKAWARE_CONF_OPTS} ${EXTRA_OECONF}
}

do_compile() {
    oe_runmake
}

do_install() {
    oe_runmake DESTDIR=${D} install

    for f in ${D}${includedir}/*/config.h ${D}${libdir}/pkgconfig/*.pc; do
        [ -e "$f" ] || continue
        sed -i \
            -e 's,-I${STAGING_INCDIR},,g' \
            -e 's,-L${STAGING_LIBDIR},,g' \
            -e 's,${STAGING_DIR_HOST},,g' \
            -e 's,${STAGING_DIR_TARGET},,g' \
            -e 's,${WORKDIR},,g' \
            -e 's,${TMPDIR},,g' \
            "$f"
    done
}
