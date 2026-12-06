# The recipe sets CFLAGS on the make command line, which drops every flag the
# Makefile appends. Without -DSANITY xl2tpd never reads the peer's Nr, keeps
# resending SCCRQ, and the server opens a new tunnel each time, so no call
# comes up. CFLAGS and LDFLAGS come from the environment here; OSFLAGS leaves
# out the kernel source include, since linux-libc-headers has the L2TP
# headers. With -DUSE_KERNEL the PPP data stays in the kernel (l2tp_ppp) and
# pppd loads its pppol2tp plugin from ppp-l2tp.
do_compile () {
    # The build runs in the source tree; drop objects built with other flags.
    oe_runmake clean
    oe_runmake PREFIX="${prefix}" OSFLAGS="-DLINUX -DUSE_KERNEL" all
}

RDEPENDS:${PN} += "ppp ppp-l2tp"
