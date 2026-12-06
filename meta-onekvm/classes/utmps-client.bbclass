# Link musl programs against static libutmps so they do not resolve
# pututxline/getutxent to musl's no-op stubs in libc.so.

DEPENDS:append:libc-musl = " utmps"

# BusyBox is in the initramfs; do not pull the utmps daemons there.
UTMPS_RUNTIME_DEPENDS ?= "1"

# Append to the expanded package name. A literal RDEPENDS:${PN} key can
# replace a recipe's RDEPENDS:coreutils key during expansion, dropping its
# existing dependencies (notably coreutils-stdbuf).
python __anonymous() {
    if ('libc-musl' in d.getVar('OVERRIDES').split(':')
            and d.getVar('UTMPS_RUNTIME_DEPENDS') == '1'):
        d.appendVar('RDEPENDS:' + d.getVar('PN'), ' utmps')
}

CFLAGS:append:libc-musl = " -I${STAGING_INCDIR}/utmps-compat"
# Put archives in LIBS so they are after objects. LDFLAGS is scanned first
# and would drop the .a; --whole-archive of libskarnet collides with
# dropbear's bundled libtomcrypt (sha256_init).
export LIBS
LIBS:append:libc-musl = " ${STAGING_LIBDIR}/libutmps.a ${STAGING_LIBDIR}/libskarnet.a"
