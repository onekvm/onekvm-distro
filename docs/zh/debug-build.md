# 调试构建

[English](../en/debug-build.md) | 简体中文

调试构建直接用本地 Git 工作树生成 IPK，可包含 staged、unstaged 和 untracked
改动，不要求先提交。它不修改配方的 `SRCREV`、`PR`，也不向 `kas/` 写入覆盖。
不选择调试源码时，构建严格使用配方和组件锁固定的 revision。

## 基本规则

- 本项目维护的非内核源码直接改源码仓库，用 `ONEKVM_DEBUG_WORKTREES` 调试，
  不新增 OE patch。Linux 内核和 U-Boot 可用 OE patch，见
  [补丁归属](oe-patch-ownership.md)。
- 普通构建只走 Make。单次指定机型写成 `make ONEKVM_MACHINE=<机型> ...`；
  `ONEKVM_MACHINE=... make ...` 会被 `.env` 覆盖。
- 复用机型已有的 build 目录，同目录任务等待锁。不为临时打包或解析检查另建目录、
  改锁或另起容器。

三个层级互相独立：

| 层级 | 位置 | 内容 |
| --- | --- | --- |
| 机型状态 | `.oe/<机型>/` | 生成的 kas 片段、revision 文件、签名材料 |
| OE build | `mk/machines.mk` 中的 `MACHINE_BUILD_DIR_<机型>`（容器内 `/work/build*`，宿主 `.oe/build*`） | 解析缓存、sysroot、编译与部署输出 |
| 调试编译目录 | `${WORKDIR}/onekvm-debug-build/<PN>/<ID>` | 选定工作树的 externalsrc 编译产物 |

`ONEKVM_KAS_STATE_REL` 只改变机型状态目录，必须位于 `.oe/` 内。它不替代按
`KAS_BUILD_DIR` 加的构建锁。

## 选择调试源码

### 单次：`ONEKVM_DEBUG_WORKTREES`

值用逗号分隔。`<仓库>` 使用工作区中该仓库的当前内容；`<仓库>=<来源>` 使用下表的
来源；`<仓库>=off` 关闭 `build.conf` 中的同名设置。

```sh
ONEKVM_DEBUG_WORKTREES=onekvm-ui \
    make build package onekvm-ui

ONEKVM_DEBUG_WORKTREES=onekvm-ui,onekvm-video-soph-mmf \
    make ONEKVM_MACHINE=onekvm-nanokvm build package onekvm-ui onekvm-video-soph-mmf

ONEKVM_DEBUG_WORKTREES=onekvm-extension-host \
    make build extension host

ONEKVM_DEBUG_WORKTREES=linux-6.18-sg200x \
    make ONEKVM_MACHINE=onekvm-nanokvm build kernel
```

### 构建配置文件

按机型长期使用的设置和调试源码写在仓库根目录的 `build.conf`（不进 Git）。从
[`build.conf.example`](../../build.conf.example) 复制：

```ini
[common]
component_local_mirror = yes

[onekvm-nanokvm-go]
debug.linux-6.18-ax620e = current
debug.onekvm-ui = feat/my-branch
```

`[common]` 对所有机型生效，`[<机型>]` 逐项覆盖。机型段名须是 `mk/machines.mk`
登记的机型。未知的段、设置或取值让所有 Make 命令在启动构建前报错并给出行号。

