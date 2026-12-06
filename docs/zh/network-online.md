# 网络上线判定

[English](../en/network-online.md) | 简体中文

`systemd-conf` 为 `systemd-networkd-wait-online.service` 安装发行版默认值：

```ini
[Service]
ExecStart=
ExecStart=/usr/lib/systemd/systemd-networkd-wait-online --any --operational-state=routable
```

任意受 networkd 管理且参与上线判定的接口达到 `routable` 后，
`network-online.target` 的等待即可完成。有线和无线按同一规则处理；
未连接的备用 Wi-Fi 不再使已经具备有线地址的设备等待所有接口，最终超时。
没有符合条件的接口时仍等待并按服务默认时限超时。

此设置不修改接口地址、路由、DNS、Wi-Fi 凭据或启用状态，也不代表外网、DNS
或特定远程服务已可达。应用配置包后执行 `systemctl daemon-reload`，
可以单独重新运行等待服务验证；无需重启 networkd 或 Core。
