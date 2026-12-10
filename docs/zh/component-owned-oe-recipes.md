# 组件自带 OpenEmbedded 配方

[English](../en/component-owned-oe-recipes.md) | 简体中文

组件仓库维护自身源码、配方和打包文件。distro 负责版本锁、公共 class、BSP、
镜像组合、签名与软件源。源码修复直接提交到归属仓库，不用 OE patch 修改自有源码。

## Layer 与版本锁

组件 layer 位于仓库的 `oe-recipes/`，配方放在 `recipes-onekvm/<组件>/`。每个 layer
声明唯一集合名、实际依赖，以及与 distro layer 相同的 `LAYERSERIES_COMPAT`。公共
`onekvm-extension.bbclass` 留在 distro，避免组件复制或循环依赖。扩展校验和打包
所用的 Python 代码位于 [`meta-onekvm/lib/onekvm/extension.py`](../../meta-onekvm/lib/onekvm/extension.py)。

| 锁文件 | 内容 | 加载时机 |
| --- | --- | --- |
| `kas/components.lock` | 系统镜像所需的组件 | 每次构建 |
| `kas/components-machines.lock` | 特定机型的系统组件 | 对应机型的系统配置，或请求的配方、调试源码匹配时 |
| `kas/components-extensions.lock` | 公开的可选扩展 | 请求的配方、扩展或调试源码匹配时 |
| `kas/components-local.lock` | 本机自己开发的扩展；不进 Git，可不存在 | 同可选锁 |

可选私有层存在时，构建入口还读取它自带的组件锁，规则与可选锁相同。

`kas/components-local.lock` 用于构建尚未登记到上述锁的扩展仓库，例如第三方开发者
自己的扩展：仓库放在工作区（与 `onekvm-distro` 同级），在此文件加一行即可用
`make build extension <key>` 构建，不必修改受版本控制的锁。URL 写
`file:///sources/<仓库>`；只用调试源码构建时 commit 可写 40 个 `0`。同一仓库不得同时出现在
其他锁中。可用 `ONEKVM_LOCAL_COMPONENT_LOCK=<绝对路径>` 改用其他文件，`make config show`
显示当前使用的路径。

每行用 `|` 分隔：

| 列 | 内容 |
| --- | --- |
| 1 | key，扩展可用 `make build extension <key>` 构建 |
| 2 | 仓库名，也是工作区目录名和调试源码名 |
| 3 | 获取 URL；`file:///sources/<仓库>` 表示从工作区检出获取 |
| 4 | 固定 commit（40 位） |
| 5 | layer 路径 |
| 6 | 配方 PN，逗号分隔 |
| 7 | 可选：发布分支，kas 和配方从该分支获取固定提交（仅 HTTPS URL） |
| 8 | 仅机型锁和可选锁：额外触发加载该 layer 的配方或目标，如运行时配方或 `packagegroup-onekvm-feed-tools` |
| 9 | 仅机型锁：默认加载该 layer 的机型，逗号分隔 |

`make build extension <ID>`、`make build package <PN>`、`make feed build` 和调试源码
会加载匹配的可选 layer。进入 shell 做配方维护时，用 `ONEKVM_COMPONENT_TARGETS`
预先加载：

```sh
ONEKVM_COMPONENT_TARGETS=onekvm-extension-ddns make dev shell
```

`scripts/generate-component-kas.sh` 据此生成 kas layer 登记，并为每个配方设置
`ONEKVM_COMPONENT_SRCREV` 和 `ONEKVM_COMPONENT_GIT_URI`；生成文件只在 `.oe/` 中。
组件配方从这两个变量取源码，不硬编码自身提交。发布的配方与自有源码必须来自同一
固定提交，不使用 `AUTOREV`、本机 `HEAD` 或永久 `externalsrc`。

多源码配方区分组件与第三方 revision，保留 `SRCREV_FORMAT`。例如 MMF backend、
runtime、modules 共用组件 layer，但 runtime 的 Sophgo MPI、sensor、osdrv 源码和
modules 的 osdrv 源码各自锁定，不得用 backend 的提交覆盖。内核由 distro 的 BSP
layer 集成。

调试工作树和固定提交的本地 mirror 见 [调试构建](debug-build.md)。

## 扩展程序依赖

