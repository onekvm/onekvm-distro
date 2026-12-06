# Network online detection

English | [简体中文](../zh/network-online.md)

`systemd-conf` installs the distro default for
`systemd-networkd-wait-online.service`:

```ini
[Service]
ExecStart=
ExecStart=/usr/lib/systemd/systemd-networkd-wait-online --any --operational-state=routable
```

Waiting on `network-online.target` completes as soon as any networkd-managed
interface participating in online detection reaches `routable`. Wired and
wireless interfaces follow the same rule; an unconnected backup Wi-Fi interface
no longer forces a device with a wired address to wait for all interfaces and
time out. When no qualifying interface is present, the service still waits and
times out after its default timeout.

This setting does not change interface addresses, routes, DNS, Wi-Fi
credentials, or enabled states, nor does it guarantee reachability of the
internet, DNS, or any specific remote service. After applying the config
package, run `systemctl daemon-reload`; the wait service can be re-run
standalone to verify without restarting networkd or Core.
