# OneKVM BSP layer

English | [简体中文](README.zh-CN.md)

`meta-onekvm-bsp` holds policy shared by machines of different vendors,
including the low-memory and screen profiles, kernel module packaging, the
official U-Boot release with its out-of-tree board build
(`recipes-bsp/u-boot`), `onekvm-nanokvm-firstboot`, the A/B storage layout
every board shares (`onekvm-storage-layout`), and the build of a
board's own initramfs entrypoint (`recipes-core/initramfs/onekvm-board-init.inc`).
Device root images inherit `onekvm-device-root`, which writes their fstab and
checks that the compressed root fits its slot. Board layers are grouped by device vendor:
`meta-sipeed/meta-nanokvm`, `meta-sipeed/meta-nanokvm-pro`,
`meta-sipeed/meta-nanokvm-go`, `meta-luckfox/meta-picokvm`, and
`meta-qemu/meta-qemux86-64`. Each holds that board's machine configuration,
boot chain, disk image, bundle, and board packages. `meta-sipeed` is also a
layer for content shared by Sipeed boards, such as the AX620E kernel.
Distribution policy remains in `meta-onekvm`.

Out-of-tree module recipes in these layers inherit `onekvm-kernel-module`
for the Kbuild helper, per-machine compile lock, and module packaging defaults.

Content used by several boards of one vendor goes in that vendor's layer,
content for one board in its board layer, and content shared across vendors
here. The RISC-V binutils and GCC patches stay here because NanoKVM and
qemux86-64 share one build directory and therefore one GCC source tree.

A machine kas file adds that machine's layer. Appends in a machine layer are
parsed only when the layer is enabled. Each append sits in the same category
directory as the recipe it extends, for example `recipes-core/systemd/`, and
shared include files there are picked up with `require`. Appends that apply to
a single machine live in that machine's layer. An image that uses `require` to
include another recipe does not inherit that recipe's appends.

## Low-memory profile

NanoKVM and NanoKVM Pro explicitly include
`conf/machine/include/onekvm-low-memory.inc`. It adds the
`onekvm-low-memory` override and selects journald as the sole system logger.
Shared policy:

- `recipes-core/systemd/systemd_%.bbappend` removes unused login/session, coredump, hibernation,
  virtual-console and related features while retaining container support.
- `recipes-core/systemd/systemd/` limits volatile journal storage to 1 MiB and journald memory to
  7 MiB high / 8 MiB max; presets disable the virtual login console and audit
  socket.
- Image appends in `recipes-core/images/` share `onekvm-low-memory-image.inc` to avoid recommending the
  hardware database and unused journal HTTP helpers. Image `BAD_RECOMMENDATIONS` only shape the
  rootfs; an opkg upgrade on the device still installs every recommendation it can resolve. The
  systemd append therefore also drops `systemd-mime` and `udev-hwdb` from the package (likewise
  GLib's `shared-mime-info` on NanoKVM and RAUC's `rauc-mark-good` everywhere).
- `recipes-core/systemd/systemd-low-memory-boot.inc` shares the effective networkd/resolved units,
  a 10/16 MiB resolved memory limit, bounded DNS caches, conditional network
  generation, and removal of unused credential imports.
- `recipes-core/systemd/systemd-persistence.inc` stores the random seed under `/data/system`.
- `recipes-core/packagegroups/packagegroup-onekvm.bbappend` holds shared runtime tools; board video,
  wireless and display backends remain in the respective machine appends.
- `recipes-onekvm/onekvm-machine/machine/collect-diagnostics` is shared without a cross-board file search.

Other machines keep their existing policy unless they explicitly opt in.
Machines with this profile use one-shot coldplug and release udev when no active
unit needs it. By default the pass waits for modules and enumerates all devices,
as Pro and Go need for fixed SDIO Wi-Fi/Bluetooth and MMC. NanoKVM triggers only
network devices, and PicoKVM a short list of subsystems: their layers set
`ONEKVM_UDEV_COLDPLUG_ARGS`, `ONEKVM_UDEV_COLDPLUG_AFTER`, and
`ONEKVM_UDEV_SUBSYSTEM_TRIGGER` for their machine. Every pass
uses `--settle`: udevd stops as soon as the oneshot exits, so the oneshot must
wait until the triggered events have been processed, or networkd leaves the
affected links `pending`. The coldplug oneshot deliberately has no
`RemainAfterExit`, which would pin udevd in memory.

Continuous hotplug is explicit: `systemctl start onekvm-udev.target` holds udev
and its sockets; stopping the target releases them after any other consumers
finish. With the target stopped, device events after the initial pass are not
continuously processed. This tradeoff is intentional for both machines.
Core holds udevd and its sockets with its own units while it needs hotplug:
`onekvm-usb-network-hotplug.service` while the USB network adapter is on, and
`onekvm-virtual-network-hotplug.service` while networkd owns VLAN, tunnel or
WireGuard links, which it may create after the initial pass.

NanoKVM's board-specific systemd directory contains only its fixed serial
service and PID limit (65536 for the current 64-bit Linux 6.18 with BASE_SMALL
disabled). Pro retains the normal serial-console generator. PID number space
is separate from `threads-max` and cgroup/systemd task limits.

`onekvm-device-nanokvm-boot-tuning` keeps storage preparation, MMC initramfs
rules, MMF and OLED integration, and board-specific ordering drop-ins. Shared
units are installed once by systemd under `/usr/lib/systemd/system`; its upgrade
hook removes the old recipe-owned `/etc` copies so they cannot shadow the
shared policy. Avoid adding a second full copy where a board drop-in suffices.

## Single-core profile

NanoKVM and PicoKVM include `conf/machine/include/onekvm-single-core.inc`,
which adds the `onekvm-single-core` override. Boot work the first Web login does
not need waits until OneKVM is up and then uses only idle CPU time:

- `recipes-core/systemd/systemd-single-core-boot.inc` orders resolved,
  timesyncd and networkd's persistent storage after OneKVM, drops boot
  generators, sockets and mounts nothing on these boards uses, and keeps the
  root remount read-only.
- `recipes-onekvm/single-core-boot/` holds the discovery, extension host,
  extensions slice and D-Bus socket drop-ins; each board's boot-tuning recipe
  installs them under its own names.

## EDID presets

The machine recipes install their presets from
[`recipes-onekvm/onekvm-machine/machine/edid/`](recipes-onekvm/onekvm-machine/machine/edid/).
Run `python3 generate-edid.py --machine sg200x` in that directory to refresh the
SG200x presets and installation list. The other choices are `pro`, `picokvm`
and `go`. Each list records the source path and installed filename on each line.
Run `python3 -m unittest discover -s scripts/tests -p 'test_*edid*.py'` from
the repository root to check the catalogues and binaries.

## Dependencies

This layer depends on OE-Core, `meta-onekvm`, meta-networking, and meta-rauc.
The tested revisions are pinned in `kas/base.yml` at the repository root.

## Patches and maintenance

Send patches as pull requests to <https://github.com/onekvm/onekvm-distro>.
Report BSP issues through the same repository.

Maintainer: lowtech-guy <223006751+lowtech-guy@users.noreply.github.com>
