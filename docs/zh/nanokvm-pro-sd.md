# NanoKVM Pro SD 系统镜像

[English](../en/nanokvm-pro-sd.md) | 简体中文

NanoKVM Pro 的 SD 系统从卡上的 FAT 分区读取内核、DTB 和 initramfs，根为只读
A/B 槽，可写数据在共用的 userdata。布局解析、首启和 Recovery 与 eMMC 共用，见
[Pro 共用 A/B 与 Recovery](nanokvm-pro-ab-recovery.md)。

## SD 卡槽

| 项目 | 配置 |
| --- | --- |
| 控制器 | AX630C `0x104e0000` Cadence SDHCI，SPI IRQ 74，驱动内建（`CONFIG_MMC_SDHCI_CADENCE=y`） |
| 设备树别名 | eMMC、无线 SDIO、SD 卡槽固定为 `mmc0`、`mmc1`、`mmc2` |
| 总线 | 4 位，源时钟和最高卡时钟 200 MHz |
| 时序 | 3.3 V high-speed；1.8 V SDR12、SDR25、SDR50、DDR50、SDR104，按卡能力协商 |
| 插卡检测 | 轮询（`broken-cd`），与厂商 NanoKVM 一致；备选的 GPIO1_A11 是 Desk 版屏幕的 DC 线 |

无线 SDIO 不产生块设备，SD 的块设备编号不能从 host 编号推断。设备树显式配置
SD CLK/CMD/DAT0–3、供电和电压选择引脚；reset、时钟初始化和 PHY 各档延迟取自
厂商 NanoKVM BSP。

CMD11 设置 SDHCI 电压后，驱动等待外部开关稳定并检查 pad 的 VDET 状态，再切换
CMD/DAT 输入 pad；初始上电和失败恢复时复原 3.3 V pad，电压未就绪返回错误。

Axera SD 使用控制器硬件调谐，不走 eMMC 的 HRS06 软件扫描，不能照搬旧 SDK 或
通用 Cadence 的软件调谐路径。频率变化时重新锁定 PHY DLL。单次硬件扫描超时后，
先中止请求，再重锁 DLL、等待稳定并重试完整扫描，最多五次（内核补丁
`0007-mmc-axera-sd-tuning-retry.patch`）。只有控制器报告 tuned clock 才算成功；
全部失败仍向 MMC core 返回错误，不保留未调谐的 SDR104，也不能把命令／数据复位后的
残留状态当成扫描结果。SDR104 降到 100 MHz 会出现控制器中断超时，不是受支持的配置。
eMMC 和无线 SDIO 不走这条路径，无线 SDIO 限制为 50 MHz／3.3 V。

## 根文件系统与引导载荷

根镜像为 squashfs，zstd 级别 19、1 MiB 块（`onekvm-nanokvm-pro-emmc-image.bb` 的
`EXTRA_IMAGECMD:squashfs`）；格式由 `meta-onekvm/conf/distro/onekvm.conf` 的
`ONEKVM_ROOT_FSTYPE` 选择。每槽 128 MiB，根镜像超出即构建失败。内核、Recovery、
更新流程和安装器仍能读取 EROFS 根（参数见 `ONEKVM_EROFS_ARGS`），只为兼容旧槽；
回退到 EROFS 旧槽时按该槽自己启动脚本中的 `rootfstype` 挂载。

| 载荷 | 格式 | 加载地址 | 上限 |
| --- | --- | --- | --- |
| `Image-a/b` | gzip 压缩的 ARM64 legacy uImage，`bootm` 解压到 `0x41000000` | `0x43000000` | 压缩后 18 MiB，展开 32 MiB |
| `ax630c-a/b.dtb` | 内核 DTB 加入 NPU 节点和 lazy CMA 池后的启动 DTB | `0x47000000` | — |
| `initramfs-a/b.uimg` | zstd 19 压缩的 cpio，legacy ramdisk 头 | `0x49000000` | — |