| 设置 | 取值 | 对应变量 |
| --- | --- | --- |
| `machine` | 已登记机型，只能写在 `[common]` | `ONEKVM_MACHINE` |
| `edition` | `standard`、`pro` | `ONEKVM_EDITION` |
| `release_channel` | `preview`、`stable` | `ONEKVM_RELEASE_CHANNEL` |
| `component_local_mirror` | `yes`、`no` | `ONEKVM_COMPONENT_LOCAL_MIRROR` |
| `jobs` | 正整数（默认 `$(nproc)`） | `ONEKVM_JOBS` |
| `bb_number_threads` | 正整数（默认继承 `jobs`） | `ONEKVM_BB_NUMBER_THREADS` |
| `parallel_make_jobs` | 正整数（默认继承 `jobs`） | `ONEKVM_PARALLEL_MAKE_JOBS` |
| `zstd_threads` | 正整数（默认 `min($(nproc), 8)`） | `ONEKVM_ZSTD_THREADS` |
| `bb_pressure_max_memory` | 非负整数（默认 `20000`，`0` 关闭） | `ONEKVM_BB_PRESSURE_MAX_MEMORY` |
| `rust_cache` | `yes`、`no`（默认 `yes`） | `ONEKVM_RUST_CACHE` |
| `rust_cache_size` | 大小，如 `200G`、`50GiB` | `ONEKVM_RUST_CACHE_SIZE` |
| `sstate_mirrors` | `off` 或逗号分隔的 `http(s)` / `file` 镜像基础 URL | `ONEKVM_SSTATE_MIRRORS` |
| `bb_hashserve_upstream` | `off`、`host:port` 或 `ws(s)://...` | `ONEKVM_BB_HASHSERVE_UPSTREAM` |
| `debug.<仓库>` | 见下表 | `ONEKVM_DEBUG_WORKTREES` |

调试源码的来源：

| 来源 | 使用的源码 |
| --- | --- |
| `current` | 工作区中该仓库的当前内容，含未提交改动 |
| `<分支>` | 该仓库的本地分支。已有工作树检出该分支时直接使用，否则构建时在 `.oe/worktrees/<仓库>/<分支>` 创建并复用 |
| `/绝对路径` | 任意目录 |
| `off` | 在机型段关闭 `[common]` 中的同名设置 |

分支必须已在本地存在；入口不 fetch，也不切换已有检出。路径不能含空白、`|`、`,`
或通配符。

优先级（调试源码除外）：Make 命令行 > 环境变量 > `[<机型>]` > `[common]` >
`.env` > 默认值。同一变量同时出现在环境变量和 `.env` 时以 `.env` 为准，单次覆盖
请用命令行参数。`make config machine` 只写 `.env`；`build.conf` 设置了 `machine`
时会提示以它为准。`ONEKVM_DEBUG_WORKTREES` 在 `build.conf` 之上追加或覆盖。

```sh
make CONF=build.go.conf build image sd      # 换用其他配置文件
make CONF= build package onekvm-ui          # 本次不读配置文件
```

`CONF=` 只在 Make 命令行生效，相对路径按执行 make 的目录解析。环境变量和 `.env`
中改用 `ONEKVM_BUILD_CONF=<文件>`。`build.<名字>.conf` 同样不进 Git。

`make config show` 列出生效的设置和每个调试源码（`DEBUG_SOURCE=<仓库> <来源>
<路径>`）；尚未创建的分支工作树标注 `(created by the next build)`。

源码工作区默认是 `onekvm-distro` 的上级目录；linked worktree 位于其他位置时取主
检出的上级目录。需要其他工作区时设置 `ONEKVM_WORKSPACE_DIR`。

## 支持的仓库

仓库名是工作区中的目录名，`current` 读取 `<工作区>/<仓库>`。`make workspace setup` 只克隆
配方直接读取的仓库；调试组件仓库前先自行克隆到工作区。

- **组件仓库**：`kas/components.lock`、`kas/components-machines.lock`、`kas/components-extensions.lock`（以及可选
  私有层的组件锁和不进 Git 的 `kas/components-local.lock`）登记的每个仓库都可直接使用。覆盖的配方取该行的 `recipes` 列，
  组件 layer 也改从工作树加载。新增组件只需登记到锁中；自己开发、不打算登记的扩展写入
  `kas/components-local.lock`，见[组件自带 OpenEmbedded 配方](component-owned-oe-recipes.md)。
- **其他仓库**：内核、machine、视频后端、驱动、U-Boot 等的映射写在
  `scripts/kas.sh` 的 `case "$source_repo"` 中。

传入不支持的值时，`scripts/kas.sh` 在启动容器前打印全部支持项并以状态码 2 退出。

`onekvm-core` 的调试源码和开发仓库只对可选私有层中的源码配方有效；公开构建使用
[预编译 Core](core-prebuilt.md)。

