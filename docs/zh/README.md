# 文档

[English](../en/README.md) | 简体中文

`onekvm-distro` 的设计说明、构建流程、签名策略与各机型启动文档索引。

| 主题 | 文档 |
| --- | --- |
| 构建与开发 | [调试构建](debug-build.md)、[组件配方](component-owned-oe-recipes.md)、[补丁归属](oe-patch-ownership.md)、[包架构](package-architectures.md)、[Core 预编译包](core-prebuilt.md)、[Core PGO](core-pgo.md)、[硬件优化](hardware-optimization.md)、[屏幕 App 构建](screen-app-build.md) |
| 签名与更新 | [启动信任链](boot-trust.md)、[发布验证算法](verification-policy.md)、[安装镜像签名](install-image-signing.md)、[内核模块身份](kernel-module-identity.md)、[可选内核模块持久化](kernel-module-persistence.md)、[扩展 CI](extension-ci.md) |
| 系统服务 | [诊断服务](diagnostics.md)、[网络上线判定](network-online.md)、[默认 NTP](ntp-defaults.md)、[kTLS 发送](ktls-tx.md) |
| PicoKVM | [kTLS 收发卸载](picokvm-ktls.md) |
| NanoKVM | [早期启动](nanokvm-early-boot.md)、[启动压缩](nanokvm-boot-compression.md)、[可选 SDIO 空闲管理](nanokvm-sdio-idle.md) |
| NanoKVM Pro | [A/B 与 Recovery](nanokvm-pro-ab-recovery.md)、[SD 镜像](nanokvm-pro-sd.md)、[硬件加密](nanokvm-pro-crypto.md)、[本地输入](nanokvm-pro-input.md)、[watchdog](nanokvm-pro-watchdog.md)、[无线](nanokvm-pro-wireless.md) |
| NanoKVM Go | [启动](nanokvm-go-boot.md)、[启动故障恢复](nanokvm-go-recovery.md) |

另见根目录 [README](../../README.zh-CN.md) 与 [工具目录](../../tools/README.zh-CN.md)。
