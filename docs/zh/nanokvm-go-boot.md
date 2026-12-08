# NanoKVM Go 启动链与 A/B 布局

[English](../en/nanokvm-go-boot.md) | 简体中文

NanoKVM Go（machine `onekvm-nanokvm-go`）使用 AX620QF，运行 AArch64 Linux 6.18。
设备从 SD 卡启动：OneKVM SPL、BL31 和官方 U-Boot 按槽载入 FIT，根文件系统是只读
SquashFS A/B 槽，系统经 RAUC 更新包更新。视频经 USB-C DP Alt Mode 输入，网络只有 Wi-Fi。
故障恢复见 [NanoKVM Go 启动故障恢复](nanokvm-go-recovery.md)。

## 硬件

| 项目 | 硬件事实 | 系统实现 |
| --- | --- | --- |
| CPU | AX620QF，双核 Cortex-A53；原厂固件运行 AArch32，SoC 支持 AArch64 | AArch64；tune、Rust 与链接参数来自共享的 `meta-sipeed/conf/machine/include/onekvm-ax620e.inc`；BL31 经 PSCI 启动第二核 |
| 内存 | 256 MiB LPDDR4，`0x40000000` 起 | 见[内存布局](#内存布局) |
| SD | `/dev/mmcblk1` | 见 [SD A/B 布局](#sd-ab-布局) |
| 串口 | UART3 `0x06080000`，`ttyS3`，115200 | SPL、BL31、U-Boot、Linux 全程使用 UART3 |
| 网络 | AIC8800D80 SDIO Wi-Fi，无以太网；SDIO reset 为 GPIO1_A28 | 共享 AIC8800 驱动与固件；`machine.json` 声明无以太网 |
| 蓝牙 | AIC8800 SDIO BT | 内核 Bluetooth 模块与 BlueZ；`AutoEnable=false`，Core 只在首次配网时开启 |
| DP 桥片 | LT7911EXC，接主 USB-C 的 DP Alt Mode，同时处理 USB-PD；I²C0 `0x41`，IRQ GPIO1_A0，reset GPIO1_A1 | `lt7911_manage` 驱动，探测时校验芯片 ID，接口在 `/proc/lt7911_info`；见 [EDID](#edid) |
| USB | DWC3 OTG，默认 device 角色 | configfs gadget，VID:PID `359f:3305` |
| 小屏 | SPI2 ST7789P3，240×284 RGB565；CS GPIO1_A27，DC GPIO1_A19，reset GPIO0_A31 | `fb_st7789p3`；U-Boot 先画 logo，Linux 保留画面 |
| 背光 | UART1_TXD 引脚复用为 PWM06 | AX620E PWM 驱动，PWM1 channel 2 |
| 触摸 | Hynitron，I²C1 `0x15`，IRQ GPIO0_A2，reset GPIO0_A4 | `hynitron-cst816x`；x 0–239，y 0–295，Y 反向 |
| 加速度计 | 原厂 DT 声明 SC7A20（I²C0 `0x19`），实机未贴片 | DT 保留节点但禁用；驱动仍编为模块，镜像不安装也不自动加载 |
| DP 音频 | I²S slave | Go 的 PAD0 路由为 `0x320` |
| 内部播放 | 内部 codec 与 I²S master | `ax620e-codec` + DesignWare I²S，48 kHz 立体声 |

原厂媒体栈依赖 32 位 glibc 的 `libax_*.so`，不能载入 musl 系统。OneKVM 使用开放的
VIN / VCMD / TDP 驱动（`onekvm-ax620e-media-modules`）。

## 启动链

```text
BootROM → boot.bin（OneKVM SPL，AArch64 EL3）
        → atf.img（BL31，EL3，无 OP-TEE）
        → uboot.bin（官方 U-Boot，EL1）
        → boot-a.itb / boot-b.itb → bootm → Linux + 内置 initramfs
        → SD 根槽，或 Wi-Fi + NFS 根
```

| FAT 文件 | 配方 | 源码 |
| --- | --- | --- |
| `boot.bin` | `onekvm-go-spl` 编译，`onekvm-nanokvm-go-firmware` 签名封装 | `ax620e_sdk` 分支 `go/vendor-uboot` 的 `boot/bl1` |
| `atf.img` | `onekvm-go-atf`，共用 `meta-sipeed/recipes-bsp/atf/onekvm-ax620e-atf.inc` | 同一 SDK 的 TF-A 2.7，`PLAT=ax620e` |
| `uboot.bin` | `onekvm-go-uboot` | 官方 U-Boot 发布版，加 `meta-sipeed/recipes-bsp/u-boot/files/` 的 AX620E SoC 补丁和 `meta-sipeed/meta-nanokvm-go/recipes-bsp/u-boot/files/` 的板级补丁，`nanokvm_go_defconfig` |
| `boot-{a,b}.itb` | `onekvm-nanokvm-go-boot-image` | `linux-ax620e`（`ax620q_nanokvm_go_defconfig` + `ax620q-nanokvm-go-trim.cfg`） |

固定版本所在位置：

| 输入 | 变量 |
| --- | --- |
| [ax620e_sdk](https://github.com/onekvm/ax620e_sdk) | `meta-sipeed/meta-nanokvm-go/recipes-bsp/firmware/go-sdk.inc` 的 `SRCREV` |
| [onekvm-nanokvm-go-machine](https://github.com/onekvm/onekvm-nanokvm-go-machine)（`/init`、机型文件） | `meta-sipeed/meta-nanokvm-go/recipes-onekvm/onekvm-machine-nanokvm-go/go-source.inc` 的 `SRCREV` |
| 官方 U-Boot | `meta-onekvm-bsp/recipes-bsp/u-boot/onekvm-u-boot-upstream.inc` 的 tag 与 `SRCREV` |
| [Linux 6.18 LTS](https://www.kernel.org/) | `meta-onekvm-bsp/recipes-kernel/linux/linux-onekvm-lts.inc` 的 `LINUX_VERSION` 和 `SRC_URI[sha256sum]`，以及 `linux-ax620e` 的补丁 |

固件、FIT 和 SD 镜像的组合脚本（`package-firmware.py`、`package-fit.py`、`build-sd.py`）
直接从构建容器的 `/sources/onekvm-nanokvm-go-machine/` 调用，配方用
`do_compile[file-checksums]` 跟踪其内容，不经 `go-source.inc` 的固定版本。
本项目可维护的非内核源码直接改 SDK 或 machine 仓库；U-Boot 保持官方源码，Go 的改动以补丁放在板级层。

### SPL

`onekvm-go-spl` 用 SDK 的 `boot/bl1/sd/nanokvm-go-config.mak` 编译：`ARCH=arm64`、
`SUPPORT_ATF=TRUE`、无 OP-TEE、`SUPPPORT_GZIPD=FALSE`。SPL 初始化 LPDDR4，输出到 UART3，
进入 C main 后设置 180 s 硬件 watchdog，再从 FAT 读 `atf.img` 和 `uboot.bin`。

- `boot.bin` 为 256 KiB 的 ROM 封装：两份 128 KiB 包，各含 1 KiB 头和 SPL，入口
  `0x03000400`。EIP 固件位于每包偏移 `0xcc00`，SPL 因此最多 50 KiB；配方另检查
  `_bss_end` 和 `stack_top` 不超过 OCM 窗口 `0x03020000`。封装用 SDK 的
  `build/tools/imgsign/spl_AX620E_sign.py` 和 `tools/imgsign` 中的密钥，不能把 raw SPL 改名为 `boot.bin`。
- `uboot.bin` 和 `atf.img` 是未压缩 payload 加 1 KiB Axera 签名头。SDK SPL 的解压暂存区
  `IMAGE_COMPRESSED_PADDR=0x58000000` 超出 256 MiB DRAM；恢复压缩须同时修正暂存地址和长度边界。
- 同一配方另编 `spl-ramtest.bin`（`AX_SPL_GO_RAM_TEST`）：跳过 DDR 初始化，只供从原厂
  U-Boot 在内存中运行调试，不打包进 `boot.bin`。

### BL31

`onekvm-go-atf` 以 `-DONEKVM_NANOKVM_GO` 编译 SDK 的 TF-A 2.7：控制台改为 UART3，
DDR 映射从 `0x40000000` 起覆盖 256 MiB（厂商默认从 `ATF_IMG_ADDR` 起映射，会越过 DRAM）。
BL31 载入 `0x40040000`，包不超过 256 KiB，常驻内存；内核 DT 以 `atf@40040000` no-map 保留。
BL33 以 AArch64 EL1 进入。SDK 的 PSCI 没有 `system_reset` / `system_off`，复位一律走硬件 watchdog。

### U-Boot

| 项目 | 行为 |
| --- | --- |
| 入口 | SPL 把带 1 KiB 头的 `uboot.bin` 载入 `0x44000000`，从 `0x44000400` 进入。`CONFIG_SKIP_RELOCATE` 原地运行：AArch64 ADRP 按 4 KiB 页寻址，搬移增量不是 4 KiB 的整数倍就会算错地址 |
| 启动命令 | 默认执行 `onekvm_go_boot`：读 `boot-slot`，载入该槽的 `boot-a.itb` / `boot-b.itb`。没有 `boot-slot` 时载入单根卡的 `boot.itb`，也没有就先试槽 A；`boot-slot` 内容无效时先试槽 A。试启规则见[系统更新与回退](#系统更新与回退) |
| 校验 | FIT 中每个镜像须带匹配的 SHA-256，默认配置的 DT 须兼容 `sipeed,nanokvm-go`；失败时改试另一槽。DT 未按 8 字节对齐时检查其对齐副本 |
| 命令行 | 先追加 FAT 上 `uEnv.txt` 的 `othbootargs`（见[额外内核参数](#额外内核参数)），再追加 `rauc.slot=<槽>` 和 FIT 默认配置中的 `onekvm.build-id=`；载入 `boot.itb` 时只追加 `othbootargs` |
| 解压 | 软件解压 gzip 内核到 `0x40200000`，DT 放在 `fdt_high=0x43100000` 以下 |
| 内存 | 可用内存顶限制在 `0x48000000`，栈 1 MiB；Go+ 共用 Go DT，U-Boot 报告 512 MiB |
| SD | 50 MHz High Speed（200 MHz / 4）并用 SDMA；Linux DT 为 33.3 MHz |
| 环境 | `CONFIG_ENV_IS_NOWHERE`，`saveenv` 无处可写 |
| watchdog | 接管 SPL 的 180 s watchdog，每个启动步骤重新计时，不在后台喂狗 |
| 提示符 | `bootdelay=0`，只检查一次串口按键：从上电起持续按键才能停下。提示符下的修复命令见[恢复文档](nanokvm-go-recovery.md#u-boot-提示符修复) |
| 屏幕 | 按 `fb_st7789p3` 的序列初始化面板，画 logo 和进度条，给内核面板节点加 `onekvm,boot-logo` |

配方要求 `.config` 含 `CONFIG_TEXT_BASE=0x44000400`、`CONFIG_SKIP_RELOCATE`、
`CONFIG_ENV_IS_NOWHERE`、`CONFIG_WDT_AXERA`、`CONFIG_FIT` 和 `CONFIG_FAT_WRITE`，
拒绝 `CONFIG_WATCHDOG`、`CONFIG_WATCHDOG_AUTOSTART` 和任何 `CONFIG_ENV_IS_IN_*`，
`u-boot.bin` 不超过 2 MiB − 1 KiB，交叉编译前先运行 `board/sipeed/nanokvm-go/boot_slot_test.c` 宿主测试。

安全启动按未熔断处理：只有 SPL 检查 `uboot.bin` 的签名，FIT 只校验 SHA-256，不验签。
改为熔断安全启动时，须为 FIT 配置签名并把公钥放进 U-Boot DT。

### 内存布局

DRAM 为 `[0x40000000, 0x50000000)`，区间均为左闭右开。

| 用途 | 地址 | 约束 |
| --- | --- | --- |
| DDR retrain | `0x40000000–0x40001000` | 内核 DT no-map |
| BL31 | 头 `0x4003fc00`；payload `0x40040000–0x40080000` | 常驻；内核 DT no-map |
| Linux Image + initramfs | `0x40200000–0x43000000`，46 MiB | `package-fit.py` 检查 A64 Image 头的 `image_size` 不超过 46 MiB，`text_offset` 与 `0x40200000` 的 2 MiB 对齐相容，内核不会被搬到 BL31 所在区域 |
| 启动 DT | `0x43100000` 以下 | DT 不超过 1 MiB − 64 KiB，留出 U-Boot fixup 余量 |
| U-Boot | 头 `0x44000000`；入口 `0x44000400` | 原地运行，`u-boot.bin` 上限 2 MiB − 1 KiB |
| 槽 FIT | `0x44400000–0x45ffd000`，29,347,840 B | 整个读入后校验；`package-fit.py` 拒绝更大的 FIT |
| crash 保留 | `0x45ffd000–0x46000000`，12 KiB | 内核 DT no-map，U-Boot 不写入 |
| U-Boot heap / 栈 / 页表 | `0x48000000` 以下 | heap 16 MiB，栈 1 MiB；只在引导阶段使用 |
| 媒体区 | `0x48000000–0x50000000`，128 MiB | 见下文 |

内核 DTS 在媒体区保留 capture 32 MiB（`0x48000000`）、encoder frame 88 MiB（`0x4a000000`）
和 VCMD 8 MiB（`0x4f800000`），全部 no-map。启动 DTB 由 `ax620e-media-dtb.py` 把前两块换成
从 `0x4a000000` 起的一个可复用 lazy CMA 池，大小为 `ONEKVM_LAZY_CMA_POOL_MIB`（默认 64 MiB），
不推流时由 Linux 使用；其余 56 MiB 直接归 Linux，VCMD 仍为 no-map。U-Boot 不使用媒体区。

### 从原厂 U-Boot 链式载入

开发时可不改卡上的原厂启动文件：原厂 SPL 初始化 DDR，停在原厂 U-Boot 提示符后载入
OneKVM 的 BL31 和 Linux。失败时断电即回原厂系统。

```text
原厂 SPL（A32）→ 原厂 U-Boot → go_chain.bin：写 RVBAR0，RMR 热复位进 AArch64 EL3
  → BL31 → Linux（EL2）或 OneKVM U-Boot（EL1）
```

| p1 FAT 上的文件 | 载入地址 | 来源 |
| --- | --- | --- |
| `onekvm/chain/bl31.bin` | `0x40040000` | `onekvm-go-firmware/bl31.bin` |
| `onekvm/chain/Image` | `0x40200000` | 内核部署目录的 `Image-initramfs-onekvm-nanokvm-go.bin` |
| `onekvm/chain/go.dtb` | `0x43000000` | `onekvm-go-boot/go.dtb`（`boot.itb` 内的 DT） |
| `onekvm/chain/go_chain.bin` | `0x43100000` | `onekvm-go-firmware/go_chain.bin`（`onekvm-go-chain`） |

```text
fatload mmc 1:1 0x40040000 onekvm/chain/bl31.bin
fatload mmc 1:1 0x40200000 onekvm/chain/Image
fatload mmc 1:1 0x43000000 onekvm/chain/go.dtb
fatload mmc 1:1 0x43100000 onekvm/chain/go_chain.bin
icache off
dcache off
go 0x43100000
```

`go_chain.bin` 偏移 `0x40` 起依次是 BL31 入口、BL33 入口、DTB 地址（各 8 字节）和
BL33 SPSR（4 字节），配方检查前三项默认值。热复位不回写脏缓存，`dcache off` 不能省。
FAT 有 `onekvm/nfs-root` 和 `onekvm/wpa_supplicant.conf` 时，Linux 走 [Wi-Fi NFS 根](#wi-fi-nfs-根)。

把 OneKVM U-Boot 作为 BL33 时，不载入 Image 和 DTB，把带签名头的 `uboot.bin`
（`onekvm-go-firmware-boot/uboot.bin`，FAT 根目录仍是原厂文件，可另存为 `onekvm/chain/uboot64.bin`）
载入 `0x44000000`，再改入口和 SPSR（EL1h）。U-Boot 随后按 `boot-slot` 启动 SD 槽：

```text
fatload mmc 1:1 0x40040000 onekvm/chain/bl31.bin
fatload mmc 1:1 0x44000000 onekvm/chain/uboot64.bin
fatload mmc 1:1 0x43100000 onekvm/chain/go_chain.bin
mw.l 0x43100048 0x44000400
mw.l 0x4310004c 0x0
mw.l 0x43100058 0x3c5
icache off
dcache off
go 0x43100000
```

## SD A/B 布局

SD 卡的 MBR 磁盘标识为 `0x4f4b5647`（NanoKVM Pro SD 为 `0x4f4b5650`），
槽容量与 NanoKVM Pro SD 相同，512 字节扇区：

| 分区 | 起始扇区 | 内容 |
| --- | ---: | --- |
| MBR | 0 | 只有分区表，引导代码区为零 |
| p1 FAT32 128 MiB，活动 | 2048 | `boot.bin`、`atf.img`、`uboot.bin`、`boot-{a,b}.itb`、`boot-slot`、`uEnv.txt`、`boot-trial/`、`onekvm/` |
| p2 128 MiB | 264192 | 根 A，SquashFS |
| p3 128 MiB | 526336 | 根 B，首次启动建立 |
| p4 | 788480 | userdata，首次启动由 initramfs 建到卡尾 |

BootROM 和 SPL 的 FatFs 按 MBR 顺序找第一个 FAT 卷，读 `boot.bin`、`atf.img` 和 `uboot.bin`。
FAT 必须保持为第一个分区，扇区 0–2047 除分区表外不写入；FAT 的隐藏扇区数等于分区起点。

`boot-slot` 内容为 `A` 或 `B`，可带一个换行。initramfs 只在磁盘标识和分区几何与写入的
SD 镜像或完整 A/B 布局完全匹配时操作 SD：

- 写入的镜像只有 p1 和 p2，p2 长度等于根镜像。首次启动用 `onekvm-system-lifecycle` 的
  `carrier-expand.sh` 一次写入分区表：p2 扩到 128 MiB，追加 p3，卡尾至少还有 256 MiB 时追加 p4
  到卡尾；已有的 p4 保持原大小。不擦签名、不移动数据，断电后下次启动重做。
- 新建的 p4 格式化为 f2fs。
- 已有的 f2fs 或 ext4 userdata 保留；带其中任一超级块但挂载失败的分区不格式化。
- userdata 不可用时以 tmpfs 作 upper 继续启动，并写 `/run/onekvm/userdata-unavailable`。
- 根槽挂在 `/mnt/.rofs`，userdata 挂在 `/media/userdata`，其 `storage` 目录绑定到
  `/mnt/storage`。A/B 共用 userdata 上的 overlay `upper` / `work`，persistence 按 `rauc.slot=` 区分槽位。

挂载 overlay 前，initramfs 运行与 NanoKVM Pro 相同的 `initramfs-kernel-overlay` 和
`initramfs-image-overlay`：清掉 upper 中属于镜像的文件副本，把镜像 build ID 和内核 magic
记到 upper 的 `/.onekvm-image-build-id`、`/.onekvm-kernel-magic`。persistence 见到两者与当前镜像
一致就跳过逐文件比较。脚本失败时仍挂载 overlay，由 persistence 逐个比较。

不带 `rauc.slot=` 启动（U-Boot 载入的是 `boot.itb`）时，initramfs 按旧的单根卡把 p2 当 ext4 挂载。

### SD 镜像与首次启动

`build-sd.py` 生成 128 MiB 的 FAT：固件、`boot-a.itb`、`boot-slot`（`A`）、`uEnv.txt` 和
`onekvm/install-b`。`onekvm-system-lifecycle` 的共用存储镜像构建器（`build-image.py`，profile
`go-sd`，镜像尾部 profile 编号 4）再写出 `onekvm-nanokvm-go-sd.img`：只有 p1、p2 的分区表，
FAT 的已用部分（按 1 MiB 取整，其余为空洞），p2 起点处的根 A（只有根镜像长度），以及镜像尾部
信息。镜像止于根 A 之后，写卡时 userdata 不动，整卡写入保留原有设置。根镜像超过 128 MiB 槽容量时
镜像构建（`ONEKVM_ROOT_SLOT_BYTES`）和镜像构建器都会拒绝。

initramfs 先按上节扩展分区表；从槽 A 启动且 FAT 有 `onekvm/install-b` 时，显示安装界面后把槽 A
复制为槽 B：

| 步骤 | 处理 | 失败时 |
| --- | --- | --- |
| 根 B | 把根 A 按 1 MiB 块复制到 p3（SquashFS `bytes_used` 取整），清页缓存后回读两份比较 SHA-256 | 不复制启动文件、保留标记；槽 A 照常启动，下次启动重做 |
| 启动文件 | 把槽 A 的启动文件经 `.new` 临时文件复制为槽 B 的文件，回读一致后改名到位，最后删除标记 | 槽 A 照常启动，暂时没有可回退的槽，下次启动重做 |

槽 B 的启动文件只在根 B 校验一致后出现，因此 U-Boot 不会启动不完整的槽 B。

RAUC 写入槽 B 时也删除 `onekvm/install-b`，之后回到槽 A 不会覆盖已更新的 B。

### 额外内核参数

主线 U-Boot 读 FAT 上的 `uEnv.txt`，把最后一行 `othbootargs=` 的值追加到内置参数之后、
`rauc.slot=` 之前。镜像默认：

```text
othbootargs=systemd.show_status=error
```

在 `/boot/uEnv.txt` 修改或删除这一行，重启后生效；配方变量 `ONEKVM_GO_EXTRA_BOOTARGS` 决定镜像默认值。
文件只解析不导入 U-Boot 环境，允许空行、`#` 注释和 `NAME=VALUE` 行。下列情况整个文件被忽略、照常启动，
U-Boot 在串口打印一行提示：文件超过 4 KiB；含可打印 ASCII、制表符和换行以外的字节；有其他形式的行；
参数超过 1024 个字符，或含 `rauc.slot=`、`onekvm.build-id=`、单独的 `--` 或不成对的 `"`。文件缺失或为空时不提示。

RAUC 的 bundle hook 只写 `boot-{a,b}.itb` 等槽文件，从不改写 `uEnv.txt`；首次启动也只复制槽 A 的启动文件。
U-Boot 不随 RAUC 更新，在带读取功能的 U-Boot 之前写入的卡上 `uEnv.txt` 不起作用，重新整卡写入后才生效。

initramfs 的 BusyBox 用 OE 默认配置：`dd` 只认 `if/of/bs/count/skip/seek`，`head` 没有 `-c`，
`wc -c` 会读完整个文件。machine 仓库的测试检查 `/init` 不用前两者。

## 根文件系统与压缩

| 内容 | 格式 | 设置位置 |
| --- | --- | --- |
| 根槽 | SquashFS，zstd 19、512 KiB 块；另出 `tar.zst` | `onekvm-nanokvm-go-image.bb` 的 `EXTRA_IMAGECMD:squashfs`；槽上限 `ONEKVM_ROOT_SLOT_BYTES` |
| 内置 initramfs | zstd 压缩的 cpio，嵌在 Image 内 | `linux-ax620e_6.18.bb` 的 `KERNEL_EXTRA_ARGS:append:onekvm-nanokvm-go`（`CONFIG_INITRAMFS_COMPRESSION_ZSTD=y`） |
| FIT 中的内核 | Image（含 initramfs）整体 gzip -9 | `package-fit.py` |
| RAUC 更新包 | verity 格式 `.fwup`，内部 SquashFS 用 gzip | `onekvm-nanokvm-go-bundle.bb` 的 `BUNDLE_ARGS` |

initramfs 在 Image 内保持压缩：U-Boot 把外层 gzip 解到 46 MiB 的 Image 窗口时不展开整个 cpio。
内核 trim 配置关闭 bzip2 / lzma / xz / lzo / lz4 的 initrd 解压，并内置 dm-verity 供 RAUC 挂载更新包。
配方在编译前检查 `RD_ZSTD`、SquashFS（zlib、zstd）、f2fs、overlayfs、VFAT、NFSv3 等启动必需选项。

## 系统更新与回退

RAUC 更新包含根槽 SquashFS 和同一构建的 `onekvm-go-boot/boot.itb`、`build-id`，
compatible 为 `OneKVM NanoKVM Go`。`system.conf` 用 custom bootloader，后端是
`/usr/libexec/onekvm/go-bootchooser`；`rootfs.0` / `rootfs.1` 为 p2 / p3（bootname `A` / `B`），
FAT 挂在 `/boot`。后端与 PicoKVM 共用 `meta-onekvm-bsp/recipes-core/rauc/files/onekvm-fat-bootchooser`，
两者的 U-Boot 读写相同的 `boot-slot` 和 `boot-trial/tries`。

`install-check` 拒绝 NFS 根、非 A/B 卡、未挂载的 `/boot`，以及 cmdline 没有 `onekvm.build-id=`
的系统（U-Boot 太旧）。RAUC 写入非活动槽后，`slot-post-install` 拒绝替换正在运行的槽，删除该槽的
`kernel-x.img` / `dtb-x.img`，经临时文件写入 `boot-x.itb`，并写 `.image-refresh-pending`，使同一
build ID 的重装也清理镜像自带文件的覆盖副本。随后后端 `set-primary` 依次写槽状态、
`boot-trial/tries`（`3`）和 `boot-slot`。

| 阶段 | 行为 |
| --- | --- |
| U-Boot | `boot-trial/tries` 不存在时启动 `boot-slot`；为 1–9 时原地写回减 1 的值后启动它；为 0、内容无效或写回失败时启动另一槽。原地覆写 2 字节文件只改数据簇和目录项 |
| Linux | 共用的 `onekvm-rauc-health` 核对 cmdline build ID、根中的 build ID 与模块 build ID，并要求 `/boot` 已挂载；通过后 `mark-good`，后端删除 `tries` |
| 健康检查失败 | Go 机型包以更高优先级的 update-alternatives 提供 `handle-slot-failure`，执行 `rauc status mark-bad booted`，后端选回另一槽（须为 good）并结束试启，再由 `onekvm-reboot.timer` 经硬件 watchdog 复位 |
| 内核前失败 | initramfs 挂根失败时停喂 watchdog；三次复位后 `tries` 为 0，U-Boot 改启另一槽，该槽的健康检查把试启槽标为 bad 并改回 `boot-slot` |

槽状态存于 FAT 的 `boot-trial/state-a`、`state-b`，缺失视为 good。FAT 没有原子替换，
后端只在内容变化时写文件，经临时文件、`sync` 和 `mv` 替换。NFS 根（`/run/onekvm/nfs-wifi`）不运行健康检查。

## Wi-Fi NFS 根

U-Boot 不需要 Wi-Fi 或 NFS 功能，NFS 由 SD 上槽 FIT 的内置 initramfs 完成：

1. 只读挂载 FAT，从 `onekvm/nfs-root` 读一行 IPv4 `server:/absolute/export`，从
   `onekvm/wpa_supplicant.conf` 读认证配置；不执行 FAT 上的 shell 内容。
2. 加载 AIC8800，限时认证和 DHCP，以 NFSv3 / TCP / hard / nolock 挂载根目录。
3. supplicant 及其 `/run` 中的配置、控制 socket 和 DNS 跨过 `switch_root` 保留；wlan0 标为
   networkd unmanaged，常规 supplicant 服务被屏蔽，根系统的 `onekvm-go-nfs-network.service` 续租。
4. 创建 `/run/onekvm/nfs-wifi`，`/run/onekvm/boot-slot` 写 `dev`。Core 不接管该无线链路。

FAT 没有 `onekvm/nfs-root` 时按 `rauc.slot=` 挂载 SD 根槽。默认 SD 镜像不含这两个文件和 Wi-Fi 凭据。
NFS 导出须允许 root 写入；运行中不要修改承载根目录的无线连接。FIT 中的内核须与 NFS 根中的模块
来自同一构建，`make ... build image nfs` 同时生成两者。NFS 启动不计入 Recovery 启动计数。

## watchdog

| 阶段 | 行为 |
| --- | --- |
| SPL | 进入 C main 后以 24 MHz、两段倒计时设置 180 s；BootROM 和 SPL 早期汇编不受保护 |
| BL31 | 保留 watchdog |
| U-Boot | 接管同一超时，每个启动步骤重新计时，不在后台喂狗；空闲的提示符也会复位 |
| initramfs | `onekvm-go-watchdog --boot` 设 60 s 超时并喂狗，启动宽限 240 s；进入 Recovery 后取消宽限；致命错误时停喂等待复位 |
| 根系统 | `onekvm-watchdog.service` 先经 `go-watchdog-handoff` 等 initramfs feeder 释放，再以 `--startup-timeout-sec 180 --hardware-reset` 接管，排在 `onekvm.service` 之前，不自动重启 |
| 重启 | `onekvm-reboot.timer` 启动 `onekvm-go-reset.service`，以 5 s 硬件 watchdog 复位 |

watchdog 只能复位，不能修复 SD 上损坏的 SPL 或 U-Boot。

## EDID

信号源从 LT7911EXC 的 Shadow（512 B）读 EDID。桥片上电时把 Flash 中的 EDID 读进 MCU 内存；
DP 每次接入或重进 Alt Mode，固件都用这份副本重写 Shadow（状态寄存器 `E0AE` 经 4 到 5），
随后由 PD 任务发 HPD。Type-C 模式下 HPD 是固件发出的 USB-PD Attention 消息，没有可由驱动单独
控制的 HPD 引脚。Shadow 不能读回，MCU 内存也不能经 I²C 访问。

| 写入方式 | 驱动做法 | 生效范围 |
| --- | --- | --- |
| 永久（`/proc/lt7911_info/edid`） | 与 Flash 中的 EDID 相同则不擦写；否则读出 EDID 所在 4 KiB 扇区，只擦这一扇区，写回其余内容，读回校验后复位桥片 | 断电保留 |
| 临时（`/proc/lt7911_info/edid_shadow`，仅 root 可写） | 不写 Flash。复位桥片，等状态到 5 时写 `E0EE=1` 暂停 MCU，按固件自身的载入顺序改写 Shadow，再写 `E0EE=0` 放行，固件随后照常发 HPD | 重启、永久写入或桥片固件更新后失效 |

临时 EDID 生效时，驱动每 100 ms 读一次 `E0AE`，见到 3 或 4 就赶在 HPD 前重写；重写失败时丢弃
临时 EDID 并复位桥片，回到 Flash 中的 EDID。`edid_snapshot` 报告信号源看到的 EDID，读 Flash 不改变它。

系统重启不复位桥片：Shadow 中的临时 EDID 留到 DP 重新接入或桥片复位为止，但重启后的驱动只知道
Flash 中的 EDID，`edid_snapshot` 报告它，也不再重写临时 EDID。机型包另带一份 720p60 预设 EDID。

## 构建

```sh
make ONEKVM_MACHINE=onekvm-nanokvm-go config show
make ONEKVM_MACHINE=onekvm-nanokvm-go build firmware   # boot.bin、atf.img、uboot.bin
make ONEKVM_MACHINE=onekvm-nanokvm-go build kernel
make ONEKVM_MACHINE=onekvm-nanokvm-go build image sd   # SD 镜像和 RAUC 更新包
make ONEKVM_MACHINE=onekvm-nanokvm-go build image nfs  # NFS 根和槽 FIT
```

kas 入口为 `kas/nanokvm-go-system.yml`，`firmware`、`sd`、`nfs` 分别用
`kas/nanokvm-go-firmware.yml`、`kas/nanokvm-go-sd.yml`、`kas/nanokvm-go-nfs.yml`。
调试工作树（`ax620e_sdk`、`onekvm-u-boot`、`onekvm-nanokvm-go-machine`、`linux-6.18-ax620e` 等）
用 `ONEKVM_DEBUG_WORKTREES` 选择，见[调试构建](debug-build.md)；`onekvm-u-boot` 须是已应用上述补丁的
官方 U-Boot 工作树。

| 部署产物 | 内容 |
| --- | --- |
| `onekvm-go-firmware/` | 未签名的 `spl.bin`、`bl31.bin`、`u-boot.bin`、`go_chain.bin`、`spl-ramtest.bin` 及 ELF / map |
| `onekvm-go-firmware-boot/` | 签名封装后的 `boot.bin`、`atf.img`、`uboot.bin` 和 manifest |
| `onekvm-go-boot/` | 槽 FIT `boot.itb`、其中的 `go.dtb`、`build-id` 和 manifest |
| `onekvm-nanokvm-go-sd.img` | SD 镜像及 `.sha256`、`.manifest` |

`build-sd.py` 按两份 manifest 核对固件和 FIT 的 SHA-256 与 arm64 架构；SD 配方另核对 FIT 与根的 build ID
一致，镜像构建器检查根镜像的文件系统和槽容量。固件封装、FIT 和 SD 组合任务每次都读取当前产物重做，
不创建部署 sstate，避免调试重建后恢复旧的 FIT 或整盘文件。

## 参考

- SDK：[SPL](https://github.com/onekvm/ax620e_sdk/tree/go/vendor-uboot/boot/bl1)、
  [链式载入器](https://github.com/onekvm/ax620e_sdk/tree/go/vendor-uboot/boot/onekvm-go-chain)、
  [BL31 平台](https://github.com/onekvm/ax620e_sdk/tree/go/vendor-uboot/boot/atf/arm-trusted-firmware-2.7/plat/axera/ax620e)
- Sipeed 原厂内核：[Go DTS](https://github.com/sipeed/maix_ax620e_sdk_kernel/blob/f0c18b62e4c4aca3638ca55bc0f359f9e724254f/linux/linux-4.19.125/arch/arm/boot/dts/axera/AX620Q_emmc_arm32_k419_sipeed_nanoagent.dts)、
  [LT7911](https://github.com/sipeed/maix_ax620e_sdk_kernel/blob/f0c18b62e4c4aca3638ca55bc0f359f9e724254f/linux/linux-4.19.125/drivers/misc/lt7911_manage.c)、
  [ST7789P3](https://github.com/sipeed/maix_ax620e_sdk_kernel/blob/f0c18b62e4c4aca3638ca55bc0f359f9e724254f/linux/linux-4.19.125/drivers/staging/fbtft/fb_st7789p3.c)
