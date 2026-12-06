# NanoKVM Pro SD 启动固件

[English](README.sd-firmware.md) | 简体中文

`make ONEKVM_MACHINE=onekvm-nanokvm-pro build firmware` 用于构建并打包 SD 启动固件；SD 镜像构建复用同一组配方。SPL 和 ATF 来自固定版本的 `ax620e_sdk` 源码；U-Boot 来自上游 v2026.10 并应用 OneKVM 板级补丁。

| 配方 | 位于机型 `DEPLOY_DIR_IMAGE` 下的产物 |
| --- | --- |
| `ax620e-spl` | `ax620e-spl/spl-rom-test.bin`、ELF/map、manifest |
| `ax620e-uboot` | `ax620e-uboot/u-boot.bin`、配置、ELF/map、manifest |
| `ax620e-atf` | `ax620e-atf/bl31.bin`、ELF、manifest |
| `onekvm-nanokvm-pro-sd-firmware` | `onekvm-pro-sd-firmware/{boot.bin,uboot.bin,atf.img,firmware.json}` |

打包配方在 OE 内调用 SDK 的 `boot/bl1/tools/package-sd-firmware.py`。脚本校验输入清单，将 ROM-SD SPL 与其 EIP 负载打包为两份 128 KiB 副本，压缩并打包 U-Boot/ATF，附加 U-Boot OKVM ABI 1 / EL2 标签，并校验签名与加载器边界。生成的清单会记录源码 revision、大小与哈希值。SD 镜像配方校验这些生成文件并将其复制到 FAT 分区。

`boot.bin` 通过全新的 50 MHz 枚举读取原厂 eMMC DDR 参数包并加载 SD 上的 ATF/U-Boot。该文件仅用于 SD FAT 分区，严禁作为 eMMC SPL 更新刷写。U-Boot 采用隔离的 OneKVM SD 配置，环境变量仅驻留内存。ATF 针对 SDK 的 AX620E/AX630C 平台编译，加载地址为 `0x40040000`，不含 OP-TEE；不会修改原厂 eMMC 中的 ATF。

本构建不以任何既有 SD 镜像、手工复制的固件、固定二进制包或用户下载服务器作为输入。负载、签名和镜像均留在 `.oe/` 目录下。未熔丝（unfused）开发启动链使用 SDK 开发签名密钥；这不代表支持厂商量产签名或已熔丝主板。

镜像生成阶段仅将这些固件包复制到 SD FAT 分区。在原厂硬件上启用自动 SD 启动优先仍属于安装器的独立、需经明确审查的主 eMMC SPL 操作。首次启动压缩载体分区或克隆槽位 B 时，绝不可删除这些启动固件文件。
