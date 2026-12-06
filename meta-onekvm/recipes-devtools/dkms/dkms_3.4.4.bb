SUMMARY = "Dynamic Kernel Module Support"
HOMEPAGE = "https://github.com/dkms-project/dkms"
LICENSE = "GPL-2.0-or-later"
LIC_FILES_CHKSUM = "file://COPYING;md5=570a9b3749dd0463a1778803b12a6dce"

SRC_URI = "git://github.com/dkms-project/dkms.git;protocol=https;branch=main"
SRCREV = "cb2790f3d900598d5e55865540f45a049a696e66"

inherit allarch systemd

EXTRA_OEMAKE = "SBIN=${sbindir} LIBDIR=${libdir}/dkms MODDIR=${nonarch_base_libdir}/modules KCONF=${sysconfdir}/kernel KINSTALL=${libdir}/kernel/install.d SYSTEMD=${systemd_system_unitdir}"

do_compile() {
    oe_runmake all
}

do_install() {
    oe_runmake DESTDIR=${D} install-redhat
}

SYSTEMD_SERVICE:${PN} = "dkms.service"
SYSTEMD_AUTO_ENABLE = "disable"
CONFFILES:${PN} = "${sysconfdir}/dkms/framework.conf"
FILES:${PN} += "${libdir}/dkms ${libdir}/kernel/install.d ${localstatedir}/lib/dkms"
FILES:${PN}-bash-completion = "${datadir}/bash-completion"
FILES:${PN}-zsh-completion = "${datadir}/zsh"
PACKAGES =+ "${PN}-bash-completion ${PN}-zsh-completion"

RDEPENDS:${PN} = "bash coreutils diffutils findutils gawk grep sed make gcc gcc-symlinks binutils binutils-symlinks kmod tar gzip xz patch openssl"
RRECOMMENDS:${PN} = "linux-headers"
