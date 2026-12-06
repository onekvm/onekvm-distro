SUMMARY = "skarnet.org general-purpose C library"
HOMEPAGE = "https://skarnet.org/software/skalibs/"
LICENSE = "ISC"
LIC_FILES_CHKSUM = "file://COPYING;md5=ea5b4b9a81f21793db1a769bee7302f3"

SRC_URI = "git://github.com/skarnet/skalibs.git;protocol=https;branch=main"
SRCREV = "4f42e46eff746603a0762c0299cc63d9c7004bcf"

inherit skaware

# These four cannot be probed when cross-compiling. Values match Linux/musl.
EXTRA_OECONF = "\
    --with-sysdep-devurandom=yes \
    --with-sysdep-posixspawnearlyreturn=no \
    --with-sysdep-procselfexe=/proc/self/exe \
    --with-sysdep-selectinfinite=yes \
"

FILES:${PN}-dev += "${libdir}/skalibs"
