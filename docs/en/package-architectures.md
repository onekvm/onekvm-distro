# Package architectures

English | [简体中文](../zh/package-architectures.md)

OneKVM userspace IPKs identify both the runtime architecture and CPU tuning.
The package `Architecture` field, filename, feed index, and opkg architecture
configuration use the same value. Compiler flags and the extension manifest's
runtime `architecture` do not change when this label changes.

| Target | Userspace package architecture | Previous label |
| --- | --- | --- |
| NanoKVM Pro / NanoKVM Go | `aarch64_cortex-a53` | `cortexa53` |
| PicoKVM | `arm_cortex-a7t2hf-neon-vfpv4` | `arm_cortex-a7t2hf-neon`, `cortexa7t2hf-neon` |
| NanoKVM / Cube | `riscv64_c906` | `riscv64imafdc` |
| QEMU x86-64 | `x86_64_generic-v3` | `x86-64-v3` |

The ARMv7 suffix retains Thumb-2, the hard-float ABI, NEON and VFPv4. C906
packages use the existing T-Head instruction tuning and must not be offered to
generic RV64GC machines. Pro and Go keep their Cortex-A53 erratum workaround
and existing Rust AES/SHA feature restrictions.

Packages already declared `all` remain architecture independent. Kernel,
drivers, firmware, and board-specific packages retain their machine package
architecture and kernel ABI constraints; this naming does not make them
portable between devices.

Images list the previous compatible labels before the new label in
`/etc/opkg/arch.conf`, so new packages get higher priority while installed
packages and existing feeds remain usable. When upgrading an older image,
update `opkg-arch-config` before installing packages with the new label. The
software source must include the dependency closure for the same system
version, libc, CPU, and kernel ABI; OpenWrt IPKs are not interchangeable.

Each machine configuration sets its label, for example
`meta-luckfox/meta-picokvm/conf/machine/onekvm-picokvm.conf`; NanoKVM Pro and
NanoKVM Go share theirs in `meta-sipeed/conf/machine/include/onekvm-ax620e.inc`.
Keep a machine or SoC override on these settings: native and SDK recipes clear
`MACHINEOVERRIDES` and must keep OE's own names.

IP tunnels are an optional environment extension, `ip-tunnels`. Build it with
`make build extension ip-tunnels`. The extension depends on the separate
`onekvm-kernel-module-ip-tunnels` package, declares its required modules to
the extension host, and does not run a resident service. Install it from the
Network settings prompt or Plugin Marketplace, then configure GRE, GRETAP,
IPIP, SIT, VXLAN, GENEVE, FOU, or BareUDP in Network settings.
