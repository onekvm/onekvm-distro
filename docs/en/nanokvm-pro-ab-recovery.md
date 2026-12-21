# NanoKVM Pro Shared A/B and Recovery

English | [简体中文](../zh/nanokvm-pro-ab-recovery.md)

Pro SD, Pro eMMC, and Cube share layout resolution and image construction in
`storage/` of the
[onekvm-system-lifecycle](https://github.com/onekvm/onekvm-system-lifecycle)
repository, firstboot in
[onekvm-nanokvm-sg200x-machine](https://github.com/onekvm/onekvm-nanokvm-sg200x-machine),
and the recovery flow in
[onekvm-recovery](https://github.com/onekvm/onekvm-recovery); hardware
differences are handled by profiles and the bootchooser. The root filesystem is
SquashFS (see `ONEKVM_ROOT_FSTYPE` in `meta-onekvm/conf/distro/onekvm.conf` for
the current default), and A/B slots share `upper/work` on userdata. New userdata
partitions use f2fs, while existing ext4/f2fs partitions are preserved without
reformatting. Both Pro media share the same `OneKVM NanoKVM Pro` compatible
string and root image. Cube, Pro SD, and Pro eMMC all use 128 MiB per slot;
builds fail if the root image exceeds this limit, including standalone signed
update bundle builds.

The Pro kernel, update flow, Recovery, installer, and storage status all
recognize both SquashFS and EROFS roots, with EROFS retained only for
compatibility with legacy slots. Signed bundles themselves use SquashFS and are
written to the root slot as `raw` by RAUC; each slot's boot script supplies its
own `rootfstype`, so falling back to an older EROFS slot still mounts it as
EROFS.

## Build and artifacts

```sh
make ONEKVM_MACHINE=onekvm-nanokvm-pro build image sd
make ONEKVM_MACHINE=onekvm-nanokvm-pro build image emmc
```

Make has no subcommand for signed update bundles. Reuse the Pro build directory
(`KAS_BUILD_DIR` from `make config show`, defined in `mk/machines.mk`) and the
image kas configuration directly:

```sh
build_dir=$(make -s ONEKVM_MACHINE=onekvm-nanokvm-pro config show | sed -n 's/^KAS_BUILD_DIR=//p')
ONEKVM_MACHINE=onekvm-nanokvm-pro KAS_BUILD_DIR="$build_dir" \
  ./scripts/kas.sh shell kas/nanokvm-pro-sd.yml \
  -c 'bitbake onekvm-nanokvm-pro-sd-bundle onekvm-nanokvm-pro-emmc-bundle'
```

Configure debug worktrees and local component mirrors according to
[debug builds](debug-build.md); do not put `externalsrc` or temporary `SRCREV`
overrides into `kas/`. Artifacts are deployed under
`tmp/deploy/images/onekvm-nanokvm-pro/` in the Pro build directory:

- `onekvm-nanokvm-pro-sd.img`, `onekvm-nanokvm-pro-emmc.img`, and their
  `.manifest` and `.sha256` files.
- SD/eMMC `*-bundle-*.fwup`: signed verity bundles containing the root image,
  A/B boot scripts for both media, kernel, DTB, initramfs, build ID, and
  `recovery.zip`. The install hook selects the boot script for the active media.

Each `.img` ends with a 512-byte OneKVM trailer without changing the payload
length or partition offsets. The first 480 bytes hold metadata, and the final 32
bytes hold the SHA-256 digest over `payload + metadata`. Fields are
little-endian with offsets relative to the start of the trailer:

| Offset | Field |
| --- | --- |
| `[0:16]` | magic `ONEKVM-IMG-META\0` |
| `[16]` u16 | format version 1 for a plain root or 2 for [dm-verity with FEC](boot-trust.md) |
| `[18]` u16 | metadata length (480) |
| `[20]` u8 | profile: `1=nanokvm`, `2=pro-sd`, `3=pro-emmc` |
| `[21]` u8 | media: `1=SD`, `2=eMMC` |
| `[22]` u16 | network policy flag: 1 when the root contains the network policy marker file |
| `[24]` u64 | payload length |
| `[32]` u16 | build ID field length (96) |
| `[36:68]` | payload SHA-256 |
| `[68:164]` | build ID |
| `[164]` u16 | machine name length |
| `[168:232]` | machine name, e.g. `onekvm-nanokvm-pro` |
| Last 32 bytes | whole-file hash |

See `storage/build-image.py` in `onekvm-system-lifecycle` for construction
details. `.img.sha256` remains the whole-file release checksum. The flasher
reads and validates the trailer first, then selects the SD or eMMC write path by
profile; the trailer itself is never written to the target media. Images without
a trailer must be rejected so an image for the wrong media is not flashed into
an unbootable state.

The SD image is a compact two-partition carrier that expands to four partitions
on first boot; see [Pro SD System Image](nanokvm-pro-sd.md). Do not flash the
whole card online while running from the active SD root.

## Cube/SG200x layout and upgrade compatibility

New Cube/SG200x images use a 128 MiB boot FAT: boot starts at sector 1, rootfs A
at `264192`, rootfs B at `528384`, and userdata at `790528`; rootfs A and B are
128 MiB each, with a 1 MiB alignment gap before B. On existing devices still on
the legacy layout (32 MiB boot, rootfs A at `67584`, rootfs B at `331776`), the
storage resolver recognizes the legacy geometry, and RAUC/Recovery updates only
the existing partitions and boot files without repartitioning online. New full
images are only for new-layout devices or offline reflashing.

The SD release carrier ships a single `boot.sd` and uses a `bootclone` marker
containing `A` to declare the copy source for slot B. First boot creates and
verifies an independent `boot-b.itb` from the protected RAM backup, then deletes
`bootgrow` and `bootclone`; after installation, slots A and B each keep their
own FIT image, selected by `uEnv.txt`. When Recovery imports such an `.img`, it
verifies the markers and A/B build IDs first, then writes the same FIT to the
target slot's file while preserving the active slot. Legacy dual-FIT images
continue using their respective payloads. Older Recovery releases must be
updated via `.fwup` before they can recognize single-FIT `.img` files.

## Legacy Pro layout migration

The signed bundle's `install-check` hook verifies that both slots are 128 MiB
before any write occurs. Older Pro layouts such as 512 MiB per slot have
different start offsets for slot B and userdata and cannot be repartitioned
through a normal RAUC update: back up userdata (including upper, configuration,
extensions, and storage) from NFS or an offline system, reflash the new carrier,
let firstboot create the layout, and then restore the data. Do not flash the
whole card online from an active SD root, and do not simply move the userdata
start offset and reuse the old filesystem. Per-slot upper directories from early
experimental builds are migrated to the shared upper directory on first upgrade
boot; once migrated, do not roll back directly with an old experimental boot
script.

## eMMC layout

The vendor raw image has no MBR or GPT. Partitions come from
`AX630C_emmc_arm64_k419_sipeed_nanokvm.xml` in the axp package, where `unit=2`
specifies 1 KiB units laid out contiguously from byte 0. Vendor Linux does not
read an on-disk partition table; `blkdevparts` matches this table, making the
root partition `mmcblk0p17`.

| Partition | Byte offset | Size |
| --- | ---: | ---: |
| spl | 0 | 768 KiB |
| ddrinit | 786432 | 512 KiB |
| atf / atf_b | 1310720 / 1572864 | 256 KiB each |
| uboot / uboot_b | 1835008 / 3407872 | 1536 KiB each |
| env | 4980736 | 1024 KiB, empty in release images |
| logo / logo_b | 6029312 / 12320768 | 6144 KiB each |
| optee / optee_b | 18612224 / 19660800 | 1024 KiB each |
| dtb / dtb_b | 20709376 / 21757952 | 1024 KiB each |
| kernel / kernel_b | 22806528 / 89915392 | 64 MiB each |
| boot | 157024256 | 128 MiB FAT |
| rootfs | 291241984 | 4608 MiB ext4 in image, fills remaining space on device |

Code partitions begin with the Axera signature header `0x55543322`. The rootfs
inside the axp package is Android sparse (`0xED26FF3A`), which expands to the
ext4 region above. `tools/pack-pro-emmc.py` in
[onekvm-nanokvm-pro-machine](https://github.com/onekvm/onekvm-nanokvm-pro-machine)
reassembles the axp into a raw image according to this table; the output
includes the vendor boot chain and must not be written to eMMC from LBA 0 with
`dd`.

OneKVM's eMMC system area uses the same four region sizes as the final SD
layout. SPL reads ddrinit, ATF, U-Boot, and OP-TEE at fixed offsets, so those
partitions remain in place; `optee_b` ends at byte 20,709,376. The logo
partitions sit between env and OP-TEE and are not used as system partitions. The
system area begins at the next 1 MiB boundary (byte 20,971,520, sector 40960).
The kernel, DTB, and initramfs live in FAT without separate kernel slots, and no
MBR is written to disk.

| Region | Byte offset | Sector | Size / purpose |
| --- | ---: | ---: | --- |
| boot FAT | 20971520 | 40960 | 128 MiB; A/B kernel, DTB, initramfs, scripts, and Recovery |
| rootfs A | 155189248 | 303104 | 128 MiB read-only root slot |
| rootfs B | 289406976 | 565248 | 128 MiB read-only root slot |
| userdata | 423624704 | 827392 | Remaining user space |

The release image does not carry SPL, U-Boot, or the rest of the boot chain; the
first 20,971,520 bytes are a hole. **Do not overwrite the whole file from LBA 0
with plain `dd`**, as that zeroes the hole and destroys the boot chain. Deploy
only the payload ranges described in the manifest, or use the signed A/B update
flow. The compact image ends after rootfs A; slot B and userdata are created on
first boot. The trailing 512-byte trailer is not part of `pro-rootfs-a` and must
not be written to eMMC as payload data.

Linux enables built-in `CONFIG_CMDLINE_PARTITION`, and the boot script passes:

```text
blkdevparts=mmcblk0:128M@20971520(pro-boot),128M@155189248(pro-rootfs-a),128M(pro-rootfs-b),-(pro-userdata)
root=PARTLABEL=pro-rootfs-a
rauc.slot=A
onekvm.media=pro-emmc
overlayrootrwdev=PARTLABEL=pro-userdata
```

These parameters create `mmcblk0p1`–`p4`; without them, those nodes are not
guaranteed to exist. Initialization verifies MMC type, start sectors, sizes, and
`PARTNAME`, and never writes an MBR to eMMC.

Vendor U-Boot does not have this partition table: `fatload mmc 0:1` cannot read
this FAT, and `axera_boot` does not load the legacy uImage and initramfs from
FAT. OneKVM U-Boot recognizes these four partitions only when sector 0 of
`mmc 0` is not an MBR and sector 40960 is a FAT volume labeled `ONEKVMBOOT`.
When `is_sd_boot` is unset, `bootcmd` is `onekvm_emmc_boot`, which reads up to
64 KiB of `boot.scr` from `mmc 0:1` and executes it; SD-first boot still uses
`onekvm_sd_boot`. OneKVM U-Boot does not write to the environment. When entered
through the vendor eMMC SPL, BL33 runs at EL1, Linux also boots at EL1, and KVM
is unavailable.

## Recovery

A normal system triggers Recovery via the Recovery button in System Settings or
`onekvm-recovery`, which writes a one-shot `/boot/nextboot-mode.txt`. Pro also
supports holding the rotary knob (`KEY_ENTER`) at power-on, while Cube uses the
BOOT button. The marker is deleted before entering Recovery, and the recovery
environment is independent of the normal root filesystem. Without the SD-first
SPL, rebooting an SD system returns to eMMC, so a full shutdown, serial
confirmation, and temporary boot per the
[SD documentation](nanokvm-pro-sd.md#boot-modes) are required; a plain `reboot`
is not a substitute.

Recovery loads `recovery.zip` from the active boot media; while idle, boot,
rootfs, and userdata are not kept mounted. After DHCP, it provides HTTP/HTTPS, a
serial/ACM console, and a Recovery/IP screen (C906L OLED on Cube, JD9853
framebuffer on Pro). SD exposes the whole card as writable USB MSC; Pro eMMC
exposes only ACM to avoid exposing the entire vendor boot area.

For `.fwup`, offline RAUC verifies the CMS signature, mounts the bundle
read-only via dm-verity, and reads and checks each payload incrementally without
keeping a full decompressed copy in RAM; it also verifies the machine compatible
and validates certificates against the signing time. Once verified, it marks the
inactive slot bad, writes the root image with a length bound, reads back its
hash, installs the matching boot payloads and `recovery.zip` for the target
slot, and finally activates the slot. The full `.img` path checks machine/media,
layout, root image (SquashFS or EROFS superblock) size, and payloads, and still
restores only the inactive slot and its matching boot files without touching
MBR, FIP, or U-Boot. Raw images are unsigned and must be obtained from a trusted
source and checked against the release hash. Signature errors and corrupted
payloads must be rejected before any write so the target slot remains untouched.

Offline RAUC, the gzip unpacker, and full `od`/`dd` are loaded into RAM from an
XZ tool payload so neither initramfs image grows. The outer SquashFS of a signed
bundle uses gzip regardless of the root image's compression format.

Factory reset formats only userdata on the active media; resetting the Web user
locates the persistent configuration first. Both actions unbind the USB gadget
before touching storage. See the
[Recovery boot flow](https://github.com/onekvm/onekvm-recovery/blob/main/docs/initramfs-flow.zh-CN.md)
for mount boundaries.

Pro eMMC has only completed host-side image and boot-payload verification so
far; on-device boot and default `bootcmd` acceptance have not yet been run.
