# Core profile-guided optimization

English | [简体中文](../zh/core-pgo.md)

`onekvm-core-pgo.bbclass` adds opt-in instrumentation PGO to the Core recipe.
The normal build stays uninstrumented. All modes keep Core's Cargo release
profile (size-optimized, with `opt-level = 3` for the frame and packet path),
fat LTO and one codegen unit. `generate` links `profiler_builtins` from the
standard library. The official aarch64 library includes it; for other targets
`onekvm-rust-toolchain` compiles `libstd-rs` with the profiler for Core only.
Neither instruments the standard library itself.

| Variable | Values |
| --- | --- |
| `ONEKVM_CORE_PGO_MODE:pn-onekvm-core` | `off` (default), `generate`, `use` |
| `ONEKVM_CORE_PGO_PROFILE:pn-onekvm-core` | Absolute `.profdata` path visible inside the build container, without whitespace |
| `PACKAGECONFIG:append:pn-onekvm-core = " crypto-diag"` | Build the optional `onekvm-crypto-diag` IPK for controlled SRTP comparisons |

Use a local kas fragment under `.oe/`, appended to the machine's existing
configuration. Run `make config show` with that same machine and kas selection,
then `ONEKVM_DEBUG_WORKTREES=onekvm-core make ... build package onekvm-core`.
Reuse the machine's usual build directory and lock. Do not commit local profile
paths, development source overrides, generated profiles or trained binaries.

## Collect and consume a profile

1. Set the mode to `generate`, build the application IPKs and retain
   `${B}/onekvm-core-pgo-identity.json`. Install the matching application on its
   target machine. Keep the uninstrumented candidate IPKs available for A/B.
2. Give only the training Core process an `LLVM_PROFILE_FILE` environment, for
   example `/run/onekvm-pgo/%m-%p.profraw`, and create that directory first.
   A temporary systemd drop-in under `/run` is sufficient. Restart only Core.
3. Exercise representative video sessions, codecs, bitrates, audio, HID,
   reconnects and API traffic. Record CPU frequency, frame rate, actual received
   bitrate and session count. Instrumented execution is training data, not a
   performance result. Do not combine profiles from different machines.
4. Exit Core normally so compiler-rt writes the counters. Follow the device's
   watchdog constraints; do not leave Core stopped under an armed heartbeat
   watchdog. Remove the training environment and bring Core back promptly.
5. Merge the raw files with the `llvm-profdata` that matches rustc's LLVM:
   `usr/lib/rustlib/x86_64-unknown-linux-gnu/bin/llvm-profdata` in Core's
   native sysroot with the default prebuilt Rust, or OE's `llvm-native` one
   with `ONEKVM_RUST_TOOLCHAIN=source`. Run this custom diagnostic in the
   existing machine kas shell and lock when Make has no corresponding command;
   do not start another build directory or container to bypass a lock.
6. Copy the generation identity next to the merged file as
   `<profile>.profdata.json`, adding `profile_sha256` containing the merged
   file's SHA-256. Change mode to `use`, point the profile variable at the
   container-visible path, then build with the same feature set and sources.
7. Deploy and compare the uninstrumented and PGO application at equal load.
   Retain PGO only when its improvement exceeds normal run-to-run variation.
   Restore the original device configuration and CPU governor after testing.

The compile preflight rejects a profile with a different machine, Rust target,
tuning features, normalized Rust flags, Cargo build flags, edition, compiler
version, source fingerprint or checksum. The source fingerprint covers Rust,
Cargo manifests/lockfiles and native C/header inputs under `rust/` and `sdk/`.
It is an input compatibility guard; it does not establish workload coverage.
Collect a new profile after changes to those inputs.

LLVM instrumentation does not need kernel perf-event support. It counts
executions and edges; those counts do not directly measure function CPU time.
A profile that only exercised H.264 without audio does not establish results
for HEVC, Opus, a software-encryption fallback or additional viewers.
