# OneKVM Discovery

English | [简体中文](README.zh-CN.md)

A Bash script that announces this device's assigned private IPv4 addresses
to the configured OneKVM finder using curl.
Core's public `GET /api/discover` stays unchanged and browsers
still verify candidate addresses before displaying a device.

## Runtime

- The boot timer starts a small native event waiter. It runs the existing Bash
  reporter only when its saved report/retry deadline is due, Core configuration
  changes, Core returns, or an IPv4/link event arrives. The waiter reuses one
  system-bus connection and blocks in poll; it does not start CLI processes on
  a 30-second idle tick. Bash and curl exit after each check.
- TLS certificate verification stays enabled;
  redirects are disabled. No account, token, hostname, MAC, or machine ID is sent.
- Read the discovery switch and finder URL through
  `onekvm-cli 'show configuration network | display set'`. curl uses the system's
  saved proxy environment directly.
- Read assigned IPv4 addresses through `onekvm-cli show system network`.
  Core enumerates running interfaces; keep only RFC1918 addresses, cap at 16.
  No subnet scanning.
- Announce at startup, on config/address changes, and every 600 seconds.
  Retry failures after 30/60/120/240/480/600 seconds. A small, mode-0600 schedule
  file in `/run/onekvm-discovery/` retains deadlines and a change fingerprint.
  It contains no settings, URLs or proxy credentials. A different boot or corrupt
  state resets the schedule; concurrent invocations using the same state are
  excluded by a file lock. Nothing is written to persistent storage.
- POST `{ "hosts": ["<device-ip>"] }` to the configured URL's **origin** at
  `/api/discovery-cache?cidr=<network>%2F24`. Paths/fragments on the finder page
  URL are ignored. Each address is announced to its /24 cache (the finder default).
- Every request has a 5-second connect timeout, 10-second total timeout and a
  64 KiB response limit. SIGTERM cancels transfers; logs contain status codes only.
- Core must be running to read settings and addresses. If the CLI fails,
  pause reporting and retry after 30 seconds or when Core returns.

The finder Worker must support additive POST announcements. Existing browser PUT
snapshots remain supported. Cache hints are separated by observed public egress IP
and CIDR, expire after six hours, and contain only candidate LAN IPs. The browser
and device share hints on the same public IPv4 address or the same IPv6 `/64`.
A VPN, proxy, or different `/64` keeps them separate. The Cloudflare
Cache API is a best effort cache: concurrent writers/edge eviction can lose hints;
normal browser probing remains the fallback. Custom finder deployments without
POST support return 405; the service retries without modifying other settings.

## Build and run

The script, units and D-Bus policy are maintained beside this recipe. No separate
source checkout or `ONEKVM_DEBUG_WORKTREES` override is needed. The event waiter
is compiled by the normal OE target compiler with libsystemd.
From the distro root:

```sh
make ONEKVM_MACHINE=onekvm-nanokvm build package onekvm-discovery
# On the device, read the running configuration and force one announcement:
onekvm-discovery --once
```

Run the existing tests from this directory:

```sh
bash -n files/onekvm-discovery
python3 tests/settings.py
python3 tests/protocol.py
python3 tests/lifecycle.py
cc -std=c11 tests/schedule.c -o /tmp/discovery-schedule-test
/tmp/discovery-schedule-test
python3 tests/monitor.py
```

The service runs as the non-login system user `onekvm-discovery`, with an empty
capability set. Its mode-0700 runtime directory and mode-0600 schedule belong to
that user. D-Bus grants only `Status.GetState` and `Management.GetRunningConfig`;
the latter returns the running configuration, not an individual field. Management
writes remain unavailable. Installing the package reloads D-Bus policy before
starting the service.

Runtime dependencies are libsystemd, Bash, curl, onekvm-cli, util-linux's flock
and standard BusyBox utilities. The sandbox also allows AF_NETLINK to receive
address/link notifications; no network-administration capability is granted. The script reads CLI text without parsing JSON or invoking jq
or ip. User creation and systemd integration use the normal OE package helpers.

The boot timer stays independent of `onekvm.service`; the waiter stays running
between reports and has failure restart enabled. Enabling the reporter also
enables its boot timer. To stop announcements, stop the timer and reporter;
disable the timer to prevent boot activation. The existing discovery setting
persistently disables announcements while retaining event-driven re-enablement.
These controls leave Core's inbound discovery endpoint available.

The small resident waiter trades some idle memory for fewer bash/CLI launches;
report PSS/private pages separately from RSS, and compare CPU and wakeups under
the same address/configuration state. No memory or power saving is inferred from
process counts. The stored schedule and HTTP protocol remain unchanged.
