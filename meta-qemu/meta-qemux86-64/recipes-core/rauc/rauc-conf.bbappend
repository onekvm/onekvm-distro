# The x86-64 test machine switches slots through the GRUB environment.
RDEPENDS:${PN} += "grub-editenv"

# Its system.conf (meta-onekvm) stays in /usr/lib/rauc.
ONEKVM_RAUC_LIB_SYSTEM_CONF = "1"