需要注意的映射：

| 仓库 | 行为 |
| --- | --- |
| `onekvm-u-boot` | 按机型覆盖：PicoKVM `onekvm-picokvm-uboot`，NanoKVM Pro `ax620e-uboot`，其他 `onekvm-go-uboot` |
| `linux-6.18-sg200x` | 注入 `linux-sophgo`（`SOPHGO_KERNEL_SOURCE` 指向工作树），defconfig 和配置片段仍取自配方，不加调试 PR 后缀 |
| `linux-6.18-ax620e` | 注入 `linux-ax620e`，内核 release 后缀取工作树 `HEAD`（见下文） |
| `osdrv-sg200x` | 只覆盖 `onekvm-video-soph-mmf-modules` 的驱动源码；同时改模块配方或加载脚本时再加 `onekvm-video-soph-mmf` |
| EasyTier、Rathole、VNT、NetBird、ZeroTier、JetKVM Cloud 扩展 | 第三方运行时仍按配方下载、解包和打补丁；入口通过 `ONEKVM_EXTENSION_SOURCE` 只替换 OneKVM 控制器、清单和网页资源 |

网络扩展的 `ONEKVM_EXTENSION_SOURCE_REV` 记录工作树 tree ID，并进入编译或安装
任务签名，控制器和清单修改会触发重新打包。

### AX620E 内核 release

NanoKVM Pro／Go 的内核 release 为 `<内核版本>-onekvm-<7 位哈希>`。`uname -r`、
`/lib/modules/<release>/`、模块包名和 vermagic 都使用它。固定构建用 kernel.org
源码包的校验值和 `linux-ax620e` 按顺序应用到该机型的补丁计算后缀。
调试 `linux-6.18-ax620e` 时取工作树 `HEAD` 的前 7 位，已跟踪文件有未提交改动时
加 `-dirty`。模块配方从已构建的内核读取 release。

## 组件锁与本地 mirror

组件配方有两份输入：固定提交中的 layer 和配方编译的源码，正式构建由组件锁同时
锁定。验证已提交但尚未推送的组件提交时，用本地 mirror：

```sh
ONEKVM_COMPONENT_LOCAL_MIRROR=1 \
    make build extension wake-on-lan
```

kas 仍 checkout 锁中的 commit，只是从工作区的同名仓库获取，不读浮动 `HEAD`；锁中的
组件仓库都须已克隆到工作区。
启用本地 mirror 时，MMF 模块配方也会从工作区的 `osdrv-sg200x` 仓库获取配方固定的提交。
组件还有未提交改动时再加调试源码；锁中引用其他未推送提交时两个变量同时使用：

```sh
ONEKVM_COMPONENT_LOCAL_MIRROR=1 \
ONEKVM_DEBUG_WORKTREES=onekvm-extension-wake-on-lan \
    make build extension wake-on-lan
```

生成的组件片段在 `.oe/<机型>/onekvm-components.yml`，不写回 `kas/`。发布 CI 不得
设置 `ONEKVM_COMPONENT_LOCAL_MIRROR`。

容器启动前，`scripts/seed-git-mirrors.sh` 把 `.oe/downloads/git2` 中 OneKVM
GitHub 仓库镜像的分支快进到工作区同名仓库的同名分支。分叉的分支和没有本地检出的
仓库仍由 BitBake 拉取。发布前用 `ONEKVM_SEED_GIT_MIRRORS=0` 确认固定提交都能从
GitHub 获取。

### 屏幕源码

`kas/components-machines.lock` 固定屏幕设备 layer 和服务源码。`onekvm-screen-ui-native`
从同一提交安装共享 SDK，也可供未加载设备 layer 的扩展使用。

| 模式 | 屏幕 layer、服务与 SDK 源码 |
| --- | --- |
| 本地 mirror | 从工作区的 `onekvm-screen-display` 读取固定提交 `750aa4f`。本地 Git URL 使用 `nobranch=1`，该提交可保留在 `public-main`。 |
| GitHub | 从 `main` 获取同一固定提交。`750aa4f` 进入 GitHub `main` 之前，此模式无法获取该提交。 |
| `ONEKVM_DEBUG_WORKTREES=onekvm-screen-display=<分支或路径>` | layer、服务和 SDK 使用选定工作树，服务和 SDK 通过 `externalsrc` 构建。 |

