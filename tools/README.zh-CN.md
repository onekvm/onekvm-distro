# 开发与验收工具

[English](README.md) | 简体中文

这里放手动运行的工具，构建流程不调用它们。Make 和 kas 使用的脚本在 `scripts/`。

| 目录 | 工具 | 用途 |
| --- | --- | --- |
| `.` | `setup_env.sh` | 检查或安装 Linux 宿主依赖、校验 Docker/Podman、预拉取固定版本 kas 镜像并选择默认机型（`bash tools/setup_env.sh --help`） |
| `latency/` | `kvm-latency-clock` | 在 HDMI 信号源主机的桌面和终端同时显示毫秒时钟，对比 KVM 画面得到端到端延迟；Windows 用 `kvm-latency-clock.cmd` |
| `media/` | `rtsp-fps.go`、`webrtc-fps.go`、`vnc-fps.py` | 从开发机连接设备的 RTSP、WebRTC 或 VNC，统计收到的完整帧率 |
| `device/` | `systemd-memory.sh root@<设备>` | 统计设备上各 systemd unit 的内存 |
| `device/` | `utmps-systemd-test.sh`、`utmps-listener-test.sh` | 在设备上以 root 运行，验证 utmps 权限、监听复用和空闲退出 |
| `device/` | `ssh-accounting-test.py root@<设备>` | 在开发机运行，验证真实 SSH 会话的登录记录，不关闭已有会话 |
| `nfs/` | `install.sh` | 经只读 NFS 导出给设备安装 IPK，配置见 [`nfs/README.zh-CN.md`](nfs/README.zh-CN.md) |
| `kernel/` | `check-nanokvm-dt-fixup.py` | 用已构建的内核源码和 DTB 检查 NanoKVM 早期设备树修正 |
| `extension-ci/` | `control.sh`、`upgrade.sh` | 网络扩展升级验收的临时控制面和升级步骤，见 [扩展 CI](../docs/zh/extension-ci.md) |

Go 工具用 `go run`，参数见 `-h`；它们依赖的模块（gortsplib、pion）需要自行准备。
