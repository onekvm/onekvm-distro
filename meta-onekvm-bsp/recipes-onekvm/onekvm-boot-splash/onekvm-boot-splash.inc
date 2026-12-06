inherit systemd

DEPENDS += "onekvm-boot-splash-data"

PACKAGES =+ "onekvm-boot-splash onekvm-boot-progress"

ONEKVM_BOOT_SPLASH_DATA = "${RECIPE_SYSROOT}${datadir}/onekvm-boot-splash"
ONEKVM_BOOT_SPLASH_SOURCE = "${WORKDIR}/boot-splash-source"
ONEKVM_BOOT_SPLASH_ASSETS ?= "${ONEKVM_BOOT_SPLASH_DATA}/assets.h"
ONEKVM_BOOT_SPLASH_CFLAGS ?= "-Wall -Wextra -Werror"
ONEKVM_BOOT_SPLASH_LDFLAGS ?= ""

# Give the assembled sources the same debug paths as the old board directory.
CFLAGS:append = " -ffile-prefix-map=${ONEKVM_BOOT_SPLASH_SOURCE}=${TARGET_DBGSRC_DIR}"

do_configure[noexec] = "1"

do_compile() {
    install -d ${ONEKVM_BOOT_SPLASH_SOURCE}/boot-splash
    install -m0644 ${S}/boot-splash/onekvm-boot-splash.c \
        ${ONEKVM_BOOT_SPLASH_DATA}/log-font.h ${ONEKVM_BOOT_SPLASH_SOURCE}/boot-splash/
    install -m0644 ${ONEKVM_BOOT_SPLASH_ASSETS} ${ONEKVM_BOOT_SPLASH_SOURCE}/boot-splash/assets.h

    ${CC} ${CPPFLAGS} ${CFLAGS} ${ONEKVM_BOOT_SPLASH_CFLAGS} \
        ${ONEKVM_BOOT_SPLASH_SOURCE}/boot-splash/onekvm-boot-splash.c \
        ${LDFLAGS} ${ONEKVM_BOOT_SPLASH_LDFLAGS} -o ${B}/onekvm-boot-splash
}
do_compile[cleandirs] = "${ONEKVM_BOOT_SPLASH_SOURCE}"

onekvm_boot_splash_install() {
    install -Dm0755 ${B}/onekvm-boot-splash ${D}${sbindir}/onekvm-boot-splash
    install -d ${D}${systemd_system_unitdir}
    install -m0644 ${ONEKVM_BOOT_SPLASH_DATA}/systemd/onekvm-boot-progress-*.service \
        ${D}${systemd_system_unitdir}/
}

FILES:onekvm-boot-splash = "${sbindir}/onekvm-boot-splash"
FILES:onekvm-boot-progress = "${systemd_system_unitdir}/onekvm-boot-progress-*.service"
RDEPENDS:onekvm-boot-progress = "onekvm-boot-splash"
SYSTEMD_PACKAGES = "onekvm-boot-progress"
SYSTEMD_SERVICE:onekvm-boot-progress = "\
    onekvm-boot-progress-early.service \
    onekvm-boot-progress-sysinit.service \
    onekvm-boot-progress-basic.service \
"
