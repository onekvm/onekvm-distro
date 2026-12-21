# 启动时信任链

[English](../en/boot-trust.md) | 简体中文

安装镜像签名只在 Installer 或 Recovery 消费制品时验证（见 [发布验证算法](verification-policy.md)）。
重启后由下表中的固件和 initramfs 选择实际的根分区。代码是否支持验签与设备是否已烧录
信任根是两件事，须分别确认。

| 启动实现 | 信任根与 bootloader | 内核、DTB 与 initramfs | 实际挂载根 |
| --- | --- | --- | --- |
| NanoKVM Cube / PCIe，SG2002 | BootROM 从 SD 加载 `fip.bin` 中的 FSBL、OpenSBI、U-Boot。[sophgo-fsbl 配方](../../meta-sipeed/meta-nanokvm/recipes-bsp/sophgo-fsbl/sophgo-fsbl_git.bb)以 `FSBL_SECURE_BOOT_SUPPORT=` 构建。BootROM 与熔丝状态未确认。 | boot FAT 的 `uEnv.txt` 选择 A/B，加载 `boot.sd` 或 `boot-b.itb`。FIT 的 kernel、ramdisk、FDT 各带 SHA-256 hash，配置无发布者签名；U-Boot 未启用 `CONFIG_FIT_SIGNATURE`。[FIT 脚本](../../meta-sipeed/meta-nanokvm/recipes-bsp/boot/onekvm-nanokvm-boot-image/oe-nanokvm-fit-image.sh) | 直接挂载 `mmcblk0p2/p3` 的 SquashFS，`mmcblk0p4` 提供持久 overlay。 |
| NanoKVM Pro eMMC，AX630C | BootROM → 原厂 SPL/ATF/U-Boot，eMMC 安装保留原厂固件前缀与环境。ROM 安全状态、原厂证书和公钥传递未确认。[Pro A/B 与 Recovery](nanokvm-pro-ab-recovery.md) | boot FAT 的 A/B 脚本各读 legacy kernel uImage、DTB 和 initramfs uImage 后执行 `bootm`，只有 uImage 的 CRC 与格式检查。 | 槽脚本用 `root=` 和 `rootfstype=` 指定物理槽。当前构建为 SquashFS；Pro 内核与 Recovery 仍能读取 EROFS 槽。另挂持久 overlay。 |
| NanoKVM Pro SD，AX630C | 原厂启动策略，或经专门授权的 SD 优先 SPL → SD 上的 ATF/U-Boot。SD 固件的装载校验不构成已确认的生产信任根。[Pro SD](nanokvm-pro-sd.md) | 与 eMMC 共用启动工件格式，A/B 脚本选择不同介质与分区。 | `root=PARTUUID=4f4b5650-02/03`；持久数据分区为 `-04`。 |
| NanoKVM Go，AX620Q | SD 上的 `boot.bin`（OneKVM SPL）用 SDK 签名工具和 SDK 开发密钥封装；`atf.img`、`uboot.bin` 带 Axera 签名头，由 SPL 检查。熔丝、公钥指纹和 ROM 是否强制验签未确认。[固件配方](../../meta-sipeed/meta-nanokvm-go/recipes-bsp/firmware/onekvm-nanokvm-go-firmware_1.0.bb) | U-Boot 从 FAT 选择 `boot-a.itb`、`boot-b.itb`，没有 `boot-slot` 时用单根卡的 `boot.itb`；`go_load_fit` 校验各组件 hash，`CONFIG_FIT_SIGNATURE` 关闭。[Go 启动链](nanokvm-go-boot.md) | initramfs 只读挂载 `mmcblk1p2/p3` 的 SquashFS，`mmcblk1p4` 提供持久 overlay。 |
| PicoKVM，RV1106 | BootROM → SD idbloader/SPL → U-Boot；另有 MaskROM/USB 装载路径。熔丝策略与 ROM 根公钥未确认。[U-Boot 配方](../../meta-luckfox/meta-picokvm/recipes-bsp/u-boot/onekvm-picokvm-uboot_git.bb) | A/B 各载入外置数据的 FIT；kernel 和 FDT 带 SHA-256 hash，配置无发布者签名。[FIT 脚本](../../meta-luckfox/meta-picokvm/recipes-bsp/boot/onekvm-picokvm-boot-image/oe-picokvm-fit-image.sh) | initramfs 从 eMMC 或 SD 的所选槽只读挂载 SquashFS，再叠加 userdata overlay。 |
| QEMU x86-64 | OVMF 加载 ESP 中的 GRUB。默认 QEMU 测试不验证 Secure Boot `db` 对 EFI 与内核的授权。[分区配置](../../meta-qemu/meta-qemux86-64/files/wic/onekvm-qemux86-ab.wks.in) | GRUB 从 `boot_a/b` 加载 `bzImage` 与 initramfs。[GRUB 配置](../../meta-qemu/meta-qemux86-64/files/wic/onekvm-grub.cfg) | `PARTLABEL=rootfs_a/b` 默认经 dm-verity 挂载 SquashFS，userdata 提供 ext4 overlay。 |

Recovery 的 `recovery.zip` 来自 boot FAT。若启动固件或 FAT 能经其他通道修改，Recovery
本身的来源也须验证。对某个 FIT 读出并计算的 SHA-256 只对应那次读出的文件。引导项、
内核命令行、恢复入口和固件回退分支属于同一信任边界。

## RAUC 与挂载后的根

RAUC 的 CMS 签名保护 bundle manifest。安装时，RAUC 用其中的根散列、盐和树大小
校验 bundle。重启后，`ONEKVM_ROOT_VERITY` 独立控制本地只读根分区的校验。
QEMU x86-64 默认启用，其他机型默认关闭。关闭时 initramfs 直接挂载物理槽。

启用后，打包程序将 SquashFS 或 EROFS 补齐到 4 KiB，在同一分区内追加 SHA-256
散列树和 Reed-Solomon 校验块（`fec_roots=2`），约增加 1.6% 空间。超出槽容量
会中止构建。每个槽的启动文件携带数据块数和根散列，x86 使用 initramfs 中的
`/etc/onekvm-root-verity`，其他机型使用 DTB 根节点的 `onekvm,root-verity`。
更新时须一起替换对应的启动文件和根镜像。

initramfs 通过只读的 `onekvm-root` 映射挂载本地槽。描述缺失、格式错误或映射失败
时停止挂载。内核按需校验，在内存中纠正可恢复的读取错误，不回写介质。无法恢复时
返回 I/O 错误。NFS、可写 overlay 和 userdata 不受此映射保护。overlay 仍可覆盖配置
和启动服务。根散列的可信度取决于固件和启动文件的完整性，启用该选项不会开启安全启动。

### 在开发构建中启用

硬件镜像需要支持完整根分区复制的 `onekvm-system-lifecycle`、Recovery 和机型启动
脚本。安装镜像使用 v2 尾部元数据，旧 Installer 和 Recovery 会拒绝该版本。先更新安装工具。
固定版本更新前，可用对应源码工作树构建，例如在 NanoKVM 上运行

```sh
ONEKVM_DEBUG_WORKTREES=onekvm-system-lifecycle,onekvm-recovery,onekvm-nanokvm-machine \
  make ONEKVM_MACHINE=onekvm-nanokvm ONEKVM_ROOT_VERITY=1 build image default
```

NanoKVM Pro 也使用 `onekvm-nanokvm-machine` 的首次启动脚本。Go 和 PicoKVM 分别
选用 `onekvm-nanokvm-go-machine` 和 `onekvm-picokvm-machine`。传入
`ONEKVM_ROOT_VERITY=0` 可构建原有格式。