扩展直接用 `RDEPENDS` 依赖实际程序包，不增加只聚合依赖的 `${PN}-runtime`。编译
依赖和 `RPROVIDES` 不能替代可安装载荷。该规则适用于全部扩展与机型。

| 扩展 | 程序包 | 提供方 |
| --- | --- | --- |
| Tailscale | `tailscale` | meta-networking 配方加扩展仓库的 bbappend |
| ZeroTier | `zerotier-one` | 扩展配方的子包 |
| NetBird | `netbird` | 扩展配方的子包 |
| EasyTier | `easytier` | 扩展配方的子包 |
| Rathole | `rathole` | 扩展配方的子包 |
| VNT | `vnt` | 扩展配方的子包 |
| FRP | `frpc` | 扩展仓库中的独立配方 |
| Cloudflare Tunnel | `cloudflared` | 扩展仓库中的独立配方 |
| Pangolin | `pangolin-newt` | 扩展仓库中的独立配方 |
| NPS | `npc` | 扩展仓库中的独立配方 |
| DDNS | `ddns-go` | 扩展仓库中的独立配方 |

- 程序的 Go modules、crates 和许可证随提供它的配方维护。
- 控制器使用程序的安装路径；扩展宿主管理 daemon 生命周期，不另起第二份服务。
- Tailscale 依赖含程序的 `tailscale` 包，不依赖只含服务配置的 `tailscaled` 子包。
- Samba runtime 含特权 manager、unit 和配置，是实际服务包，应保留。
- 拆分或改名程序包时处理旧包退出、文件所有权和安装顺序，按需设置替换、冲突和
  版本约束。软件源和离线 `.ipks` 必须能解析直接依赖；不用宽泛的清理脚本删除
  共享程序。

## 可选只读运行时镜像

API v2 扩展配方可以继承 `onekvm-extension-runtime-image`：

- 安装任务照常把清单、页面和清单引用的入口程序放在
  `${D}${ONEKVM_EXTENSION_ROOT}`。
- 私有程序、库和资源安装到
  `${ONEKVM_EXTENSION_RUNTIME_IMAGE_ROOT}${ONEKVM_EXTENSION_RUNTIME_PREFIX}` 下的
  `bin/`、`lib/`、`share/`。只能使用普通文件和可读、可遍历的目录。
- 运行时通过 `/usr/lib/onekvm/extensions/<id>/` 访问私有载荷。依赖系统程序或库时
  仍在 `RDEPENDS` 声明对应包。

class 生成 SquashFS（SG2002 用 LZ4，其他机型默认 gzip），从目标配置写入
`extension-release.<id>` 的 OS ID、系统版本和架构，把 `runtime/<id>.raw` 及其
SHA-256 写入清单，并自动依赖宿主能力包 `onekvm-extension-runtime-image`。旧系统
需先通过签名系统更新获得该能力。

用 `make ONEKVM_MACHINE=<机型> build extension <ID>` 和 `make feed stage` 生成签名
软件包源；设备信任该源后，可在插件市场安装或运行 `onekvm-extension install <ID>`。
本地 IPK/IPKS 和 Web 上传限制为 32 MiB，更大的扩展通过签名源安装。作者示例见
onekvm-extension-example 仓库的 `examples/runtime-image/`。

## 归属

- 扩展配方位于各自仓库的组件 layer。distro 只保留 x86 测试机用的 smoke fixture
  （`meta-qemu/meta-qemux86-64/recipes-onekvm/extensions/smoke`）和 NPU 运行时等少数配方。
- NanoKVM machine、firstboot、recovery 和 RAUC health 的源码分别归 machine、
  recovery 和 system-lifecycle 仓库，配方由 distro 和 BSP layer 集成。
- 扩展宿主 `onekvm-extension-host`（Rust）提供宿主、CLI、systemd/D-Bus 策略及受信
  软件源配置。旧 manager 包名和命令只为升级兼容保留，新镜像直接依赖 host。
- 防火墙规则由系统 nftables 安装，内核模块包由 BSP 按机型提供。

把配方迁入组件 layer 时，同一批改动移除旧 provider 并启用新 layer，保持每个 PN
只有一个归属；核对版本、架构、依赖、载荷路径、许可证、QA、固定提交构建和设备
升级。统一同仓库多个 PN 的 revision 前先比较实际消费的文件。归属迁移与功能升级
分开提交。