PocketJS 编译器和屏幕宿主的 Cargo Git 依赖均使用各自声明的 Git 地址。构建屏幕
宿主前，确认这些地址能获取配方和 `Cargo.lock` 固定的提交。

屏幕公开时，把 `750aa4f` 发布到 GitHub `main`，本地验证配置可以停用 mirror 与调试
工作树。发布同一提交时保留现有的固定点、远程 `branch=main` 和本地 `nobranch=1`。
若改为发布另一个提交，同时更新机型锁和 SDK 配方的后备 `ONEKVM_COMPONENT_SRCREV`。

## 开发仓库

源码还没有工作树时，用 `make dev repo create` 从配方释放一个长期开发仓库。它在
所选机型环境中调用 `devtool modify`，按配方固定的 `SRCREV` 解包并应用配方补丁，
再解除临时 devtool workspace。默认配方是当前机型的 `virtual/kernel`，默认目录是
`.oe/dev-sources/<实际 PN>/`：

```sh
make dev repo create
make dev repo create RECIPE=onekvm-ui
make dev repo create RECIPE=virtual/kernel DIR=/path/to/linux-sophgo
make dev repo list
make dev repo reset RECIPE=virtual/kernel
```

- `DIR` 可用绝对路径或相对仓库根目录的路径，目标须不存在或为空。路径允许空格，
  不能含 `#`、`|`、`$`、反斜线或冒号。
- 成功后 `.env` 增加一行映射，例如
  `ONEKVM_DEV_REPO_linux_sophgo=linux-sophgo|virtual/kernel|/path/to/linux-sophgo`。
- 之后的 `make build ...`、`make dev shell`、`make check machine` 和
  `make config kernel` 自动把映射作为 `externalsrc`，片段生成在
  `.oe/<机型>/onekvm-dev-repos.yml`，revision 后缀为 `.dev<UTC 时间>`。
- 同一配方同时被 `ONEKVM_DEBUG_WORKTREES` 选中时，以调试源码为准。
- `reset` 也接受实际 PN，只从 `.env` 删除映射，不删除源码。

## 内核配置

`make config kernel` 在所选机型的 OE 环境中打开内核菜单，并把相对构建基线的差异
保存到 `.oe/menuconfig/<机型>.cfg`。本地内核工作树中有固定 revision 尚未包含的
Kconfig 选项时，把该工作树作为调试源码：

```sh
ONEKVM_DEBUG_WORKTREES=linux-6.18-sg200x make config kernel
```

## 构建与产物

`make build package` 和 `make build extension` 对目标执行 `package_write_ipk`，
随后执行 `do_rm_work`，只留下 `temp/` 日志。externalsrc 调试配方和其他列入
`RM_WORK_EXCLUDE` 的配方保留工作目录和增量编译缓存。这两条命令不构建完整镜像；
镜像用 `make build image`。

```sh
make ONEKVM_MACHINE=onekvm-nanokvm-pro build package onekvm-core onekvm-ui
make ONEKVM_MACHINE=onekvm-nanokvm build package mmf     # 机型别名
make build extension rustdesk                            # 锁中的 key、host 或完整 PN
```

IPK 位于 `make config show` 显示的 build 目录下：
`.oe/<build 目录>/tmp/deploy/ipk/<包架构>/`。调试包的 revision 为
`<配方 PR>.debug<UTC 时间>`。

## 变更检测

- `scripts/kas.sh` 用临时 Git index 对整个工作树计算 tree ID。已跟踪、staged、
  新增和删除的文件都会改变 ID；被 Git 忽略的文件不参与。真实 index 不受影响。
- 每个配方最近的 tree ID、工作树身份和构建号保存在 `.oe/<机型>/debug-worktrees/`。
  内容和工作树身份都不变时复用同一 revision，否则分配单调递增的 UTC 时间戳。
