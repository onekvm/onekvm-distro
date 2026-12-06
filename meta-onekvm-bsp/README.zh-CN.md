# OneKVM BSP 层

[English](README.md) | 简体中文

`meta-onekvm-bsp` 维护不同厂商机型之间共享的策略，包括低内存与屏幕配置、内核模块打包、官方 U-Boot 发布版及其树外板级构建（`recipes-bsp/u-boot`）、`onekvm-nanokvm-firstboot`、所有开发板共享的 A/B 存储布局（`onekvm-storage-layout`），以及各板独立 initramfs 入口的构建（`recipes-core/initramfs/onekvm-board-init.inc`）。设备根镜像继承 `onekvm-device-root`，由其生成 fstab 并校验压缩后的根文件系统能否装入对应槽位。板级层按设备厂商分组：`meta-sipeed/meta-nanokvm`、`meta-sipeed/meta-nanokvm-pro`、`meta-sipeed/meta-nanokvm-go`、`meta-luckfox/meta-picokvm` 和 `meta-qemu/meta-qemux86-64`，各自保存对应开发板的机型配置、启动链、磁盘镜像、升级包及板级软件包。`meta-sipeed` 同时也是 Sipeed 多款开发板共享内容（例如 AX620E 内核）的所在层。发行版级策略保留在 `meta-onekvm`。

这些层中的树外内核模块配方继承 `onekvm-kernel-module`，以复用 Kbuild 辅助逻辑、按机型隔离的编译锁以及默认的模块打包规则。

同一厂商多款开发板共用的内容放在该厂商层，单款开发板专属内容放在其板级层，跨厂商共享的内容放在本层。RISC-V 的 binutils 与 GCC 补丁留在本层，因为 NanoKVM 与 qemux86-64 共享同一个构建目录，进而共享同一份 GCC 源码树。

各机型的 kas 文件会引入对应机型层。机型层中的 `.bbappend` 仅在该层启用时才会被解析。每个 `.bbappend` 放置在与其扩展配方相同的类别目录中（例如 `recipes-core/systemd/`），该目录下的共享 `.inc` 文件通过 `require` 引入。仅适用于单一机型的 `.bbappend` 放在该机型层中。使用 `require` 包含另一个配方的镜像不会继承被包含配方的 `.bbappend`。

## 低内存配置

NanoKVM 和 NanoKVM Pro 显式包含 `conf/machine/include/onekvm-low-memory.inc`。该文件添加 `onekvm-low-memory` override，并选择 journald 作为唯一的系统日志服务。共享策略包括：

- `recipes-core/systemd/systemd_%.bbappend` 移除未使用的登录/会话、coredump、休眠、虚拟控制台等相关特性，同时保留容器支持。
- `recipes-core/systemd/systemd/` 将内存 journal 存储限制为 1 MiB，将 journald 内存限制为 7 MiB high / 8 MiB max；preset 禁用虚拟登录控制台和 audit socket。
- `recipes-core/images/` 下的镜像 `.bbappend` 共用 `onekvm-low-memory-image.inc`，避免推荐安装硬件数据库及未使用的 journal HTTP 辅助组件。镜像级 `BAD_RECOMMENDATIONS` 仅影响 rootfs 构建；设备端执行 opkg 升级时仍会安装所有可解析的推荐包，因此 systemd 的 `.bbappend` 同时在软件包层面移除了 `systemd-mime` 和 `udev-hwdb`（同理，NanoKVM 上移除 GLib 的 `shared-mime-info`，所有机型移除 RAUC 的 `rauc-mark-good`）。
- `recipes-core/systemd/systemd-low-memory-boot.inc` 共享生效的 networkd/resolved unit、10/16 MiB resolved 内存限制、有界 DNS 缓存、按需网络生成以及移除未使用的凭据导入。
- `recipes-core/systemd/systemd-persistence.inc` 将随机数种子保存在 `/data/system` 下。
- `recipes-core/packagegroups/packagegroup-onekvm.bbappend` 包含共享运行时工具；各板级的视频、无线和显示后端保留在各自机型的 `.bbappend` 中。
- `recipes-onekvm/onekvm-machine/machine/collect-diagnostics` 直接共享，无需跨板级文件查找。

