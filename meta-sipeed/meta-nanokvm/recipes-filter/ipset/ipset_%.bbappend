# NanoKVM's kernel and modules come from the external SG2002 BSP. The bundled
# ipset kernel-module build would incorrectly target linux-dummy; only build
# the independent userspace utility here.
EXTRA_OECONF:append:onekvm-nanokvm = " --with-kmod=no"

python __anonymous() {
    if d.getVar("MACHINE") == "onekvm-nanokvm":
        depends = d.getVarFlag("do_configure", "depends") or ""
        depends = depends.replace("make-mod-scripts:do_compile", "")
        d.setVarFlag("do_configure", "depends", depends)
}
