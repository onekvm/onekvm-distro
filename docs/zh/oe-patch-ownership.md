# OE 源码补丁归属

[English](../en/oe-patch-ownership.md) | 简体中文

本项目可维护的非内核源码直接在源码仓库保存改动，不用 OE patch。Linux 内核和
U-Boot 允许使用 OE patch；固定 `SRCREV` 须指向不含该改动的提交，避免重复应用。
把补丁迁回源码仓库时，同时删除 `SRC_URI` 引用和补丁文件，并把固定版本更新到包含
改动的提交。没有本项目维护的源码仓库的第三方代码可以保留 patch。

## 内核与 U-Boot

| 配方 | 上游 | 补丁与保留原因 |
| --- | --- | --- |
| `u-boot`（NanoKVM）、`onekvm-picokvm-uboot`、`onekvm-go-uboot`、`ax620e-uboot` | 官方 U-Boot，固定 tag 见 `meta-onekvm-bsp/recipes-bsp/u-boot/onekvm-u-boot-upstream.inc` | 统一使用官方源码，本项目改动只以 OE patch 维护，不建源码 fork。补丁按机型放在板级层：NanoKVM 为 SG200x 补丁（`meta-sipeed/meta-nanokvm`），PicoKVM 为 RV1103B/RV1106 平台及板级补丁（`meta-luckfox/meta-picokvm`）；Go 和 Pro 共用 `meta-sipeed` 中的 AX620E SoC 补丁，再各自追加板级补丁。升级 U-Boot 时逐个核对，已进入官方版本的删除。 |
| `linux-sophgo`（NanoKVM） | kernel.org 6.18 LTS | SG200x 平台和 NanoKVM 板级补丁在 `meta-sipeed/meta-nanokvm/recipes-kernel/linux/linux-sophgo/`。平台补丁包含该机型的 USB MSD 改动，后续补丁保留 SD、OLED／ATX、USB gadget 和以太网修复。 |
| `linux-ax620e`（NanoKVM Pro／Go） | kernel.org 6.18 LTS | AX620E 平台和 Pro／Go 板级补丁在 `meta-sipeed/recipes-kernel/linux/linux-ax620e/`。SD 调谐重试（`0007`）和 JENC VCMD 设备树绑定（`0008`）只用于 Pro。JENC 驱动源码在 `osdrv-ax620e`。 |
| `linux-rv1106`（PicoKVM） | kernel.org 6.18 LTS | RV1106 平台、PicoKVM 板级和 KMPP 编码器补丁在 `meta-luckfox/meta-picokvm/recipes-kernel/linux/linux-rv1106/`。 |
| `linux-rv1106`、`linux-ax620e`、`linux-yocto`（x86_64） | kernel.org 6.18 LTS 或 OE 上游内核 | 在 `meta-onekvm-bsp/recipes-kernel/linux/files/` 共用 USB MSD 的 DVD ISO profile 和 NBD direct-BIO 补丁 `0001`。 |

三个厂商内核共用 `meta-onekvm-bsp/recipes-kernel/linux/linux-onekvm-lts.inc` 的 kernel.org 版本和 SHA-256。升级时一起更新这两项，按机型核对补丁并构建内核与模块。补丁头记录迁移所用的原 fork 提交。

## 组件仓库中的补丁

这些补丁与配方一起位于对应组件仓库的 `oe-recipes` layer，不在 distro 中。

| 配方 | 上游 | 保留原因 |
| --- | --- | --- |
| `onekvm-video-soph-mmf-runtime`（onekvm-video-soph-mmf 仓库） | Sophgo `cvi_mpi` 等 | 运行库编译兼容、GDC 释放顺序修复及 VENC 码流映射缓存。补丁目标是配方另行获取的 Sophgo 源码，本项目没有对应版本的源码仓库。 |
| 扩展打包的第三方程序 | 各自上游，及 Rust `time` crate | 补丁目标是扩展配方另行获取的第三方源码，不在扩展仓库自有源码内。目前有 Tailscale、ZeroTier、NetBird、DDNS、EasyTier、Rathole、VNT、Minecraft Cuberite 和 RDP（FreeRDP）扩展。 |

