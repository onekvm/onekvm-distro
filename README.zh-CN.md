# onekvm-distro

[English](README.md) | 简体中文

OneKVM 的 OpenEmbedded 发行版，提供机型 BSP、系统镜像、内核、应用和扩展的构建入口。
系统使用 systemd、musl 和 opkg，镜像采用只读 SquashFS，由 `/data` 提供可写根 overlay。
支持 RAUC 的机型通过 boot/rootfs A/B 更新。

## 快速开始

宿主需要 Linux、Git、GNU Make、Python 3、GnuPG、OpenSSL、`flock`，以及 Docker 或
Podman。Docker 守护进程不可用时自动改用 Podman，也可用
`ONEKVM_CONTAINER_ENGINE=docker|podman` 指定。x86 QEMU/KVM 验收还需要可写的
`/dev/kvm`。

以 NanoKVM Cube / PCIe 为例，在仓库根目录执行：

```sh
# 1. 初始化宿主构建环境并选择默认机型
bash tools/setup_env.sh --machine onekvm-nanokvm

# 2. 构建默认镜像（也可显式指定类型，如 `make build image sd`）
make build image
```

`bash tools/setup_env.sh` 会检查宿主依赖与 Docker/Podman、拉取固定版本的 kas 镜像，
并保存默认机型（省略 `--machine` 时交互选择；传 `--check` 仅检查不作修改）。
构建时会自动按固定提交从 GitHub 获取全部公开组件源码与预编译 Core 包。可随时执行
`make config show` 查看生效的机型、配置文件和构建目录；单次指定配置文件可传
`make CONF=<文件> ...`（如 `make CONF=build.go.conf build image`，`make CONF= ...`
禁用 `build.conf`）。

### 构建输入

