# meta-sipeed

[English](README.md) | 简体中文

多款 Sipeed 机型共享的内容：AX620E 机型配置与内核源码 revision（`conf/machine/include/onekvm-ax620e.inc`）、AX620E 内核（`linux-ax620e`）、AX620E 媒体模块、EIP-130 固件、AIC8800 Wi-Fi、AX620E GStreamer 配置与运行时软件包（`recipes-core/packagegroups`）、AX620E NFS 根文件系统配置（`recipes-core/images`），以及供 NanoKVM Go 和 NanoKVM Pro 共用的 `recipes-bsp/u-boot` 下的 AX620E SoC U-Boot 补丁和 `recipes-bsp/atf` 下的 TF-A BL31 构建。各开发板的 U-Boot 配方与板级补丁放在各自板级层中；U-Boot 发布版及其树外构建与 PicoKVM 共享在 `meta-onekvm-bsp`。

每款 Sipeed 开发板在本目录下都有独立层：`meta-nanokvm`、`meta-nanokvm-pro` 和 `meta-nanokvm-go`。各 Sipeed 机型的 kas 文件会同时引入本层与对应板级层。仅单款开发板使用的内容放在其板级层；与其他厂商共享的内容保留在 `meta-onekvm-bsp`。

## 依赖

本层依赖 OE-Core、`meta-onekvm`、`meta-onekvm-bsp`、meta-networking 和 meta-rauc。经过测试的 revision 固定在仓库根目录的 `kas/base.yml` 中。

## 补丁与维护

请通过 Pull Request 向 <https://github.com/onekvm/onekvm-distro> 提交补丁。
