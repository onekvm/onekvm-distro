ONEKVM_EDID_MACHINE = "sg200x"
require recipes-onekvm/onekvm-machine/onekvm-machine-files.inc

SUMMARY = "OneKVM NanoKVM machine identity and fixed hardware configuration"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://LICENSE;md5=a05c554f5399552ed9b33534f247d514"
PR = "r10"

SRC_URI = "git://github.com/onekvm/onekvm-nanokvm-sg200x-machine.git;protocol=https;branch=main file://collect-diagnostics file://diagnostics-job file://onekvm-diagnostics@.service"
SRCREV = "2af8323e30f25aa05bec6f83d03b8face249b520"

COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
PACKAGE_ARCH = "${MACHINE_ARCH}"

inherit systemd

SYSTEMD_SERVICE:${PN} = "onekvm-machine-nanokvm-detect.service"
SYSTEMD_AUTO_ENABLE:${PN} = "enable"

do_compile() {
    ${CC} ${CFLAGS} ${LDFLAGS} \
        ${S}/src/onekvm-machine-nanokvm-detect.c \
        -o ${B}/onekvm-machine-nanokvm-i2c-probe
}

do_install() {
    install -d ${D}${datadir}/onekvm
    printf 'nanokvm\n' > ${D}${datadir}/onekvm/machine
    install -m 0644 ${S}/profiles/nanokvm-machine.json \
        ${D}${datadir}/onekvm/machine.json
	for variant in alpha beta pcie lite; do
		install -Dm0644 ${S}/profiles/gpio-atx-${variant}.json \
			${D}${datadir}/onekvm/gpio-atx/${variant}.json
	done
    install -Dm0644 ${S}/modules-load/onekvm-nanokvm-i2c-gpio.conf \
        ${D}${sysconfdir}/modules-load.d/onekvm-nanokvm-i2c-gpio.conf
    install -Dm0644 ${S}/udev/99-onekvm-nanokvm-i2c.rules \
        ${D}${sysconfdir}/udev/rules.d/99-onekvm-nanokvm-i2c.rules
    install -Dm0755 ${B}/onekvm-machine-nanokvm-i2c-probe \
        ${D}${libexecdir}/onekvm/onekvm-machine-nanokvm-i2c-probe
    install -Dm0755 ${S}/src/onekvm-machine-nanokvm-detect \
        ${D}${libexecdir}/onekvm/onekvm-machine-nanokvm-detect
    install -Dm0644 ${S}/systemd/onekvm-machine-nanokvm-detect.service \
        ${D}${systemd_system_unitdir}/onekvm-machine-nanokvm-detect.service
    install -Dm0644 ${S}/systemd/50-onekvm-machine-nanokvm.conf \
        ${D}${systemd_system_unitdir}/onekvm.service.d/50-onekvm-machine-nanokvm.conf
    install -Dm0755 ${UNPACKDIR}/collect-diagnostics \
        ${D}${libexecdir}/onekvm/collect-diagnostics
    install -Dm0755 ${UNPACKDIR}/diagnostics-job \
        ${D}${libexecdir}/onekvm/diagnostics-job
    install -Dm0644 ${UNPACKDIR}/onekvm-diagnostics@.service \
        ${D}${systemd_system_unitdir}/onekvm-diagnostics@.service
}

RDEPENDS:${PN} += "busybox kmod onekvm-nanokvm-oled zip coreutils util-linux-flock onekvm-capture-firmware onekvm-capture-chip-init"
RPROVIDES:${PN} += "onekvm-machine"
FILES:${PN} = "\
    ${datadir}/onekvm/machine \
    ${datadir}/onekvm/machine.json \
	${datadir}/onekvm/gpio-atx \
    ${sysconfdir}/modules-load.d/onekvm-nanokvm-i2c-gpio.conf \
    ${sysconfdir}/udev/rules.d/99-onekvm-nanokvm-i2c.rules \
    ${libexecdir}/onekvm/onekvm-machine-nanokvm-i2c-probe \
    ${libexecdir}/onekvm/onekvm-machine-nanokvm-detect \
    ${libexecdir}/onekvm/collect-diagnostics \
    ${libexecdir}/onekvm/diagnostics-job \
    ${systemd_system_unitdir}/onekvm-diagnostics@.service \
    ${systemd_system_unitdir}/onekvm-machine-nanokvm-detect.service \
    ${systemd_system_unitdir}/onekvm.service.d/50-onekvm-machine-nanokvm.conf \
"

# These files belonged to older machine packages, where CryptoDMA was loaded
# unconditionally.  Keep upgrades aligned with clean images now that the
# driver is delivered as an optional, disabled-by-default module IPK.
pkg_postinst:${PN}() {
    rm -f $D${sysconfdir}/systemd/system/multi-user.target.wants/onekvm-machine-nanokvm-detect.service
    if [ -z "$D" ]; then
        rm -f \
            /etc/modules-load.d/onekvm-nanokvm-cryptodma.conf \
            /etc/modprobe.d/onekvm-nanokvm-cryptodma.conf
    fi
}