- 随源码变化的值（调试/开发 revision 后缀、调试编译目录 ID、网络扩展源码 revision、
  AX620E 内核 release 后缀）写入 `.oe/<机型>/revisions/<PN>`。
  `meta-onekvm/classes/onekvm-debug-revision.bbclass` 读取该文件并登记为解析依赖，
  源码变化只重新解析该配方。
- 生成的片段 `.oe/<机型>/onekvm-debug-worktrees.yml` 只向请求的配方注入
  `externalsrc`。工作区以只读挂载，选中的仓库另加读写挂载，供 OE 写
  `oe-devtool-tree-sha1-*`。
- OE 不为 externalsrc 配方生成 sstate。源码不变时后续构建复用 task stamp。

每个工作树的实际路径对应一个编译目录。切到另一工作树时使用它自己的产物。在同一
工作树内编辑或检出其他提交可增量编译，只提交已经构建过的内容会复用任务。没有
Git 元数据的绝对路径来源在内容变化后重新配置和编译，支持保留旧时间戳的源码副本。

首次使用按路径区分的编译目录时，配方会构建一次。运行
`make dev prune-debug-builds DRY_RUN=1` 可预览当前机型可清理的目录。去掉 `DRY_RUN=1`
后执行清理。源码目录已经删除且能核对原父目录时才会清理。父目录缺失、无法访问或
其所在文件系统已经卸载时，产物会保留。缺少父目录记录的缓存也会保留。

如果已确认旧版按提交生成的缓存所用源码已删除，且原父目录所在的文件系统已挂载，
可提供原仓库名、规范绝对路径、完整提交号和原父目录身份来预览清理。

```sh
LEGACY_DEBUG_REPO=onekvm-ui LEGACY_DEBUG_SOURCE=/path/to/removed-worktree \
    LEGACY_DEBUG_HEAD=0123456789abcdef0123456789abcdef01234567 \
    LEGACY_DEBUG_PARENT_ID="$(stat -Lc '%d:%i' -- /path/to)" \
    make dev prune-debug-builds DRY_RUN=1
```

旧来源没有 Git 元数据时用 `LEGACY_DEBUG_HEAD=-`。使用创建旧目录时的 distro 检出和
机型设置。清理仍存在的工作树留下的旧缓存，可用原构建设置进入 `make dev shell`，
执行 `bitbake -c clean <PN>`。它会清理该配方的整个工作目录，下次构建重新生成产物。

## 缓存与工具链

### C/C++

C/C++ 目标配方继承 OE 的 `ccache` class，工具由 `ccache-native` 提供。共享目录为
`SSTATE_DIR` 同级的 `ccache`（默认 `.oe/ccache`），按目标架构和配方分目录。
`bitbake -c cleanccache <PN>` 或 `cleanall` 清除对应缓存。可设置 `CCACHE_TOP_DIR`
改位置，`CCACHE_DISABLE = "1"` 或 `CCACHE_DISABLE:pn-<PN> = "1"` 关闭。

### Rust、Go、Node.js 工具链

默认使用官方预编译发布包。`ONEKVM_TOOLCHAIN=prebuilt|source` 统一选择，
`ONEKVM_RUST_TOOLCHAIN`、`ONEKVM_GO_TOOLCHAIN`、`ONEKVM_NODE_TOOLCHAIN` 单独覆盖，
例如 `make ONEKVM_RUST_TOOLCHAIN=source build extension host`。切换会改变任务
签名，依赖的配方随之重编；`source` 在没有 sstate 时需先编译工具链。

| 语言 | `prebuilt`（默认） | `source` |
| --- | --- | --- |
| Rust | `onekvm-rust-bin-native` 和官方标准库 `onekvm-rust-std` | `rust-native`、`cargo-native`、`libstd-rs` |
| Go | `onekvm-go-modern-native` | `go-cross`、`go-runtime` |
| Node.js | `nodejs-bin-native` | `nodejs-native` |