上限用于避开 `0x44200000` 起的 OP-TEE，由 `onekvm-nanokvm-pro-sd-boot` 在构建时检查。
ramdisk 头的压缩字段仍写 gzip：U-Boot 不读该字段，Linux 自行识别 zstd，已发布的
安装器只接受这个值。

启动脚本在 `bootm` 前设置 `initrd_high=0xffffffffffffffff`，让 U-Boot 原地使用已加载的
ramdisk。原厂 U-Boot 把板上 1 GiB 内存报告为约 2 GiB，默认会把 initramfs 重定位到
真实 RAM 之外；Linux 把这段 initrd 加入 RAM，释放后在那里分配内核对象，这些地址与
低端采集池别名，采集写入后触发内核异常。只限制设备树内存范围不能阻止 initrd 重新
引入错误地址。

## 构建与产物

```sh
make ONEKVM_MACHINE=onekvm-nanokvm-pro build image sd
```

调试工作树和组件本地 mirror 见[调试构建](debug-build.md)。签名更新包的构建命令见
[Pro 共用 A/B 与 Recovery](nanokvm-pro-ab-recovery.md#构建与产物)。开发用 NFS 根用
`make ONEKVM_MACHINE=onekvm-nanokvm-pro build image nfs` 构建。

产物位于 Pro 构建目录的 `tmp/deploy/images/onekvm-nanokvm-pro/`：

| 文件 | 内容 |
| --- | --- |
| `onekvm-nanokvm-pro-sd.img` | 指向 `onekvm-nanokvm-pro-sd-<版本>-r<修订>.img`（来自 `ONEKVM_BUILD_ID`，去掉机型名）；紧凑 MBR 载体，末尾带 512 字节 trailer |
| `.img.sha256`、`.img.manifest` | 整文件校验和（含 trailer）；构建 ID、布局、输入哈希和三份引导固件的 SHA-256 |
| `onekvm-nanokvm-pro-sd-image-*.rootfs.squashfs` | 单独的只读根 |
| `onekvm-nanokvm-pro-sd-bundle-*.fwup` | 签名 A/B 更新包，含根镜像及配套内核、DTB、initramfs |

trailer 位于分区载荷之后，不改变 MBR 分区起点和大小；刷机程序先校验其中的
profile、介质类型和 SHA-256 再写卡。格式见
[Pro 共用 A/B 与 Recovery](nanokvm-pro-ab-recovery.md#构建与产物)。

## 分区布局

下载镜像是紧凑载体：只有按引导文件加余量生成的 boot FAT 和一份根镜像 A。首次启动
把 rootfs、引导文件和 `firstboot.txt` 备份到 RAM 并校验，再建立 128 MiB boot FAT、
四个分区和 A/B 槽。镜像中的分区大小不代表安装后的容量。

512 字节扇区，MBR disk ID `4f4b5650`，安装后布局：

| 分区 | 起始扇区 | 内容 |
| --- | ---: | --- |
| 1 | 2048 | 128 MiB FAT16：A/B 内核、DTB、initramfs、启动脚本、SD 引导固件与 `recovery.zip` |
| 2 | 264192 | 128 MiB 只读 rootfs A |
| 3 | 526336 | 128 MiB 只读 rootfs B |
| 4 | 788480 | userdata，扩到卡尾；新卡用 f2fs，已有 ext4/f2fs 保留 |

根使用 `root=PARTUUID=4f4b5650-02` 或 `-03`，不依赖 `/dev/mmcblkN` 枚举顺序。
初始化检查启动介质、槽位和精确几何，拒绝未知布局；已有布局不因 rootfs A 损坏而
无法进入 Recovery。userdata 的 `upper/work` 由 A/B 共用，`/data` 位于 upper 内，
`/mnt/storage` 绑定 userdata 的 storage 目录，与 Cube 相同。

RAUC compatible 为 `OneKVM NanoKVM Pro`，SD 与 eMMC 共用根镜像和更新流程。槽位别名
`/dev/onekvm-rootfs-a`、`-b` 只从本次启动的 root 参数解析，同时插着另一种介质也不会
选错盘。更新先把非活动槽标为 bad，写入根镜像和配套引导载荷，再激活；激活只把对应槽的
脚本复制为 FAT 上的 `boot.scr`，不写 U-Boot 环境。健康检查核对 boot、rootfs、modules
的构建 ID 后 mark-good；失败时把当前槽标为 bad、切到另一槽并重启。内核内建
device-mapper 和 dm-verity，用于挂载 verity 格式的 bundle。

原厂 U-Boot 没有 SD 自动扫描和启动尝试计数：A/B 更新和手动回退可用，但没有上电
自动进入 SD，也没有内核启动失败后的自动回退。

## 升级兼容

A/B 共用的可写层可能遮盖新根中的 Core、CLI、网页入口和视频后端。initramfs 在挂载
overlayfs 前（`onekvm-image-overlay`）按目标镜像的软件包文件清单，移除 `/usr` 下
镜像自带文件在 upper 中的旧副本，并清除所属目录的 overlay opaque 属性；不递归删除
意外的目录内容。`/etc` 只移除能证明未改动、且属于目标镜像软件包的副本：槽 opkg 数据库
记录的 conffile 内容仍等于记录的 md5；其他列出的文件自该包安装后 inode 未变（ctime 不晚于
`Installed-Time`）；列出的符号链接目标相同；该包维护脚本以 `$D/etc/…` 点名、不晚于安装后
10 分钟且不晚于 opkg 最后一次写该数据库时出现的 whiteout，或目标也被脚本点名的链接（不含指向 `/dev/null` 的屏蔽）；与目标镜像
同一路径的软件包文件完全相同的副本。systemctl 生成的启用和屏蔽链接、未列出的文件、镜像外
软件包也列出的路径都保留。`/data`、`/usr/local` 和镜像软件包未列出的本地文件保持不变。
目标槽的 opkg baseline 可能来自更早一次启动，不能用它判断共享文件属于哪个镜像。
模块树按 kernel magic 单独隔离。

upper 中的镜像标记只在清理成功后更新；同镜像正常重启保留独立安装的应用更新。
Pro 的 RAUC 安装钩子另写目标构建 ID 的 `.image-refresh-pending`，同版本重装和复用
旧槽时也执行清理；kernel magic 变化可识别仍在用旧 initramfs 的升级起点。

经扩展宿主安装的内核补充包，维护脚本保持 `meta-onekvm-bsp` 生成的标准形式
（`$D` 为空时执行单条 `depmod -a`）：扩展宿主只接受白名单内的脚本，早期宿主只接受这一
种，否则在 RAUC 写入前的预检阶段拒绝。目标 kernel magic、模块 vermagic 和签名仍照常
校验。AES 已内置于 Pro 内核，根镜像 baseline 仍包含能力包
`onekvm-kernel-module-crypto-aes`，旧宿主据此不再要求上传不含 `.ko` 的 AES 包。

## 启动方式

SD 的 FAT 携带源码构建的 `boot.bin`（ROM-SD 入口 SPL）、`uboot.bin`（OneKVM SD
U-Boot）和 `atf.img`（SD ATF），以及两槽（紧凑载体只有 A 槽，首启补齐 B 槽）的内核、
DTB、initramfs、`boot-a/b.cmd`、`boot-a/b.scr` 和构建号。`boot.scr` 是当前首选槽脚本的副本。

| 启动链 | 行为 |
| --- | --- |
| eMMC 主 SPL 已换成 SD 优先 SPL | SD 上 `uboot.bin`、`atf.img` 校验通过时进入 SD ATF 和 SD U-Boot（EL2），执行 `onekvm_sd_boot` |
| ROM 从 SD 启动 | `boot.bin` 从 eMMC 读取原厂 DDR 参数，再加载 SD ATF 和 SD U-Boot |
| 原厂 eMMC SPL 与原厂 U-Boot | 不扫描 SD；需在串口手动加载 `boot.scr` |

原厂 eMMC SPL 不会自动进入 SD 启动链，自动 SD 优先需要安装器单独确认后更新主 SPL。
厂商的 `sd_update`／`axera_boot` 命令不等同于通用的 `boot.scr` 扫描，不能宣称插卡即
自动启动。

原厂 U-Boot 使用简单解析器，不支持 `if/then/fi`，每条命令最多 16 个参数（含命令名）。
因此启动脚本逐行书写，只用 `mmc`、`fatload`、`setenv`、`bootm`；构建时检查命令和每行
参数数，确保 `rauc.slot` 与 `onekvm.build-id` 完整传入内核。选择槽位只写 SD FAT。

在原厂 U-Boot 的串口中临时引导 SD：

```text
mmc list
mmc dev 1
mmc rescan
fatload mmc 1:1 0x48000000 boot.scr
source 0x48000000
```

原厂 U-Boot 中 eMMC 是 `mmc 0`，SD 卡槽 `mmc@104E0000` 是 `mmc 1`。其他 U-Boot
编号不同时，需同步修改 `onekvm-nanokvm-pro-sd-boot` 生成的 `mmc dev` 和 `fatload`
设备号再重建。这些都是临时 RAM 参数，不执行 `saveenv`。

从运行中的 SD 系统重新测试启动时，先 `sync`、卸载 `/boot` 再关机，串口确认关机完成后
才断电，避免 FAT 未卸载就掉电。SD ATF 不实现 PSCI `SYSTEM_OFF`，内核卸载文件系统后
安全 halt，不会切断板卡供电。

写卡前确认目标设备。镜像只用于 SD，不得套用 eMMC 用户区或 boot0 的偏移布局。

## SD 优先 SPL 与独立 SD U-Boot

| 配方 | 来源 | 输出 |
| --- | --- | --- |
| `ax620e-spl` | `onekvm/ax620e_sdk` 的 `boot/bl1` | baseline、sd-first、rom-test 三种未签名 SPL，含 ELF/map 和 manifest |
| `ax620e-atf` | 同一 SDK 的 ATF 2.7 | SD BL31（`0x40040000`，不含 OP-TEE） |
| `ax620e-uboot` | 主线 U-Boot（tag 见 `onekvm-u-boot-upstream.inc`）加 NanoKVM Pro 板级补丁 | 独立的 SD U-Boot |
| `onekvm-nanokvm-pro-sd-firmware` | 上述输出 | 签名打包的 `boot.bin`、`uboot.bin`、`atf.img` 和 `firmware.json` |

`make ONEKVM_MACHINE=onekvm-nanokvm-pro build firmware` 单独构建这套固件；SD 镜像
通过 `onekvm-nanokvm-pro-sd-firmware:do_deploy` 依赖同样的配方。镜像配方核对
`firmware.json` 中的哈希和大小、签名头、载荷边界及 U-Boot 的 OneKVM EL2 标记，任一
失败即停止；manifest 记录 `bootloader_firmware=sd-spl-atf-uboot` 与三份固件的
SHA-256。紧凑载体只省去 B 槽的重复载荷，首启扩容保留这些文件。来源与复现见
[`README.sd-firmware.md`](../../meta-sipeed/meta-nanokvm-pro/recipes-bsp/ax620e-boot/files/README.sd-firmware.zh-CN.md)，
完整格式见 SDK 的
[`boot/bl1/README.sd-first.md`](https://github.com/onekvm/ax620e_sdk/blob/main/boot/bl1/README.sd-first.md)。
`ax620e-spl` 的显式 `do_test_package` 任务只供使用指定 ATF 文件和哈希的实验，
不是镜像依赖。

普通 eMMC 启动（UDA 及三种 boot partition 模式）先运行原有 DDR 初始化，保留物理
eMMC 类型，再检查 SD 上的 `uboot.bin` 与 `atf.img`。两者通过完整读取、头部／载荷
校验和、压缩输入及输出边界检查后，由 SD ATF 启动 SD U-Boot。缺失或不合法的固件在
交接前回到原厂 eMMC 路径；探测截止时间 1500 ms，失败时停止 SD/gzip DMA，并恢复
MMC 软件状态、SD 时钟和引脚。显式下载、恢复、内核失败请求和原生 ROM-SD 路径不被
拦截。进入 SD ATF 后，U-Boot 或内核失败不再回落。

`boot.bin` 由 rom-test 构建打包，只放进 SD FAT，**不可写入 eMMC**。它要求从 ROM-SD
入口进入，以 50 MHz 重新枚举 eMMC 并读取原厂 DDR 参数，读取失败立即停止，不沿用上次
启动的 RAM；它还先丢弃 ROM-SD 已配置的 SD CMD 复用，验证选择器能自行建立 SD 引脚
路由。这些行为不在 eMMC 用的 SD 优先 SPL 中。

只有头部带 `OKVM`、ABI 1 和 EL2 请求位的 OneKVM SD U-Boot 以 EL2 进入；普通厂商 SD
包和原厂 eMMC 保持 EL1。该标记是选择约定，不是密码学身份认证。OneKVM U-Boot 按实际
1 GiB RAM 配置，没有持久环境，不读取厂商 A/B 记录和内核参数。从 SD 优先 SPL 进入时
`bootcmd` 为 `onekvm_sd_boot`：检查 SD，加载最多 64 KiB 的 legacy `boot.scr`，拒绝
截断载荷后执行。从原厂 eMMC SPL 进入时 `is_sd_boot` 为空，改为 `onekvm_emmc_boot`，
对 mmc 0 做同样检查并从 FAT 第一分区读取 `boot.scr`。两种路径都原地使用 initramfs，
都不读写原厂环境。

SPL 每个 128 KiB 签名包中，EIP 固件从 `0xcc00` 开始，扣除 1 KiB 头部，代码只能占
`0xc800`（50 KiB）。OE 使用 LTO 和 section GC，在链接后和签名打包时都检查该边界；
不能按 128 KiB 代码空间打包。

SPL 的 MMIO 读写必须同时约束普通内存：写寄存器前、读寄存器后使用带 `memory`
clobber 的 `dmb sy`。只有 `volatile` 时，LTO 会删除 DMA 校验描述符的初始化，硬件
随后把旧栈内容当成地址和指令，导致芯片元数据损坏、DDR 训练超时和暖重启失败。
这类问题不能靠改 DDR 型号、频率或参数规避；修改后检查链接后的描述符写入，并实测
冷启动和暖重启。

更新 eMMC 主 SPL 前必须准备 ROM 下载恢复手段：SPL 早期失败时，U-Boot 和 NFS 恢复
都不可用。

## KVM 虚拟化

AX630C 的 Cortex-A53 实现了 EL2：两个 CPU 的 `ID_AA64PFR0_EL1` 为 `0x2222`，EL2
字段 `[11:8]` 为 `2`，支持 AArch64 和 AArch32。不能用用户态 MRS 模拟值判断：Linux
`cpufeature.c` 把 EL2/EL3 字段标为 `FTR_HIDDEN`。

Pro 板级 defconfig 启用 `CONFIG_VIRTUALIZATION=y` 和 `CONFIG_KVM=y`。KVM 的虚拟 GIC
代码需要 GICv3/ITS 链接依赖，因此 ARM64 的 AXERA 裁剪在开启 KVM 时保留
`ARM_GIC_V3`，并默认启用 `ARM_GIC_V3_ITS`；物理中断控制器仍按设备树绑定 GIC-400。
这些无 prompt 的内部符号只写在 defconfig 里不保证生效，须检查最终 `.config` 并完成链接。

GIC-400 的 GICC 区域覆盖 `0x01852000` 起的 8 KiB，包含 `GICC_DIR`（偏移 `0x1000`），
宿主才能启用 split EOI/Deactivate。GICH/GICV 分别位于 `0x01854000`／`0x01856000`。
VGIC maintenance 中断为 INTID 25，即设备树 `GIC_PPI 9`、双核 mask、高电平触发。
缺少这些描述时，只开内核 KVM 配置不能使用 VGIC。

原厂启动链两处降到 EL1：SPL 把 ATF 的 BL33 SPSR 设为 EL1h；U-Boot 的
`CONFIG_ARMV8_SWITCH_TO_EL1` 在启动 AArch64 内核时再切到 EL1。ATF 本身支持 BL33 EL2
交接，并经 PSCI 把次级 CPU 启动到同一级别，无需更换 ATF 或 OP-TEE。EL2 交接只用于
OneKVM 自有的 SD 启动链（OneKVM U-Boot 禁止 `CONFIG_ARMV8_SWITCH_TO_EL1`）；原厂系统
保持 EL1。

## 机身小屏启动画面与安装提示

OneKVM U-Boot 在 Desk 版的 JD9853 SPI 小屏上显示 OneKVM 启动图，不依赖 HDMI/MIPI
显示栈，也不读写原厂 eMMC 环境；原厂 U-Boot 的画面保持厂商行为。进入 initramfs 后
继续显示启动图，安装和扩容时显示阶段进度。素材由 onekvm-nanokvm-pro-machine 仓库的
`boot-splash/` 生成；U-Boot 使用旋转后的 RGB565 RLE 素材，不引入字体或图片解码器。

安装检查中止时，若能写启动分区，就在 `onekvm-boot-error` 中按 `try-1.zip`、
`try-2.zip` 递增保存压缩包，包内分开保存原因、启动参数、分区、挂载和内核日志。压缩
失败时改为同名文件夹，不同时保留两份。小屏提示该文件夹；写不进去时提示查看串口。

安装器选定的语言与时区写入 `firstboot.txt` 的 `set system language` 和
`set system time-zone`，时区默认 UTC。initramfs 只把规范的语言语句当作数据读取，
显示简体中文、繁体中文或英文提示，不执行配置文件。首次启动的 CLI 导入器负责持久化
语言、时区、账户和网络配置。

## 视频与音频

HDMI 音频经 LT6911 I²S、AX630C 外设 DMA 和 ALSA 声卡 `OneKVMHDMI` 采集，支持
48 kHz、S16_LE、双声道。内核配置须为 `CONFIG_AXERA_DMAPER=y`、
`CONFIG_SND_SOC_AX630C_HDMI=y`，编译前检查，防止源码缺少实现时 Kconfig 静默丢弃未知
项；对应设备树节点也必须启用。设备上以 `/sys/class/sound/card*/id` 出现
`OneKVMHDMI` 和实际采集为准。USB 声卡是另一个输入，USB 采集可用不能证明 HDMI 音频
驱动已安装。

LT6911 桥片管理、CSI-2、VIN、VC8000E、TDP 和 Hantro 均以模块交付。CSI-2、VIN、
VC8000E 和 TDP 由 `onekvm-ax620e-media-modules` 从 osdrv-ax620e 树外构建，沿用原
`kernel-module-*` 包名（`RPROVIDES`）并自动加载；Pro 内核关闭树内同名驱动（编译前
检查），只开 `VIDEO_AX620E_EXTERNAL_MEDIA` 提供它们依赖的 V4L2／videobuf2 模块。

启动 DTB 先由 NPU 模块提供的 `onekvm-ax630c-npu-dtb.py` 加入 NPU 节点，再由
`ax620e-media-dtb.py --lazy-pool-mib` 把 VIN 和 VENC 各 96 MiB 的 no-map 预留区换成
一个共享 CMA 池，大小为 `ONEKVM_LAZY_CMA_POOL_MIB`（机型配置默认 96）。采集与编码
缓冲由 `onekvm-lazy-cma` 按需分配：Pro 机型配置的 `ONEKVM_LAZY_CMA_OPTIONS` 设 `normal_request_max_mb=16`，
不超过 16 MiB 的请求先用普通内存，大块用该池；关流后保留的块（`retain_max_mb=192`）
在内存紧张时归还 Linux。默认 100 MiB CMA 与 8 MiB VCMD 命令区不变。

驱动模块必须匹配目标镜像的 kernel release 和 magic，不能拿另一构建的模块替换；同一
内核 ABI 下的驱动更新可以单独交付模块。详见
[视频驱动模块](https://github.com/onekvm/onekvm-video-ax630c/blob/master/docs/zh/video-driver-modules.md)。

## 编译与内核配置

用户态编译策略见[硬件优化](hardware-optimization.md)，机型设置在
`meta-sipeed/conf/machine/include/onekvm-ax620e.inc`：

- C/C++ 使用 OE 的 `cortexa53` tune（`-mcpu=cortex-a53+crc`），保留 `-O2`、强栈保护、
  FORTIFY、格式串检查和链接加固。
- Cortex-A53 r0p4 需要 843419 勘误规避。GCC 的 CPU 选项不会把该开关传给链接器，目标
  用户态链接（含 Rust 的 OE 链接包装器）统一显式加入 `-Wl,--fix-cortex-a53-843419`；
  不能凭 `-Q --help=target` 的显示判断修复已生效。内核保留
  `CONFIG_ARM64_ERRATUM_843419=y`。
- AX630C 只报告 FP、ASIMD 和 CRC32，没有 AES/SHA 扩展。LLVM 的 `cortex-a53` 预设会
  启用可选加密指令，因此 Rust 同时传入 `-C target-cpu=cortex-a53` 和
  `-C target-feature=-aes,-sha2`。支持运行时检测的加密库保留各自的指令分派。
- 内核单独使用 `TARGET_CC_KERNEL_ARCH=-mtune=cortex-a53`，保留 ARM64 的
  `-mgeneral-regs-only` 和 `-O2`，只调整指令调度。AIC8800 等外部模块显式使用 OE 的
  `KERNEL_CC`／`KERNEL_LD`，须与内核配置一起重建。

内核在板级 defconfig 之上合并 `ax630c-nanokvm-pro-trim.cfg`，`linux-ax620e_6.18.bb`
在编译前检查关键选项：

- 关闭 `RANDOMIZE_BASE`。Linux 6.18 会因本平台 KASLR 强制开启 KPTI；Cortex-A53 在
  Meltdown 安全名单中，关闭 KASLR 后由内核按 CPU 能力决定是否使用 KPTI，不使用
  `mitigations=off`。内核地址布局不再随机化；用户态 ASLR、强栈保护、FORTIFY、严格
  kernel/module W^X 保留。
- `NR_CPUS=2`；关闭 VT、PCI、非本机 UART 变体、蓝牙 RFCOMM/BNEP/HIDP、ALSA 旧接口和
  proc 调试输出、I2C mux、SPI memory，以及 gzip、zstd 以外的 initramfs 解压器。关闭
  无关网卡厂商菜单只防止以后误启驱动，菜单本身不含驱动代码。
- PC 侧 USB 的双角色与内建 Gadget 保留；USB 主机磁盘的 SCSI、`sd_mod` 和
  `usb_storage` 为随镜像提供的模块。NFS v3/TCP、SquashFS/EROFS/overlay、ext4/f2fs、
  dm-verity、KVM 与 VPN/容器/防火墙相关功能保留，不能因设备没有扩展插槽就删除。

## SSH 与串口登录

串口登录拒绝空密码，包括 root；可先在网页终端执行 `passwd` 设置系统密码，网页账户
密码与系统密码独立。Dropbear 使用 `-s`，只接受公钥认证。userdata 中已有的
`/etc/default/dropbear` 会覆盖镜像默认值，升级时先确认公钥认证可用，再加入 `-s` 并
去掉允许空密码的 `-B`。SSH 客户端即使指定 `PreferredAuthentications=publickey` 也会
先尝试 `none`；验证时确认日志显示 `using "publickey"`，并单独验证无凭据连接失败。

## 屏幕与预装插件

Desk 版的屏幕由 `onekvm-device-screen-display` 独占 `/dev/fb0`，同时提供 D-Bus 设置
接口和网页。旧的 `onekvm-extension-screen-display` 也直接绘制 framebuffer，不能与它
同时运行；该包在 Pro 上声明替换并冲突旧扩展，SD／eMMC 根镜像不再安装旧扩展，原屏幕
配置目录保留。

Pro 默认包组预装 HDMI 回环插件（`nanokvm-pro-hdmi-loopout`），源码和 OE 配方归
[onekvm-extension-hdmi-loopout](https://github.com/onekvm/onekvm-extension-hdmi-loopout)，
版本由 `kas/components.lock` 固定。

## 存储类型显示

Core 根据 `/proc/self/mountinfo` 中 `/` 的设备号解析对应 sysfs 块设备的
`device/type`；overlay 根使用 `/mnt/.rofs`。只有 `SD` 和 `MMC` 分别报告 `SD Card`
与 `eMMC`；NFS、缺失设备和无法解析的根返回空字符串，网页和屏幕隐藏类型。插入其他
存储卡不改变 rootfs 的类型，屏幕端不扫描全部 MMC 设备，也不把文件系统名称当作介质
类型。

系统页的整卡容量来自 rootfs 所在块设备的 sysfs 扇区数，文件系统可用空间单独通过
statvfs 统计。分区挂载按 mountinfo 的设备号关联，`/dev/root` 别名也能正确显示；
绑定挂载不覆盖根挂载的角色。板级 compatible `sipeed,nanokvm-pro` 对应 1 GiB
LPDDR4X，不能据 AX630C SoC 名称推断所有板卡的内存规格。

## 诊断数据

诊断服务的通用流程见[独立诊断服务](diagnostics.md)。采集脚本
`/usr/libexec/onekvm/collect-diagnostics` 与其他机型共用，按设备树
`sipeed,nanokvm-pro` 另外采集：LT6911 的只读 proc 接口、framebuffer／背光参数、
温度、CPU 调频、Wi-Fi／蓝牙及屏幕服务日志。基础信息包括 Core D-Bus 状态（含内存
类型和整盘容量）、MMC 介质标识、分区与挂载、当前槽、RAUC 状态、包版本、网络和
系统日志。

Core 状态中的音频和虚拟介质字段来自配置，USB 的实际情况看
`hardware/usb-gadget.txt`：UDC 的 `state`／`current_speed`，configfs 中 gadget 的
设备描述符、配置属性、已链接功能，以及每个功能（含未链接的）的关键属性，例如 HID
的 subclass／protocol／`no_out_endpoint`／报告描述符字节数、UAC 声道、虚拟介质是否
有介质（不含文件名）。`commands/usb-config.txt`、`commands/audio-config.txt` 是对应
设置，`logs/usb-link.txt` 是本次启动 Core 记录的 USB 链路变化。

采集不扫描 I2C、不写桥片或屏幕、不抓取 framebuffer；外部命令设有超时，缺失接口在包内
记录。压缩包及工作目录使用私有权限，sysfs 链接按实际内容采集。

## 软件源

`ONEKVM_RELEASE_CHANNEL` 选择软件源路径，统一托管在 `pkg.onekvm.org`
（`meta-onekvm/conf/distro/include/onekvm-package-feeds.inc`）：`preview`（默认）使用
`preview/${DISTRO_VERSION}`，`stable` 使用 `${DISTRO_VERSION}`；通用包按架构放在
`packages/all` 与 `packages/aarch64_cortex-a53/{main,extensions}`（Pro 与 Go 共用），
机型专属包放在 `targets/nanokvm-pro`；均使用未压缩 `Packages` 与分离签名。
