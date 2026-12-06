# OneKVM 发行版层

[English](README.md) | 简体中文

`meta-onekvm` 包含 OneKVM 发行版策略、通用镜像、服务、应用程序和扩展配方。跨机型共享的板级策略保留在 `meta-onekvm-bsp`。每个机型额外引入各自的 `meta-<vendor>/meta-<machine>` 层。

## 依赖

本层依赖 OE-Core、meta-oe、meta-python、meta-networking、meta-filesystems 和 meta-rauc。经过测试的 revision 固定在仓库根目录的 `kas/base.yml` 中。

## 软件包升级

`onekvm-systemd-upgrade.bbclass` 在 opkg 升级软件包期间保持其 systemd unit 继续运行。oe-core 默认的 prerm 会停止这些 unit，进而连带停止所有依赖它们的 unit，且在下次重启前不会重新拉起。postinst 仍会应用 enable 或 preset 规则，并重启标记为“enable”的软件包 unit。在引入该 bbclass 之前安装的软件包在首次升级时仍会执行旧的 prerm，因此升级后需确认 DNS、时间同步和 Core 处于运行状态。

## 补丁与维护

请通过 Pull Request 向 <https://github.com/onekvm/onekvm-distro> 提交补丁，并通过同一仓库报告本层问题。

维护者：lowtech-guy <223006751+lowtech-guy@users.noreply.github.com>
