# 独立诊断服务

[English](../en/diagnostics.md) | 简体中文

NanoKVM、NanoKVM Pro、NanoKVM Go 和 PicoKVM 的机型包都安装同一组诊断文件，源文件在
`meta-onekvm-bsp/recipes-onekvm/onekvm-machine/machine/`：

| 文件 | 安装位置 | 作用 |
| --- | --- | --- |
| `diagnostics-job` | `/usr/libexec/onekvm/diagnostics-job` | 公共入口：接收请求、执行与结束清理 |
| `collect-diagnostics` | `/usr/libexec/onekvm/collect-diagnostics` | 采集日志与硬件状态并打包 |
| `onekvm-diagnostics@.service` | systemd 单元目录 | `Type=oneshot` 采集模板 |

采集由 systemd 运行，不依赖 Core、屏幕或网络，不随调用者退出而停止。服务不开机启用，
没有 timer，也不在故障时触发；只有明确请求才采集，不自动上传或发送日志。
`TimeoutStartSec=300`。成功、失败或超时都执行 `ExecStopPost` 清理。

| 目标 | 调用 | 结果 |
| --- | --- | --- |
| `runtime`（Web UI） | `diagnostics-job start runtime` | ZIP 留在 `/var/tmp/onekvm/diagnostics/jobs/<UUID>/`，供网页下载 |
| `boot`（小屏） | `diagnostics-job start boot` | 采集后另存为 `/boot/onekvm-diagnostics.zip` |

省略目标时为 `runtime`。

## 任务与复用

- `start` 在 `/run/onekvm-diagnostics/request.lock` 内决定新建还是加入。已有 `queued` 或
  `running` 任务时返回同一个 UUID，不报忙，也不再采集一次。systemd 已接受但尚未激活、
  采集、服务恢复和 ZIP 写入期间都可加入。
- 新任务异步启动 `onekvm-diagnostics@runtime:<UUID>.service` 或
  `onekvm-diagnostics@boot:<UUID>.service`。`ExecStart` 和 `ExecStopPost` 都从 `%i`
  取得目标和 UUID，不读取 current 文件。清理还核对 `INVOCATION_ID`，加入的实例不会
  恢复原任务的服务，也不会改写其状态。
- 不同目标共用一个任务。`runtime` 请求加入 `boot` 任务后可直接下载；`boot` 请求加入
  `runtime` 任务时写入 `boot-requested`，同一 ZIP 生成后再保存到 `/boot`，保存成功后
  才标记完成。
- 请求 `boot` 时 `/boot` 必须已挂载，否则只拒绝该请求，不影响已有任务。

## 采集内容

导出只读取日志、缓存的桥片身份和硬件状态，包括 Core 的退出结果与重启次数，以及
持久化、首启配置、tmpfiles 和小屏服务的状态与日志。Core 查询使用有界超时。
采集设置 `ONEKVM_DIAGNOSTICS_FIRMWARE=0`，不读取需要独占桥片的原始 Flash，也不停止或
重启 Core、视频和扩展。原始固件读取属于单独调用的固件工具。

`boot` 目标的附加行为：

- ZIP 先在任务目录生成，复制到 `/boot` 下的临时文件，逐字节比对后原子替换并 `sync`。
  失败不覆盖此前的完整 ZIP。成功后写入 `boot-archive`，内容为保存路径。
- 若 Core 未运行而 `onekvm-watchdog.service` 仍在运行，采集前暂停 watchdog，避免其
  60 秒超时打断导出；无论成败，清理时都恢复。此过程不启动或重启 Core。

## 状态文件

| 路径 | 内容 |
| --- | --- |
| `/var/tmp/onekvm/diagnostics/jobs/<UUID>/state` | `queued`、`running`、`done` 或 `error` |
| `/var/tmp/onekvm/diagnostics/jobs/<UUID>/log` | 进度日志；最后给出 `ONEKVM_DIAGNOSTICS_ARCHIVE=<路径>` |
| `/run/onekvm-diagnostics/current` | 全局活动任务索引 |
| `/run/onekvm-diagnostics/runtime.current`、`boot.current` | 该目标最近发起或加入的 UUID，仅供互斥判断和查看 |

## 调用入口

- **Web UI**：用户通过已认证的 Core API 发起 `runtime` 任务，网页流式显示日志，结束后
  下载 ZIP。Core 的任务查询和下载接口调用同一入口。
- **小屏**：设备小屏应用 `onekvm-device-screen-display`（安装于 NanoKVM Pro、NanoKVM Go
  和 PicoKVM）在初始化页三秒内连按 OneKVM 标志五次，打开导出确认框；初始化完成后入口
  在“设置 → 恢复”。打开或取消确认框都不采集，按“导出”才发起 `boot` 任务。入口只开放给
  内置初始化页和内置设置应用，与 Core 是否运行无关；扩展应用和公开 D-Bus `Set` 不能调用。
  实现见 [onekvm-screen-display](https://github.com/onekvm/onekvm-screen-display)。
- **Shell**：直接启动模板实例时先生成 UUID：

  ```sh
  diagnostics_id=$(cat /proc/sys/kernel/random/uuid)
  systemctl start "onekvm-diagnostics@boot:${diagnostics_id}.service"
  ```

  `systemctl start` 等待实例结束，加 `--no-block` 立即返回。已有活动任务时，直接实例也
  只加入，并在 journal 输出被复用的 UUID；需要可靠取得 UUID 的调用者应使用
  `diagnostics-job start`。

诊断不能找回此前重启丢失的内存 journal，也不改变日志持久化策略。
