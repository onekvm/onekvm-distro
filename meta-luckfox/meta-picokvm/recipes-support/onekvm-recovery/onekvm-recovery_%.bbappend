# The PicoKVM init sources the hook itself; a factory reset there creates ext4.
# rauc-conf stays: Recovery installs .fwup updates with its bootchooser and
# bundle hook.
RDEPENDS:${PN}-initramfs:remove:onekvm-picokvm = "initramfs-framework-base f2fs-tools"
