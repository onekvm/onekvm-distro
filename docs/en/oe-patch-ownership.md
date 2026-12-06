# OE source patch ownership

English | [简体中文](../zh/oe-patch-ownership.md)

Non-kernel source code maintained by this project keeps its changes directly in
the source repository without OE patches. Linux kernel and U-Boot may use OE
patches; pinned `SRCREV` values must point to commits without those changes to
avoid duplicate application. When migrating a patch back into a source
repository, remove the `SRC_URI` reference and patch file at the same time and
update the pinned revision to a commit containing the change. Third-party code
without a project-maintained source repository may keep patches.

## Kernel and U-Boot

| Recipe | Upstream | Patches and reason for retention |
| --- | --- | --- |
| `u-boot` (NanoKVM), `onekvm-picokvm-uboot`, `onekvm-go-uboot`, `ax620e-uboot` | Official U-Boot; pinned tag in `meta-onekvm-bsp/recipes-bsp/u-boot/onekvm-u-boot-upstream.inc` | All use official upstream source; project changes are maintained exclusively as OE patches with no source fork. Patches live in board layers per machine: SG200x patches for NanoKVM (`meta-sipeed/meta-nanokvm`), RV1103B/RV1106 platform and board patches for PicoKVM (`meta-luckfox/meta-picokvm`), and shared AX620E SoC patches in `meta-sipeed` plus per-board patches for Go and Pro. Review each patch on U-Boot upgrades and drop any merged upstream. |
| `linux-rv1106`, `linux-ax620e`, `linux-yocto` (x86_64) | OneKVM kernels and OE upstream kernel | Shared `meta-onekvm-bsp/recipes-kernel/linux/files/0001-usb-gadget-mass-storage-onekvm-msd.patch`: USB MSD DVD ISO profile and NBD direct-BIO. None of the three pinned sources include this change; `linux-sophgo` already includes it in source and does not apply this patch. |
| `linux-ax620e` (NanoKVM Pro only) | OneKVM AX620E kernel | `0007-mmc-axera-sd-tuning-retry.patch`: resets the DLL after an SD tuning timeout and retries a full scan a bounded number of times. Pinned source (`ONEKVM_AX620E_SRCREV` in `meta-sipeed/conf/machine/include/onekvm-ax620e.inc`) does not include this fix; drop the patch once merged into source and the pinned revision is updated. |
| `linux-sophgo` | OneKVM SG200x kernel | Alpha OLED/ATX pin ownership and PCIe optional SDIO (`0004`, `0006`), SD functional clock fix (`0005`), UAC1 configfs name fix (`0003`), DWC2 descriptor DMA interrupt-IN BNA recovery (`0008`), DWC2 isochronous-IN scatter-gather copy, NAK interrupt masking, and missed-transfer reporting needed for USB camera (`0009`–`0011`), DWC2 remote wakeup (`0012`), and CVITEK Ethernet reading device-tree multicast filter config to receive mDNS (`0013`). Pinned revision (`SOPHGO_KERNEL_SRCREV`) does not include these changes. `0005` and `0008` are already committed on `linux-6.18-sg200x` main; drop them when updating the pinned revision. |

## Patches in component repositories

These patches live alongside recipes in each component repository's `oe-recipes`
layer rather than in distro.

| Recipe | Upstream | Reason for retention |
| --- | --- | --- |
| `onekvm-video-soph-mmf-runtime` (`onekvm-video-soph-mmf` repo) | Sophgo `cvi_mpi`, etc. | Runtime library build compatibility, GDC release-order fix, and VENC stream-mapping cache. Patches target Sophgo source fetched separately by the recipe; this project has no source repo for that version. |
| Third-party programs packaged by extensions | Respective upstreams, and the Rust `time` crate | Patches target third-party source fetched separately by extension recipes, outside the extension repositories' own source. Currently applies to Tailscale, ZeroTier, NetBird, DDNS, EasyTier, Rathole, VNT, Minecraft Cuberite, and RDP (FreeRDP) extensions. |

## Third-party patches in distro

None of the recipes below have a project-maintained source repository.

| Recipe | Upstream | Reason for retention |
| --- | --- | --- |
| `cviruntime` (NanoKVM NPU) | Sophgo cviruntime | The runtime picks the first carveout ION heap by default; the patch prefers `onekvm-lazy-cma`'s `lazy-cma` heap and falls back to carveout if unavailable. |
| GCC, binutils (`meta-onekvm-bsp`) | GNU | XTheadVector 0.7 support for RISC-V C906: GCC auto-vectorization, 0.7 instruction mnemonics, and XTheadZvamo plus integer-extension downgrade for `thead-c906-nanokvm`; binutils recognizes `v0p7` in Sipeed object files as XTheadVector. |
| systemd, initramfs-framework, BusyBox, base-passwd, dropbear, util-linux, shadow, procps, opkg | OE upstream | Distro integration and compatibility fixes (musl, utmps, read-only root overlay, opkg signing and SHA-256, etc.). |
| opkg-utils | Yocto | Reads each package only once when `opkg-make-index` emits both md5 and sha256; every `do_rootfs` rebuilds the index across all dependency packages. |
| RAUC | RAUC | Allows an install request to specify a one-shot certificate trust store while retaining signature, data integrity, and machine checks without modifying the global trust store; holds a userdata write lease during installation and boot marking on NanoKVM. |
| utmps | skarnet | systemd socket-activation integration: reads kernel UID/GID from the connection, reuses the listening process, and exits on idle instead of relying on s6 credential environment variables so each query does not spawn a unit; reuses and prunes stale session records. |
| `openai-codex` | OpenAI | Target compatibility: uses prebuilt `rusty_v8` libraries without the pointer-compression sandbox on riscv64, avoiding `if-let` guard syntax unsupported by the current Rust toolchain. |
| `pocketjs-native` | PocketJS (`pocket-nexus/pocketjs`) | Patches in `meta-onekvm/recipes-devtools/pocketjs/files/` applied in order `0001`–`0005` on top of official `9123a1d4`. Preserves QuickJS bytecode, arc sampling, glyph descenders, streaming texture storage, and shared DOM / on-demand images. Shared by the compiler, screen Rust host, and local development. |
| curl | curl | Replaces the OE ptest timeout patch for the upgraded version while keeping the 600-second server wait for slow test hosts. |
| wget | GNU | Strips the build sysroot path introduced by libuuid from version output to keep the package reproducible. |
| android-tools | Android | Launches Bash directly for ADB debug sessions; the daemon package explicitly depends on Bash. |
| `python3-binwalk` | binwalk | Python 3.14 removed the `imp` module; switches user module and plugin loading to `importlib`. |
| `python3-pyudev` (musl target) | pyudev | Falls back to the `libudev.so.1` SONAME on minimal systems without `ldconfig` or compiler tools, avoiding a hard dependency on development tools. |
| `python3-rtslib-fb` | Open-iSCSI | Fixes legacy `rtslib_fb` imports in `targetctl` to use the `rtslib` namespace actually installed by the wheel. |
| `targetcli-fb` (NanoKVM machine append) | Open-iSCSI | NanoKVM does not enable GObject introspection; restricts the Gio dependency to optional TCMU D-Bus discovery while keeping standard LIO file/block/pSCSI management. |
| `gstreamer1.0-plugins-bad` (AX620E machine append) | GStreamer | Probes standard cache hints per queue in V4L2 Request decoding, allocates cacheable MMAP buffers, and keeps `CREATE_BUFS` memory mode consistent; CPU/DMA synchronization remains managed by videobuf2. |
