# Development and validation tools

English | [简体中文](README.zh-CN.md)

This directory contains tools invoked manually; the build flow does not call
them. Scripts used by Make and kas live in `scripts/`.

| Directory | Tool | Purpose |
| --- | --- | --- |
| `.` | `setup_env.sh` | Checks/installs Linux host prerequisites, verifies Docker/Podman, pre-pulls the pinned kas image, and selects the default machine (`bash tools/setup_env.sh --help`) |
| `latency/` | `kvm-latency-clock` | Displays a millisecond clock on both the desktop and terminal of the HDMI source host to measure end-to-end latency against the KVM stream; use `kvm-latency-clock.cmd` on Windows |
| `media/` | `rtsp-fps.go`, `webrtc-fps.go`, `vnc-fps.py` | Connects from the development host to the device's RTSP, WebRTC, or VNC stream and measures received complete frame rate |
| `device/` | `systemd-memory.sh root@<device>` | Reports memory usage of systemd units on the device |
| `device/` | `utmps-systemd-test.sh`, `utmps-listener-test.sh` | Run as root on the device to verify utmps permissions, listener reuse, and idle exit |
| `device/` | `ssh-accounting-test.py root@<device>` | Run on the development host to verify login accounting for real SSH sessions without closing existing sessions |
| `nfs/` | `install.sh` | Installs IPKs on a device via a read-only NFS export; see [`nfs/README.md`](nfs/README.md) for setup |
| `kernel/` | `check-nanokvm-dt-fixup.py` | Checks NanoKVM early device-tree fixups using the built kernel source and DTB |
| `extension-ci/` | `control.sh`, `upgrade.sh` | Ephemeral control plane and upgrade steps for network extension upgrade validation; see [Extension CI](../docs/en/extension-ci.md) |

Run Go tools with `go run` and pass `-h` for options; their dependent modules
(gortsplib, pion) must be prepared separately.
