# NanoKVM Pro SD System Image

English | [简体中文](../zh/nanokvm-pro-sd.md)

The NanoKVM Pro SD system loads the kernel, DTB, and initramfs from the card's
FAT partition, uses read-only A/B root slots, and stores writable data on a
shared userdata partition. Layout resolution, firstboot, and Recovery are shared
with eMMC; see [Shared Pro A/B and Recovery](nanokvm-pro-ab-recovery.md).

## SD card slot

| Item | Configuration |
| --- | --- |
| Controller | AX630C `0x104e0000` Cadence SDHCI, SPI IRQ 74, built-in driver (`CONFIG_MMC_SDHCI_CADENCE=y`) |
| Devicetree aliases | eMMC, wireless SDIO, and the SD card slot are fixed to `mmc0`, `mmc1`, and `mmc2` |
| Bus | 4-bit, 200 MHz source clock and max card clock |
| Timings | 3.3 V high-speed; 1.8 V SDR12, SDR25, SDR50, DDR50, SDR104 negotiated per card capability |
| Card detect | Polling (`broken-cd`), matching vendor NanoKVM; the alternate GPIO1_A11 is the Desk display's DC line |

Wireless SDIO creates no block device, so the SD card's block device number
cannot be inferred from the host index. The devicetree explicitly configures SD
CLK/CMD/DAT0–3, power, and voltage-select pins; resets, clock initialization,
and per-mode PHY delays are taken from the vendor NanoKVM BSP.

After `CMD11` switches the SDHCI voltage, the driver waits for the external
regulator switch to settle and checks the pad VDET status before switching the
CMD/DAT input pads; initial power-up and failure recovery restore 3.3 V pads,
and an unready voltage returns an error.

Axera SD uses controller hardware tuning rather than eMMC's HRS06 software scan;
do not copy the legacy SDK or generic Cadence software-tuning path. The PHY DLL
is relocked on frequency changes. If a hardware tuning scan times out, the
driver aborts the request, relocks the DLL, waits for stability, and retries a
full scan up to five times (kernel patch
`0007-mmc-axera-sd-tuning-retry.patch`). Tuning succeeds only when the
controller reports a tuned clock; if all attempts fail, an error is returned to
the MMC core without keeping untuned SDR104 or treating residual status after
command/data reset as a valid scan result. Downclocking SDR104 to 100 MHz causes
controller interrupt timeouts and is not a supported configuration. eMMC and
wireless SDIO do not take this path; wireless SDIO is capped at 50 MHz / 3.3 V.

## Root filesystem and boot payloads

The root image is SquashFS with zstd level 19 and 1 MiB blocks
(`EXTRA_IMAGECMD:squashfs` in `onekvm-nanokvm-pro-emmc-image.bb`), selected by
`ONEKVM_ROOT_FSTYPE` in `meta-onekvm/conf/distro/onekvm.conf`. Each slot is
128 MiB, and builds fail if the root image exceeds this limit. The kernel,
Recovery, update flow, and installer can still read EROFS roots (options in
`ONEKVM_EROFS_ARGS`) solely for compatibility with legacy slots; falling back to
an EROFS slot mounts it using the `rootfstype` specified in that slot's own boot
script.

| Payload | Format | Load address | Limit |
| --- | --- | --- | --- |
| `Image-a/b` | gzip-compressed ARM64 legacy uImage; `bootm` decompresses to `0x41000000` | `0x43000000` | 18 MiB compressed, 32 MiB uncompressed |
| `ax630c-a/b.dtb` | Boot DTB built by patching the kernel DTB with the NPU node and lazy CMA pool | `0x47000000` | — |
| `initramfs-a/b.uimg` | zstd 19 compressed cpio with legacy ramdisk header | `0x49000000` | — |

The size limits avoid OP-TEE starting at `0x44200000` and are enforced at build
time by `onekvm-nanokvm-pro-sd-boot`. The ramdisk header still sets its
compression field to gzip: U-Boot ignores that field, Linux auto-detects zstd,
and released installers accept only that value.

The boot script sets `initrd_high=0xffffffffffffffff` before `bootm` so U-Boot
uses the loaded ramdisk in place. Vendor U-Boot reports the onboard 1 GiB RAM as
~2 GiB and would otherwise relocate initramfs beyond physical RAM; Linux then
adds that initrd region to RAM and later allocates kernel objects there once
freed, aliasing the low capture pool and triggering kernel faults when capture
DMA writes into it. Clamping the devicetree memory range alone does not stop
initrd relocation from reintroducing bad addresses.