其他机型除非显式启用，否则保持原有策略。启用该配置的机型采用一次性（one-shot）冷插拔（coldplug），在没有活跃 unit 需要 udev 时即释放 udev。默认流程会等待模块并枚举所有设备，以满足 Pro 和 Go 上固定 SDIO Wi-Fi/蓝牙和 MMC 的需要。NanoKVM 仅触发网络设备，PicoKVM 仅触发简短的子系统列表：各自机型层为其设置 `ONEKVM_UDEV_COLDPLUG_ARGS`、`ONEKVM_UDEV_COLDPLUG_AFTER` 和 `ONEKVM_UDEV_SUBSYSTEM_TRIGGER`。每次触发均带 `--settle`：由于 udevd 会在 oneshot 退出后立即停止，oneshot 必须等待已触发事件处理完毕，否则 networkd 会将受影响的链路停留在 `pending` 状态。冷插拔 oneshot 刻意不设置 `RemainAfterExit`，避免将 udevd 常驻在内存中。

持续热插拔采用显式按需启用：`systemctl start onekvm-udev.target` 会持有 udev 及其 socket；停止该 target 后，待其他使用方结束即可释放它们。在该 target 停止期间，初始冷插拔之后的设备事件不会被持续处理。这是两款机型上有意为之的权衡。Core 会在需要热插拔时通过自身 unit 持有 udevd 及其 socket：启用 USB 网卡时为 `onekvm-usb-network-hotplug.service`，当 networkd 管理 VLAN、隧道或 WireGuard 链路（可能在初始冷插拔之后创建）时为 `onekvm-virtual-network-hotplug.service`。

NanoKVM 的板级 systemd 目录仅包含其固定串口服务和 PID 上限（当前禁用 `BASE_SMALL` 的 64 位 Linux 6.18 为 65536）。Pro 保留常规串口控制台生成器。PID 号空间独立于 `threads-max` 以及 cgroup/systemd 任务数上限。

`onekvm-device-nanokvm-boot-tuning` 保留存储准备、MMC initramfs 规则、MMF 与 OLED 集成以及板级排序 drop-in。共享 unit 由 systemd 统一安装在 `/usr/lib/systemd/system`；其升级钩子会清理旧版配方留在 `/etc` 下的副本，防止其遮蔽共享策略。凡是板级 drop-in 能解决的场景，避免新增第二份完整副本。

## 单核配置

NanoKVM 和 PicoKVM 包含 `conf/machine/include/onekvm-single-core.inc`，该文件添加 `onekvm-single-core` override。首次 Web 登录不需要的启动任务会延后至 OneKVM 就绪后再以空闲 CPU 优先级执行：

- `recipes-core/systemd/systemd-single-core-boot.inc` 将 resolved、timesyncd 和 networkd 的持久化存储排在 OneKVM 之后，移除这些开发板不使用的启动生成器、socket 和挂载，并保持根文件系统重新挂载为只读。
- `recipes-onekvm/single-core-boot/` 保存 discovery、extension host、extensions slice 和 D-Bus socket 的 drop-in；各开发板的 boot-tuning 配方按自身命名安装这些文件。

## EDID 预设

各机型配方从 [`recipes-onekvm/onekvm-machine/machine/edid/`](recipes-onekvm/onekvm-machine/machine/edid/) 安装 EDID 预设。在该目录下运行 `python3 generate-edid.py --machine sg200x` 可刷新 SG200x 预设及安装清单，其他可选值为 `pro`、`picokvm` 和 `go`。每份清单逐行记录源路径和安装后的文件名。在仓库根目录运行 `python3 -m unittest discover -s scripts/tests -p 'test_*edid*.py'` 可校验目录与二进制文件。

## 依赖

本层依赖 OE-Core、`meta-onekvm`、meta-networking 和 meta-rauc。经过测试的 revision 固定在仓库根目录的 `kas/base.yml` 中。

## 补丁与维护

请通过 Pull Request 向 <https://github.com/onekvm/onekvm-distro> 提交补丁，并通过同一仓库报告 BSP 问题。

维护者：lowtech-guy <223006751+lowtech-guy@users.noreply.github.com>
