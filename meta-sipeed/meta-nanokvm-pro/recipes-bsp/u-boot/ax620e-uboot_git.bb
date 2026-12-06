SUMMARY = "Isolated OneKVM SD U-Boot for NanoKVM Pro"
LICENSE = "GPL-2.0-or-later"
LIC_FILES_CHKSUM = "file://Licenses/README;md5=2ca5f2c35c8cc335f0a19756634782f1"
COMPATIBLE_MACHINE = "^onekvm-nanokvm-pro$"

require recipes-bsp/u-boot/onekvm-u-boot-ax620e.inc

SRC_URI += " \
    file://0005-arm-axera-allow-el2-entry-a-dram-base-past-0x40000000-and-the-ax630c.patch \
    file://0006-board-sipeed-add-the-nanokvm-pro.patch \
    file://0007-doc-sipeed-describe-the-nanokvm-pro.patch \
    file://0008-board-nanokvm-pro-disable-saveenv.patch \
"

ONEKVM_UBOOT_BOARD = "NanoKVM Pro"
ONEKVM_UBOOT_DEFCONFIG = "nanokvm_pro_defconfig"
# The SPL enters U-Boot in place at 0x5c000400; it boots the slot script
# from the SD card at EL2.
ONEKVM_UBOOT_REQUIRED_CONFIG = "CONFIG_TARGET_NANOKVM_PRO=y CONFIG_TEXT_BASE=0x5c000400 CONFIG_SKIP_RELOCATE=y \
    CONFIG_ENV_IS_NOWHERE=y CONFIG_CMD_SOURCE=y CONFIG_CMD_MMC=y CONFIG_CMD_FAT=y CONFIG_CMD_BOOTM=y \
    CONFIG_LEGACY_IMAGE_FORMAT=y CONFIG_WDT_AXERA=y"
ONEKVM_UBOOT_FORBIDDEN_CONFIG += "CONFIG_CMD_SAVEENV=y CONFIG_ARMV8_SWITCH_TO_EL1=y"
ONEKVM_UBOOT_DEPLOY_SUBDIR = "ax620e-uboot"

python do_deploy:append() {
    import hashlib, json
    with open(os.path.join(build, 'u-boot.bin'), 'rb') as stream:
        payload = stream.read()
    with open(os.path.join(out, 'manifest.json'), 'w') as stream:
        json.dump({'source_revision': d.getVar('SRCREV'), 'recipe_revision': d.getVar('PR'),
                   'scope': 'OneKVM SD only', 'bl33_el': 2, 'dram_bytes': 1024 * 1024 * 1024,
                   'persistent_environment': False, 'signed': False, 'flashable': False,
                   'size': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}, stream, indent=2)
        stream.write('\n')
}
