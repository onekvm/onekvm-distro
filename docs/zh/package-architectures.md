# 软件包架构

[English](../en/package-architectures.md) | 简体中文

OneKVM 用户态 IPK 同时标识运行架构与 CPU 调优配置。软件包的 `Architecture` 字段、文件名、
软件源索引以及 opkg 架构配置均使用同一个值。变更该标识不会改变编译器标志，也不会改变扩展清单中的运行时 `architecture` 字段。

| 目标平台 | 用户态软件包架构 | 原先标识 |
| --- | --- | --- |
| NanoKVM Pro / NanoKVM Go | `aarch64_cortex-a53` | `cortexa53` |
| PicoKVM | `arm_cortex-a7t2hf-neon-vfpv4` | `arm_cortex-a7t2hf-neon`、`cortexa7t2hf-neon` |
| NanoKVM / Cube | `riscv64_c906` | `riscv64imafdc` |
| QEMU x86-64 | `x86_64_generic-v3` | `x86-64-v3` |

ARMv7 后缀保留 Thumb-2、硬浮点 ABI、NEON 与 VFPv4 标识。C906 软件包采用既有平头哥（T-Head）指令调优，不得提供给通用 RV64GC 机器使用。Pro 与 Go 保留其 Cortex-A53 erratum 规避及既有 Rust AES/SHA 特性限制。

已声明为 `all` 的软件包保持架构无关。内核、驱动、固件及板级专属软件包保留其机型架构与内核 ABI 约束；该命名规则不会使它们在不同设备之间通用。

镜像在 `/etc/opkg/arch.conf` 中将原先兼容的标识排在新标识之前，从而令新软件包拥有更高优先级，同时保证已安装软件包与现有软件源仍可正常使用。升级旧版镜像时，需先更新 `opkg-arch-config` 再安装新标识软件包。软件源必须包含同一系统版本、libc、CPU 与内核 ABI 下的完整依赖闭包；不可与 OpenWrt IPK 混用。

各机型配置分别设置自身标识，例如 `meta-luckfox/meta-picokvm/conf/machine/onekvm-picokvm.conf`；NanoKVM Pro 与 NanoKVM Go 在 `meta-sipeed/conf/machine/include/onekvm-ax620e.inc` 中共享同一配置。这些设置必须保留机型或 SoC 级 override：native 和 SDK 配方会清空 `MACHINEOVERRIDES`，必须保留 OE 原有命名。

IP 隧道作为可选环境扩展 `ip-tunnels` 提供，可通过 `make build extension ip-tunnels` 构建。该扩展依赖独立的 `onekvm-kernel-module-ip-tunnels` 软件包，向扩展宿主声明所需内核模块，且不运行常驻服务。可通过网络设置提示或插件市场安装，随后在网络设置中配置 GRE、GRETAP、IPIP、SIT、VXLAN、GENEVE、FOU 或 BareUDP。
