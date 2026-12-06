# The Go init sources the hook itself. rauc-conf supplies the keyring and
# bootchooser for the offline installer.
RDEPENDS:${PN}-initramfs:remove:onekvm-nanokvm-go = "initramfs-framework-base e2fsprogs-mke2fs"
