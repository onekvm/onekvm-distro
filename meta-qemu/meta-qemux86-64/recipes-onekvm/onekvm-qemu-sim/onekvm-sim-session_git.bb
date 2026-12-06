SUMMARY = "X11 session and capture helper for the simulated controlled host"

require onekvm-virtual-target.inc

inherit pkgconfig

DEPENDS = "libx11 libxext libxfixes"
RDEPENDS:${PN} = "busybox"

do_compile() {
    ${CC} ${CPPFLAGS} ${CFLAGS} -D_POSIX_C_SOURCE=200809L -std=c11 -Wall -Wextra -Werror \
        $(pkg-config --cflags x11 xext xfixes) "${S}/src/capture/main.c" \
        ${LDFLAGS} $(pkg-config --libs x11 xext xfixes) -o sim-capture
}

do_install() {
    install -d "${D}${prefix}/local/bin" "${D}${sysconfdir}/X11" \
        "${D}${localstatedir}/lib/xkb" "${D}/fb"
    install -d -m 0755 "${D}/root"
    install -m 0755 sim-capture "${S}/container/sim-session" "${D}${prefix}/local/bin/"
    install -m 0644 "${S}/container/xorg-virtio.conf" "${D}${sysconfdir}/X11/"
}

FILES:${PN} += "${prefix}/local/bin /fb /root ${localstatedir}/lib/xkb"