- 预编译 Rust 使用官方内置目标（如 `riscv64gc-unknown-linux-musl`），仍动态链接
  系统 musl 和 libgcc_s。ARMv7 的 `neon`、`thumb-mode` 未稳定 target feature 提示
  属预期。没有官方标准库的 tune 和需要 `profiler_builtins` 的插桩 PGO 仍由
  `libstd-rs` 编译标准库。预编译 Rust 版本与 OE 的 Rust 一致，选择逻辑见
  `meta-onekvm/classes/onekvm-rust-toolchain.bbclass`。
- 单个配方需要 OE 的 Go 工具链时设 `ONEKVM_GO_OE_TOOLCHAIN = "1"`。
- 调试和正式 Core 使用 Core 仓库中同一套 `[profile.release]`。不要用
  `DEBUG_BUILD`、`CARGO_PROFILE_RELEASE_*` 或改 LTO、codegen-units 换编译时间。

### Rust 缓存

distro 全局继承 `onekvm-rust-cache`，作用于所有继承 `cargo_common` 的配方（含
native/SDK 配方），`cargo-native`、`rust` 和 sccache 自身除外。

| 缓存 | 位置与行为 |
| --- | --- |
| Cargo 下载 | 关闭 BitBake vendoring 的配方用 `${WORKDIR}/cargo-home`；vendoring 配方沿用 OE 的 `UNPACKDIR/cargo_home` |
| Cargo 产物 | `${B}/target` 跨 reconfigure 和失败重试保留 |
| rustc 结果 | sccache，默认 `SSTATE_DIR` 同级的 `sccache`，上限 200 GiB，跨机型、配方和 build 目录共享 |

OE 生成的 target JSON 和标准库内容进入缓存键，变化时 Cargo 产物失效。每个配方在
`do_compile` 期间通过独立 Unix socket 使用自己的 sccache 服务，成功后输出统计并
停止服务，失败遗留的服务在下次编译前回收；统计见该配方的 `temp/log.do_compile`
和 `temp/sccache-stats.json`。已有 `RUSTC_WRAPPER` 的配方只应用 Cargo 目录保留。
`bitbake -c clean` 和 `rm_work` 清除配方内的 Cargo 缓存，不清除 sccache。

```bitbake
ONEKVM_RUST_CACHE_SIZE = "200G"
ONEKVM_RUST_CACHE_DIR = "/work/sccache"
# 全局关闭，或仅关闭某个配方：
# ONEKVM_RUST_CACHE = "0"
# ONEKVM_RUST_CACHE:pn-onekvm-extension-host = "0"
```

缓存目录必须在构建容器的可写挂载中；默认路径无需额外挂载。

### Web

`onekvm-ui` 和继承 `onekvm-web` 的扩展共用 `SSTATE_DIR` 同级的 `web-cache`
（默认 `.oe/web-cache`）中的 Corepack 缓存和 pnpm store。
请随源码提交 `pnpm-lock.yaml`。构建使用 `package.json` 指定的 pnpm 版本执行
`pnpm install --frozen-lockfile`。旧版源码只有 `package-lock.json` 时，
先在构建副本中执行 `pnpm import`，源码工作树保持不变。

### 共享目录与清理

- 所有 build 目录共用 `.oe/downloads` 和 `.oe/sstate-cache`；hash equivalence
  数据库也在共享 sstate 目录（`BB_HASHSERVE_DB_DIR`）。不要在 build 目录内另建
  `downloads` 或 `sstate-cache`。
- 只有 `onekvm-` 开头的配方生成 `-dbg` 包，所有配方都不生成 `-src` 包
  （`meta-onekvm/conf/distro/onekvm.conf`）。
- 每次容器退出后（含失败），`scripts/kas.sh` 在构建锁内清理：

| 对象 | 默认保留 | 变量（`0` 全部保留） |
| --- | --- | --- |
| 该 build 目录未使用的解析缓存 `bb_cache*.dat.*` | 7 天 | `ONEKVM_PARSE_CACHE_DAYS` |
| 该 build 目录的 `tmp/buildstats/<时间>` | 7 天 | `ONEKVM_BUILDSTATS_DAYS` |
| 共享 sstate 中未被读取的对象（每天最多扫描一次） | 30 天 | `ONEKVM_SSTATE_DAYS` |

