# Default fallback NTP servers

English | [简体中文](../zh/ntp-defaults.md)

`systemd-conf` installs the distro default in
`/usr/lib/systemd/timesyncd.conf.d/10-onekvm-ntp.conf`:

```ini
[Time]
FallbackNTP=
FallbackNTP=time.cloudflare.com time.windows.com time.nist.gov ntp.nict.jp time.aws.com ntp.tencent.com ntp.aliyun.com
```

The empty assignment clears any earlier fallback list, followed by seven public
services. The list is tried in order—Cloudflare, Windows, NIST, NICT, AWS,
Tencent, and Alibaba Cloud; once a server synchronizes successfully, it stays in
use rather than being ranked automatically by region or latency. Tencent and
Alibaba Cloud use their official public endpoints open to non-cloud devices; see
the [Tencent Cloud NTP overview](https://cloud.tencent.com/document/product/213/30392)
and [Alibaba Cloud NTP configuration](https://help.aliyun.com/document_detail/92704.html).

AWS, which uses leap-second smearing, is included by user choice; servers in the
list may diverge during a leap-second window.

`NTP=` is left unset, and neither the user's
`/etc/systemd/timesyncd.conf.d/onekvm.conf` nor DHCP-provided settings are
overwritten. `timesyncd` uses fallback servers only when no system, runtime, or
link NTP server is configured; an unreachable configured server does not cause
fallback servers to take over automatically. Reaching these servers still
requires working DNS and UDP port 123.

For diagnostics, run `timedatectl show-timesync --all` to inspect the active
list and current server, and `timedatectl show -p NTPSynchronized` to confirm
synchronization; a running service or successful DNS resolution does not mean
time sync has completed.
