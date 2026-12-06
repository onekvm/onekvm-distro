# Userspace compiler and media optimization

English | [简体中文](../zh/hardware-optimization.md)

| Target | C/C++ | Rust | Go |
| --- | --- | --- | --- |
| SG2002 / C906 (NanoKVM) | OneKVM GCC `-mcpu=thead-c906-nanokvm -mno-fence-tso`: scalar XTHead and XTheadVector 0.7, ELEN capped at 32, `fence rw,rw` instead of `fence.tso` | Scalar XTHead target features; no standard V 1.0; LLVM still emits `fence.tso` for acquire-release fences | RV64GC-compatible baseline; CGO inherits the GCC tune |
| AX630C, AX620Q / Cortex-A53 (NanoKVM Pro, NanoKVM Go) | `cortex-a53+crc`, linker workaround for erratum 843419 | `target-cpu=cortex-a53`, AES/SHA2 features disabled, same linker workaround | ARMv8.0 baseline; CGO inherits the A53 tune |
| RV1106 / Cortex-A7 (PicoKVM) | `cortexa7thf-neon-vfpv4`: Thumb-2, hard float, NEON with VFPv4 | `target-cpu=cortex-a7` | `GOARM=7`; CGO inherits the A7 tune |

The settings live in `meta-sipeed/meta-nanokvm/conf/machine/include/onekvm-c906-xthead.inc`,
`meta-sipeed/conf/machine/include/onekvm-ax620e.inc` and
`meta-luckfox/meta-picokvm/conf/machine/onekvm-picokvm.conf`. Do not globally
enable CPU features beyond the actual board, and do not remove per-package
vector workarounds to obtain a better benchmark score.

C906 has no `fence.tso`: OpenSBI emulates each one with a trap, and vendor
firmware raises SIGILL. The NanoKVM tune passes `-mno-fence-tso` to every
target GCC build, and the `fence-tso` package QA check
(`meta-sipeed/meta-nanokvm/classes-global/onekvm-fence-tso-qa.bbclass`) warns
about the package, file and count of what remains, typically Rust code.

## Build policy by component

Machine tuning is shared by all target recipes. It does not imply that a
component uses an application release profile or has had a workload
comparison. Check the selected recipe, source override and generated compile
command.

| Component | Build policy | Evaluation boundary |
| --- | --- | --- |
| Core | Cargo release: fat LTO, one codegen unit, `opt-level = "s"` with `opt-level = 3` for the per-frame and per-packet crates (frame fan-out, WebRTC packetization and RTCP, SRTP and TLS) | Profile and codegen changes need a CPU, memory and latency remeasure on NanoKVM and NanoKVM Pro; PGO: [Core PGO](core-pgo.md) |
| MMF backend and source-built multimedia runtime | Machine GCC tune and OE `-O2`; the recipe disables the backend's vendor tuning block (`ONEKVM_USE_VENDOR_TUNE_FLAGS=OFF`) | Compare backend and runtime changes separately; compiler flags do not accelerate hardware capture or encoding |
| AX630C backend | Machine GCC tune, OE `-O2`, hardening and the A53 linker workaround | The repository Makefile is for host checks; device builds use the recipe's `CC`, `CFLAGS` and `LDFLAGS` |
| Rust extension host | `opt-level = "s"`, fat LTO, one codegen unit | Measure an active extension-management workload before trading size for speed |
| Device screen host (`onekvm-device-screen-display`) | `opt-level = "z"`, fat LTO, one codegen unit | Keep the deployed source override and embedded UI assets paired when profiling or rebuilding |
| musl | NanoKVM uses a recipe-specific `-O3`; other targets keep OE policy | Do not copy benchmark-only unrolling flags into libc |
| Opus | meta-oe recipe: `--enable-asm --enable-intrinsics`, NE10 on AArch64 and NEON ARMv7; no intrinsics exist for C906's vector 0.7 ISA | A compiled optional path does not prove the CPU executes it; A53 must not execute dot-product instructions and C906 must not execute RVV 1.0 |
| OpenSSL and other source-built system libraries | Machine GCC tune plus the library's own optimization and assembly selection | Keep feature detection and verify the operation the application actually uses |
| Kernel and modules | Separate architecture/ABI and optimization policy: NanoKVM `CONFIG_CC_OPTIMIZE_FOR_SIZE`, NanoKVM Pro `CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE`; kernel LTO off | Module/kernel pairing rules still apply |

Rules:

- Backend O2 stays the default. Change a component's optimization level only
  when a measured workload shows a repeatable gain; a smaller shared object is
  not evidence of lower resident memory or faster video.
- A CPU tune that describes the real core (for example VFPv4 and hardware
  divide on the A7) is not a speed claim. New instructions mostly appear in
  floating-point code such as Opus and in division; measure with real audio or
  the exercised code before claiming a gain.
- The NanoKVM kernel's size optimization is not by itself a performance
  defect. An O2 comparison needs a matched kernel and modules, memory and code
  size measurements, and representative device load. Never copy user-space SIMD
  flags into kernel builds.
- Closed firmware and prebuilt objects gain nothing from rebuilding their
  package.
- The Go compiler ignores GCC's `-mcpu` for pure Go code, and raising the ISA
  baseline is not a substitute for CPU scheduling. C906's XTHead extensions do
  not provide the standard RISC-V extensions a higher Go baseline requires.
  Profile an exercised plugin before changing its build; a disabled VPN, tunnel
  or service has no representative hotspot.

## Measure a candidate

- Use the same source, CPU governor, input, resolution, encoder, received
  bitrate, number of video sessions and audio mode on both sides. Alternate
  reboots between the two builds and report the median.
- Record the negotiated WebRTC codec and SRTP profile, decoded frames, packet
  loss and freezes. Browser render drops and server packet loss are different
  counters. A configured bitrate ceiling is not the received bitrate.
- Compare software HMAC implementations within one diagnostic binary using
  `ONEKVM_SRTP_SOFTWARE_HMAC=rust|openssl`. Alternate rounds and normalize CPU
  time by the payload bits actually encrypted. The Core recipe's `crypto-diag`
  PACKAGECONFIG builds the `onekvm-crypto-diag` package; its independent
  ciphertext and tag checks must pass before a sample counts. CTR-only results
  say nothing about the SG2002 native CTR/HMAC batch path, and the AX630C
  production backend stays on software SRTP.
- Annex-B prefix search may use a small native helper built by the target GCC
  (XTheadVector byte loads on C906, libc byte search elsewhere); stream
  ownership and NAL classification stay in Rust. Keep the portable and legacy
  selections for controlled comparisons, and test guard-page and truncated
  input for vector loads near the end of a slice. The scanner contract is in
  the onekvm-core repository's `docs/codec-scan.md`.
- Core PGO instrumentation counts execution edges rather than sampling CPU
  time and needs no perf-event support in the deployed kernel. Trained profiles
  are machine- and input-specific build artifacts, not source assets.

## Compiler-model experiments

A processor name alone does not establish a useful scheduling model. Start
from a traceable vendor model, adapt its scheduling classes to the LLVM version
in use, and keep it out of the production compiler until it builds, preserves
the board's ISA restrictions and improves representative Rust hot loops or the
application beyond measurement variation. Diagnostic tools such as `llc` or
`llvm-mca` are built in the selected machine's normal build directory under its
lock, from `make dev shell` when no other Make target fits; never create a
separate BitBake build or parse directory.
