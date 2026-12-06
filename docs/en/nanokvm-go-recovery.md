# NanoKVM Go boot failure recovery

English | [简体中文](../zh/nanokvm-go-recovery.md)

NanoKVM Go has `chip_mode` 0 (SD / USB / UART combo mode). The BootROM reads `boot.bin` from SD p1
first; if that succeeds, it boots immediately without enabling USB. Only if SD boot fails does it
open UART and USB download windows (`32c9:1000`) in turn, halting if no handshake occurs. The public
SDK's FDL2 has no SD-writing path, so there is currently no working AXDL flashing flow.

The pinhole BOOT button on the enclosure does not affect BootROM selection. On the vendor system,
vendor U-Boot reads this button to load the recovery Linux from p1; on OneKVM, the slot FIT's
initramfs reads it to enter [OneKVM Recovery](#onekvm-recovery), which exports the entire SD card as
USB mass storage. If SPL, U-Boot, or both slots' boot files are corrupted, the only remaining
recovery path is removing the screen, taking out the SD card, and writing it with a card reader. For
the boot chain and SD layout, see [NanoKVM Go boot chain and A/B layout](nanokvm-go-boot.md).

## BootROM selection

Based on disassembly of a read-only BootROM dump (`0x01860000`) from a stock Go unit:

| Step | Behavior |
| --- | --- |
| 1 | Read `0x0239000C` (0 on Go); when bit0 is 0, take the SD-first path |
| 2 | Load `boot.bin` from SD; on success, write `0x02340204`=6 (SD channel) and jump to it without enabling USB |
| 3 | On SD failure: wait ~20 ms for UART0 / UART1 handshake, then enable USB `32c9:1000` and wait ~10 s for `<<<` |
| 4 | Still no handshake: try eMMC per bit3..1 (Go has no eMMC), open one more UART / USB round, then halt in place |

The download window exists only during those few dozen seconds after power-on; afterward the ROM
halts in place and does not arm the watchdog. Devices with failing SD reads in
[NanoKVM-Go issue #28](https://github.com/sipeed/NanoKVM-Go/issues/28) hit this path: ROM handshake
and FDL1 (including DDR init) succeed, while FDL2 does not respond.

## Vendor boot chain

| Stage | Read target and behavior |
| --- | --- |
| BootROM | `boot.bin` on p1 FAT32: two 128 KiB ROM containers whose A64 entry warm-resets into AArch32 SPL |
| SPL | Initializes LPDDR4, reads `uboot.bin` from FAT, decompresses via gzipd, and jumps to `0x44000400`; no BL31, single U-Boot copy |
| U-Boot `sd_boot` | Normally reads `/boot/kernel.img`, `dtb.img`, and `configs` from p2 ext4; if BOOT is held or p2 reads fail, appends `boot_key=1` and loads the recovery files of the same names from p1 FAT. Uses header length only, no signature check |
| initramfs `/init` | Normally mounts p2 and runs `switch_root`; exports p2 as USB mass storage if any condition below is met |

Standard vendor images are raw ext4 images written to p2, and vendor in-app updates in SD mode also
copy only the kernel and DTB to p2 `/boot`. Neither touches p1, so field devices typically keep
their factory p1 contents.

## Vendor USB mass storage entry

The vendor recovery Linux initramfs `msc()` exposes USB mass storage via configfs:

| Host-visible item | Value |
| --- | --- |
| USB ID and strings | `359f:3305`, manufacturer `sipeed`, product and serial `nanokvm-go` |
| Disk model | `Linux File-Stor Gadget`: `inquiry_string` is unset, using the Linux default |
| Disk contents | `/dev/mmcblk1p2` only: raw ext4 without a partition table, sized to p2; does not include p1 or the full card |
| Serial | Root shell in RAM on UART3; `show_iostat` prints write progress |

Writes to this drive land only in p2. Entry conditions:

| Trigger | Source |
| --- | --- |
| BOOT held at power-on, or p2 kernel / DTB read failure | U-Boot appends `boot_key=1` and boots the p1 recovery kernel |
| cmdline contains `recovery=1` | initramfs |
| `/boot/rec` exists on p2 | Written by vendor app |
| p2 mount fails and still fails after `e2fsck` | initramfs |

All of these rely on vendor SPL, U-Boot, and recovery kernel residing on p1. OneKVM's SD image
replaces SPL and U-Boot, and `onekvm_go_boot` loads only slot FITs from FAT, so the vendor BOOT-key
path, p2 ext4, recovery kernel, and flashing drive are unreachable.

## OneKVM Recovery

The slot FIT initramfs runs the shared `onekvm-recovery` hook without relying on an SPL / U-Boot
recovery path:

| Entry | Condition |
| --- | --- |
| BOOT button | Held at boot (`GPIO3_A2`, active low), read by initramfs |
| System settings | Advanced Settings → System → Debug & Recovery Tools → Recovery, writes `/boot/nextboot-mode.txt` and reboots |
| Boot counter | Increments `boot_retry_time.txt` on each boot and clears it after 2 minutes of normal operation; enters Recovery after 10 attempts. NFS boots are not counted |

| Host-visible item | Value |
| --- | --- |
| USB | `3346:1009`, product name `OneKVM NanoKVM Recovery` |
| Disk | Entire SD card (`/dev/mmcblk1`), model `OneKVM SD Recovery`, writable |
| Console | One USB ACM and one UART3 (115200); press any key for a shell, run `reboot` to exit |
| Screen | OneKVM logo and English Recovery prompt |

`storage-layout.sh` identifies the SD card by DT compatible `sipeed,nanokvm-go`, disk signature
`0x4f4b5647`, and fixed partition offsets; a freshly written image is expanded to the A/B layout
(including p4) before entering Recovery. During Recovery, the watchdog feeder keeps feeding and
cancels the boot grace period. Because Go has no Ethernet, Recovery provides USB storage and
consoles.

Writing `onekvm-nanokvm-go-sd.img` to the whole Recovery disk restores the system. The image ends
after Root A in p2 without touching userdata; first boot expands the partition table back to A/B,
preserves or creates p4 in place, retains existing settings, and copies Root A to Root B. Because
extensions are prepared per slot and kernel only during system updates, user-installed extensions
remain disabled after a full-card write while their binaries and data stay on userdata; bundled
extensions are unaffected.

To preserve the active slot and partition table, install a signed Go `.img` or `.fwup` from the
UART3 console with `onekvm-recovery-install-fwup FILE`. Image installation writes only the inactive
slot's root filesystem and FIT; SPL, BL31, U-Boot, and userdata remain untouched. You can place the
artifact under `/mnt/storage/` before entering Recovery, then run `onekvm-recovery-prepare-data` on
UART3 to detach USB and mount userdata, using files under `/run/onekvm-recovery-data/storage/` as
input. Reboot after installation to trial the new slot.

## U-Boot prompt recovery

OneKVM U-Boot sets `bootdelay` to 0, so stopping at the prompt requires continuously sending
keystrokes over UART3 from power-on. At the prompt, the 180 s watchdog is still running; stop it
first:

```text
wdt dev watchdog@4840000
wdt stop
```

You can then use `fatload` / `fatwrite` to restore FAT files from on-card backups (such as
`uboot.bin`, `boot-a.itb`, or `boot-slot`), or receive files over UART with `loady` before writing
them, and finally run `boot` to re-run `onekvm_go_boot`:

```text
fatload mmc 1:1 0x44400000 <backup>
fatwrite mmc 1:1 0x44400000 <target> ${filesize}
boot
```

`0x44400000` is the slot FIT load window and serves as a scratch buffer at the prompt. If both slots
are invalid, U-Boot prints `no valid boot image on the SD card` and drops to the prompt, where the
watchdog will still trigger a reset.

The SD system's root account is locked. For serial debugging, run
`setenv bootargs 'systemd.debug_shell=ttyS3 systemd.mask=serial-getty@ttyS3.service'` followed by
`boot`; `onekvm_go_boot` appends the slot parameters afterward, and the environment is not saved.

## Keeping the vendor first stage

Development units where removing the SD card is inconvenient can keep vendor SPL / U-Boot while
using the A/B layout, leaving every step recoverable from the vendor U-Boot serial console:

| Location | Action |
| --- | --- |
| p1 FAT | Do not reformat; keep vendor `boot.bin`, `uboot.bin`, and recovery `kernel.img` / `dtb.img` untouched; add `onekvm/chain/` (BL31, OneKVM U-Boot, `go_chain.bin`), `boot-slot`, and `boot-{a,b}.itb`; add `onekvm/install-b` if placing only slot A's file |
| Sector 0 | Update only disk signature `0x4f4b5647` and p2 / p3 entries (sectors 264192 / 526336, 262144 sectors each); keep p1 entry and boot code area unchanged |
| p2 / p3 | Write Root A / Root B; if only Root A is written, `onekvm/install-b` copies it to Root B on first boot. The vendor system is overwritten, and p4 is created on first boot |

| Boot method | Result |
| --- | --- |
| Unattended | p2 is no longer ext4, so vendor U-Boot takes the recovery path (`boot_key=1`): serial drops to a root shell, USB exports p2, card is not written |
| Hold key from reboot | Stops in vendor U-Boot; because p2 lacks `/boot/configs`, `maix_uboot_autoboot_key` does not disable interruption |
| After stopping, [chainload OneKVM U-Boot](nanokvm-go-boot.md#chainloading-from-vendor-u-boot) | Boots the SD slot per `boot-slot`; switches to NFS boot if `onekvm/nfs-root` is present on FAT |
| OneKVM system hangs | Watchdog reset returns to the two rows above |

## Cases requiring SD card removal

- `boot.bin`, `atf.img`, or `uboot.bin` is corrupted: Recovery is unreachable. The BootROM enables
  USB download only when SD boot fails, and public FDL2 cannot write SD; if SPL loads but fails to
  run, the watchdog can only reset and cannot restore files.
- Neither slot's FIT can boot: U-Boot stops at the prompt, requiring card removal if no serial console
  is attached.

## References

| Reference | Notes |
| --- | --- |
| `ax620e_sdk` `boot/uboot/u-boot-2020.04/cmd/axera/sd_boot/sd_boot.c` | Vendor U-Boot: `check_and_config_upgrade()` reads button; `load_nanokvm_go_boot_images()` selects p2 or p1 |
| `ax620e_sdk` `boot/bl1/driver/gpio/gpio.h` | GPIO3 base `0x06001000`, `0x8c` is `EXT_PORTA` |
| `ax620e_sdk` `build/projects/AX620Q_emmc_arm32_k419_sipeed_nanoagent/initramfs/init` | Vendor USB mass storage conditions |
| `ax620e_sdk` `boot/atf/arm-trusted-firmware-2.7/plat/axera/ax620e/include/ax620e_def.h` | `IROM_BASE` `0x01860000`, 64 KiB |
| [onekvm-recovery](https://github.com/onekvm/onekvm-recovery) `initramfs/20-recovery` | Recovery entries, boot counter, and USB descriptors |
| `meta-sipeed/meta-nanokvm-go/recipes-bsp/u-boot/files/` | OneKVM U-Boot slot selection, prompt, and watchdog behavior |
