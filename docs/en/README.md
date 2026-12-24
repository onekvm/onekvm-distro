# Documentation

English | [简体中文](../zh/README.md)

Design notes, build workflows, signing policies, and machine bring-up references for `onekvm-distro`.

| Topic | Documents |
| --- | --- |
| Build and development | [Debug builds](debug-build.md), [component recipes](component-owned-oe-recipes.md), [patch ownership](oe-patch-ownership.md), [package architectures](package-architectures.md), [prebuilt Core](core-prebuilt.md), [Core PGO](core-pgo.md), [hardware optimization](hardware-optimization.md), [screen app build](screen-app-build.md) |
| Signing and updates | [Boot trust chain](boot-trust.md), [release verification algorithms](verification-policy.md), [install image signing](install-image-signing.md), [kernel module identity](kernel-module-identity.md), [optional kernel module persistence](kernel-module-persistence.md), [extension CI](extension-ci.md) |
| System services | [Diagnostics service](diagnostics.md), [network-online detection](network-online.md), [default NTP](ntp-defaults.md), [kTLS transmission](ktls-tx.md) |
| PicoKVM | [kTLS transmit and receive offload](picokvm-ktls.md) |
| NanoKVM | [Early boot](nanokvm-early-boot.md), [boot compression](nanokvm-boot-compression.md), [optional SDIO idle management](nanokvm-sdio-idle.md) |
| NanoKVM Pro | [A/B and Recovery](nanokvm-pro-ab-recovery.md), [SD image](nanokvm-pro-sd.md), [hardware crypto](nanokvm-pro-crypto.md), [local input](nanokvm-pro-input.md), [watchdog](nanokvm-pro-watchdog.md), [wireless](nanokvm-pro-wireless.md) |
| NanoKVM Go | [Boot](nanokvm-go-boot.md), [boot failure recovery](nanokvm-go-recovery.md) |

See also the root [README](../../README.md) and [tools](../../tools/README.md).
