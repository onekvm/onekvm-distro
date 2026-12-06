# OneKVM distro TODO

English | [简体中文](TODO.zh-CN.md)

This file only tracks remaining work at the distribution, image, or system
integration layer; component-internal tasks belong in their respective source
repositories, and completed items are tracked in Git history.

## NanoKVM image and kernel

- [ ] Keep the common `cfg80211`, `rfkill`, and Bluetooth stacks as kernel modules on NanoKVM PCIe / NanoKVM; package RTL8733BS/`btrtksdio` and future AIC8800 drivers as optional out-of-tree `.ko`/IPK packages, keep them unloaded by default services, and re-verify on NanoKVM PCIe.
- [ ] Maintain compatibility with the legacy 32 MiB `/boot` layout: preserve A/B FIT, FIP, Recovery, and RAUC update semantics; verify that gzip-compressed FIT kernels free at least 3 MiB, and complete cold-boot, RAUC A/B update, and Recovery validation on the legacy layout.

## Extension integration

- [ ] Add a versioned Unix socket extension API covering video, audio, HID, health status, and backpressure.
- [ ] Support extensions registering standalone advanced settings pages restricted to sandboxed HTML or validated layout documents.
- [ ] Separate extension visibility, lifecycle, and service state, and complete start/stop and pre-uninstall cleanup hooks.
- [ ] Provide signed feed installation, rollback, start/stop, logs, and resource limit management in the authenticated API and Web UI.
- [x] Provide versioned extension package feed publishing (`make feed stage|publish|serve`, `<product>/<version>/` layout); cross-version upgrades still depend on `onekvm-upgrade`.
- [x] Ship Plugin Marketplace as a standalone extension `onekvm-extension-plugin-marketplace` (id: `plugin-marketplace`) using `opkg-admin` permission to write `/etc/opkg` without going through a host catalog API.
- [ ] Implement `onekvm-upgrade`: manually installed across `system_version` boundaries to perform kernel/RAUC and feed transitions; same-version plugins only use the current feed.
- [ ] Add WireGuard interface and peer configuration and runtime status in Network settings.

## Validation and release

- [ ] Validate desktop and mobile settings layouts, plugin controls, and status bar overflow or overlap.
- [ ] Remove redundant hover backgrounds on status icons while keeping LED status indicators.
- [ ] Eliminate dual-encoder throughput degradation when WebRTC and Tight-JPEG VNC run concurrently.
- [ ] Complete the first full x86 validation run on a real self-hosted CI runner and archive the evidence.
- [ ] Finalize Core's project license and remove `CLOSED` from the `onekvm-core` recipe (UI is already GPL-3.0-only).
- [ ] Verify byte-for-byte reproducibility of signed RAUC bundles and WIC images.
