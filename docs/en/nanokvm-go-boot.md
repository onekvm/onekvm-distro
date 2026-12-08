# NanoKVM Go boot chain and A/B layout

English | [简体中文](../zh/nanokvm-go-boot.md)

NanoKVM Go (machine `onekvm-nanokvm-go`) uses an AX620QF running AArch64 Linux 6.18. The device
boots from an SD card: OneKVM SPL, BL31, and upstream U-Boot load a per-slot FIT image, the root
filesystem uses read-only SquashFS A/B slots, and system updates use RAUC bundles. Video enters over
USB-C DP Alt Mode, and networking is Wi-Fi only. For failure recovery, see
[NanoKVM Go boot failure recovery](nanokvm-go-recovery.md).

## Hardware

| Item | Hardware facts | System implementation |
| --- | --- | --- |
| CPU | AX620QF, dual-core Cortex-A53; vendor firmware runs AArch32, SoC supports AArch64 | AArch64; tune, Rust, and linker settings come from shared `meta-sipeed/conf/machine/include/onekvm-ax620e.inc`; BL31 brings up the second core via PSCI |
| Memory | 256 MiB LPDDR4 starting at `0x40000000` | See [Memory layout](#memory-layout) |
| SD | `/dev/mmcblk1` | See [SD A/B layout](#sd-ab-layout) |
| Serial | UART3 `0x06080000`, `ttyS3`, 115200 | SPL, BL31, U-Boot, and Linux all use UART3 |
| Network | AIC8800D80 SDIO Wi-Fi, no Ethernet; SDIO reset on GPIO1_A28 | Shared AIC8800 driver and firmware; `machine.json` declares no Ethernet |
| Bluetooth | AIC8800 SDIO BT | Kernel Bluetooth modules and BlueZ; `AutoEnable=false`, enabled by Core only during initial Wi-Fi provisioning |
| DP bridge | LT7911EXC on main USB-C DP Alt Mode, also handles USB-PD; I²C0 `0x41`, IRQ GPIO1_A0, reset GPIO1_A1 | `lt7911_manage` driver, checks chip ID on probe, interface at `/proc/lt7911_info`; see [EDID](#edid) |
| USB | DWC3 OTG, default device role | configfs gadget, VID:PID `359f:3305` |
| Screen | SPI2 ST7789P3, 240×284 RGB565; CS GPIO1_A27, DC GPIO1_A19, reset GPIO0_A31 | `fb_st7789p3`; U-Boot draws the logo first, Linux preserves the frame |
| Backlight | UART1_TXD pin muxed to PWM06 | AX620E PWM driver, PWM1 channel 2 |
| Touch | Hynitron, I²C1 `0x15`, IRQ GPIO0_A2, reset GPIO0_A4 | `hynitron-cst816x`; x 0–239, y 0–295, inverted Y |
| Accelerometer | Vendor DT declares SC7A20 (I²C0 `0x19`), unpopulated on hardware | DT keeps the node disabled; driver is still built as a module, neither installed in the image nor auto-loaded |
| DP audio | I²S slave | Go PAD0 routing set to `0x320` |
| Internal playback | Internal codec and I²S master | `ax620e-codec` + DesignWare I²S, 48 kHz stereo |

The vendor media stack depends on 32-bit glibc `libax_*.so` libraries and cannot load on a musl
system. OneKVM uses the open VIN / VCMD / TDP drivers (`onekvm-ax620e-media-modules`).

## Boot chain

```text
BootROM → boot.bin (OneKVM SPL, AArch64 EL3)
        → atf.img (BL31, EL3, no OP-TEE)
        → uboot.bin (upstream U-Boot, EL1)
        → boot-a.itb / boot-b.itb → bootm → Linux + built-in initramfs
        → SD root slot, or Wi-Fi + NFS root
```

| FAT file | Recipe | Source |
| --- | --- | --- |
| `boot.bin` | Built by `onekvm-go-spl`, signed and wrapped by `onekvm-nanokvm-go-firmware` | `boot/bl1` on branch `go/vendor-uboot` of `ax620e_sdk` |
| `atf.img` | `onekvm-go-atf`, sharing `meta-sipeed/recipes-bsp/atf/onekvm-ax620e-atf.inc` | TF-A 2.7 from the same SDK, `PLAT=ax620e` |
| `uboot.bin` | `onekvm-go-uboot` | Upstream U-Boot release with AX620E SoC patches in `meta-sipeed/recipes-bsp/u-boot/files/` and board patches in `meta-sipeed/meta-nanokvm-go/recipes-bsp/u-boot/files/`, `nanokvm_go_defconfig` |
| `boot-{a,b}.itb` | `onekvm-nanokvm-go-boot-image` | `linux-ax620e` (`ax620q_nanokvm_go_defconfig` + `ax620q-nanokvm-go-trim.cfg`) |

Pinned revisions:

| Input | Variable |
| --- | --- |
| [ax620e_sdk](https://github.com/onekvm/ax620e_sdk) | `SRCREV` in `meta-sipeed/meta-nanokvm-go/recipes-bsp/firmware/go-sdk.inc` |
| [onekvm-nanokvm-go-machine](https://github.com/onekvm/onekvm-nanokvm-go-machine) (`/init`, machine files) | `SRCREV` in `meta-sipeed/meta-nanokvm-go/recipes-onekvm/onekvm-machine-nanokvm-go/go-source.inc` |
| Upstream U-Boot | Tag and `SRCREV` in `meta-onekvm-bsp/recipes-bsp/u-boot/onekvm-u-boot-upstream.inc` |
| [Linux 6.18 LTS](https://www.kernel.org/) | `LINUX_VERSION` and `SRC_URI[sha256sum]` in `meta-onekvm-bsp/recipes-kernel/linux/linux-onekvm-lts.inc`, plus the `linux-ax620e` patches |

Assembly scripts for firmware, FIT, and SD images (`package-firmware.py`, `package-fit.py`,
`build-sd.py`) are invoked directly from `/sources/onekvm-nanokvm-go-machine/` inside the build
container; recipes track their contents via `do_compile[file-checksums]` rather than the pinned
revision in `go-source.inc`. Project-maintained non-kernel sources are edited directly in the SDK or
machine repositories; U-Boot stays on upstream sources with Go changes carried as board-layer
patches.

### SPL

`onekvm-go-spl` builds with the SDK's `boot/bl1/sd/nanokvm-go-config.mak`: `ARCH=arm64`,
`SUPPORT_ATF=TRUE`, no OP-TEE, `SUPPPORT_GZIPD=FALSE`. SPL initializes LPDDR4, logs to UART3, arms a
180 s hardware watchdog upon entering C `main`, and reads `atf.img` and `uboot.bin` from FAT.

- `boot.bin` is a 256 KiB ROM container: two 128 KiB packages, each with a 1 KiB header and SPL,
  entry `0x03000400`. EIP firmware sits at offset `0xcc00` in each package, capping SPL at 50 KiB;
  the recipe also verifies that `_bss_end` and `stack_top` do not exceed the OCM window
  `0x03020000`. Packaging uses the SDK's `build/tools/imgsign/spl_AX620E_sign.py` and keys in
  `tools/imgsign`; a raw SPL cannot simply be renamed to `boot.bin`.
- `uboot.bin` and `atf.img` are uncompressed payloads with a 1 KiB Axera signature header. The SDK
  SPL's decompression scratch address `IMAGE_COMPRESSED_PADDR=0x58000000` lies beyond 256 MiB DRAM;
  re-enabling compression requires fixing both the scratch address and length bounds.
- The same recipe also builds `spl-ramtest.bin` (`AX_SPL_GO_RAM_TEST`), which skips DDR
  initialization and is only for in-memory debugging from vendor U-Boot; it is not packaged into
  `boot.bin`.

### BL31

`onekvm-go-atf` builds the SDK's TF-A 2.7 with `-DONEKVM_NANOKVM_GO`: the console is switched to
UART3, and DDR is mapped for 256 MiB starting at `0x40000000` (the vendor default maps from
`ATF_IMG_ADDR` and overruns DRAM). BL31 loads at `0x40040000`, is capped at 256 KiB, and stays
resident in RAM; the kernel DT reserves it with `atf@40040000` (`no-map`). BL33 is entered at
AArch64 EL1. The SDK's PSCI omits `system_reset` / `system_off`, so all resets go through the
hardware watchdog.

### U-Boot

| Item | Behavior |
| --- | --- |
| Entry | SPL loads `uboot.bin` (with 1 KiB header) to `0x44000000` and enters at `0x44000400`. Runs in place with `CONFIG_SKIP_RELOCATE`: AArch64 `ADRP` addresses 4 KiB pages, so relocating by a non-multiple of 4 KiB produces wrong addresses |
| Boot command | Runs `onekvm_go_boot` by default: reads `boot-slot` and loads that slot's `boot-a.itb` / `boot-b.itb`. Without `boot-slot`, loads single-root `boot.itb`, or falls back to trying slot A; if `boot-slot` is invalid, tries slot A first. See [System updates and rollback](#system-updates-and-rollback) for trial rules |
| Verification | Every image in the FIT must have a matching SHA-256, and the default configuration's DT must be compatible with `sipeed,nanokvm-go`; on failure, tries the other slot. If the DT is not 8-byte aligned, checks an aligned copy |
| Command line | First appends `othbootargs` from `uEnv.txt` on FAT (see [Extra kernel parameters](#extra-kernel-parameters)), then `rauc.slot=<slot>` and `onekvm.build-id=` from the FIT default configuration; when loading `boot.itb`, appends `othbootargs` only |
| Decompression | Software-decompresses the gzip kernel to `0x40200000` and places the DT below `fdt_high=0x43100000` |
| Memory | Usable RAM top capped at `0x48000000`, 1 MiB stack; Go+ shares the Go DT and U-Boot reports 512 MiB |
| SD | 50 MHz High Speed (200 MHz / 4) with SDMA; Linux DT uses 33.3 MHz |
| Environment | `CONFIG_ENV_IS_NOWHERE`; `saveenv` has no backing storage |
| Watchdog | Takes over SPL's 180 s watchdog, resetting the timer at each boot step with no background feeding |
| Prompt | `bootdelay=0`, checks UART input once: hold a key from power-on to stop at the prompt. For recovery commands at the prompt, see [the recovery guide](nanokvm-go-recovery.md#u-boot-prompt-recovery) |
| Display | Initializes the panel with the `fb_st7789p3` sequence, draws the logo and progress bar, and adds `onekvm,boot-logo` to the kernel panel node |

The recipe requires `.config` to contain `CONFIG_TEXT_BASE=0x44000400`, `CONFIG_SKIP_RELOCATE`,
`CONFIG_ENV_IS_NOWHERE`, `CONFIG_WDT_AXERA`, `CONFIG_FIT`, and `CONFIG_FAT_WRITE`; rejects
`CONFIG_WATCHDOG`, `CONFIG_WATCHDOG_AUTOSTART`, and any `CONFIG_ENV_IS_IN_*`; caps `u-boot.bin` at
`2 MiB - 1 KiB`; and runs host tests in `board/sipeed/nanokvm-go/boot_slot_test.c` before
cross-compiling.

Secure boot is treated as unfused: only SPL checks `uboot.bin`'s signature, and FIT verifies SHA-256
hashes without signature verification. Switching to fused secure boot requires signing FIT images
and embedding the public key in the U-Boot DT.

### Memory layout

DRAM spans `[0x40000000, 0x50000000)`; all intervals below are half-open `[start, end)`.

| Purpose | Address | Constraints |
| --- | --- | --- |
| DDR retrain | `0x40000000–0x40001000` | Kernel DT `no-map` |
| BL31 | Header `0x4003fc00`; payload `0x40040000–0x40080000` | Resident; kernel DT `no-map` |
| Linux Image + initramfs | `0x40200000–0x43000000`, 46 MiB | `package-fit.py` checks that the A64 Image header's `image_size` does not exceed 46 MiB and `text_offset` is compatible with 2 MiB alignment at `0x40200000`, so the kernel is not relocated into BL31 |
| Boot DT | Below `0x43100000` | DT ≤ `1 MiB - 64 KiB`, leaving room for U-Boot fixups |
| U-Boot | Header `0x44000000`; entry `0x44000400` | Runs in place; `u-boot.bin` ≤ `2 MiB - 1 KiB` |
| Slot FIT | `0x44400000–0x45ffd000`, 29,347,840 B | Read in full before verification; `package-fit.py` rejects larger FITs |
| Crash reserved | `0x45ffd000–0x46000000`, 12 KiB | Kernel DT `no-map`; U-Boot does not write to it |
| U-Boot heap / stack / page tables | Below `0x48000000` | 16 MiB heap, 1 MiB stack; boot-time only |
| Media region | `0x48000000–0x50000000`, 128 MiB | See below |

The kernel DTS reserves 32 MiB for capture (`0x48000000`), 88 MiB for encoder frames (`0x4a000000`),
and 8 MiB for VCMD (`0x4f800000`), all `no-map`. For the boot DTB, `ax620e-media-dtb.py` replaces
the first two regions with a single reusable lazy CMA pool starting at `0x4a000000` of size
`ONEKVM_LAZY_CMA_POOL_MIB` (default 64 MiB) that Linux can use when not streaming; the remaining
56 MiB go directly to Linux, while VCMD remains `no-map`. U-Boot does not use the media region.

### Chainloading from vendor U-Boot

During development, the vendor boot files on the SD card can be left untouched: vendor SPL
initializes DDR, and stopping at the vendor U-Boot prompt lets you load OneKVM's BL31 and Linux.
Power cycling returns to the vendor system on failure.

```text
Vendor SPL (A32) → Vendor U-Boot → go_chain.bin: write RVBAR0, RMR warm reset into AArch64 EL3
  → BL31 → Linux (EL2) or OneKVM U-Boot (EL1)
```

| File on p1 FAT | Load address | Source |
| --- | --- | --- |
| `onekvm/chain/bl31.bin` | `0x40040000` | `onekvm-go-firmware/bl31.bin` |
| `onekvm/chain/Image` | `0x40200000` | `Image-initramfs-onekvm-nanokvm-go.bin` in kernel deploy dir |
| `onekvm/chain/go.dtb` | `0x43000000` | `onekvm-go-boot/go.dtb` (DT inside `boot.itb`) |
| `onekvm/chain/go_chain.bin` | `0x43100000` | `onekvm-go-firmware/go_chain.bin` (`onekvm-go-chain`) |

```text
fatload mmc 1:1 0x40040000 onekvm/chain/bl31.bin
fatload mmc 1:1 0x40200000 onekvm/chain/Image
fatload mmc 1:1 0x43000000 onekvm/chain/go.dtb
fatload mmc 1:1 0x43100000 onekvm/chain/go_chain.bin
icache off
dcache off
go 0x43100000
```

Starting at offset `0x40` in `go_chain.bin` are the BL31 entry, BL33 entry, DTB address (8 bytes
each), and BL33 SPSR (4 bytes); the recipe checks the default values of the first three. Warm reset
does not flush dirty cache lines, so `dcache off` must not be omitted. If FAT contains
`onekvm/nfs-root` and `onekvm/wpa_supplicant.conf`, Linux boots into [Wi-Fi NFS root](#wi-fi-nfs-root).

To chainload OneKVM U-Boot as BL33 instead, skip loading `Image` and `go.dtb`, load the signed
`uboot.bin` (`onekvm-go-firmware-boot/uboot.bin`, saved e.g. as `onekvm/chain/uboot64.bin` while
keeping the vendor file in the FAT root) to `0x44000000`, and patch the BL33 entry and SPSR (EL1h).
U-Boot then boots the SD slot according to `boot-slot`:

```text
fatload mmc 1:1 0x40040000 onekvm/chain/bl31.bin
fatload mmc 1:1 0x44000000 onekvm/chain/uboot64.bin
fatload mmc 1:1 0x43100000 onekvm/chain/go_chain.bin
mw.l 0x43100048 0x44000400
mw.l 0x4310004c 0x0
mw.l 0x43100058 0x3c5
icache off
dcache off
go 0x43100000
```

## SD A/B layout

The SD card MBR disk signature is `0x4f4b5647` (NanoKVM Pro SD uses `0x4f4b5650`). Slot sizes match
NanoKVM Pro SD, using 512-byte sectors:

| Partition | Start sector | Contents |
| --- | ---: | --- |
| MBR | 0 | Partition table only; boot code area is zeroed |
| p1 FAT32 128 MiB, active | 2048 | `boot.bin`, `atf.img`, `uboot.bin`, `boot-{a,b}.itb`, `boot-slot`, `uEnv.txt`, `boot-trial/`, `onekvm/` |
| p2 128 MiB | 264192 | Root A, SquashFS |
| p3 128 MiB | 526336 | Root B, created on first boot |
| p4 | 788480 | userdata, created to end of card by initramfs on first boot |

BootROM and SPL's FatFs locate the first FAT volume in MBR order to read `boot.bin`, `atf.img`, and
`uboot.bin`. FAT must remain the first partition, sectors 0–2047 are untouched outside the partition
table, and the FAT hidden-sector count equals the partition start sector.

`boot-slot` contains `A` or `B` with an optional trailing newline. initramfs operates on the SD card
only when the disk signature and partition geometry exactly match either the written SD image or the
expanded A/B layout:

- The written image contains only p1 and p2, with p2 sized to the root image. On first boot,
  `carrier-expand.sh` from `onekvm-system-lifecycle` writes the partition table in one pass: expands
  p2 to 128 MiB, appends p3, and appends p4 to the end of the card if at least 256 MiB remains; an
  existing p4 keeps its size. No signatures are wiped and no data is moved; power loss retries on
  the next boot.
- A newly created p4 is formatted as f2fs.
- Existing f2fs or ext4 userdata is preserved; a partition carrying either superblock that fails to
  mount is not formatted.
- If userdata is unavailable, boot continues with tmpfs as the overlay upper layer and creates
  `/run/onekvm/userdata-unavailable`.
- The root slot mounts at `/mnt/.rofs`, userdata mounts at `/media/userdata`, and its `storage`
  directory is bind-mounted to `/mnt/storage`. Slots A and B share overlay `upper` / `work` on
  userdata, with persistence keyed by `rauc.slot=`.

Before mounting the overlay, initramfs runs the same `initramfs-kernel-overlay` and
`initramfs-image-overlay` hooks as NanoKVM Pro: removing image-owned file copies from `upper` and
recording the image build ID and kernel magic in `/.onekvm-image-build-id` and
`/.onekvm-kernel-magic` inside `upper`. When both match the current image, persistence skips
per-file comparisons. If the hooks fail, the overlay is still mounted and persistence compares files
individually.

When booted without `rauc.slot=` (U-Boot loaded `boot.itb`), initramfs mounts p2 as ext4 for legacy
single-root cards.

### SD image and first boot

`build-sd.py` builds the 128 MiB FAT volume containing firmware, `boot-a.itb`, `boot-slot` (`A`),
`uEnv.txt`, and `onekvm/install-b`. The shared storage image builder in `onekvm-system-lifecycle`
(`build-image.py`, profile `go-sd`, image footer profile ID 4) then writes
`onekvm-nanokvm-go-sd.img`: a partition table with p1 and p2 only, the used portion of FAT (rounded
up to 1 MiB, rest sparse), Root A at p2's start sector (sized to the root image only), and the image
footer. Because the image ends right after Root A, writing the full image leaves userdata untouched
and preserves existing settings. Both image creation (`ONEKVM_ROOT_SLOT_BYTES`) and the image
builder reject root images exceeding the 128 MiB slot limit.

initramfs first expands the partition table as above; when booting from slot A with
`onekvm/install-b` present on FAT, it displays the installer screen and copies slot A to slot B:

| Step | Action | On failure |
| --- | --- | --- |
| Root B | Copy Root A to p3 in 1 MiB blocks (rounded up from SquashFS `bytes_used`), drop page caches, read both back and compare SHA-256 | Skip boot file copy and keep the marker; slot A boots normally and retries next boot |
| Boot files | Copy slot A's boot file to slot B via a `.new` temp file, verify by read-back, rename into place, then remove the marker | Slot A boots normally with no fallback slot yet; retries next boot |

Slot B's boot file appears only after Root B passes verification, so U-Boot never boots an
incomplete slot B.

RAUC also removes `onekvm/install-b` when writing slot B, preventing a subsequent boot of slot A
from overwriting an updated slot B.

### Extra kernel parameters

Upstream U-Boot reads `uEnv.txt` from FAT and appends the value of the last `othbootargs=` line
after the built-in arguments and before `rauc.slot=`. Image default:

```text
othbootargs=systemd.show_status=error
```

Editing or removing this line in `/boot/uEnv.txt` takes effect on the next reboot; the recipe
variable `ONEKVM_GO_EXTRA_BOOTARGS` sets the image default. The file is parsed without importing
into the U-Boot environment and allows blank lines, `#` comments, and `NAME=VALUE` lines. The entire
file is ignored (booting normally with a single UART notice) if it exceeds 4 KiB; contains bytes
other than printable ASCII, tab, or newline; contains malformed lines; or has arguments longer than
1024 characters or containing `rauc.slot=`, `onekvm.build-id=`, standalone `--`, or unpaired `"`. A
missing or empty file produces no message.

RAUC's bundle hook writes only slot files such as `boot-{a,b}.itb` and never modifies `uEnv.txt`;
first boot likewise copies only slot A's boot file. Because U-Boot is not updated by RAUC,
`uEnv.txt` has no effect on cards flashed before this U-Boot support was added until the card is
re-imaged.

initramfs uses OE's default BusyBox configuration: `dd` accepts only `if/of/bs/count/skip/seek`,
`head` lacks `-c`, and `wc -c` reads the entire file. Tests in the machine repository verify that
`/init` avoids the first two.

## Root filesystem and compression

| Component | Format | Configured in |
| --- | --- | --- |
| Root slot | SquashFS, zstd level 19, 512 KiB blocks; also emits `tar.zst` | `EXTRA_IMAGECMD:squashfs` in `onekvm-nanokvm-go-image.bb`; slot limit `ONEKVM_ROOT_SLOT_BYTES` |
| Built-in initramfs | zstd-compressed cpio embedded in `Image` | `KERNEL_EXTRA_ARGS:append:onekvm-nanokvm-go` in `linux-ax620e_6.18.bb` (`CONFIG_INITRAMFS_COMPRESSION_ZSTD=y`) |
| Kernel in FIT | `Image` (including initramfs) compressed as a whole with `gzip -9` | `package-fit.py` |
| RAUC bundle | verity-format `.fwup`, inner SquashFS using gzip | `BUNDLE_ARGS` in `onekvm-nanokvm-go-bundle.bb` |

Keeping initramfs compressed inside `Image` avoids expanding the full cpio when U-Boot decompresses
the outer gzip stream into the 46 MiB `Image` window. The kernel trim config disables bzip2 / lzma /
xz / lzo / lz4 initrd decompressors and builds in `dm-verity` for RAUC bundle mounting. Before
compilation, the kernel recipe verifies boot-critical options including `RD_ZSTD`, SquashFS
(zlib, zstd), f2fs, overlayfs, VFAT, and NFSv3.

## System updates and rollback

The RAUC bundle contains the root-slot SquashFS together with `onekvm-go-boot/boot.itb` and
`build-id` from the same build, with compatible string `OneKVM NanoKVM Go`. `system.conf` uses a
custom bootloader backed by `/usr/libexec/onekvm/go-bootchooser`; `rootfs.0` / `rootfs.1` map to
p2 / p3 (bootnames `A` / `B`), and FAT is mounted at `/boot`. The backend shares
`meta-onekvm-bsp/recipes-core/rauc/files/onekvm-fat-bootchooser` with PicoKVM, and both U-Boot
ports use the same `boot-slot` and `boot-trial/tries` files.

`install-check` rejects NFS roots, non-A/B cards, an unmounted `/boot`, and systems lacking
`onekvm.build-id=` in cmdline (U-Boot too old). After RAUC writes the inactive slot,
`slot-post-install` refuses to overwrite the running slot, removes any legacy `kernel-x.img` /
`dtb-x.img` for that slot, atomically installs `boot-x.itb` via a temp file, and creates
`.image-refresh-pending` so reinstalling the same build ID also clears overlaid copies of image
files. The backend's `set-primary` then updates slot state, `boot-trial/tries` (`3`), and
`boot-slot` in sequence.

| Stage | Behavior |
| --- | --- |
| U-Boot | Boots `boot-slot` if `boot-trial/tries` does not exist; if 1–9, decrements it in place and boots `boot-slot`; if 0, invalid, or write-back fails, boots the other slot. Overwriting the 2-byte file in place updates only its data cluster and directory entry |
| Linux | Shared `onekvm-rauc-health` checks cmdline build ID, root build ID, and module build ID, and requires `/boot` to be mounted; on pass it runs `mark-good`, and the backend deletes `tries` |
| Health check failure | The Go machine package provides a higher-priority `handle-slot-failure` via update-alternatives that runs `rauc status mark-bad booted`; the backend switches back to the other slot (must be `good`) and ends the trial, then `onekvm-reboot.timer` resets via the hardware watchdog |
| Pre-kernel failure | If initramfs fails to mount root, it stops feeding the watchdog; after three resets `tries` reaches 0, U-Boot boots the other slot, and that slot's health check marks the trial slot `bad` and restores `boot-slot` |

Slot state is stored in `boot-trial/state-a` and `state-b` on FAT; a missing file counts as `good`.
Because FAT lacks atomic rename replacement, the backend writes only when contents change, using a
temp file, `sync`, and `mv`. NFS root (`/run/onekvm/nfs-wifi`) skips health checks.

## Wi-Fi NFS root

U-Boot needs no Wi-Fi or NFS support; NFS mounting is handled by the built-in initramfs of the SD
slot FIT:

1. Mount FAT read-only and read a single IPv4 `server:/absolute/export` line from `onekvm/nfs-root`
   plus credentials from `onekvm/wpa_supplicant.conf`; shell content on FAT is never executed.
2. Load AIC8800, authenticate and run DHCP with timeouts, and mount root via NFSv3 / TCP / hard /
   nolock.
3. Preserve `wpa_supplicant` along with its `/run` config, control socket, and DNS across
   `switch_root`; mark `wlan0` unmanaged by networkd, mask the normal supplicant service, and let
   `onekvm-go-nfs-network.service` in the root system renew DHCP leases.
4. Create `/run/onekvm/nfs-wifi` and write `dev` to `/run/onekvm/boot-slot`. Core does not take over
   this wireless link.

Without `onekvm/nfs-root` on FAT, initramfs mounts the SD root slot per `rauc.slot=`. Default SD
images do not include either file or any Wi-Fi credentials. The NFS export must allow root writes;
do not modify the active wireless connection carrying root. The kernel in the FIT and the modules in
the NFS root must come from the same build (`make ... build image nfs` produces both). NFS boots do
not increment the Recovery boot counter.

## Watchdog

| Stage | Behavior |
| --- | --- |
| SPL | After entering C `main`, configures a 180 s two-stage countdown at 24 MHz; BootROM and early SPL assembly are unprotected |
| BL31 | Leaves the watchdog running |
| U-Boot | Takes over the same timeout and resets it at each boot step without background feeding; an idle prompt also resets |
| initramfs | `onekvm-go-watchdog --boot` sets a 60 s timeout and feeds it, with a 240 s boot grace window; entering Recovery cancels the grace window; fatal errors stop feeding to trigger reset |
| Root system | `onekvm-watchdog.service` first waits for the initramfs feeder to hand off via `go-watchdog-handoff`, then takes over with `--startup-timeout-sec 180 --hardware-reset`, ordered before `onekvm.service` without auto-restart |
| Reboot | `onekvm-reboot.timer` triggers `onekvm-go-reset.service`, resetting via a 5 s hardware watchdog |

The watchdog can only reset the SoC; it cannot repair a corrupted SPL or U-Boot on the SD card.

## EDID

The source reads EDID from LT7911EXC's Shadow RAM (512 B). At power-on, the bridge loads EDID from
Flash into MCU RAM; every time DP attaches or re-enters Alt Mode, firmware rewrites Shadow from that
copy (status register `E0AE` transitions through 4 to 5), after which the PD task sends HPD. In
Type-C mode, HPD is a firmware-generated USB-PD Attention message, with no standalone HPD pin for
the driver to toggle. Shadow cannot be read back, and MCU RAM is inaccessible over I²C.

| Write mode | Driver behavior | Persistence |
| --- | --- | --- |
| Permanent (`/proc/lt7911_info/edid`) | Skips erase/write if identical to Flash; otherwise reads the 4 KiB sector holding EDID, erases only that sector, writes back remaining contents, reads back to verify, and resets the bridge | Survives power loss |
| Temporary (`/proc/lt7911_info/edid_shadow`, root-writable only) | Does not write Flash. Resets the bridge, waits for status 5, writes `E0EE=1` to halt the MCU, rewrites Shadow in firmware's load order, then writes `E0EE=0` to resume so firmware sends HPD normally | Cleared by reboot, permanent write, or bridge firmware update |

While a temporary EDID is active, the driver polls `E0AE` every 100 ms and rewrites Shadow before
HPD whenever it sees 3 or 4; if rewriting fails, it discards the temporary EDID and resets the
bridge back to the Flash EDID. `edid_snapshot` reports the EDID seen by the source and is unaffected
by Flash reads.

System reboot does not reset the bridge: the temporary EDID stays in Shadow until DP re-attaches or
the bridge resets, but after reboot the driver only knows the Flash EDID, `edid_snapshot` reports
that Flash EDID, and the driver no longer rewrites the temporary EDID. The machine package also
ships a 720p60 preset EDID.

## Building

```sh
make ONEKVM_MACHINE=onekvm-nanokvm-go config show
make ONEKVM_MACHINE=onekvm-nanokvm-go build firmware   # boot.bin, atf.img, uboot.bin
make ONEKVM_MACHINE=onekvm-nanokvm-go build kernel
make ONEKVM_MACHINE=onekvm-nanokvm-go build image sd   # SD image and RAUC bundle
make ONEKVM_MACHINE=onekvm-nanokvm-go build image nfs  # NFS root and slot FIT
```

The kas entry point is `kas/nanokvm-go-system.yml`, with `firmware`, `sd`, and `nfs` using
`kas/nanokvm-go-firmware.yml`, `kas/nanokvm-go-sd.yml`, and `kas/nanokvm-go-nfs.yml` respectively.
Debug worktrees (`ax620e_sdk`, `onekvm-u-boot`, `onekvm-nanokvm-go-machine`, `linux-6.18-ax620e`,
etc.) are selected with `ONEKVM_DEBUG_WORKTREES` (see [Debug builds](debug-build.md));
`onekvm-u-boot` must be an upstream U-Boot worktree with the patches above applied.

| Deploy artifact | Contents |
| --- | --- |
| `onekvm-go-firmware/` | Unsigned `spl.bin`, `bl31.bin`, `u-boot.bin`, `go_chain.bin`, `spl-ramtest.bin`, plus ELF / map files |
| `onekvm-go-firmware-boot/` | Signed and wrapped `boot.bin`, `atf.img`, `uboot.bin`, and manifest |
| `onekvm-go-boot/` | Slot FIT `boot.itb`, its `go.dtb`, `build-id`, and manifest |
| `onekvm-nanokvm-go-sd.img` | SD image plus `.sha256` and `.manifest` |

`build-sd.py` verifies firmware and FIT SHA-256 hashes and arm64 architecture against both
manifests; the SD recipe also verifies that the FIT and root build IDs match, and the image builder
checks root filesystem type and slot size. Firmware packaging, FIT assembly, and SD assembly tasks
always rebuild from current artifacts without creating deploy sstate, avoiding stale FIT or disk
images being restored after debug rebuilds.

## References

- SDK: [SPL](https://github.com/onekvm/ax620e_sdk/tree/go/vendor-uboot/boot/bl1),
  [Chainloader](https://github.com/onekvm/ax620e_sdk/tree/go/vendor-uboot/boot/onekvm-go-chain),
  [BL31 platform](https://github.com/onekvm/ax620e_sdk/tree/go/vendor-uboot/boot/atf/arm-trusted-firmware-2.7/plat/axera/ax620e)
- Sipeed vendor kernel: [Go DTS](https://github.com/sipeed/maix_ax620e_sdk_kernel/blob/f0c18b62e4c4aca3638ca55bc0f359f9e724254f/linux/linux-4.19.125/arch/arm/boot/dts/axera/AX620Q_emmc_arm32_k419_sipeed_nanoagent.dts),
  [LT7911](https://github.com/sipeed/maix_ax620e_sdk_kernel/blob/f0c18b62e4c4aca3638ca55bc0f359f9e724254f/linux/linux-4.19.125/drivers/misc/lt7911_manage.c),
  [ST7789P3](https://github.com/sipeed/maix_ax620e_sdk_kernel/blob/f0c18b62e4c4aca3638ca55bc0f359f9e724254f/linux/linux-4.19.125/drivers/staging/fbtft/fb_st7789p3.c)
