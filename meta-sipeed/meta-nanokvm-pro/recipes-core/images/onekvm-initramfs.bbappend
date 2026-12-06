# Board storage initialization and independent recovery environment.
PACKAGE_INSTALL:append:onekvm-nanokvm-pro = " onekvm-nanokvm-firstboot onekvm-nanokvm-pro-boot-splash onekvm-recovery-initramfs"
# Built-in cfg80211 requests regulatory.db before the root is mounted and
# does not retry, so the database must be in the initramfs.
PACKAGE_INSTALL:append:onekvm-nanokvm-pro = " wireless-regdb-static"
# The Pro kernel unpacks it; level 19 is about 20% smaller than gzip and boots as fast.
ZSTD_COMPRESSION_LEVEL:onekvm-nanokvm-pro = "19"
