require recipes-kernel/aic8800/aic8800-modules.inc
SUMMARY = "NanoKVM PCIe AIC8800 SDIO Wi-Fi modules"
COMPATIBLE_MACHINE = "^onekvm-nanokvm$"
# The PCIe slot can be empty or have a Realtek radio. Select by SDIO ID.
AIC_LOAD_AT_BOOT = "0"
AIC_SDIO_BT = "n"
