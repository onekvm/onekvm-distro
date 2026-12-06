# Official U-Boot release shared by every board; boards add their patches.
SRC_URI = "git://github.com/u-boot/u-boot.git;protocol=https;nobranch=1;tag=v2026.10;destsuffix=onekvm-u-boot"
SRCREV = "5508406582f6f7120dce0c4b3059819a41788db2"
S = "${UNPACKDIR}/onekvm-u-boot"

BB_GIT_SHALLOW = "1"
BB_GIT_SHALLOW_DEPTH = "1"
