# 可选 SDIO 的空闲管理

[English](../en/nanokvm-sdio-idle.md) | 简体中文

PCIe 的可选无线模块没有卡检测线。共享设备树使用 broken-cd，未安装模块时 Linux 会持续尝试枚举。onekvm-sdio-idle.timer 在启动 60 秒后检查一次：仅当 4320000.wifi-sd 属于 cvitek,cv181x-sdio、禁用 MMC/SD 且没有枚举卡时，才暂停该控制器。已存在的卡、其他板型和 Wi-Fi NFS 根不受处理。

这一策略不依赖无线网络是否已连接，也不等待 Wi-Fi 固件加载完成；SDIO 卡已经枚举就保留控制器。不会周期性解绑/重绑：当前厂商驱动的 remove 路径未完整回收 host 和映射，频繁重绑不适合作为退避机制。服务不常驻，不修改设备树、内核、SD0 或启动固件。

当前厂商驱动解绑任一控制器时还会移除共享的 `/proc/cvi/cvi_info` 诊断入口，直到下次启动；SD0 的块设备和 I/O 不受该入口影响。单次解绑保留的 host／寄存器映射不能计为内存节省，显式重试也不应循环调用。这些限制需要在驱动清理路径修复后再解除。

需要再次检测模块时运行 /usr/libexec/onekvm/onekvm-sdio-idle retry；等待最多 10 秒，检测到卡则保留，否则再次暂停。需要恢复持续探测时先 systemctl disable --now onekvm-sdio-idle.timer，再运行 /usr/libexec/onekvm/onekvm-sdio-idle resume。重新启用计时器可恢复下一次启动后的检查。手动安装模块通常需要断电；如果启动时无线接口尚未出现，恢复枚举后可能还需重启 onekvm.service 才能创建无线控制器。

测试需要覆盖已枚举但尚未联网的卡、没有卡、错误控制器和显式恢复；验证 SD0、网络配置和视频仍工作。sysfs 与运行目录可通过 ONEKVM_SDIO_SYSFS、ONEKVM_SDIO_STATE 指向临时目录，以验证策略且不操作硬件。
