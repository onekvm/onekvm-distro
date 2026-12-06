SUMMARY = "NanoKVM Go early hardware watchdog and network handoff tools"
require go-source.inc
do_compile() {
    ${CC} ${CFLAGS} ${LDFLAGS} -Wall -Wextra -Werror ${S}/watchdog.c -o ${B}/onekvm-go-watchdog
}
do_install() {
    install -Dm0755 ${B}/onekvm-go-watchdog ${D}${libexecdir}/onekvm/onekvm-go-watchdog
    install -Dm0755 ${S}/watchdog-handoff ${D}${libexecdir}/onekvm/go-watchdog-handoff
    install -Dm0755 ${S}/go-udhcpc ${D}${libexecdir}/onekvm/go-udhcpc
}
FILES:${PN} = "${libexecdir}/onekvm"
RDEPENDS:${PN} = "busybox iproute2"
