# NanoKVM Go 启动故障恢复

[English](../en/nanokvm-go-recovery.md) | 简体中文

Go 的 chip_mode 为 0（SD / USB / UART 组合模式）。BootROM 先读 SD p1 的 `boot.bin`，
成功即启动，不开 USB；只有 SD 引导失败才依次开 UART 和 USB 下载窗口（`32c9:1000`），
没有握手就停住。公开 SDK 的 FDL2 没有写 SD 的路径，目前没有可用的 AXDL 刷机流程。

外壳针孔 BOOT 键不参与 BootROM 的选择。原厂系统由原厂 U-Boot 读这个键，改为载入 p1 的恢复
Linux；OneKVM 系统由槽 FIT 的 initramfs 读它，进入 [OneKVM Recovery](#onekvm-recovery)，
把整张卡导出为 USB 存储。SPL、U-Boot 或两个槽的启动文件都损坏时，唯一可用的入口是拆屏取出
SD 卡，用读卡器写入。启动链与 SD 布局见 [NanoKVM Go 启动链与 A/B 布局](nanokvm-go-boot.md)。

## BootROM 选择

依据原厂 Go 上只读导出的 BootROM（`0x01860000`）反汇编：

| 顺序 | 行为 |
| --- | --- |
| 1 | 读 `0x0239000C`（Go 为 0）；bit0 为 0 时走 SD 优先路径 |
| 2 | 从 SD 载入 `boot.bin`；成功则写 `0x02340204`=6（SD 通道）并跳入，不开 USB |
| 3 | SD 失败：UART0 / UART1 握手约 20 ms，再开 USB `32c9:1000` 等待 `<<<` 约 10 秒 |
| 4 | 仍无握手：按 bit3..1 试 eMMC（Go 板上无 eMMC），再开一轮 UART / USB，之后原地停住 |

下载窗口只在上电后的这几十秒内有效；之后 ROM 原地停住，ROM 代码不使用看门狗。
[NanoKVM-Go issue #28](https://github.com/sipeed/NanoKVM-Go/issues/28) 中 SD 读失败的设备进入此路径，
ROM 握手和 FDL1（含 DDR 初始化）成功，FDL2 无应答。

## 原厂启动链

| 阶段 | 读取位置与行为 |
| --- | --- |
| BootROM | p1 FAT32 的 `boot.bin`：两份 128 KiB ROM 封装，A64 入口热复位进 AArch32 SPL |
| SPL | 初始化 LPDDR4，读 FAT 的 `uboot.bin`，gzipd 解压后跳到 `0x44000400`；无 BL31，U-Boot 只有这一份 |
| U-Boot `sd_boot` | 常规读 p2 ext4 的 `/boot/kernel.img`、`dtb.img`、`configs`；按住 BOOT 或 p2 读取失败时追加 `boot_key=1`，改读 p1 FAT 的同名恢复文件。只用头中长度，不验签 |
| initramfs `/init` | 常规挂载 p2 后 `switch_root`；满足下表任一条件时把 p2 导出为 USB 存储 |

原厂常规镜像是写进 p2 的 raw ext4；原厂应用内升级在 SD 模式下也只把 kernel / DTB 复制到 p2 `/boot`。
两者都不更新 p1，现场设备的 p1 通常停在出厂版本。

## 原厂 USB 存储入口

原厂恢复 Linux 的 initramfs `msc()` 通过 configfs 建立 USB mass storage：

| 主机可见项 | 值 |
| --- | --- |
| USB ID 与字符串 | `359f:3305`，厂商 `sipeed`，产品与序列号 `nanokvm-go` |
| 磁盘型号 | `Linux File-Stor Gadget`：未设置 `inquiry_string`，使用 Linux 默认值 |
| 磁盘内容 | 仅 `/dev/mmcblk1p2`：无分区表的 ext4，容量即 p2；不含 p1 或整卡 |
| 串口 | UART3 上留有 RAM 中的 root shell，`show_iostat` 打印写入进度 |

写进这块盘的数据只落在 p2。进入条件：

| 触发 | 来源 |
| --- | --- |
| 按住 BOOT 上电，或 p2 kernel / DTB 读取失败 | U-Boot 追加 `boot_key=1`，启动 p1 恢复内核 |
| cmdline 含 `recovery=1` | initramfs |
| p2 存在 `/boot/rec` | 原厂应用写入 |
| p2 挂载失败，e2fsck 后仍失败 | initramfs |

这些入口都依赖卡上 p1 的原厂 SPL、U-Boot 和恢复内核。OneKVM 的 SD 镜像替换了 SPL 和 U-Boot，
`onekvm_go_boot` 只从 FAT 读槽 FIT，原厂的 BOOT 键路径、p2 ext4、恢复内核和刷机盘对它都不可达。

## OneKVM Recovery

槽 FIT 的 initramfs 运行与其他机型共用的 `onekvm-recovery` hook，不依赖 SPL / U-Boot 的恢复路径：

| 入口 | 条件 |
| --- | --- |
| BOOT 键 | 开机时按住（GPIO3_A2，低电平为按下），由 initramfs 读取 |
| 系统设置 | 高级设置 → 系统 → 调试与恢复工具 → Recovery，写入 `/boot/nextboot-mode.txt` 后重启 |
| 启动计数 | 每次启动在 `boot_retry_time.txt` 记一次，正常运行 2 分钟后清零；累计 10 次进入 Recovery。NFS 启动不计数 |

| 主机可见项 | 值 |
| --- | --- |
| USB | `3346:1009`，产品名 `OneKVM NanoKVM Recovery` |
| 磁盘 | 整张 SD 卡（`/dev/mmcblk1`），型号 `OneKVM SD Recovery`，可写 |
| 控制台 | USB ACM 与 UART3（115200）各一个；按任意键进入 shell，`reboot` 退出 |
| 小屏 | OneKVM Logo 和英文 Recovery 提示 |

`storage-layout.sh` 按设备树机型 `sipeed,nanokvm-go`、磁盘标识 `0x4f4b5647` 和固定的分区偏移识别 SD 卡，
写入的镜像先扩成 A/B 布局（含 p4）再进入。Recovery 期间 watchdog feeder 继续喂狗，并取消启动宽限期限。
Go 没有以太网，Recovery 提供 USB 存储和控制台。

向 Recovery 磁盘整卡写入 `onekvm-nanokvm-go-sd.img` 即恢复系统。该镜像止于 p2 中的根 A，不触及 userdata；
首次启动把分区表扩回 A/B 布局，在原位置保留或新建 p4，保留原有设置，再把根 A 复制到根 B。
插件按槽位和内核预先准备，只有系统更新会做这一步：整卡写入后，写入前另装的插件不会启用，
其程序和数据仍在 userdata 上；镜像自带的插件不受影响。

如需保留正在使用的槽和分区表，可在 UART3 控制台用 `onekvm-recovery-install-fwup FILE`
安装已签名的 Go `.img` 或 `.fwup`。镜像安装写入闲置槽的根文件系统和 FIT；SPL、BL31、U-Boot
和 userdata 保持原样。可在进入 Recovery 前把制品放到 `/mnt/storage/`，然后在 UART3 运行
`onekvm-recovery-prepare-data` 断开 USB 并挂载 userdata，用 `/run/onekvm-recovery-data/storage/`
下的文件作为输入。安装完成后重启试用新槽。

## U-Boot 提示符修复

OneKVM U-Boot 的 `bootdelay` 为 0，从上电起持续经 UART3 发送按键才能停在提示符。提示符下 watchdog
仍按 180 s 超时计时，先停掉它：

```text
wdt dev watchdog@4840000
wdt stop
```

之后可用 `fatload` / `fatwrite` 把卡上的副本写回 FAT 文件（如 `uboot.bin`、`boot-a.itb`、`boot-slot`），
或用 `loady` 经串口接收文件再写入，最后 `boot` 重新执行 `onekvm_go_boot`：

```text
fatload mmc 1:1 0x44400000 <副本>
fatwrite mmc 1:1 0x44400000 <目标文件> ${filesize}
boot
```

`0x44400000` 是槽 FIT 的载入窗口，提示符下可作暂存区。两个槽都无效时 U-Boot 打印
`no valid boot image on the SD card` 并停在提示符，watchdog 仍会复位。

SD 系统的 root 账户锁定。串口调试时可在提示符执行
`setenv bootargs 'systemd.debug_shell=ttyS3 systemd.mask=serial-getty@ttyS3.service'` 后 `boot`；
`onekvm_go_boot` 在其后追加槽参数，环境不会保存。

## 保留原厂首阶段

不便取卡的开发设备可保留原厂 SPL / U-Boot 写入 A/B 布局，每一步都能从原厂 U-Boot 串口恢复：

| 位置 | 操作 |
| --- | --- |
| p1 FAT | 不重新格式化；原厂 `boot.bin`、`uboot.bin`、恢复 `kernel.img` / `dtb.img` 不动，增加 `onekvm/chain/`（BL31、OneKVM U-Boot、`go_chain.bin`）、`boot-slot`、`boot-{a,b}.itb`；只放槽 A 的文件时另加 `onekvm/install-b` |
| 扇区 0 | 只改磁盘标识 `0x4f4b5647` 与 p2 / p3 表项（264192 / 526336，各 262144 扇区）；p1 表项与引导代码区不变 |
| p2 / p3 | 写入根 A / 根 B；只写根 A 时由 `onekvm/install-b` 让首次启动复制到根 B。原厂系统被覆盖，p4 由首次启动建立 |

| 开机方式 | 结果 |
| --- | --- |
| 无人值守 | p2 不再是 ext4，原厂 U-Boot 改走恢复路径（`boot_key=1`）：串口给出 root shell，USB 导出 p2，不写卡 |
| 从重启开始持续按键 | 停在原厂 U-Boot；p2 没有 `/boot/configs`，`maix_uboot_autoboot_key` 不会关闭打断 |
| 停住后[链式载入 OneKVM U-Boot](nanokvm-go-boot.md#从原厂-u-boot-链式载入) | 按 `boot-slot` 从 SD 槽启动；FAT 有 `onekvm/nfs-root` 时改为 NFS 启动 |
| OneKVM 系统卡死 | watchdog 复位后回到上两行 |

## 只能取卡的情况

- `boot.bin`、`atf.img` 或 `uboot.bin` 损坏：Recovery 不可达。ROM 只在 SD 引导失败时开 USB 下载，
  公开 FDL2 又不能写 SD；SPL 能被载入但运行失败时，watchdog 只能复位，不能换回文件。
- 两个槽的 FIT 都无法启动：U-Boot 停在提示符，没有串口时只能取卡。

## 依据

| 依据 | 说明 |
| --- | --- |
| `ax620e_sdk` `boot/uboot/u-boot-2020.04/cmd/axera/sd_boot/sd_boot.c` | 原厂 U-Boot：`check_and_config_upgrade()` 读按键；`load_nanokvm_go_boot_images()` 选择 p2 或 p1 |
| `ax620e_sdk` `boot/bl1/driver/gpio/gpio.h` | GPIO3 基址 `0x06001000`，`0x8c` 为 `EXT_PORTA` |
| `ax620e_sdk` `build/projects/AX620Q_emmc_arm32_k419_sipeed_nanoagent/initramfs/init` | 原厂 USB 存储条件 |
| `ax620e_sdk` `boot/atf/arm-trusted-firmware-2.7/plat/axera/ax620e/include/ax620e_def.h` | `IROM_BASE` `0x01860000`，64 KiB |
| [onekvm-recovery](https://github.com/onekvm/onekvm-recovery) `initramfs/20-recovery` | Recovery 入口、启动计数和 USB 描述符 |
| `meta-sipeed/meta-nanokvm-go/recipes-bsp/u-boot/files/` | OneKVM U-Boot 的槽选择、提示符与 watchdog 行为 |
