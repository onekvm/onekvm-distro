# Boot-time chain of trust

English | [简体中文](../zh/boot-trust.md)

Install-image signatures are verified only when the Installer or Recovery consumes
an artifact (see [Release verification policy](verification-policy.md)). After
reboot, the firmware and initramfs listed below select the actual root partition.
Whether the code supports signature verification and whether a device has fused a
root of trust are two separate questions and must be confirmed independently.

| Boot implementation | Root of trust and bootloader | Kernel, DTB, and initramfs | Mounted root |
| --- | --- | --- | --- |
| NanoKVM Cube / PCIe, SG2002 | BootROM loads FSBL, OpenSBI, and U-Boot from `fip.bin` on SD. The [sophgo-fsbl recipe](../../meta-sipeed/meta-nanokvm/recipes-bsp/sophgo-fsbl/sophgo-fsbl_git.bb) builds with `FSBL_SECURE_BOOT_SUPPORT=`. BootROM and eFuse state are unconfirmed. | `uEnv.txt` on the boot FAT partition selects A/B and loads `boot.sd` or `boot-b.itb`. The FIT kernel, ramdisk, and FDT each carry a SHA-256 hash, with no publisher signature on configurations; `CONFIG_FIT_SIGNATURE` is disabled in U-Boot. [FIT script](../../meta-sipeed/meta-nanokvm/recipes-bsp/boot/onekvm-nanokvm-boot-image/oe-nanokvm-fit-image.sh) | Mounts SquashFS directly from `mmcblk0p2/p3`; `mmcblk0p4` provides the persistent overlay. |
| NanoKVM Pro eMMC, AX630C | BootROM → stock SPL/ATF/U-Boot; eMMC installation preserves the stock firmware prefix and environment. ROM security state, stock certificates, and public-key handoff are unconfirmed. [Pro A/B and Recovery](nanokvm-pro-ab-recovery.md) | A/B scripts on boot FAT load a legacy kernel uImage, DTB, and initramfs uImage before running `bootm`, with only uImage CRC and format checks. | Slot scripts specify the physical slot via `root=` and `rootfstype=`. Current builds use SquashFS; the Pro kernel and Recovery can still read EROFS slots. A persistent overlay is mounted on top. |
| NanoKVM Pro SD, AX630C | Stock boot policy, or a specifically authorized SD-first SPL → ATF/U-Boot on SD. Load-time checks on SD firmware do not establish a confirmed production root of trust. [Pro SD](nanokvm-pro-sd.md) | Shares boot artifact format with eMMC; A/B scripts select different media and partitions. | `root=PARTUUID=4f4b5650-02/03`; persistent data partition is `-04`. |
| NanoKVM Go, AX620Q | `boot.bin` (OneKVM SPL) on SD is packaged with the SDK signing tool and SDK development key; `atf.img` and `uboot.bin` carry Axera signature headers checked by SPL. eFuses, public-key fingerprint, and whether ROM enforces signature verification are unconfirmed. [Firmware recipe](../../meta-sipeed/meta-nanokvm-go/recipes-bsp/firmware/onekvm-nanokvm-go-firmware_1.0.bb) | U-Boot selects `boot-a.itb` or `boot-b.itb` from FAT, falling back to single-root `boot.itb` when `boot-slot` is absent; `go_load_fit` checks component hashes with `CONFIG_FIT_SIGNATURE` disabled. [Go boot chain](nanokvm-go-boot.md) | initramfs mounts SquashFS read-only from `mmcblk1p2/p3`; `mmcblk1p4` provides the persistent overlay. |
| PicoKVM, RV1106 | BootROM → SD idbloader/SPL → U-Boot; a MaskROM/USB load path also exists. Fuse policy and ROM root public key are unconfirmed. [U-Boot recipe](../../meta-luckfox/meta-picokvm/recipes-bsp/u-boot/onekvm-picokvm-uboot_git.bb) | A/B each load an external-data FIT; kernel and FDT carry SHA-256 hashes, with no publisher signature on configurations. [FIT script](../../meta-luckfox/meta-picokvm/recipes-bsp/boot/onekvm-picokvm-boot-image/oe-picokvm-fit-image.sh) | initramfs mounts SquashFS read-only from the selected eMMC or SD slot, layered with the userdata overlay. |
| QEMU x86-64 | OVMF loads GRUB from the ESP. Default QEMU tests do not verify Secure Boot `db` authorization for EFI binaries or the kernel. [Partition layout](../../meta-qemu/meta-qemux86-64/files/wic/onekvm-qemux86-ab.wks.in) | GRUB loads `bzImage` and initramfs from `boot_a/b`. [GRUB config](../../meta-qemu/meta-qemux86-64/files/wic/onekvm-grub.cfg) | `PARTLABEL=rootfs_a/b` use dm-verity for SquashFS by default. Userdata provides an ext4 overlay. |

Recovery's `recovery.zip` comes from the boot FAT partition. If boot firmware or
the FAT partition can be modified through another channel, the origin of Recovery
itself must also be verified. A SHA-256 computed over a FIT read from storage
covers only that specific read. Boot entries, kernel command lines, recovery
entry points, and firmware fallback paths all belong to the same trust boundary.

## RAUC and the mounted root

RAUC authenticates the bundle manifest with CMS and uses its root hash, salt
and tree size to verify the bundle during installation. After reboot,
`ONEKVM_ROOT_VERITY` independently controls verification of the local read-only
root. It defaults to 1 on QEMU x86-64 and 0 on hardware. When disabled,
initramfs mounts the physical slot directly.

When enabled, the builder pads SquashFS or EROFS to 4 KiB and appends a SHA-256
hash tree and Reed-Solomon parity (`fec_roots=2`) in the same partition. This
adds about 1.6% to the image. The build fails if the result exceeds the slot.
Each boot slot carries its own data block count and root hash in the x86
initramfs file `/etc/onekvm-root-verity` or the DTB root property
`onekvm,root-verity` on hardware. Update the boot files and root image together.

Initramfs mounts the local slot through the read-only `onekvm-root` mapping.
Missing or invalid metadata and mapping errors prevent the mount. The kernel
verifies reads on demand, corrects recoverable errors in memory without writing
back to the medium and returns I/O errors for unrecoverable reads. NFS, writable
overlays and userdata are outside the mapping. An overlay can still shadow
configuration and startup services. Trust in the root hash depends on firmware
and boot file integrity. This option does not enable Secure Boot.

### Enable verification in a development build

Hardware images need versions of `onekvm-system-lifecycle`, Recovery and the
machine init scripts that preserve the complete protected root. Update the
installation tools first. Older Installer and Recovery versions reject the v2
installation image trailer. Until the release pins include these changes, use
matching source worktrees. For example, build for NanoKVM with

```sh
ONEKVM_DEBUG_WORKTREES=onekvm-system-lifecycle,onekvm-recovery,onekvm-nanokvm-machine \
  make ONEKVM_MACHINE=onekvm-nanokvm ONEKVM_ROOT_VERITY=1 build image default
```

NanoKVM Pro shares the firstboot script from `onekvm-nanokvm-machine`. Select
`onekvm-nanokvm-go-machine` for Go or `onekvm-picokvm-machine` for PicoKVM.
Use `ONEKVM_ROOT_VERITY=0` to build the original format.