## Build and artifacts

```sh
make ONEKVM_MACHINE=onekvm-nanokvm-pro build image sd
```

See [debug builds](debug-build.md) for debug worktrees and local component
mirrors, and
[Shared Pro A/B and Recovery](nanokvm-pro-ab-recovery.md#build-and-artifacts)
for signed update bundle commands. Build a development NFS root with
`make ONEKVM_MACHINE=onekvm-nanokvm-pro build image nfs`.

Artifacts are deployed under `tmp/deploy/images/onekvm-nanokvm-pro/` in the Pro
build directory:

| File | Contents |
| --- | --- |
| `onekvm-nanokvm-pro-sd.img` | Symlink to `onekvm-nanokvm-pro-sd-<version>-r<rev>.img` (derived from `ONEKVM_BUILD_ID` without the machine name); compact MBR carrier with a 512-byte trailer |
| `.img.sha256`, `.img.manifest` | Whole-file checksum (including trailer); build ID, layout, input hashes, and SHA-256 hashes of the three boot firmware files |
| `onekvm-nanokvm-pro-sd-image-*.rootfs.squashfs` | Standalone read-only root image |
| `onekvm-nanokvm-pro-sd-bundle-*.fwup` | Signed A/B update bundle containing the root image and matching kernel, DTB, and initramfs |

The trailer sits after the partition payload without altering MBR partition
offsets or sizes; the flasher validates its profile, media type, and SHA-256
before writing the card. See
[Shared Pro A/B and Recovery](nanokvm-pro-ab-recovery.md#build-and-artifacts)
for the format.

## Partition layout

The downloadable image is a compact carrier containing only a boot FAT sized for
the boot files plus headroom and a single root image A. On first boot, initramfs
backs up rootfs, boot files, and `firstboot.txt` to RAM, verifies them, and then
builds the 128 MiB boot FAT, all four partitions, and both A/B slots. Partition
sizes inside the download image do not reflect the installed capacity.

512-byte sectors, MBR disk ID `4f4b5650`, installed layout:

| Partition | Start sector | Contents |
| --- | ---: | --- |
| 1 | 2048 | 128 MiB FAT16: A/B kernel, DTB, initramfs, boot scripts, SD boot firmware, and `recovery.zip` |
| 2 | 264192 | 128 MiB read-only rootfs A |
| 3 | 526336 | 128 MiB read-only rootfs B |
| 4 | 788480 | userdata, expanded to end of card; f2fs on new cards, existing ext4/f2fs preserved |

Root mounting uses `root=PARTUUID=4f4b5650-02` or `-03` rather than relying on
`/dev/mmcblkN` enumeration order. Initialization verifies boot media, slot, and
exact geometry, rejecting unknown layouts; a damaged rootfs A on an existing
layout does not prevent entering Recovery. Both A and B slots share `upper/work`
on userdata, `/data` resides inside upper, and `/mnt/storage` bind-mounts the
storage directory on userdata, matching Cube.

The RAUC compatible string is `OneKVM NanoKVM Pro`; SD and eMMC share the root
image and update flow. Slot aliases `/dev/onekvm-rootfs-a` and `-b` are resolved
solely from the active boot's `root=` parameter, so inserting another storage
medium cannot select the wrong disk. Updates mark the inactive slot bad, write
the root image and matching boot payloads, and activate the slot solely by
copying that slot's script to `boot.scr` on FAT without touching the U-Boot
environment. Health checks verify the build IDs of boot, rootfs, and modules
before calling `mark-good`; on failure, the current slot is marked bad and the
system switches to the other slot and reboots. Device-mapper and dm-verity are
built into the kernel to mount verity-format bundles.

Vendor U-Boot lacks SD auto-scanning and boot-attempt counting: A/B updates and
manual rollback work, but there is neither automatic SD boot at power-on nor
automatic fallback if a kernel fails to boot.

## Upgrade compatibility

The shared A/B writable layer can shadow Core, CLI, web entry points, and video
backends from a new root image. Before mounting overlayfs, initramfs
(`onekvm-image-overlay`) removes stale copies in upper of image-shipped files
under `/usr` according to the target image's package file manifest and clears
the overlay opaque attribute on their parent directories without recursively
deleting unrelated directory contents. Under `/etc`, it removes only copies that
belong to target-image packages and can be proven unmodified: conffiles recorded
in the slot's opkg database whose contents still match the recorded MD5; other
listed files whose inode has not changed since package installation (`ctime` no
later than `Installed-Time`); listed symlinks with identical targets; whiteouts
for paths explicitly referenced as `$D/etc/…` in the package maintainer script
that appeared within 10 minutes of installation and no later than opkg's last
write to that database, or symlinks whose target is also named by that script
(excluding `/dev/null` masks); and copies byte-identical to the package file at
the same path in the target image. Enablement and mask symlinks created by
`systemctl`, unlisted files, and paths also claimed by non-image packages are
preserved. `/data`, `/usr/local`, and local files not listed by image packages
are untouched. Because the target slot's opkg baseline may come from an earlier
boot, it cannot be used to decide which image owns a shared file. Module trees
are isolated per kernel magic.

The image marker in upper is updated only after cleanup succeeds; normal reboots
on the same image preserve independently installed application updates. The Pro
RAUC install hook also writes `.image-refresh-pending` with the target build ID
so same-version reinstalls and slot reuse still trigger cleanup; a kernel magic
change identifies upgrades starting from an older initramfs.

Kernel supplement packages installed through the extension host keep the
standard maintainer script generated by `meta-onekvm-bsp` (a single `depmod -a`
when `$D` is empty): the extension host accepts only allowlisted scripts, and
older hosts accept only this exact form, rejecting anything else during RAUC
pre-check before any write. Target kernel magic, module vermagic, and signatures
are still checked as usual. Although AES is built into the Pro kernel, the root
image baseline still includes the capability package
`onekvm-kernel-module-crypto-aes` so older hosts do not ask to upload an empty
AES package with no `.ko`.

## Boot modes

The SD FAT partition carries source-built `boot.bin` (ROM-SD entry SPL),
`uboot.bin` (OneKVM SD U-Boot), and `atf.img` (SD ATF), along with both slots'
(only slot A in the compact carrier; firstboot populates slot B) kernel, DTB,
initramfs, `boot-a/b.cmd`, `boot-a/b.scr`, and build IDs. `boot.scr` is a copy
of the preferred slot's script.

| Boot chain | Behavior |
| --- | --- |
| Primary eMMC SPL replaced with SD-first SPL | When `uboot.bin` and `atf.img` on SD pass validation, enters SD ATF and SD U-Boot (EL2) and runs `onekvm_sd_boot` |
| ROM boots from SD | `boot.bin` reads vendor DDR parameters from eMMC, then loads SD ATF and SD U-Boot |
| Vendor eMMC SPL and vendor U-Boot | Does not scan SD; load `boot.scr` manually over serial |

The vendor eMMC SPL never enters the SD boot chain automatically; automatic
SD-first boot requires updating the primary SPL after explicit confirmation in
the installer. Vendor `sd_update` and `axera_boot` commands are not equivalent
to generic `boot.scr` scanning, so plug-and-boot from SD must not be claimed on
stock SPL.

Vendor U-Boot uses a simple parser without `if/then/fi` and allows at most 16
arguments per command (including the command name). Boot scripts are therefore
written line-by-line using only `mmc`, `fatload`, `setenv`, and `bootm`; the
build validates commands and argument counts per line so `rauc.slot` and
`onekvm.build-id` reach the kernel intact. Slot selection writes only to SD FAT.

To temporarily boot SD from the vendor U-Boot serial console:

```text
mmc list
mmc dev 1
mmc rescan
fatload mmc 1:1 0x48000000 boot.scr
source 0x48000000
```

In vendor U-Boot, eMMC is `mmc 0` and the SD slot `mmc@104E0000` is `mmc 1`. If
another U-Boot uses different numbering, update the `mmc dev` and `fatload`
device numbers generated by `onekvm-nanokvm-pro-sd-boot` and rebuild. All of
these are temporary RAM operations; do not run `saveenv`.

Before power-cycling a running SD system to retest boot, run `sync`, unmount
`/boot`, and shut down cleanly, waiting for serial confirmation of halt before
cutting power so FAT is not left dirty. SD ATF does not implement PSCI
`SYSTEM_OFF`; the kernel unmounts filesystems and halts safely without cutting
board power.

Verify the target block device before flashing. This image is for SD only and
must not be applied to eMMC user-area or `boot0` offset layouts.

## SD-first SPL and standalone SD U-Boot

| Recipe | Source | Output |
| --- | --- | --- |
| `ax620e-spl` | `boot/bl1` in `onekvm/ax620e_sdk` | Unsigned `baseline`, `sd-first`, and `rom-test` SPL builds with ELF/map and manifest |
| `ax620e-atf` | ATF 2.7 in the same SDK | SD BL31 (`0x40040000`, without OP-TEE) |
| `ax620e-uboot` | Mainline U-Boot (tag in `onekvm-u-boot-upstream.inc`) plus NanoKVM Pro board patches | Standalone SD U-Boot |
| `onekvm-nanokvm-pro-sd-firmware` | Above outputs | Signed `boot.bin`, `uboot.bin`, `atf.img`, and `firmware.json` |

Build this firmware set standalone with
`make ONEKVM_MACHINE=onekvm-nanokvm-pro build firmware`; the SD image depends on
the same recipe via `onekvm-nanokvm-pro-sd-firmware:do_deploy`. The image recipe
checks hashes and sizes in `firmware.json`, signature headers, payload bounds,
and the OneKVM EL2 marker in U-Boot, aborting on any failure; the manifest
records `bootloader_firmware=sd-spl-atf-uboot` and the SHA-256 of all three
firmware files. The compact carrier omits only the duplicate slot-B payloads,
and firstboot expansion preserves these firmware files. See
[`README.sd-firmware.md`](../../meta-sipeed/meta-nanokvm-pro/recipes-bsp/ax620e-boot/files/README.sd-firmware.md)
for provenance and reproduction, and
[`boot/bl1/README.sd-first.md`](https://github.com/onekvm/ax620e_sdk/blob/main/boot/bl1/README.sd-first.md)
in the SDK for the complete format. The explicit `do_test_package` task on
`ax620e-spl` is only for experiments with a custom ATF file and hash, not an
image dependency.

Normal eMMC boot (UDA and all three boot-partition modes) runs the original DDR
init first, preserves the physical eMMC mode, and then inspects `uboot.bin` and
`atf.img` on SD. Only after full reads, header/payload checksums, and compressed
input/output bounds checks pass does SD ATF launch SD U-Boot. Missing or invalid
firmware returns to the vendor eMMC path before handoff; probing has a 1500 ms
deadline and, on failure, stops SD/gzip DMA and restores MMC software state, SD
clocks, and pins. Explicit download, recovery, kernel-failure requests, and
native ROM-SD paths are not intercepted. Once SD ATF is entered, U-Boot or
kernel failures no longer fall back to eMMC.

`boot.bin` is packaged from the `rom-test` build for SD FAT only and **must not
be written to eMMC**. It requires entry from ROM-SD, re-enumerates eMMC at
50 MHz to read vendor DDR parameters, halts immediately if reading fails instead
of reusing RAM from a previous boot, and discards the SD CMD pinmux left by
ROM-SD to verify that the selector establishes SD pin routing on its own. None
of these behaviors are in the eMMC SD-first SPL.

Only OneKVM SD U-Boot carrying the `OKVM` header, ABI 1, and the EL2 request bit
enters at EL2; ordinary vendor SD packages and stock eMMC stay at EL1. This
marker is a selection convention, not cryptographic authentication. OneKVM U-Boot
configures the actual 1 GiB RAM, has no persistent environment, and ignores
vendor A/B records and kernel parameters. Entered from SD-first SPL, `bootcmd`
is `onekvm_sd_boot`: it checks SD, loads up to 64 KiB of legacy `boot.scr`,
rejects truncated payloads, and executes it. Entered from the vendor eMMC SPL,
`is_sd_boot` is unset, so it switches to `onekvm_emmc_boot`, running the same
checks on `mmc 0` and reading `boot.scr` from the first FAT partition. Both
paths use initramfs in place and neither reads nor writes the vendor
environment.

Inside each 128 KiB signed SPL package, EIP firmware begins at `0xcc00`; minus
the 1 KiB header, code is limited to `0xc800` (50 KiB). OE uses LTO and section
GC and checks this boundary at both link time and signing/packaging time; do not
pack assuming 128 KiB of code space.

SPL MMIO accesses must also order normal memory: place `dmb sy` with a `memory`
clobber before register writes and after register reads. With `volatile` alone,
LTO can eliminate DMA verification descriptor initialization, causing hardware to
interpret stale stack data as addresses and commands, corrupting chip metadata
and causing DDR training timeouts and warm-reboot failures. Do not attempt to
work around this by tweaking DDR models, frequencies, or parameters; inspect the
linked descriptor writes and test both cold boot and warm reboot after changes.

Ensure a ROM download recovery method is ready before updating the primary eMMC
SPL: if SPL fails early, neither U-Boot nor NFS recovery is available.

## KVM virtualization

The AX630C's Cortex-A53 implements EL2: both CPUs report `ID_AA64PFR0_EL1` as
`0x2222`, with the EL2 field `[11:8]` equal to `2` (supporting AArch64 and
AArch32). Do not rely on userspace MRS emulation to check this, as Linux
`cpufeature.c` marks the EL2/EL3 fields `FTR_HIDDEN`.

The Pro board defconfig enables `CONFIG_VIRTUALIZATION=y` and `CONFIG_KVM=y`.
KVM's virtual GIC code has link dependencies on GICv3/ITS, so the ARM64 AXERA
trim keeps `ARM_GIC_V3` and enables `ARM_GIC_V3_ITS` by default while the
physical interrupt controller still binds to GIC-400 via devicetree. Because
promptless internal symbols in defconfig are not guaranteed to stick, verify the
final `.config` and a full link.

The GIC-400 GICC region spans 8 KiB starting at `0x01852000` to cover `GICC_DIR`
(offset `0x1000`), enabling split EOI/Deactivate on the host. GICH and GICV sit
at `0x01854000` and `0x01856000`. The VGIC maintenance interrupt is INTID 25
(`GIC_PPI 9`, dual-core mask, level-high in devicetree). Without these
properties, enabling kernel KVM options alone cannot initialize VGIC.

The vendor boot chain drops to EL1 in two places: SPL sets ATF's BL33 SPSR to
EL1h, and U-Boot's `CONFIG_ARMV8_SWITCH_TO_EL1` drops to EL1 again before
launching an AArch64 kernel. ATF itself already supports BL33 EL2 handoff and
starts secondary CPUs at the same exception level via PSCI, so neither ATF nor
OP-TEE needs replacing. EL2 handoff is used only in OneKVM's own SD boot chain
(OneKVM U-Boot disables `CONFIG_ARMV8_SWITCH_TO_EL1`); the vendor system stays
at EL1.

## On-device display splash and installation prompts

OneKVM U-Boot displays the OneKVM boot splash on the Desk edition's JD9853 SPI
LCD without depending on the HDMI/MIPI display stack or reading/writing the
vendor eMMC environment; vendor U-Boot keeps its original splash behavior.
Initramfs continues showing the splash and reports stage progress during
installation and expansion. Assets are generated from `boot-splash/` in
`onekvm-nanokvm-pro-machine`; U-Boot uses pre-rotated RGB565 RLE assets with no
font or image decoder.

If installation validation aborts and the boot partition is writable, diagnostics
are saved in `onekvm-boot-error` as `try-1.zip`, `try-2.zip`, etc., storing the
reason, boot arguments, partitions, mounts, and kernel log separately inside the
archive. If zip creation fails, an identically named directory is created
instead, never keeping both. The screen points to that folder, or directs the
user to the serial console if the boot partition cannot be written.

The installer writes the selected language and time zone into `firstboot.txt` as
`set system language` and `set system time-zone` (defaulting to UTC). Initramfs
parses only the canonical language directive as data—never executing the file—to
display Simplified Chinese, Traditional Chinese, or English prompts. The
first-boot CLI importer persists language, time zone, account, and network
settings.

## Video and audio

HDMI audio is captured via LT6911 I²S, AX630C peripheral DMA, and the ALSA card
`OneKVMHDMI` at 48 kHz, `S16_LE`, stereo. Kernel configuration must set
`CONFIG_AXERA_DMAPER=y` and `CONFIG_SND_SOC_AX630C_HDMI=y`, verified before
compilation so Kconfig cannot silently drop unknown symbols if source is
missing; the corresponding devicetree nodes must also be enabled. On device,
verify that `OneKVMHDMI` appears in `/sys/class/sound/card*/id` and that capture
works. A USB audio card is a separate input and working USB capture does not
prove the HDMI audio driver is installed.

LT6911 bridge management, CSI-2, VIN, VC8000E, TDP, and Hantro are all delivered
as modules. `onekvm-ax620e-media-modules` builds CSI-2, VIN, VC8000E, and TDP
out-of-tree from `osdrv-ax620e`, keeping the existing `kernel-module-*` package
names (`RPROVIDES`) and autoloading; the Pro kernel disables the in-tree drivers
of the same name (verified before compilation) and enables only
`VIDEO_AX620E_EXTERNAL_MEDIA` for the V4L2/videobuf2 modules they depend on.

The boot DTB is first patched with the NPU node by `onekvm-ax630c-npu-dtb.py`
from the NPU module, then by `ax620e-media-dtb.py --lazy-pool-mib` to replace
the two 96 MiB `no-map` reserved regions for VIN and VENC with a single shared
CMA pool sized by `ONEKVM_LAZY_CMA_POOL_MIB` (machine default 96). Capture and
encode buffers are allocated on demand by `onekvm-lazy-cma`: the Pro machine's
`ONEKVM_LAZY_CMA_OPTIONS` sets `normal_request_max_mb=16`, serving requests up
to 16 MiB from normal memory first and larger allocations from the pool; blocks
retained after streaming stops (`retain_max_mb=192`) are returned to Linux under
memory pressure. The default 100 MiB CMA region and 8 MiB VCMD command buffer
remain unchanged.

Driver modules must match the target image's kernel release and magic and cannot
be swapped with modules from another build; driver updates under the same kernel
ABI may be delivered as standalone modules. See
[video driver modules](https://github.com/onekvm/onekvm-video-ax630c/blob/master/docs/zh/video-driver-modules.md).

## Compiler and kernel configuration

See [hardware optimization](hardware-optimization.md) for userspace compiler
policy. Machine settings live in
`meta-sipeed/conf/machine/include/onekvm-ax620e.inc`:

- C/C++ uses the OE `cortexa53` tune (`-mcpu=cortex-a53+crc`), retaining `-O2`,
  strong stack protection, FORTIFY, format-string checks, and linker hardening.
- Cortex-A53 r0p4 requires the erratum 843419 workaround. GCC's CPU flags do not
  pass this switch to the linker, so all target userspace links (including the
  OE Rust linker wrapper) explicitly add `-Wl,--fix-cortex-a53-843419`; do not
  rely on `-Q --help=target` to judge whether the fix is active. The kernel
  retains `CONFIG_ARM64_ERRATUM_843419=y`.
- AX630C reports only FP, ASIMD, and CRC32 without AES/SHA extensions. Because
  LLVM's `cortex-a53` preset enables optional crypto instructions, Rust passes
  both `-C target-cpu=cortex-a53` and `-C target-feature=-aes,-sha2`. Crypto
  libraries with runtime detection keep their own dispatch.
- The kernel separately uses `TARGET_CC_KERNEL_ARCH=-mtune=cortex-a53`, keeping
  ARM64 `-mgeneral-regs-only` and `-O2` while tuning scheduling only. External
  modules such as AIC8800 explicitly use OE's `KERNEL_CC`/`KERNEL_LD` and must
  be rebuilt alongside kernel config changes.

The kernel merges `ax630c-nanokvm-pro-trim.cfg` over the board defconfig, and
`linux-ax620e_6.18.bb` checks critical options before compilation:

- `RANDOMIZE_BASE` is disabled. On this platform, Linux 6.18 forces KPTI when
  KASLR is enabled; Cortex-A53 is on the Meltdown safe list, so disabling KASLR
  lets the kernel decide KPTI from CPU capabilities without `mitigations=off`.
  Kernel address layout is no longer randomized, while userspace ASLR, strong
  stack protection, FORTIFY, and strict kernel/module W^X remain enabled.
- `NR_CPUS=2`; disables VT, PCI, non-board UART variants, Bluetooth
  RFCOMM/BNEP/HIDP, legacy ALSA interfaces and proc debug output, I2C muxes, SPI
  memory, and initramfs decompressors other than gzip and zstd. Disabling
  unrelated NIC vendor menus only prevents accidentally enabling drivers later;
  the menus themselves add no code.
- Host-facing USB dual-role and built-in Gadget support are retained; SCSI,
  `sd_mod`, and `usb_storage` for USB host disks ship as modules. NFS v3/TCP,
  SquashFS/EROFS/overlay, ext4/f2fs, dm-verity, KVM, and VPN/container/firewall
  features are kept and must not be stripped simply because the board lacks
  expansion slots.

## SSH and serial console login

Serial login rejects empty passwords, including for `root`; set a system
password from the web terminal with `passwd` (the web account password is
separate from the system password). Dropbear runs with `-s` and accepts only
public-key authentication. An existing `/etc/default/dropbear` in userdata
overrides the image default: when upgrading, confirm public-key login works
first, then add `-s` and remove `-B` (which allows empty passwords). Even when
`PreferredAuthentications=publickey` is specified, SSH clients try `none` first;
verify that logs show `using "publickey"` and separately verify that
credential-less connections fail.

## Display and preinstalled plugins

On Desk, `onekvm-device-screen-display` owns `/dev/fb0` exclusively and provides
the D-Bus settings interface and web page. The legacy
`onekvm-extension-screen-display` also draws directly to the framebuffer and
cannot run alongside it; on Pro, `onekvm-device-screen-display` declares
replaces/conflicts against the old extension, SD/eMMC root images no longer
install the old extension, and the existing screen configuration directory is
preserved.

The default Pro package group preinstalls the HDMI loopout plugin
(`nanokvm-pro-hdmi-loopout`), whose source and OE recipe live in
[onekvm-extension-hdmi-loopout](https://github.com/onekvm/onekvm-extension-hdmi-loopout),
pinned via `kas/components.lock`.

## Storage media type reporting

Core resolves the `device/type` of the sysfs block device matching `/` from
`/proc/self/mountinfo` (or `/mnt/.rofs` for an overlay root). Only `SD` and
`MMC` report `SD Card` and `eMMC` respectively; NFS, missing devices, and
unresolvable roots return an empty string so the web UI and screen hide the
type. Inserting another storage card does not alter the rootfs media type; the
screen service neither scans all MMC devices nor treats filesystem names as
media types.

Total card capacity on the System page comes from the sysfs sector count of the
block device backing rootfs, while filesystem free space is computed separately
via `statvfs`. Partition mounts are matched by mountinfo device numbers so
`/dev/root` aliases resolve properly, and bind mounts do not override the root
mount's role. Board compatible `sipeed,nanokvm-pro` corresponds to 1 GiB
LPDDR4X; do not infer every board's RAM specification from the AX630C SoC name
alone.

## Diagnostics

See [standalone diagnostics service](diagnostics.md) for the general flow. The
shared script `/usr/libexec/onekvm/collect-diagnostics` detects
`sipeed,nanokvm-pro` in the devicetree and additionally collects the LT6911
read-only proc interface, framebuffer/backlight parameters, temperature, CPU
frequency scaling, Wi-Fi/Bluetooth state, and screen service logs. Baseline data
covers Core D-Bus state (including memory type and total disk capacity), MMC
media identity, partitions and mounts, active slot, RAUC status, package
versions, networking, and system logs.

Audio and virtual-media fields in Core state reflect configuration; actual USB
state is recorded in `hardware/usb-gadget.txt`: UDC `state`/`current_speed`,
configfs gadget device descriptors, configuration attributes, linked functions,
and key properties of each function (including unlinked ones) such as HID
subclass/protocol/`no_out_endpoint`/report descriptor byte length, UAC channels,
and whether virtual media has media loaded (without filenames).
`commands/usb-config.txt` and `commands/audio-config.txt` capture the
corresponding settings, and `logs/usb-link.txt` records USB link transitions
logged by Core since boot.

Collection does not scan I2C, write to the bridge or screen, or capture the
framebuffer; external commands have timeouts and missing interfaces are noted in
the archive. Archives and working directories use private permissions, and sysfs
symlinks are collected by dereferenced content.

## Package feeds

`ONEKVM_RELEASE_CHANNEL` selects the feed path under `pkg.onekvm.org`
(`meta-onekvm/conf/distro/include/onekvm-package-feeds.inc`): `preview`
(default) uses `preview/${DISTRO_VERSION}`, and `stable` uses
`${DISTRO_VERSION}`. Shared packages live under `packages/all` and
`packages/aarch64_cortex-a53/{main,extensions}` (shared by Pro and Go), while
board-specific packages live under `targets/nanokvm-pro`, all using an
uncompressed `Packages` index with a detached signature.
