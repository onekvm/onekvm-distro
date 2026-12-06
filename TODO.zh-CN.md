# OneKVM distro TODO

[English](TODO.md) | 简体中文

这里只记录仍需要在发行版、镜像或系统集成层完成的工作；组件内部任务应放在
对应源码仓库中，已完成事项由 Git 历史追踪。

## NanoKVM 镜像与内核

- [ ] 保持 NanoKVM PCIe / NanoKVM 的 `cfg80211`、`rfkill`、Bluetooth 通用栈为模块；RTL8733BS/`btrtksdio` 和后续 AIC8800 驱动作为可选外部 `.ko`/IPK，默认服务不加载，并在 NanoKVM PCIe 上复核。
- [ ] 兼容旧 32 MiB `/boot`：保留 A/B FIT、FIP、Recovery 和 RAUC 更新语义；验证 FIT 内核 gzip 压缩可释放至少 3 MiB，并完成旧布局冷启动、RAUC A/B 更新和 Recovery 验收。

## Extension 集成

- [ ] 增加版本化 Unix socket extension API，覆盖视频、音频、HID、健康状态和背压。
- [ ] 支持 extension 注册独立高级设置页面，并限定为沙箱 HTML 或验证后的布局文档。
- [ ] 分离 extension 可见性、生命周期与服务状态，补齐启停和卸载前清理 hook。
- [ ] 在认证 API 和 Web UI 中提供签名 feed 安装、回滚、启停、日志和资源限制管理。
- [x] 提供版本化扩展软件包源发布（`make feed stage|publish|serve`，布局 `<product>/<version>/`）；跨版本升级仍待 `onekvm-upgrade`。
- [x] 插件市场作为独立扩展 `onekvm-extension-plugin-marketplace`（id：`plugin-marketplace`），使用 `opkg-admin` 权限写 `/etc/opkg`；不经宿主 catalog API。
- [ ] 实现 `onekvm-upgrade`：跨 `system_version` 时手动安装，完成内核/RAUC 与 feed 切换；同版本插件只走当前 feed。
- [ ] 在网络设置中增加 WireGuard interface 和 peer 配置及运行状态。

## 验收与发布

- [ ] 验收桌面和移动端设置布局、插件控件、状态栏溢出与重叠。
- [ ] 移除状态图标多余的 hover 背景，同时保留 LED 状态指示。
- [ ] 消除 WebRTC 与 Tight-JPEG VNC 同时运行时的双编码器吞吐下降。
- [ ] 在真实 self-hosted CI runner 上完成首次 x86 全量验收并归档证据。
- [ ] 明确 Core 的项目许可证，移除 `onekvm-core` 配方的 `CLOSED`（UI 已为 GPL-3.0-only）。
- [ ] 验证签名 RAUC bundle 和 WIC 镜像的字节级可复现性。
