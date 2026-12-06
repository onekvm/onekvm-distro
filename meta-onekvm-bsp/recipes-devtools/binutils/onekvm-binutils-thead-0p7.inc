# Included from binutils_2.46.bbappend and binutils-cross_2.46.bbappend.
# The bbappend must set FILESEXTRAPATHS; THISDIR here is not reliable.
#
# RISC-V bfd only. PicoKVM / ARM binutils compile this file but never
# merge RISC-V attributes. Do not gate SRC_URI on MACHINE: binutils
# source is shared with qemux86 in /work/build.
#
# Sipeed GCC 10 Tag_RISCV_arch uses v0p7 for T-Head 0.7, not RVV 1.0.
SRC_URI:append = " \
    file://0001-riscv-parse-sipeed-v0p7-as-xtheadvector.patch \
"
