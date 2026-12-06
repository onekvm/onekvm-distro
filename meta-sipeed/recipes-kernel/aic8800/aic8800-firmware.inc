SUMMARY = "NanoKVM AIC8800 SDIO Wi-Fi and Bluetooth firmware"
DESCRIPTION = "Firmware for the AIC8800-family SDIO modules supported by the NanoKVM wireless driver"
# Only fw_adid_8800d80_u02.bin is covered by LICENSE.aic. The other files have
# unknown licenses; see docs/en/nanokvm-pro-wireless.md.
LICENSE = "CLOSED"
PR = "r1"

FILESEXTRAPATHS:prepend := "${LAYERDIR_onekvm-sipeed}/recipes-kernel/aic8800/files:"
SRC_URI = " \
    file://aic8800 \
    git://github.com/onekvm/aic8800.git;protocol=https;branch=devtool;name=sdio;destsuffix=aic8800-sdio \
    git://github.com/onekvm/aic8800-sdio-firmware.git;protocol=https;branch=main;name=board;destsuffix=aic8800-board \
"
# Same commit as the driver; its SDIO firmware is unchanged from main.
SRCREV_sdio = "309e3c5a29a7620c1256743fb335fff98e0f8de0"
# The Sipeed pin supplies the board-tested D80 binaries.
SRCREV_board = "c56f910044cc854d6c553bcb9a644f3bca5a4c38"
SRCREV_FORMAT = "sdio_board"
BB_GIT_SHALLOW = "1"
BB_GIT_SHALLOW_DEPTH = "1"
S = "${UNPACKDIR}/aic8800"
AIC_SDIO_FIRMWARE = "${UNPACKDIR}/aic8800-sdio/src/SDIO/driver_fw/fw"
AIC_SDIO_FIRMWARE_DIRS = "aic8800 aic8800DC aic8800D80 aic8800D80N aic8800D80X2"
AIC_BOARD_FIRMWARE = "${UNPACKDIR}/aic8800-board/aic8800_and_aic8800D80"
AIC_BOARD_FIRMWARE_FILES = " \
    fmacfw_8800d80_h_u02.bin \
    fmacfw_8800d80_u02.bin \
    fmacfwbt_8800d80_h_u02.bin \
    fmacfwbt_8800d80_u02.bin \
    fw_patch_8800d80_u02.bin \
    fw_patch_8800d80_u02_ext0.bin \
    fw_patch_table_8800d80_u02.bin \
    lmacfw_rf_8800d80_u02.bin \
"

COMPATIBLE_MACHINE = "^(onekvm-nanokvm-pro|onekvm-nanokvm-go)$"
AIC_BOARD = "${@d.getVar('MACHINE').removeprefix('onekvm-')}"
PACKAGE_ARCH = "${MACHINE_ARCH}"

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    install -d "${D}${libdir}/firmware/aic8800"
    # Use only SDIO firmware, preserving each driver's chipset subdirectory.
    for chipset in ${AIC_SDIO_FIRMWARE_DIRS}; do
        install -d "${D}${libdir}/firmware/aic8800/$chipset"
        install -m 0644 ${AIC_SDIO_FIRMWARE}/$chipset/*.bin \
            ${AIC_SDIO_FIRMWARE}/$chipset/*.txt \
            "${D}${libdir}/firmware/aic8800/$chipset/"
    done
    # Preserve the board-tested D80 payload, including the legacy flat path.
    set -- "${S}/fw_adid_8800d80_u02.bin" ${AIC_SDIO_FIRMWARE}/aic8800D80/*.txt
    for firmware in ${AIC_BOARD_FIRMWARE_FILES}; do
        set -- "$@" "${AIC_BOARD_FIRMWARE}/$firmware"
    done
    install -m 0644 "$@" "${D}${libdir}/firmware/aic8800/"
    install -m 0644 "$@" "${D}${libdir}/firmware/aic8800/aic8800D80/"
    # Ship the vendor terms alongside the exact board firmware they cover.
    (cd "${S}" && sha256sum -c LICENSE.aic.SHA256SUMS) || bbfatal "AIC firmware license checksum mismatch"
    install -m 0644 "${S}/LICENSE.aic" "${S}/LICENSE.aic.SHA256SUMS" "${D}${libdir}/firmware/aic8800/"
}

FILES:${PN} = "${libdir}/firmware/aic8800"
# cfg80211 needs the signed regulatory database to apply a country code.
RDEPENDS:${PN} += "wireless-regdb-static"
