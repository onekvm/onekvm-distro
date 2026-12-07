# Keep the runtime copyright notice and BSD terms with standalone IPKs.
do_install:append:class-target() {
    install -Dm0644 ${S}/src/COPYING ${D}${datadir}/licenses/${BPN}/COPYING
}

FILES:${PN}:append:class-target = " ${datadir}/licenses/${BPN}"
