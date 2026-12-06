FILESEXTRAPATHS:prepend := "${THISDIR}/gcc:"

# RISC-V backend only. PicoKVM / Pro / Go / qemux86 gcc-cross do not
# compile these files. Do not gate SRC_URI on MACHINE: gcc-source is
# work-shared with qemux86 in the same TMPDIR (/work/build).
#
# 0003 registers xtheadzvamo and adds -mcpu=thead-c906-nanokvm. It does
# not change generic thead-c906. Only onekvm-nanokvm TUNE passes that
# CPU name (conf/machine/include/onekvm-c906-xthead.inc).
# 0001 keys the C906 ELEN=32 cap on the resolved tune name so
# thead-c906-nanokvm still caps. 0004 emits vwcvt for 0.7 integer
# extend (no vsext.vf2) and drops vf4/vf8 optabs on XTheadVector.
SRC_URI:append = " \
    file://0001-riscv-c906-xtheadvector-autovec.patch \
    file://0002-riscv-xtheadvector-0p7-names.patch \
    file://0003-riscv-xtheadzvamo-c906.patch \
    file://0004-riscv-xtheadvector-vwcvt-extend.patch \
"
