# Sipeed LicheeRV-Nano-Build userspace:
#   -mcpu=c906fdv -march=rv64imafdcv0p7xthead -mcmodel=medany -mabi=lp64d
# This file is required only by onekvm-nanokvm.conf. PicoKVM / Pro / Go
# never see these flags.
# This distro's GCC 15.3 (see gcc-source bbappend):
#   - v0p7xthead is still rejected as an -march token
#   - -mcpu=c906fdv still expands to plain rv64imafdc — do not use it
#   - -mcpu=thead-c906 includes scalar xthead plus _xtheadvector
#   - -mcpu=thead-c906-nanokvm is that ISA plus _xtheadzvamo (0003).
#     Generic thead-c906 is left unchanged. Tune name stays thead-c906
#     so the C906 ELEN=32 cap still applies.
#   - loop autovec is on; C906 ELEN is capped at 32 (no e64)
#   - Do not add standard v: that emits V 1.0 and SIGILLs on C906
# Kernel: CONFIG_RISCV_ISA_V + XTHEADVECTOR, DT xtheadvector + thead,vlenb=16.
# ERRATA_THEAD_GHOSTWRITE is off for SG2002 (C906 faults, no phys write).
# Firmware recipes pass their own -march=rv64imafdc_zicsr_zifencei (no -mcpu).
# Keep OE's base TUNE_FEATURES; onekvm-nanokvm.conf labels these packages
# riscv64_c906 to distinguish this T-Head userspace from generic RISC-V binaries.
# Do not append -mcpu after stock -march=rv64imafdc: -march wins.
# C906 has no fence.tso (0x8330000f). GCC emits it for every acq_rel fence,
# including the one libstdc++ inlines where a shared_ptr drops its last
# reference. OpenSBI 1.8.1 emulates it with a trap per execution (about
# 330 ns, against 1 ns for fence rw,rw); vendor OpenSBI 0.9 raises SIGILL.
# -mno-fence-tso emits fence rw,rw instead. TUNE_CCARGS reaches only
# target compilers: native, cross and the host C compiler of Rust build.rs
# use BUILD_CC_ARCH. onekvm-fence-tso-qa warns about what remains.
TUNE_CCARGS = "-mcpu=thead-c906-nanokvm -mno-fence-tso -mcmodel=medany -mabi=lp64d"
# Clang/LLVM 22 has no thead-c906* CPU name and no -mno-fence-tso.
# compiler-rt / libcxx inherit TUNE_CCARGS and die with: unsupported
# argument to '-mcpu='. GCC still gets both; rustc uses RUSTFLAGS below.
TUNE_CCARGS:remove:toolchain-clang = "-mcpu=thead-c906-nanokvm -mno-fence-tso"
INHERIT += "onekvm-fence-tso-qa"

# qemu-user SIGILLs on thead (scalar and vector). Meson compiler sanity would
# otherwise fail libpam/glib once musl/gcc hash invalidates those recipes.
# MACHINE_FEATURES = "serial" is not enough: bitbake.conf appends DEFAULTS.
MACHINE_FEATURES_OPTED_OUT += "qemu-usermode"

# rustc/LLVM has xthead* features, not a thead-c906 CPU name. class-target
# only: native rustc is x86 and rejects these features. LLVM lowers acq_rel
# fences to fence.tso and has no option against it (Ztso is already off).
RUSTFLAGS:append:class-target = " -C target-feature=+xtheadba,+xtheadbb,+xtheadbs,+xtheadcondmov,+xtheadfmemidx,+xtheadmac,+xtheadmemidx,+xtheadmempair"
