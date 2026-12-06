# 默认 NTP 兜底服务器

[English](../en/ntp-defaults.md) | 简体中文

`systemd-conf` 在 `/usr/lib/systemd/timesyncd.conf.d/10-onekvm-ntp.conf` 安装发行版默认值：

```ini
[Time]
FallbackNTP=
FallbackNTP=time.cloudflare.com time.windows.com time.nist.gov ntp.nict.jp time.aws.com ntp.tencent.com ntp.aliyun.com
```

空赋值清除先前的 fallback 列表，随后使用七家公共服务。列表按照 Cloudflare、Windows、NIST、NICT、AWS、腾讯、阿里的顺序尝试；选中可以正常校时的服务器后持续使用，不按地区或延迟自动排名。腾讯和阿里使用官方对非云设备开放的公网域名，分别见[腾讯云 NTP 服务概述](https://cloud.tencent.com/document/product/213/30392)和[阿里云 NTP 配置说明](https://help.aliyun.com/document_detail/92704.html)。

按照用户选择包含采用闰秒平滑的 AWS；列表中的服务在闰秒窗口可能存在时间偏差。

不设置 `NTP=`，不改写用户的 `/etc/systemd/timesyncd.conf.d/onekvm.conf` 或 DHCP 下发配置。timesyncd 只有在没有系统、运行时或链路 NTP 服务器信息时才使用 fallback；已经配置的服务器不可达，不会使 fallback 自动接管。对这些服务器的访问仍需 DNS 和 UDP 123 可用。

诊断时使用 `timedatectl show-timesync --all` 查看实际列表和当前服务器，用 `timedatectl show -p NTPSynchronized` 确认已同步；服务运行或域名解析成功不代表已完成校时。