## distro 中的第三方补丁

下列配方都没有本项目维护的对应源码仓库。

| 配方 | 上游 | 保留原因 |
| --- | --- | --- |
| `cviruntime`（NanoKVM NPU） | Sophgo cviruntime | 运行库默认选第一个 carveout ION 堆；补丁改为优先使用 onekvm-lazy-cma 的 `lazy-cma` 堆，找不到再回退 carveout。 |
| GCC、binutils（`meta-onekvm-bsp`） | GNU | RISC-V C906 的 XTheadVector 0.7 支持：GCC 自动向量化、0.7 指令名、`thead-c906-nanokvm` 的 XTheadZvamo 和整数扩展降级；binutils 把 Sipeed 目标文件的 `v0p7` 识别为 XTheadVector。 |
| systemd、initramfs-framework、BusyBox、base-passwd、util-linux、shadow、procps、opkg | OE 上游 | 发行版集成及兼容修复（musl、utmps、只读根 overlay、opkg 签名与 SHA-256 等）。 |
| opkg 缓存文件名 | opkg 上游 | `0003-download-preserve-package-cache-suffix.patch` 截短缓存文件名时保留 `.ipk` 和 `.deb` 后缀，供离线安装识别。 |
| Dropbear | Dropbear | 保持 PTY 在客户端 EOF 后可用；musl 上通过 utmps 记录 SSH 会话（含无 PTY 的命令会话）。 |
| opkg-utils | Yocto | `opkg-make-index` 同时输出 md5 和 sha256 时每个包只读一次；每次 `do_rootfs` 都要为全部依赖包重建索引。 |
| RAUC | RAUC | 安装请求可指定仅本次使用的证书信任库，保留签名、数据完整性和机型校验，不改全局信任库；NanoKVM 上安装和启动标记期间持有 userdata 写入租约。 |
| utmps | skarnet | systemd socket 激活集成：从连接读取内核 UID/GID，复用监听进程并空闲退出，替代 s6 的凭据环境变量，避免每次查询创建 unit；复用并裁剪失效会话记录。 |
| `openai-codex` | OpenAI | 目标环境兼容：riscv64 使用不带指针压缩沙箱的 rusty_v8 预编译库，避开当前 Rust 工具链不支持的 if-let guard 语法。 |
| `pocketjs-native` | PocketJS（`pocket-nexus/pocketjs`） | 补丁位于 `meta-onekvm/recipes-devtools/pocketjs/files/`，按 `0001`–`0005` 顺序应用到官方 `9123a1d4`。保留 QuickJS 字节码、圆弧采样、字形下缘、流式贴图存储和共享 DOM／按需图片。编译器、屏幕 Rust 宿主和本地开发共用这套补丁。 |
| wget | GNU | 去除版本信息中由 libuuid 引入的构建 sysroot 路径，保持包可复现。 |
| android-tools | Android | ADB 调试会话直接启动 Bash；daemon 包显式依赖 Bash。 |
| `python3-binwalk` | binwalk | Python 3.14 移除了 `imp` 模块，改用 `importlib` 加载用户模块和插件。 |
| `python3-pyudev`（musl 目标） | pyudev | 最小系统没有 ldconfig 或编译工具时回退到 `libudev.so.1` SONAME，不强制安装开发工具。 |
| `python3-rtslib-fb` | Open-iSCSI | 修正 `targetctl` 遗留的 `rtslib_fb` 导入，使用 wheel 实际安装的 `rtslib` 命名空间。 |
| `targetcli-fb`（NanoKVM 机型 append） | Open-iSCSI | NanoKVM 未启用 GObject introspection；仅让可选的 TCMU D-Bus 发现依赖 Gio，保留普通 LIO file/block/pSCSI 管理。 |
| `gstreamer1.0-plugins-bad`（AX620E 机型 append） | GStreamer | V4L2 Request 解码按队列探测标准缓存提示，申请可缓存 MMAP 并保持 CREATE_BUFS 的内存模式一致；CPU/DMA 同步仍由 videobuf2 管理。 |