| 构建范围 | 输入 |
| --- | --- |
| 公开系统镜像和 IPK | 由固定提交和组件锁自动从 GitHub 获取。Core 使用与固定 revision 匹配的[预编译包](docs/zh/core-prebuilt.md)，覆盖的机型见 `meta-onekvm/recipes-onekvm/onekvm-core/onekvm-core-binaries.inc`。 |
| NanoKVM Pro／Go | 构建时自动获取 [AIC8800 无线固件](docs/zh/nanokvm-pro-wireless.md#固件来源)。 |
| x86_64/QEMU 系统镜像 | OpenEmbedded 通过 [QEMU 层](meta-qemu/meta-qemux86-64/README.zh-CN.md)的配方从软件包组装模拟桌面。 |

### Dev Container

支持 Linux Docker 宿主上的 VS Code Dev Containers 和 `devcontainer` CLI。用宿主上的
真实路径（非符号链接）打开 **`onekvm-distro` 目录**，执行 **Dev Containers: Reopen in
Container**；Remote SSH 时先连接构建宿主。

容器预装 Make、Python、签名工具和 ARM QEMU，复用宿主 Docker 启动 `scripts/kas.sh`
指定的 kas 构建容器。父目录按宿主原路径挂载，`.env`、`.oe` 和缓存留在宿主，重建
开发容器不丢失。启动后只显示帮助，不自动选择机型、克隆源码或构建。

```sh
devcontainer up --workspace-folder "$PWD"
devcontainer exec --workspace-folder "$PWD" make config show
```

- x86 KVM 验收：在本机 `.devcontainer/devcontainer.json` 顶层添加
  `"runArgs": ["--device=/dev/kvm"]` 后重建容器，`scripts/kas.sh` 会把设备继续传给
  kas 容器。
- `.env` 的开发仓库映射或 `KAS_WORK_DIR` 指向父目录之外时，添加宿主与容器路径相同
  的 bind mount 后重建。

## 命令

命令按用途分层。执行 `make` 查看总览，`make help build` 或 `make build help` 查看
下一层，`make build image help` 查看镜像类型。帮助不会启动构建。

| 分类 | 常用命令 | 用途 |
| --- | --- | --- |
| `config` | `make config show`、`make config machine`、`make config kernel` | 查看配置、选择机型、配置内核 |
| `build` | `make build kernel`、`make build firmware`、`make build image sd`、`make build package onekvm-ui`、`make build extension host` | 构建内核、固件、镜像、应用和扩展 |
| `dev` | `make dev shell`、`make dev repo create`、`make dev repo list`、`make dev repo reset` | 进入构建环境、管理开发源码 |
| `feed` | `make feed build`、`make feed stage`、`make feed publish`、`make feed serve` | 扩展软件包源 |
| `check` | `make check machine`、`make check parse`、`make check layers`、`make check all` | 配方解析和 layer 检查 |
| `test` | `make test qemu`、`make test x86 smoke`、`make test x86 all` | QEMU 冒烟测试和 x86 验收 |
| `workspace` | `make workspace setup`、`make workspace usage`、`make workspace clean` | 准备源码、查看占用、清理输出 |

`make setup` 是 `make workspace setup` 的简写。每次调用执行一个命令；`build package` 和 `build extension` 后可列出多个名字。单独
执行用途分类（如 `make build`）只显示帮助。

### 选择机型

机型默认取 `build.conf` 的 `machine`，其次 `.env` 的 `ONEKVM_MACHINE`。
`make config machine` 交互选择并写入 `.env`（没有 dialog 和 whiptail 时显示编号列表）；无交互环境用
`make config machine MACHINE=onekvm-nanokvm`。只对某个机型操作时传 Make 参数，
不要写成 `ONEKVM_MACHINE=... make ...`（会被 `.env` 覆盖）：

```sh
make ONEKVM_MACHINE=onekvm-nanokvm-pro build image emmc
make ONEKVM_MACHINE=onekvm-nanokvm-pro build package onekvm-core onekvm-ui
make ONEKVM_MACHINE=onekvm-nanokvm build extension samba host
```

长期设置和调试分支写在 `build.conf`（本机文件，不提交，优先于 `.env`）：`[common]`
对所有机型生效，`[<机型>]` 逐项覆盖。从 [`build.conf.example`](build.conf.example)
复制；`make CONF=<文件> ...` 单次换用其他配置。格式与优先级见
[调试构建](docs/zh/debug-build.md#构建配置文件)。`.env`、`build.conf` 和 `.oe/` 都是
本机状态，`.env.example`、`build.conf.example` 提供初始格式。

### 机型与 kas 配置

`mk/machines.mk` 把机型和镜像类型映射到 `kas/` 中的配置，`make config show` 显示
本次使用的 `KAS_CONFIG`、`IMAGE_KAS` 和 `KAS_BUILD_DIR`。

| 机型 | `ONEKVM_MACHINE` | 镜像类型（默认） | 固件 |
| --- | --- | --- | --- |
| NanoKVM Cube / PCIe | `onekvm-nanokvm` | `sd`（默认）、`nfs`、`bootstrap-plain`、`kernel-update` | `kas/nanokvm-firmware.yml`（FSBL、OpenSBI、U-Boot、cvirtos 组成的 FIP） |
| NanoKVM Pro | `onekvm-nanokvm-pro` | `sd`（默认）、`emmc`、`nfs` | `kas/nanokvm-pro-firmware.yml` |
| NanoKVM Go | `onekvm-nanokvm-go` | `sd`（默认）、`nfs` | `kas/nanokvm-go-firmware.yml` |
| PicoKVM | `onekvm-picokvm` | `sd`（默认）、`nfs` | `kas/picokvm-firmware.yml` |
| x86_64/QEMU | `onekvm-qemux86-64` | 默认镜像（`onekvm-image` 和 RAUC bundle） | — |

kas 文件按 `<机型>-<用途>.yml` 命名（如 `-kernel`、`-system`、`-sd`、`-emmc`、`-nfs`、`-firmware`），
逐层 include，最终都包含 [`kas/base.yml`](kas/base.yml)。`screen-display-*.yml` 是有屏
机型共用的片段，`check-layer.yml` 是 `yocto-check-layer` 的隔离环境。`-system` 是
机型构建软件包和内核的默认配置，layer 与其镜像一致。个人 `externalsrc` 路径、临时 revision 和设备调试覆盖不得提交到
`kas/`。

### 构建行为

- `make build image` 构建默认镜像（`make build image default` 等价）。
- `make build package` 和 `make build extension` 对目标执行 `package_write_ipk` 后
  执行 `do_rm_work`；externalsrc 调试配方保留工作目录。它们不构建镜像。
  `build package` 支持机型别名 `mmf`（NanoKVM）和 `rk-mpp`（PicoKVM），
  `build extension` 接受组件锁中的 key、`host` 或完整 PN；不带名字时显示可选项。
- `make build all` 构建当前机型默认镜像，同 `make build image`。
- `make config kernel` 在 OE 环境中配置内核，相对基线的差异保存到
  `.oe/menuconfig/<机型>.cfg`。
- 所有构建都经 `scripts/kas.sh` 在固定版本的 kas 容器中执行，不走树外构建路径。

不同机型可以同时构建。`ONEKVM_MACHINE` 隔离 `.oe/<机型>/` 的状态；锁分别保护机型
状态和 `KAS_BUILD_DIR`，共用同一 build 目录的目标仍会串行。下载目录和 sstate 由
`.oe/downloads`、`.oe/sstate-cache` 共享：

```sh
make ONEKVM_MACHINE=onekvm-nanokvm build image sd &
make ONEKVM_MACHINE=onekvm-picokvm build image sd &
wait
```

同一机型的命令等待默认锁并复用已选目录。不要为了避开排队覆盖构建目录、缓存或锁，
也不要另起 kas 容器。

### 组件与调试源码

组件仓库自带的 OE layer 由 `kas/components.lock`（镜像所需）和
`kas/components-extensions.lock`（可选扩展）登记仓库、固定提交、layer 路径和配方 PN。
`scripts/kas.sh` 每次在 `.oe/<机型>/onekvm-components.yml` 生成所需组件的 kas 配置。
格式和责任范围见 [组件配方](docs/zh/component-owned-oe-recipes.md)。

调试源码无需提交，也不改配方的 `PR`/`SRCREV`：

```sh
ONEKVM_DEBUG_WORKTREES=onekvm-ui make build package onekvm-ui
ONEKVM_DEBUG_WORKTREES=onekvm-extension-rustdesk make build extension rustdesk
ONEKVM_DEBUG_WORKTREES=linux-6.18-sg200x make ONEKVM_MACHINE=onekvm-nanokvm build kernel
```

内容变化时生成新的 `.debug<UTC 时间>` revision；未选择调试源码时严格使用固定
revision。`make dev repo create` 可从配方释放长期开发仓库。验证尚未推送的组件提交用
`ONEKVM_COMPONENT_LOCAL_MIRROR=1`，发布构建不得设置。完整流程、部署边界和缓存说明见
[调试构建](docs/zh/debug-build.md)。

### 包架构

- 用户态 IPK 使用“运行架构 + CPU 类型”命名，如 `aarch64_cortex-a53`；机型包与内核
  ABI 依赖保持独立。见 [包架构](docs/zh/package-architectures.md)。
- kas 容器和所有上游 layer commit 均已锁定。downloads、sstate、构建输出、测试证据和
  发布归档保存在 `.oe/`，不进 Git。

## 软件包源

两个发布通道统一使用 `https://pkg.onekvm.org`，按通用 CPU 架构与机型目标拆分子目录：
`ONEKVM_RELEASE_CHANNEL=preview`（默认）为 `/preview/<version>/{packages,targets}/...`，
`stable` 为 `/<version>/{packages,targets}/...`。通用包放在 `packages/all` 与
`packages/<arch>/{main,extensions}`，机型专属包放在 `targets/<product>`。

```sh
make ONEKVM_RELEASE_CHANNEL=stable feed build
make ONEKVM_RELEASE_CHANNEL=stable feed stage
FEED_DEST=<目标目录或 rsync 地址> make feed publish
```

- `feed build` 构建 `packagegroup-onekvm-feed-tools` 的完整运行依赖（可选网络与诊断
  包、CLI）；其他可选扩展用 `make build extension <id>` 单独构建。
- `feed stage` 把已有暂存源与当前 deploy 的 IPK 合并到
  `.oe/feeds/<channel>/<product>/<version>/`，保留尚未重建的可选包。
- `feed publish` 依次执行 `feed build`、`feed stage` 和发布到 `FEED_DEST`。
  `FEED_BASE_URL` 覆盖源的公开地址。
- 同产品、同系统版本的暂存与发布拒绝移除已有包或降低索引版本；发布前读取目标源索引
  核对。
- Core、CLI、UI、扩展宿主、视频后端、机型和屏幕配置、持久化、看门狗、启动恢复等系统
  组件只随签名系统镜像更新，不进入扩展软件包源；`scripts/feed_policy.py` 统一过滤并
  在发布检查中拒绝这些包。扩展安装端按镜像的 opkg 基线检查依赖，拒绝替换镜像内的
  系统组件。

## Layer 结构

| 路径 | 内容 |
| --- | --- |
| `meta-onekvm` | 发行版策略、通用镜像、服务、应用和公共 class |
| `meta-onekvm-bsp` | 跨厂家共用的 BSP 策略：低内存、有屏幕、内核模块打包、官方 U-Boot 基础配方 |
| `meta-sipeed` | Sipeed 机型共用配方，如 NanoKVM Pro 与 Go 的 `linux-ax620e` 和 AX620E U-Boot 补丁 |
| `meta-sipeed/meta-nanokvm` | NanoKVM Cube / PCIe（SG2002） |
| `meta-sipeed/meta-nanokvm-pro` | NanoKVM Pro（AX630C） |
| `meta-sipeed/meta-nanokvm-go` | NanoKVM Go（AX620Q） |
| `meta-luckfox/meta-picokvm` | PicoKVM（RV1106） |
| `meta-qemu/meta-qemux86-64` | x86_64 QEMU 验收机型 |

[`kas/base.yml`](kas/base.yml) 加载发行版与通用 BSP 层，各机型的 kas 配置再加载厂家层
和机型层。共享机型策略在
[`meta-onekvm-bsp/conf/machine/include/`](meta-onekvm-bsp/conf/machine/include/)。镜像、
启动、升级包和内核配方分别位于 `recipes-core/images/`、`recipes-bsp/boot/`、
`recipes-core/bundles/` 和 `recipes-kernel/linux/`。`.bbappend` 放在对应配方的同类
目录，机型专用的 append 放在机型层。`recipes-onekvm/` 存放 OneKVM 自有配方及其
append。补丁规则见 [补丁归属](docs/zh/oe-patch-ownership.md)。

## 测试与检查

### x86 验收

| 命令 | 内容 |
| --- | --- |
| `make test x86 smoke` | 快速回归：3 次冷启动和一次签名 A/B 更新与自动回滚 |
| `make test x86 runtime` | 冷启动、A/B、签名与访问控制、存储故障、断电恢复、多轮 A/B 循环 |
| `make test x86 video` | 在一次性虚拟机中安装、启用、探测并卸载 VNC、RustDesk、RTSP、RDP 和 Sunshine。分别验证 RustDesk 和 RTSP 的单路、双路收帧，再验证两种协议并发收帧。 |
| `make test x86 build-paths` | sstate、clean 和断网复建，比对 SquashFS、内核和 initramfs 内容 |
| `make test x86 evidence` | 归档发布产物和测试证据到 `.oe/release/<id>/`，附统一 `SHA256SUMS` |
| `make test x86 all` | 依次构建镜像、`build-paths`、`runtime`、`evidence` |

视频插件测试需要 x86 镜像和本地 IPK。先构建镜像，再一起构建所需软件包。

```sh
make CONF= ONEKVM_MACHINE=onekvm-qemux86-64 build image
make CONF= ONEKVM_MACHINE=onekvm-qemux86-64 build package \
    onekvm-extension-vnc onekvm-extension-rustdesk onekvm-extension-rtsp \
    onekvm-extension-rdp onekvm-extension-sunshine onekvm-freerdp uriparser json-c
make CONF= ONEKVM_MACHINE=onekvm-qemux86-64 test x86 video
```

虚拟机通过扩展宿主安装本地插件。只有明确依赖系统 FreeRDP 的 RDP 0.1.2-r0 和
0.1.3-r0 软件包使用 opkg，测试摘要会注明。虚拟机将 RustDesk 客户端上限设为 2。
两个客户端分别通过回环地址连接，使用临时密码登录。测试从 IDR 帧开始检查两种协议的 H.264 图像边界
与时间戳，并确认第二路退出后第一路原连接仍能收帧。VNC 完成 RFB
初始化并检查画面尺寸与像素深度。RDP 协商 NLA。Sunshine 处理 Moonlight 省略
`phrase` 的配对请求。模拟视频后端仅支持 H.264。测试将 RTSP 偏好设为 H.265，
检查服务能否按实际编码声明并传输 H.264。每个客户端都要从 IDR 开始接收，
RTSP 同一张画面的所有切片共用一个时间戳。每次移除插件后都检查 systemd
记录的视频服务故障，同时检查虚拟机控制台是否记录了视频进程崩溃。
关机后再查一次控制台。

构建主机安装了 FFmpeg 时，同一命令会把五份视频都解码到各自最后一张完整画面，
覆盖第二路接入前、并发播放和第二路退出后。每份视频须无错误地解出至少 5 帧，
解码帧数须与收到的完整视频访问单元数量相同。RustDesk 的时间戳精度为毫秒，
不同的画面可能共用一个时间戳。测试单独检查时间戳是否持续增加，摘要分别列出
传输时间戳计数和解码帧数。
主机没有 FFmpeg 时，摘要会注明跳过解码。MJPEG 和实际客户端显示在实机验证。

次数用 `OE_X86_BOOT_RUNS`（默认 20）、`OE_X86_SMOKE_BOOT_RUNS`（默认 3）、
`OE_X86_AB_CYCLES`（默认 20）调整；`make help test x86` 列出全部子命令。手工启动
只读 snapshot：

```sh
make ONEKVM_MACHINE=onekvm-qemux86-64 dev shell
# 以下在 kas shell 中执行：
runqemu onekvm-image nographic slirp snapshot kvm
```

`make test qemu` 对当前机型执行 QEMU 冒烟启动，目前支持 PicoKVM。网络扩展的入网、
升级和重启回归见 [扩展 CI](docs/zh/extension-ci.md)。

### OE 元数据检查

按改动范围选择；正常构建会解析同一配置，不必再追加解析。

| 改动 | 检查入口 |
| --- | --- |
| 文档、宿主命令分发 | 宿主单元测试，不启动 OE |
| 应用或扩展源码 | 构建需要的包，不追加全量解析或 world 签名 |
| 单机型配方或配置 | `make ONEKVM_MACHINE=<机型> check machine` |
| 同时影响 x86 和 NanoKVM 的公共元数据 | `make check parse`，或只检查实际受影响的机型 |
| layer 注册、依赖或兼容性 | `make check layers`，也可指定 `distro` / `bsp` |

`yocto-check-layer` 在 `kas/check-layer.yml` 创建的独立 build 目录中运行，被测 layer
不得预先出现在 `BBLAYERS` 中。

### 宿主单元测试

`scripts/tests/` 是 Python `unittest` 测试，覆盖命令分发、`build.conf` 解析、kas
状态、软件源策略和部分配方脚本，不启动 OE，也没有 Make 入口：

```sh
python3 -m unittest discover -s scripts/tests                        # 全部
python3 -m unittest discover -s scripts/tests -p test_build_config.py  # 单个文件
```

依赖构建产物的用例在产物缺失时跳过。

### CI

| 工作流 | 触发 | 内容 |
| --- | --- | --- |
| `public-build.yml`（Public OE package build） | PR、推送到 `main`/`master`、手动 | 只用公开仓库准备 NanoKVM 源码，构建 Core、CLI、UI 和语言包 IPK，产物在运行的 Artifacts 中 |
| `oe-x86.yml`（OE x86_64 acceptance） | 手动或 `oe-x86-*` tag，仅 `onekvm/onekvm-distro` | 在 self-hosted runner 上执行 `make test x86 all`，再构建视频插件包并执行 `make test x86 video` |

手动运行时勾选 `video_only`，可构建镜像并只跑视频检查，跳过发布证据上传。
两种模式都使用 `kas/components-extensions.lock` 中固定的五个视频插件提交。
运行成功后，可从该次运行的 Artifacts 下载 `onekvm-oe-x86-video-<run_id>-<attempt>`，
查看测试摘要、IPK 校验值和每份录像的帧数。该产物不含录像和虚拟机控制台日志。

在本地验证候选插件时，构建包前可将 `ONEKVM_DEBUG_WORKTREES` 设为对应仓库名，
例如 `ONEKVM_DEBUG_WORKTREES=onekvm-extension-rtsp`。

x86 工作流的 runner 需要 Docker 或 Podman、至少 80 GiB 可用空间和可写 `/dev/kvm`，
标签为 `onekvm-oe-x86`。在 runner 主机安装 FFmpeg 可检查 H.264 解码结果。未安装时，
工作流仍检查协议和视频传输，摘要会注明跳过解码。
仓库变量 `ONEKVM_CI_WORKSPACE` 指向 runner 上的源码工作区，
其中须有私有层、配方使用的同级 Git 仓库、`kas/components.lock` 固定的提交和 QEMU 桌面
rootfs。x86 本地镜像从 runner 的 `onekvm-ui` 仓库读取 UI 配方固定的提交，
该提交可在任意分支。runner 上有私有源码，而 fork 的 PR 可以自带工作流并指定任意 runner 标签，
因此：

- runner 只登记在仅允许本仓库使用的 runner 组；
- 外部贡献者的工作流一律先经批准再运行；
- 批准前检查 PR 是否新增或修改了 `.github/workflows/`。

## 目录

| 路径 | 内容 |
| --- | --- |
| `scripts/` | Make 和 kas 调用的脚本；`scripts/x86/` 为 x86 验收脚本，`scripts/tests/` 为宿主单元测试 |
| [`tools/`](tools/README.zh-CN.md) | 手动运行的工具：延迟时钟、媒体帧率客户端、设备诊断、NFS 安装等 |
| [`docs/`](docs/zh/README.md) | 设计与流程文档（中英双语），见下节 |

## 文档

| 主题 | 文档 |
| --- | --- |
| 构建与开发 | [调试构建](docs/zh/debug-build.md)、[组件配方](docs/zh/component-owned-oe-recipes.md)、[补丁归属](docs/zh/oe-patch-ownership.md)、[包架构](docs/zh/package-architectures.md)、[Core 预编译包](docs/zh/core-prebuilt.md)、[Core PGO](docs/zh/core-pgo.md)、[硬件优化](docs/zh/hardware-optimization.md)、[屏幕 App 构建](docs/zh/screen-app-build.md) |
| 签名与更新 | [启动信任链](docs/zh/boot-trust.md)、[发布验证算法](docs/zh/verification-policy.md)、[安装镜像签名](docs/zh/install-image-signing.md)、[内核模块身份](docs/zh/kernel-module-identity.md)、[可选内核模块持久化](docs/zh/kernel-module-persistence.md)、[扩展 CI](docs/zh/extension-ci.md) |
| 系统服务 | [诊断服务](docs/zh/diagnostics.md)、[网络上线判定](docs/zh/network-online.md)、[默认 NTP](docs/zh/ntp-defaults.md) |
| NanoKVM | [早期启动](docs/zh/nanokvm-early-boot.md)、[启动压缩](docs/zh/nanokvm-boot-compression.md)、[可选 SDIO 空闲管理](docs/zh/nanokvm-sdio-idle.md) |
| NanoKVM Pro | [A/B 与 Recovery](docs/zh/nanokvm-pro-ab-recovery.md)、[SD 镜像](docs/zh/nanokvm-pro-sd.md)、[硬件加密](docs/zh/nanokvm-pro-crypto.md)、[本地输入](docs/zh/nanokvm-pro-input.md)、[watchdog](docs/zh/nanokvm-pro-watchdog.md)、[无线](docs/zh/nanokvm-pro-wireless.md) |
| NanoKVM Go | [启动](docs/zh/nanokvm-go-boot.md)、[启动故障恢复](docs/zh/nanokvm-go-recovery.md) |

## 许可证与安全报告

本项目自有的 layer、脚本和文档使用 [GNU GPLv3 许可证](LICENSE)。组件的许可证以其仓库和
配方为准：`onekvm-ui` 为 `GPL-3.0-only`，`onekvm-video-v4l2` 为 `GPL-2.0-or-later`，
Core、厂商固件和 SDK 二进制按配方标记为 `CLOSED`。漏洞报告方式见
[SECURITY.zh-CN.md](SECURITY.zh-CN.md)。
