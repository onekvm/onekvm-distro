SUMMARY = "Lightweight USB MTP responder (FunctionFS)"
HOMEPAGE = "https://github.com/viveris/uMTP-Responder"
LICENSE = "GPL-3.0-only"
LIC_FILES_CHKSUM = "file://LICENSE;md5=d32239bcb673463ab874e80d47fae504"
PR = "r0"

SRC_URI = "git://github.com/viveris/uMTP-Responder.git;protocol=https;nobranch=1"
SRCREV = "8f87f7b19034055e2665eaaf07f84a41aa5f25e0"

inherit pkgconfig

# Command-line CFLAGS override the Makefile's CFLAGS += -I./inc -DUSE_SYSLOG.
EXTRA_OEMAKE = "\
	CC='${CC}' \
	CFLAGS='${CFLAGS} -I${S}/inc -Wall -DUSE_SYSLOG' \
	LDFLAGS='${LDFLAGS} -lpthread -lrt' \
"

do_compile() {
	oe_runmake
}

do_install() {
	install -Dm0755 ${B}/umtprd ${D}${sbindir}/umtprd
	install -Dm0644 /dev/null ${D}${sysconfdir}/sysctl.d/50-umtprd.conf
	# The queue only carries umtprd -cmd: requests. Kernels without POSIX
	# message queues lack the setting, so a failure is ignored there.
	printf -- '-fs.mqueue.msg_max = 32\n' >${D}${sysconfdir}/sysctl.d/50-umtprd.conf
}

FILES:${PN} = "${sbindir}/umtprd ${sysconfdir}/sysctl.d/50-umtprd.conf"
