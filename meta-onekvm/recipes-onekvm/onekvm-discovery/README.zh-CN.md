# OneKVM Discovery

[English](README.md) | 简体中文

一个通过 curl 将设备已分配的私有 IPv4 地址通告给所配置 OneKVM finder 的 Bash 脚本。
Core 的公开接口 `GET /api/discover` 保持不变，浏览器在展示设备前仍会主动验证候选地址。

## 运行机制

- 开机定时器启动一个轻量原生事件等待程序。仅当保存的上报/重试截止时间到达、Core 配置变化、Core 重新上线，或收到 IPv4/链路事件时，才调用既有的 Bash 上报脚本。等待程序复用单个系统总线连接并阻塞在 poll 中，不会按 30 秒空转周期反复启动 CLI 进程。每次检查完成后 Bash 和 curl 均退出。
- 保持启用 TLS 证书校验，禁用重定向。不发送任何账号、令牌、主机名、MAC 或 machine ID。
- 通过 `onekvm-cli 'show configuration network | display set'` 读取发现开关和 finder URL。curl 直接使用系统保存的代理环境。
- 通过 `onekvm-cli show system network` 读取已分配的 IPv4 地址。Core 仅枚举运行中的接口，仅保留 RFC1918 地址，上限 16 个。不进行子网扫描。
- 启动时、配置或地址变化时以及每 600 秒通告一次。失败按 30/60/120/240/480/600 秒退避重试。`/run/onekvm-discovery/` 下一个权限为 `0600` 的小型调度文件用于保存截止时间和变更指纹，不包含配置项、URL 或代理凭据。跨次启动或状态损坏时会重置调度；使用同一状态的并发调用通过文件锁互斥。不向持久化存储写入任何内容。
- 向配置 URL 的 **origin** 下的 `/api/discovery-cache?cidr=<network>%2F24` 发送 POST `{ "hosts": ["<device-ip>"] }`。finder 页面 URL 中的路径和片段会被忽略。每个地址通告到其对应的 `/24` 缓存（finder 默认值）。
- 每次请求设置 5 秒连接超时、10 秒总超时及 64 KiB 响应体上限。收到 SIGTERM 会取消传输；日志仅记录状态码。
- 读取配置和地址依赖 Core 处于运行状态。若 CLI 调用失败，暂停上报并在 30 秒后或 Core 恢复时重试。

finder Worker 需支持增量 POST 通告，同时继续兼容既有的浏览器 PUT 快照。缓存提示按观测到的公网出口 IP 与 CIDR 隔离，6 小时后过期，且仅包含候选局域网 IP。浏览器与设备在同一公网 IPv4 地址或同一 IPv6 `/64` 下共享提示；VPN、代理或不同 `/64` 会将它们隔离。Cloudflare Cache API 属于尽力而为（best-effort）缓存：并发写入或边缘淘汰可能导致提示丢失，常规浏览器探测始终作为兜底方案。不支持 POST 的自定义 finder 部署会返回 405，服务将按策略重试而不修改其他配置。

## 构建与运行

脚本、systemd unit 与 D-Bus 策略均维护在本配方目录旁，无需独立源码检出或 `ONEKVM_DEBUG_WORKTREES` 覆盖。事件等待程序由常规 OE 目标编译器结合 libsystemd 编译。
在发行版仓库根目录执行：

```sh
make ONEKVM_MACHINE=onekvm-nanokvm build package onekvm-discovery
# 在设备上读取运行配置并强制执行一次通告：
onekvm-discovery --once
```

在本配方目录下运行既有测试：

```sh
bash -n files/onekvm-discovery
python3 tests/settings.py
python3 tests/protocol.py
python3 tests/lifecycle.py
cc -std=c11 tests/schedule.c -o /tmp/discovery-schedule-test
/tmp/discovery-schedule-test
python3 tests/monitor.py
```

服务以不可登录的系统用户 `onekvm-discovery` 运行，且 capability 集合为空。其 `0700` 权限运行目录和 `0600` 权限调度文件均归属该用户。D-Bus 仅授予 `Status.GetState` 和 `Management.GetRunningConfig` 权限；后者返回完整运行配置而非单个字段，管理写操作仍然禁止。安装软件包时会在启动服务前重载 D-Bus 策略。

运行时依赖包括 libsystemd、Bash、curl、onekvm-cli、util-linux 的 `flock` 以及标准 BusyBox 工具。沙箱还允许 `AF_NETLINK` 以接收地址/链路通知，不授予任何网络管理 capability。脚本直接读取 CLI 文本输出，不解析 JSON，也不调用 `jq` 或 `ip`。用户创建与 systemd 集成使用常规 OE 打包辅助机制。

开机定时器独立于 `onekvm.service`；等待程序在两次上报之间常驻运行并启用失败重启。启用上报服务也会同时启用其开机定时器。若要停止通告，需同时停止定时器和上报服务；禁用定时器可防止开机拉起。既有的 discovery 配置项可持久化关闭通告，同时保留事件驱动的重新启用能力。上述控制均不影响 Core 的入站发现端点。

轻量常驻等待程序以少量空闲内存换取更少的 bash/CLI 启动次数；评估时应将 PSS/私有页与 RSS 分开报告，并在相同地址/配置状态下对比 CPU 与唤醒次数，不得仅凭进程数推断内存或功耗收益。持久化调度格式与 HTTP 协议保持不变。
