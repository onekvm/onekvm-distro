# NanoKVM Pro 共用 A/B 与 Recovery

[English](../en/nanokvm-pro-ab-recovery.md) | 简体中文

Pro SD、Pro eMMC 与 Cube 共用
[onekvm-system-lifecycle](https://github.com/onekvm/onekvm-system-lifecycle) 仓库
`storage/` 中的布局解析和镜像构造、
[onekvm-nanokvm-sg200x-machine](https://github.com/onekvm/onekvm-nanokvm-sg200x-machine)
仓库的 firstboot，以及 [onekvm-recovery](https://github.com/onekvm/onekvm-recovery)
的恢复流程；硬件差异由 profile 和 bootchooser 处理。根为 squashfs（当前默认见
`meta-onekvm/conf/distro/onekvm.conf` 的 `ONEKVM_ROOT_FSTYPE`），A/B 共用 userdata 的
`upper/work`；新 userdata 使用 f2fs，已有 ext4/f2fs 不格式化。Pro 两种介质使用相同的
`OneKVM NanoKVM Pro` compatible 和根镜像。Cube、Pro SD 和 Pro eMMC 均为每槽
128 MiB，根镜像超过容量即构建失败，单独构建签名更新包时也检查。

Pro 的内核、更新流程、Recovery、安装器和存储状态同时识别 squashfs 与 EROFS 根，
EROFS 只为兼容旧槽。签名 bundle 本身是 squashfs，RAUC 按 `raw` 写入根；槽内
`rootfstype` 由各槽自己的启动脚本给出，回退到 EROFS 旧槽仍按 EROFS 挂载。

## 构建与产物

```sh
make ONEKVM_MACHINE=onekvm-nanokvm-pro build image sd
make ONEKVM_MACHINE=onekvm-nanokvm-pro build image emmc
```

Make 没有签名更新包的子命令。沿用 Pro 的构建目录（`make config show` 输出的
`KAS_BUILD_DIR`，定义在 `mk/machines.mk`）和镜像 kas 直接构建：

```sh
build_dir=$(make -s ONEKVM_MACHINE=onekvm-nanokvm-pro config show | sed -n 's/^KAS_BUILD_DIR=//p')
ONEKVM_MACHINE=onekvm-nanokvm-pro KAS_BUILD_DIR="$build_dir" \
  ./scripts/kas.sh shell kas/nanokvm-pro-sd.yml \
  -c 'bitbake onekvm-nanokvm-pro-sd-bundle onekvm-nanokvm-pro-emmc-bundle'
```

调试工作树和组件本地 mirror 按[调试构建](debug-build.md)设置；不得把 externalsrc 或
临时 SRCREV 放进 `kas/`。产物位于 Pro 构建目录的
`tmp/deploy/images/onekvm-nanokvm-pro/`：

- `onekvm-nanokvm-pro-sd.img`、`onekvm-nanokvm-pro-emmc.img` 及其 `.manifest`、`.sha256`。
- SD/eMMC 的 `*-bundle-*.fwup`：签名 verity bundle，含根镜像、两种介质的 A/B 启动脚本、
  内核、DTB、initramfs、构建号与 `recovery.zip`。安装钩子按当前介质选用启动脚本。

`.img` 末尾有一个 512 字节的 OneKVM trailer，原有 payload 长度和分区偏移不变。前
480 字节是元数据，最后 32 字节是覆盖 `payload + metadata` 的 SHA-256。字段为小端序，
偏移从 trailer 起始处算起：

| 偏移 | 字段 |
| --- | --- |
| `[0:16]` | magic `ONEKVM-IMG-META\0` |
| `[16]` u16 | 格式版本，普通根为 1，含 [dm-verity 与 FEC](boot-trust.md) 的根为 2 |
| `[18]` u16 | 元数据长度（480） |
| `[20]` u8 | profile：`1=nanokvm`、`2=pro-sd`、`3=pro-emmc` |
| `[21]` u8 | 介质：`1=SD`、`2=eMMC` |
| `[22]` u16 | 网络策略标记：根内含网络策略标记文件时为 1 |
| `[24]` u64 | payload 长度 |
| `[32]` u16 | 构建 ID 字段长度（96） |
| `[36:68]` | payload SHA-256 |
| `[68:164]` | 构建 ID |
| `[164]` u16 | 机型名长度 |
| `[168:232]` | 机型名，如 `onekvm-nanokvm-pro` |
| 最后 32 字节 | 整文件 hash |

构造见 onekvm-system-lifecycle 仓库的 `storage/build-image.py`。`.img.sha256` 仍是整文件
的发布校验和。刷机程序先读取并校验 trailer，再按 profile 选择 SD 或 eMMC 写入路径；
trailer 不写入目标介质。无 trailer 的镜像应被拒绝，避免把另一种介质的镜像写入后无法
启动。

SD 镜像是两分区紧凑载体，首启扩为四分区，见 [Pro SD 系统镜像](nanokvm-pro-sd.md)。
不能在正在使用的 SD 根上在线整卡刷写。

## Cube/SG200x 布局与升级兼容

新的 Cube/SG200x 镜像使用 128 MiB boot FAT：boot 从扇区 1 开始，rootfs A 从 `264192`、
rootfs B 从 `528384`、userdata 从 `790528` 开始；rootfs A/B 各 128 MiB，B 前保留 1 MiB
对齐间隔。已有设备若仍是 32 MiB boot、rootfs A `67584`、rootfs B `331776` 的旧布局，
storage resolver 识别旧几何，RAUC/Recovery 只更新当前分区和 boot 文件，不在线重排
分区。新的完整镜像只用于新布局设备或离线重刷。

SD 发布载体只放一份 `boot.sd`，用内容为 `A` 的 `bootclone` 标记声明 B 的复制来源。
首装在受保护的 RAM 备份中生成并校验独立的 `boot-b.itb`，完成后删除 `bootgrow`／
`bootclone`；安装后的 A/B 各自保存 FIT，槽位由 `uEnv.txt` 选择。Recovery 导入这种
`.img` 时先检查标记与 A/B 构建 ID，再把同一 FIT 写入目标槽位对应的文件，保留活动槽。
旧双 FIT 镜像继续使用各自载荷。旧版 Recovery 须先通过 `.fwup` 更新才能识别单 FIT
`.img`。

## 旧 Pro 布局迁移

签名包的 install-check 钩子在任何写入前检查两个槽都是 128 MiB。每槽 512 MiB 等旧 Pro
布局的 B 槽和 userdata 起点不同，不能通过普通 RAUC 更新修改分区表：需从 NFS 或离线
系统备份 userdata（含 upper、配置、扩展及 storage），重刷新的载体，首启建立布局后再
恢复数据。不得在活动 SD 根上在线整卡刷写，也不能只改 userdata 起点后继续使用原文件
系统。旧实验版的每槽 upper 在首次升级启动时迁移到共用 upper；迁移后不能直接用旧实验版
启动脚本回退。

## eMMC 布局

厂商 raw 镜像没有 MBR/GPT。分区来自 axp 包中的
`AX630C_emmc_arm64_k419_sipeed_nanokvm.xml`，`unit=2` 表示尺寸按 1 KiB 计，从字节 0
依次排开。厂商 Linux 不读盘上分区表，`blkdevparts` 与该表一致，根分区因此是
`mmcblk0p17`。

| 分区 | 字节偏移 | 大小 |
| --- | ---: | ---: |
| spl | 0 | 768 KiB |
| ddrinit | 786432 | 512 KiB |
| atf / atf_b | 1310720 / 1572864 | 各 256 KiB |
| uboot / uboot_b | 1835008 / 3407872 | 各 1536 KiB |
| env | 4980736 | 1024 KiB，发布镜像中为空 |
| logo / logo_b | 6029312 / 12320768 | 各 6144 KiB |
| optee / optee_b | 18612224 / 19660800 | 各 1024 KiB |
| dtb / dtb_b | 20709376 / 21757952 | 各 1024 KiB |
| kernel / kernel_b | 22806528 / 89915392 | 各 64 MiB |
| boot | 157024256 | 128 MiB FAT |
| rootfs | 291241984 | 镜像内 4608 MiB ext4，设备上占用剩余容量 |

代码分区以 Axera 签名头 `0x55543322` 开头。axp 中的 rootfs 是 Android sparse
（`0xED26FF3A`），展开后即这段 ext4。[onekvm-nanokvm-pro-machine](https://github.com/onekvm/onekvm-nanokvm-pro-machine)
的 `tools/pack-pro-emmc.py` 按这张表把 axp 拼回 raw 镜像；结果含原厂启动链，不能对
eMMC 从 LBA 0 做 dd。

OneKVM 的 eMMC 系统区与 SD 最终布局使用同样的四段尺寸。SPL 按固定偏移读取 ddrinit、
ATF、U-Boot 和 OP-TEE，这些分区留在原位；`optee_b` 结束于字节 20,709,376。logo 夹在
env 与 OP-TEE 之间，不作为系统分区。系统区从下一个 1 MiB 边界（字节 20,971,520，
扇区 40960）开始。内核、DTB 和 initramfs 放在 FAT 中，没有独立 kernel 槽，盘上不写 MBR。

| 内容 | 字节偏移 | 扇区 | 大小/用途 |
| --- | ---: | ---: | --- |
| boot FAT | 20971520 | 40960 | 128 MiB，A/B 内核、DTB、initramfs、脚本与 Recovery |
| rootfs A | 155189248 | 303104 | 128 MiB 只读根槽 |
| rootfs B | 289406976 | 565248 | 128 MiB 只读根槽 |
| userdata | 423624704 | 827392 | 余下用户区 |

发布镜像不携带 SPL、U-Boot 等启动链，前 20,971,520 字节是空洞。**不能用普通 dd 从
LBA 0 覆盖整文件**，那会把空洞写成零并损坏启动链。部署只写 manifest 描述的载荷范围，
或走签名 A/B 更新流程。紧凑镜像结束于 A 根镜像尾，B 和 userdata 由首启建立。文件末尾
的 trailer 不属于 `pro-rootfs-a`，不能当作需要写入 eMMC 的载荷。

Linux 使用内建 `CONFIG_CMDLINE_PARTITION`，启动脚本传入：

```text
blkdevparts=mmcblk0:128M@20971520(pro-boot),128M@155189248(pro-rootfs-a),128M(pro-rootfs-b),-(pro-userdata)
root=PARTLABEL=pro-rootfs-a
rauc.slot=A
onekvm.media=pro-emmc
overlayrootrwdev=PARTLABEL=pro-userdata
```

这些参数让内核生成 mmcblk0p1–p4，没有参数时不保证存在这些节点。初始化先核对 MMC
类型、起始扇区、大小和 PARTNAME，绝不对 eMMC 写 MBR。

原厂 U-Boot 没有这张分区表，`fatload mmc 0:1` 读不到这块 FAT，`axera_boot` 也不加载
FAT 中的 legacy uImage 和 initramfs。OneKVM U-Boot 只在 mmc 0 的 0 扇区不是 MBR、且
40960 扇区是卷标 `ONEKVMBOOT` 的 FAT 时识别这四段分区；`is_sd_boot` 未置位时 bootcmd
为 `onekvm_emmc_boot`，从 `mmc 0:1` 读取最多 64 KiB 的 `boot.scr` 后执行，SD 优先启动
仍走 `onekvm_sd_boot`。OneKVM U-Boot 不写环境。经原厂 eMMC SPL 进入时 BL33 为 EL1，
Linux 也在 EL1 启动，KVM 不可用。

## Recovery

正常系统通过系统设置中的 Recovery 按钮或 `onekvm-recovery` 写一次性
`/boot/nextboot-mode.txt`。Pro 也支持开机按住旋钮（KEY_ENTER），Cube 使用 BOOT 键。
标记在进入 Recovery 前删除；恢复程序与正常根文件系统相互独立。没有 SD 优先 SPL 时，
SD 系统重启后回到 eMMC，需完整关机、串口确认后再按 [SD 文档](nanokvm-pro-sd.md#启动方式)
临时引导，普通 reboot 不能代替。

Recovery 从本次启动介质读取 `recovery.zip`，空闲时 boot、rootfs、userdata 均不常驻
挂载。DHCP 后提供 HTTP/HTTPS、串口/ACM 控制台和 Recovery/IP 屏幕：Cube 使用 C906L
OLED，Pro 使用 JD9853 framebuffer。SD 导出整卡可写 MSC；Pro eMMC 只提供 ACM，避免
暴露整个厂商启动区。

`.fwup` 由离线 RAUC 验证 CMS 签名，以 dm-verity 只读挂载并逐个读取校验载荷，不在
内存中保留完整的解压副本；同时验证机型，并用签名时间校验证书。校验通过后把非活动槽
标为 bad，限长写入根镜像，回读 hash，安装目标槽配套的引导载荷和 `recovery.zip`，最后
激活。完整 `.img` 路径检查机型/介质、布局、根镜像（squashfs 或 EROFS 超级块）大小和
载荷，也只恢复非活动槽及配套 boot，不写 MBR、FIP 或 U-Boot。raw 镜像没有签名，应从
可信来源取得并核对发布 hash。签名错误和载荷损坏必须在写入前拒绝，目标槽保持不变。

离线 RAUC、gzip 解包器与完整的 `od`/`dd` 通过 XZ 工具载荷进入内存，不增加两份
initramfs 的体积。签名 bundle 的外层 squashfs 使用 gzip，与根镜像的压缩格式无关。

恢复出厂设置只格式化本次介质的 userdata；重置 Web 用户先定位持久配置。这些动作会先
解绑 USB gadget。挂载边界详见
[Recovery 启动流程](https://github.com/onekvm/onekvm-recovery/blob/main/docs/initramfs-flow.zh-CN.md)。

Pro eMMC 目前只完成主机侧镜像和引导载荷校验，实机启动和默认 bootcmd 尚未验收。
