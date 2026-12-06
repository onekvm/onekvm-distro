# meta-qemux86-64

[English](README.md) | 简体中文

`onekvm-qemux86-64` 的机型配置、GRUB 布局、启动镜像、内核配置片段、qcow2 镜像与 RAUC 升级包配置，以及扩展生命周期冒烟测试。共享策略保留在 `meta-onekvm-bsp`。

内核包含用于可选 VirGL 桌面的 DRM VirtIO GPU 和虚拟终端支持。默认仍使用 Xvfb，无需物理 GPU 直通。宿主机渲染节点、QEMU GL 设备、桌面服务覆盖以及独立宿主机 VA-API 编码器的配置见 [虚拟目标机配置](https://github.com/onekvm/onekvm-virtual-target#host-hardware-encoding)。ivshmem 编码器传输通道还额外需要独立的 32 MiB 宿主机文件和 PCI 设备；仅添加 VirtIO GPU 不会加速视频编码。

通过常规发行版入口使用当前工作树构建测试镜像：

```sh
ONEKVM_DEBUG_WORKTREES=onekvm-virtual-target,onekvm-core,onekvm-ui \
    make ONEKVM_MACHINE=onekvm-qemux86-64 build image
```

默认的 QEMU 构建产物包含 WIC QCOW2 镜像，同时会在该机型的 deploy 目录发布 `onekvm-sim-desktop-<machine>.tar.xz` 及其软件包清单。OE 根据 `recipes-core/images/onekvm-sim-desktop.bb` 所列软件包组装该桌面根文件系统，其中包括由 `onekvm-virtual-target` 构建的会话与采集辅助程序。系统镜像将展开后的桌面包含在 `/usr/share/onekvm/sim/desktop`。更新桌面需重新构建系统镜像。

| QEMU 检查项 | 预期结果 |
| --- | --- |
| 使用默认显示后端启动新构建的 QCOW2。 | `onekvm-sim-desktop.service` 处于 active 状态，`/run/onekvm-sim/x11/X0` 为 socket 文件，`/run/onekvm-sim/fb/Xvfb_screen0` 包含 XWD 帧缓冲。KVM 画面显示 Openbox 和运行着 htop 的 xterm。 |
| 操作 KVM 键盘和鼠标。 | 指针移动、点击与按键能够正常传达到桌面和 xterm。 |
| 依次执行两次短按电源、一次复位、一次长按电源。 | 短按电源会停止并重启桌面，复位会启动全新会话，长按电源会停止桌面。电源 LED 与视频信号随服务状态联动。停止时 socket 和 XWD 消失，启动后重新出现，且既有视频流自动恢复。 |
| 切换至 VirtIO GL 后端重复上述测试。 | 会话使用 modesetting 与 glamor 启动 Xorg。`sim-capture` 继续发布相同 XWD 路径，`glxinfo -B` 报告 VirGL，调整 RandR 分辨率可实时更新采集画面。 |
