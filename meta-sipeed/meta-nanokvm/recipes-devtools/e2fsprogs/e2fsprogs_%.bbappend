# GCC 15.3's XTheadVector loop reduction loses an accumulator lane when
# the last iteration has VL < VLMAX on C906 (RVV 0.7 clears tail lanes).
# ext2fs_bitcount(1024 bytes of 0xff) returns 6176 instead of 8192, making
# e2fsck report incorrect free-block counts for a valid new filesystem.
# Keep filesystem metadata accounting scalar until the backend handles tails.
CFLAGS:append:class-target:onekvm-nanokvm = " -fno-tree-loop-vectorize"
PR:append:class-target:onekvm-nanokvm = ".c906scalar1"
