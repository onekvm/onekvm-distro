# meta-nanokvm-go

[English](README.md) | 简体中文

`onekvm-nanokvm-go`（Sipeed NanoKVM Go，AX620QF、AArch64、SD 卡与 Wi-Fi）的机型配置和板级软件包。AX620E 机型配置、Linux 6.18 内核及其他与 NanoKVM Pro 共享的内容位于 `meta-sipeed`；跨厂商共享策略保留在 `meta-onekvm-bsp`。

本层负责构建来自 `ax620e_sdk` 的 OneKVM SPL、BL31 和链式加载器，带 `recipes-bsp/u-boot/files` 中 Go 板级补丁的官方 U-Boot，按槽位区分的 FIT，只读 A/B 根文件系统，SD 卡镜像以及 RAUC 升级包。initramfs 会启动选定的 SD 槽位，或在 boot 分区指定时启动 Wi-Fi NFS 根文件系统。

```sh
make ONEKVM_MACHINE=onekvm-nanokvm-go build image sd    # SD 镜像与升级包
make ONEKVM_MACHINE=onekvm-nanokvm-go build image nfs   # NFS 根文件系统与槽位 FIT
```

硬件规格、启动链、内存与 SD 布局、更新机制与构建产物见 [NanoKVM Go 启动链与 A/B 布局](../../docs/zh/nanokvm-go-boot.md)；BootROM、USB 及 OneKVM Recovery 入口见 [NanoKVM Go 恢复指南](../../docs/zh/nanokvm-go-recovery.md)。
