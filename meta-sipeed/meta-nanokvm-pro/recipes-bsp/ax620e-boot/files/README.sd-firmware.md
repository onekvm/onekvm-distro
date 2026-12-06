# NanoKVM Pro SD boot firmware

English | [简体中文](README.sd-firmware.zh-CN.md)

`make ONEKVM_MACHINE=onekvm-nanokvm-pro build firmware` builds and packages the
SD boot firmware. The SD image build uses the same recipes. SPL and ATF come
from the pinned `ax620e_sdk` source. U-Boot comes from upstream v2026.10 with
the OneKVM board patches.

| Recipe | Output under the machine's `DEPLOY_DIR_IMAGE` |
| --- | --- |
| `ax620e-spl` | `ax620e-spl/spl-rom-test.bin`, ELF/map, manifest |
| `ax620e-uboot` | `ax620e-uboot/u-boot.bin`, configuration, ELF/map, manifest |
| `ax620e-atf` | `ax620e-atf/bl31.bin`, ELF, manifest |
| `onekvm-nanokvm-pro-sd-firmware` | `onekvm-pro-sd-firmware/{boot.bin,uboot.bin,atf.img,firmware.json}` |

The packaging recipe invokes the SDK's `boot/bl1/tools/package-sd-firmware.py`
inside OE. It verifies the input manifests, packages the ROM-SD SPL with its
EIP payload and two 128 KiB copies, compresses and packages U-Boot/ATF, adds the
U-Boot OKVM ABI 1 / EL2 tag, and verifies signatures and loader bounds. The
generated manifest records source revisions, sizes and hashes. The SD image
recipe validates those generated files and copies them into FAT.

`boot.bin` reads the factory eMMC DDR parameter package using fresh 50 MHz
enumeration and loads SD ATF/U-Boot. It belongs only in SD FAT and must never
be used as an eMMC SPL update. U-Boot is the isolated OneKVM SD configuration
with a RAM-only environment. ATF is compiled for the SDK's AX620E/AX630C platform
at `0x40040000`, without OP-TEE; the factory eMMC ATF is not modified.

No existing SD image, hand-copied firmware, fixed binary bundle or user download
server is an input to this build. Payloads, signatures and images remain under
`.oe/`. The SDK development signing key is used for the unfused development
boot chain; this does not claim vendor production signing or fused-board support.

Image generation only copies these packages into the SD FAT. Enabling automatic
SD priority on factory hardware remains the installer's separate, explicitly
reviewed primary eMMC SPL operation. Compacting the carrier or cloning slot B
on first boot must never remove these boot firmware files.
