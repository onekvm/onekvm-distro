# Core 预编译包

[English](../en/core-prebuilt.md) | 简体中文

`onekvm-core` 有两个同名、同版本的配方，按工作区里有没有私有层选择：

| 工作区 | 使用的配方 | Core 来源 |
| --- | --- | --- |
| 有 `meta-onekvm-private` 和 `onekvm-core` | 私有层的源码配方（层优先级 12） | 编译 `onekvm-core` 源码，与以前相同 |
| 没有私有层 | `meta-onekvm` 的预编译配方 | 下载 `onekvm/onekvm-core-binaries` Release 中适用的架构、ABI 和 Core 版本的归档 |

`scripts/kas.sh` 发现 `meta-onekvm-private/conf/layer.conf` 就把它加入 `BBLAYERS`；`ONEKVM_DISABLE_PRIVATE_LAYER=1` 可临时改用预编译配方。两种配方产出相同的包（`onekvm-core`、`onekvm-cli`、`onekvm-crypto-diag`），包名、版本和依赖一致，`make build package onekvm-core` 用法不变。`ONEKVM_DEBUG_WORKTREES=onekvm-core`、`make dev repo create RECIPE=onekvm-core` 和 PGO 变量只对源码配方有效。

单元文件、打包规则和 Core 的固定版本 `ONEKVM_CORE_SRCREV` 都在公开层的 `onekvm-core-common.inc`。只改单元或打包时可继续用已有归档。更换 `ONEKVM_CORE_SRCREV` 后，为受支持的机型登记匹配的新归档和校验和，否则预编译配方会跳过 `onekvm-core`。

预览版提供 RISC-V C906 musl（NanoKVM Cube／PCIe）、ARM64 Cortex-A53 musl
（NanoKVM Pro／Go）、ARMv7 Cortex-A7 musleabihf（PicoKVM）和 x86-64-v3 musl（QEMU）
四种归档。构建按机型安装对应的系统配置。
[Core Releases](https://github.com/onekvm/onekvm-core-binaries/releases)

## 打包预览版

```sh
make ONEKVM_MACHINE=<机型> build core-release
```

正式版发布前，GitHub Release 和上传目录使用 `onekvm-0.2.0-preview-<UTC 时间戳>`。
发布归档及其顶层目录使用 `onekvm-core-0.2.0-<架构与 ABI>`，例如 `onekvm-core-0.2.0-aarch64-cortexa53-musl.tar.xz`。Release tag 默认用打包命令开始时的 UTC 时间，格式为 `YYYYMMDDTHHMMSSZ`。
同一轮的各机型使用同一个 `ONEKVM_CORE_PREVIEW_TIMESTAMP`。

```sh
timestamp=$(date -u +%Y%m%dT%H%M%SZ)
make ONEKVM_MACHINE=onekvm-nanokvm ONEKVM_CORE_PREVIEW_TIMESTAMP="$timestamp" build core-release
make ONEKVM_MACHINE=onekvm-nanokvm-pro ONEKVM_CORE_PREVIEW_TIMESTAMP="$timestamp" build core-release
make ONEKVM_MACHINE=onekvm-picokvm ONEKVM_CORE_PREVIEW_TIMESTAMP="$timestamp" build core-release
make ONEKVM_MACHINE=onekvm-qemux86-64 ONEKVM_CORE_PREVIEW_TIMESTAMP="$timestamp" build core-release
```

1. 在私有层执行 `onekvm-core:do_core_release`，将打包后的可执行文件、`features`、`THIRD-PARTY-NOTICES.txt` 和 `manifest.json` 写入构建归档。manifest 保留完整 Core 提交号。
2. 在 `<构建目录>/tmp/deploy/onekvm-core-release/<Release tag>/` 生成上传资产和 `.sha256` 文件。发布目录、manifest 和第三方许可清单标题按架构、CPU 调优及 ABI 命名。可执行文件和许可正文逐字节保留，发布归档同时放入 `DL_DIR` 供本地验证。
3. `onekvm-core-binaries.inc` 记录各构建归档对应的 tag 与 SHA-256。该表只保留当前 Core 固定版本的条目。
4. 机型的 ABI、CPU 调优和二进制链接依赖一致且通过运行检查后，可共用同一归档。用
   `ONEKVM_CORE_BIN_PREVIEW_ASSET` 指定发布资产名，用 `ONEKVM_CORE_BIN_PREVIEW_ROOT`
   指定归档的顶层目录，并将使用该归档的机型固定到同一校验和。
5. 将发布用的 `.tar.xz` 和校验文件上传到 `onekvm/onekvm-core-binaries` 对应 tag 的 GitHub 预发行版，再提交 inc。

PGO `generate` 构建和带 `crypto-diag` 的构建不能发布。PGO profile 按机型区分。可执行文件按源码构建打包后的字节原样放进预编译包，预编译配方不再 strip。

`features` 由源码构建打包的结果推出，对应源码配方 `onekvm_core_has` 的检查：

| 特性 | 打包结果中的标记 |
| --- | --- |
| `network-policy-v1` | `${datadir}/onekvm/network-policy-v1` |
| `firewall-needed` | `onekvm-firewall.service.d/50-onekvm-firewall-needed.conf` |

新增依赖 Core 能力的安装步骤时，同时更新 `onekvm-core-common.inc`、源码配方的 `onekvm_core_has` 和发布任务的标记表。

## 验证预编译配方

```sh
ONEKVM_DISABLE_PRIVATE_LAYER=1 make ONEKVM_MACHINE=<机型> build package onekvm-core
```

`DL_DIR` 里已有发布包时不下载。两种配方生成的 IPK 文件名相同，验证后不带该变量再构建一次，部署目录就恢复为源码构建的 IPK。切换私有层会改变 `BBLAYERS`，BitBake 要重新解析全部配方。
