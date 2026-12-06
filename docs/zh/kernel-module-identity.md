# 镜像与内核模块身份

[English](../en/kernel-module-identity.md) | 简体中文

系统镜像在 `/usr/share/onekvm/kernel.json` 保存内核 metadata，
`/usr/share/onekvm/kernel-magic` 保存同一 magic 的单行文本。两份文件由构建流程生成，
随只读 SquashFS 和签名 fwup 分发，不能使用系统版本号代替。

系统发布版本采用 `x.y.z`：改内核时递增 `y` 并将 `z` 归零（例如
`0.2.1` → `0.3.0`），仅用户态更新递增 `z`。内核变更包括源码、补丁、配置和
影响内核产物的构建输入，即使上游版本和 `uname -r` 不变也必须递增 `y`。
同一机型的同一 `x.y` 复用相同内核及配套模块产物；不得仅修改 `rXX` 或 `z`
发布不同内核。首个正式发布前各机型保持 `0.2.0`，上述递增规则从发布后开始执行。
软件包源继续按完整系统版本分目录，不增加 magic 子目录；旧源保留。
版本号负责区分发布系列，magic 负责核对实际内核与模块，二者同时使用。

```json
{
  "schema": 1,
  "machine": "onekvm-nanokvm",
  "release": "6.18.57-onekvm-preempt",
  "magic": "sha256:<64 位小写十六进制>",
  "components": {
    "vmlinux": "<SHA-256>",
    ".config": "<SHA-256>",
    "System.map": "<SHA-256>",
    "Module.symvers": "<SHA-256>"
  }
}
```

magic 是除 `magic` 字段之外的 metadata 按键排序、无多余空白的 JSON 的 SHA-256，
带 `sha256:` 前缀。构建完成内核和树内模块后、strip 之前生成；输入缺失时构建失败。
这是一项保守的构建身份检查：即使 `uname -r` 相同，二进制、配置、符号地址或符号
版本表变化也会改变 magic。不同 magic 不等于已经证明 ABI 不兼容，而是不能复用
此前的兼容判断。相同输入重复执行不会改变 magic。

同一份 metadata 安装到 `/usr/lib/modules/<release>/onekvm-kernel.json`，
同目录还保存 `onekvm-kernel-magic`。镜像只允许识别出一个内核。包含 `.ko` 的 IPK
以及 `onekvm-kernel-modules-base` 携带 `X-OneKVM-Kernel-Release` 和
`X-OneKVM-Kernel-Magic`，树外模块依赖内核身份任务后才构建，使用同一值。
`onekvm-kernel-module` 通过 `onekvm-kernel-module-depmod` 继承这项依赖，
并提供共用的 Kbuild 入口和按机型划分的编译锁。

发布镜像时同时归档该构建的可选模块 IPK、内核 metadata 和
`SOURCE_DATE_EPOCH`。同一调试包版本再次构建时，时间戳等输入仍可能改变
`vmlinux` 和 magic，因此发布软件源应使用与镜像匹配的归档模块，逐包核对
身份。补齐漏发布的模块需要复现构建时，必须确认上述四项组件哈希和启动内核
字节均与原镜像一致；无法复现时按新内核版本发布配套系统镜像。

扩展宿主执行以下校验：

| 路径 | 行为 |
| --- | --- |
| 在线和本地扩展安装 | 下载完成后、任何安装或旧插件停止之前，逐包核对运行镜像的 release 和 magic |
| fwup 预检 | RAUC 验签后读取目标 SquashFS metadata；release 或 magic 变化都进入模块依赖预检 |
| 补充模块上传 | 模块包必须匹配目标镜像 magic，同时保留模块实际 `vermagic` 的 release 检查 |
| 升级执行与启动恢复 | 核对源、目标及持久化计划中的 magic，防止套用其他构建的计划或插件槽位 |

旧运行镜像没有 metadata 时，只允许普通用户态包安装；模块安装要求先升级系统。
缺失 metadata 不视为与另一个缺失值相等。目标 fwup 缺失 metadata 时拒绝预检，
需要重新构建包含该字段的镜像。内核自身的 `vermagic` / 符号版本检查继续有效。

可选 `updates/` 持久化目录由槽位、release 和 magic 的十六进制部分隔离：

```text
/mnt/storage/onekvm/kernel-modules/<slot>/<release>/<hash>/updates/
```

新 magic 不迁移旧目录中的模块；只有控制记录 magic 匹配的包才能播种。
槽位包数据库同时记录 `.baseline-kernel-magic`，同 build ID 换内核也会重建基线。
旧目录保留供回退。旧系统未提供 magic 时继续使用原目录布局。

根 overlay 内可能还留有 `extra/`、`kernel/` 或旧依赖索引。initramfs 在挂载 overlay
之前读取只读镜像的 magic，变化时将旧 upper 的整个 `usr/lib/modules` 子树移入
`/overlay/onekvm-kernel-module-overlays/<slot>/<old-hash>.<n>/`；来源未知的目录标记为
`unknown`。不自动恢复这些旧文件，保证 systemd 的早期模块加载先看到当前镜像的
模块树。只隔离模块及其索引，保留配置和应用数据。相同 magic 的重启不移动目录。

本地检查：

```sh
python3 -m unittest discover -s scripts/tests -p test_kernel_identity.py -v
python3 -m unittest discover -s scripts/tests -p test_kernel_overlay.py -v
python3 -m unittest discover -s scripts/tests -p test_persistence_modules.py -v
```

宿主测试在 `onekvm-extension-host` 中执行 `cargo test --locked`。