每份解析缓存约 1 GiB，配置哈希变化（换调试仓库组合或 kas 配置）才产生新的一份；
改调试源码或内核提交不会。`make workspace clean` 会广泛删除共享构建输出，不作为
日常清理步骤。

## 检查生效配置

普通源码修改无需额外执行 `bitbake -e` 或全量解析。新增工作树映射、修改注入逻辑
或排查配置异常时，先查看 `.oe/<机型>/` 下生成的片段，再进入同机型的 shell：

```sh
ONEKVM_DEBUG_WORKTREES=onekvm-ui \
    make ONEKVM_MACHINE=onekvm-nanokvm dev shell
# 以下在 kas shell 中执行：
bitbake -e onekvm-ui | sed -n '/^EXTERNALSRC=/p;/^PR=/p;/^S=/p;/^B=/p'
```

预期 `S="/sources/onekvm-ui"`，`PR` 以 `.debug<时间>` 结尾。

修改 `scripts/kas.sh` 的注入逻辑后，按影响范围确认：

1. 只有请求的配方得到 `EXTERNALSRC`，`S`、`B` 和调试 `PR` 正确。
2. `package_write_ipk` 成功，IPK 文件名带调试 revision。
3. 源码不变时重复构建不重跑配方任务；新增或删除未跟踪文件会改变 revision。
4. 不选择调试源码时不产生覆盖；不支持的仓库名以状态码 2 退出。

命令分发和配置解析的宿主侧单元测试在 `scripts/tests/`（如 `test_make_commands.py`、
`test_build_config.py`、`test_kas_state.py`），不启动 OE。

跨仓校验通过 `make test extension-policy` 运行。先在 `build.conf` 或
`ONEKVM_DEBUG_WORKTREES` 中明确选择已有的宿主和 DevKit 工作树。该命令使用同一套
调试选择逻辑读取两份源码，与 distro 的依赖规则作比较。缺少任一工作树时命令报错。

## 部署

调试产物是应用 IPK。应用调试周期不改内核、U-Boot、分区、FIP 或 RAUC 槽。只向
测试设备复制所需 IPK、安装指定文件，然后只重启 `onekvm.service`。不要在生产设备
上安装调试包。

opkg 的全局选项必须写在子命令前，否则可能只报 `Malformed package file`。重复安装
相同版本用 `--force-reinstall`；从调试包退回版本更低的正式包还需
`--force-downgrade`。`/tmp` 空间不足时，把 IPK 放到 `/mnt/storage/onekvm/` 并指定
本次专用的临时目录，安装后删除两者：

```sh
install -d -m 0700 /mnt/storage/onekvm/opkg-tmp
opkg -t /mnt/storage/onekvm/opkg-tmp --force-reinstall install \
    /mnt/storage/onekvm/<包名>_<版本>_<包架构>.ipk
```

NanoKVM 的 opkg 不接受 zstd data archive；`onekvm.conf` 统一设置
`OPKGBUILDCMD = "opkg-build -Z gzip"`，配方无需重复声明。

在支持 `onekvm-deploy` 的 NanoKVM A/B 镜像上，可把 Core、CLI、UI、语言、机型和
视频后端 IPK 组成可核验、可回滚的部署组合。测试应用部署和回退时同时构建
`onekvm-persistence`、`rauc-conf` 和 `onekvm-rauc-health`。命令和生效条件见
[系统应用部署](https://github.com/onekvm/onekvm-system-lifecycle/blob/main/deployment/README.md)。

## 恢复正式构建

不设置 `ONEKVM_DEBUG_WORKTREES`，并去掉 `build.conf` 中的 `debug.<仓库>`。`.oe/`
中的生成文件可以保留，未选择时不会加载。

改动确认后：

1. 在源码仓库提交改动。
2. 把配方的 `SRCREV` 或组件锁的 commit 固定到该提交，按需更新 `PR`。
3. 不选择调试源码，重新执行正式构建。

不得提交 `.oe/`、生成的 kas 片段、`externalsrc` 路径或临时 `SRCREV` 覆盖。
