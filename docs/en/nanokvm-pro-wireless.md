# NanoKVM Pro Onboard Wireless Module

English | [简体中文](../zh/nanokvm-pro-wireless.md)

NanoKVM Pro ships with different onboard SDIO wireless modules, so the chip
model cannot be assumed from the machine name alone:

| Module | SDIO function ID | Firmware subdirectory appended by driver |
| --- | --- | --- |
| AIC8800D80 | `c8a1:0082`, `c8a1:0182` | `aic8800D80/` |
| AIC8801 | `5449:0145` (WLAN), `544a:0146` (second function) | `aic8800/` |
| AIC8800DC / DW | `c8a1:c08d` | `aic8800DC/` |
| AIC8800D80N / LN / WN, D40N / LN / WN | `c8a1:9081` to `c8a1:9086` | `aic8800D80N/` |
| AIC8800D80X2 | `c8a1:2082` | `aic8800D80X2/` |

Both Wi-Fi and Bluetooth are provided by the same module. The AX630C devicetree
enables 4-bit, 3.3 V SDIO on `mmc1`, and the kernel enables `cfg80211` and the
Bluetooth core. `onekvm-device-nanokvm-pro-wireless-modules` builds
`aic8800_bsp`, `aic8800_fdrv`, and autoload configuration from `src/SDIO` of
[onekvm/aic8800](https://github.com/onekvm/aic8800) (a fork of
[radxa-pkg/aic8800](https://github.com/radxa-pkg/aic8800)). Radxa disables SDIO
Bluetooth by default; Pro builds enable `CONFIG_SDIO_BT`. Firmware is installed
to `/usr/lib/firmware/aic8800` by a separate IPK. Pro images also include `iw`,
`wpa-supplicant`, and `bluez5`. The machine-detection script reports Wi-Fi
presence by matching the WLAN SDIO IDs above. AIC8801 supports both 2.4 GHz and
5 GHz; query band capabilities from the driver rather than inferring them from
the chip name.

The firmware IPK depends on `wireless-regdb-static`, which installs the signed
`regulatory.db`. On Pro, `cfg80211` is built into the kernel and reads the
database once before the root filesystem is mounted without retrying on failure,
so Pro's initramfs also includes this package; on Go, `cfg80211` is a module and
reads it from the root filesystem.

Bluetooth is currently used only for BLE provisioning prior to initial setup.
Pro's BlueZ configuration sets `AutoEnable=false` so the controller is not
powered on at every boot; Core enables Bluetooth and registers the provisioning
service only while uninitialized. Once initial setup is saved, Core receives the
configuration-change notification, powers off the controller, disables pairing
and discoverability, and unregisters GATT, advertising, and the pairing agent.
Subsequent boots read the initialized state from persistent configuration and
keep Bluetooth off; other Bluetooth features are deferred to later releases.
This flow does not unload the AIC8800 driver and does not affect Wi-Fi on the
same module.

The SDIO node must configure Cadence PHY input delays, including the legacy mode
used when reading CIS during initialization. Pro keeps the vendor timings:
`sd-highspeed=4`, `legacy=3`, `sd-uhs-sdr12=3`, `sd-uhs-sdr25=2`,
`sd-uhs-sdr50=1`, `sd-uhs-ddr50=1` (all prefixed with `cdns,phy-input-delay-`),
plus `cdns,phy-dll-delay-sdclk=0`. SD card and eMMC controller timings cannot
substitute for SDIO configuration.

These 7 properties cover all SD/SDIO delay settings in the current Cadence
driver; the remaining 4 properties are MMC high-speed/DDR input delays and
HS200/HS400 clock/strobe delays for eMMC and must not be copied onto SDIO just
to fill out fields. SDR104 uses runtime tuning, so the driver has no separate
`cdns,phy-input-delay-sd-uhs-sdr104` property. Pro's SD card node likewise has
all 7 properties, and the eMMC node has all 11 driver-supported properties. The
vendor eMMC FDT additionally lists `cdns,phy-input-delay-mmc-legacy`, which
neither the vendor driver nor the current driver includes in its PHY parameter
table; do not treat that inactive property as a configured timing.

### Firmware sources

Pro and Go builds automatically fetch pinned versions of the wireless driver and
firmware. Both driver and firmware come from commit
`309e3c5a29a7620c1256743fb335fff98e0f8de0` on the `devtool` branch of
`onekvm/aic8800`, installing `.bin`/`.txt` files from `src/SDIO/driver_fw/fw`
for all five chip directories listed above without mixing in USB/PCIe firmware
or archives. Upstream file counts per directory are AIC8801: 13, DC/DW: 23,
D80: 15, D80N: 14, and D80X2: 8. Eight D80 board binaries are fetched from
OneKVM's firmware fork at the commit pinned by Sipeed and are byte-identical to
the vendor files verified on hardware. Eleven D80 board files are installed in
both the chip subdirectory and the flat directory.
[`onekvm/aic8800-sdio-firmware`](https://github.com/onekvm/aic8800-sdio-firmware/tree/c56f910044cc854d6c553bcb9a644f3bca5a4c38/aic8800_and_aic8800D80)
When the required subdirectory is missing, the module still enumerates the SDIO
function, but D80 fails loading `fw_patch_table_8800d80_u02.bin` and AIC8801
fails loading `fw_patch_table_u03.bin`, preventing `wlan0`/`hci0` creation.

### Firmware redistribution

Pro and Go firmware IPKs install the same set of files: 84 installed paths
representing 69 unique files by content. Only 1 file has a confirmed license;
the remaining 68 have unknown licensing (redistribution rights unverified):

| Files | Source | License |
| --- | --- | --- |
| `fw_adid_8800d80_u02.bin` | This repository; byte-identical to the file of the same name in `linux-firmware` | `LICENSE.aic` |
| 8 D80 board binaries: `fmacfw_8800d80_u02.bin`, `fmacfw_8800d80_h_u02.bin`, `fmacfwbt_8800d80_u02.bin`, `fmacfwbt_8800d80_h_u02.bin`, `fw_patch_8800d80_u02.bin`, `fw_patch_8800d80_u02_ext0.bin`, `fw_patch_table_8800d80_u02.bin`, `lmacfw_rf_8800d80_u02.bin` | `onekvm/aic8800-sdio-firmware`; pinned commit includes no license | Unknown |
| Remaining 60 `.bin`/`.txt` files | `src/SDIO/driver_fw/fw` in `onekvm/aic8800` | Unknown. Radxa's `debian/copyright` labels `src/*` GPL-2, with no vendor declaration |

[WHENCE](https://gitlab.com/kernel-firmware/linux-firmware/-/blob/139d861f488ee40fdcdf812927dca8463fdee5af/WHENCE)
in `linux-firmware` lists the AIC files covered by
[LICENSE.aic](https://gitlab.com/kernel-firmware/linux-firmware/-/blob/139d861f488ee40fdcdf812927dca8463fdee5af/LICENSES/LICENSE.aic),
which permits redistributing or packaging covered firmware verbatim provided the
copyright notice and license are retained. Source and firmware IPKs ship
`LICENSE.aic` and `LICENSE.aic.SHA256SUMS` alongside `fw_adid_8800d80_u02.bin`
and verify checksums at packaging time. The recipe `LICENSE` remains `CLOSED`
and does not claim an open-source license for the remaining files.

Before publicly distributing IPKs or images containing files with unknown
licenses, obtain redistribution permission from the vendor or an authorized
licensor. If replacing files with licensed upstream versions, re-verify Wi-Fi
and Bluetooth on target boards.

### Upstream driver scope

The `linux-firmware`
[AIC8800D80 U02 firmware](https://gitlab.com/kernel-firmware/linux-firmware/-/commit/8d279b943f1f55a9be0dfbe8df7329e4a233791f)
includes the Wi-Fi firmware `fmacfw_8800d80_u02.bin` and three files for a
separate Bluetooth driver. The
[upstream Wi-Fi driver v5](https://lore.kernel.org/linux-wireless/179481380237.4.13158213034346823800@bedmex.com/)
rejects D80 H revisions before firmware loading, so Pro or Go boards using
`fmacfwbt_8800d80_h_u02.bin` require a driver supporting H revisions and
matching firmware. The
[upstream Bluetooth driver v5](https://lore.kernel.org/linux-bluetooth/cover.1790235697.git.yanli.yang@bedmex.com/)
downloads firmware over SDIO and transports HCI over UART; verify target-board
UART wiring before migrating. The current driver transports HCI over SDIO.

### Chip revisions and debugging

Complete directory packaging does not imply every chip revision is supported or
tested on hardware: the pinned upstream lacks complete legacy firmware for
DC/D80 U01, and D80X2 references `fmacfwbt_8800d80_h_u02.bin` under
`CONFIG_SDIO_BT=y` even though its own firmware directory does not contain that
file. Never rename firmware from another bus or chip to paper over these gaps;
those variants require matching vendor firmware/drivers and hardware acceptance
testing.

Pro's SDIO currently uses 4-bit, 3.3 V, `max-frequency=50000000`, and
`no-1-8-v`. The driver target clock for AIC8801/DC/DW is also 50 MHz; although
the D80 series defines a 150 MHz macro, the forced-clock code in SDIO v3
initialization is wrapped in `#if 0`, so do not claim hardware runs at 150 MHz
from that macro alone. Check `actual clock` in `/sys/kernel/debug/mmc1/ios`.
50 MHz × 4 bits yields a raw bus rate of 200 Mbit/s (25 MB/s) before protocol
overhead. That is the ceiling of the current configuration, and driver constants
alone do not prove a chip's electrical maximum; enabling higher clocks or 1.8 V
UHS modes requires verifying chip specs, board power, and timings and rerunning
acceptance tests.

The current AIC8801 driver disables `use_80` by default and caps HE MCS at 9,
limiting links to 40 MHz, single stream, HE MCS9 (229.4 Mbit/s). The D80 branch
enables 80 MHz and higher MCS. Static `iw phy` capability bits, driver target
clocks, and association rates cannot substitute for actual throughput testing,
nor can two boards be assumed to share identical over-the-air or SDIO rate
ceilings simply because both are Pro units.

When troubleshooting, check SDIO enumeration, firmware loading, machine
detection, and network configuration in order:

| Symptom | Where to check |
| --- | --- |
| `mmc1: error -84 whilst initialising SDIO card`, no SDIO function | SDIO PHY timings, pins, and MMC error counters; a subsequent AIC `power on fail` may simply be an enumeration wait timeout |
| SDIO ID present, but no `wlan0`/`hci0` | AIC driver logs and the chip's firmware directory |
| `wlan0` exists, but Core reports Wi-Fi unavailable | Machine-detection script ID matching and `detected.wifi` in `/usr/share/onekvm/machine.json` |
| Scans and associates, but gets no IP address | Saved network config, `wpa_supplicant`, `systemd-networkd`, and DHCP; association does not prove addressing or connectivity |

SDIO initialization errors and userdata filesystem creation failures involve
different controllers and boot stages; never attribute them to the same root
cause without boot-log evidence.

The wireless module package (`onekvm-device-nanokvm-pro-wireless-modules`) must
match the kernel release; rebuild and install it in the same build whenever the
kernel changes. See [Pro SD System Image](nanokvm-pro-sd.md) for SD boot.

Host-side `AICWFDBG` logs errors only by default. For more verbosity, write to
the module parameters (effective immediately, reset on reboot):
`aicwf_dbg_level` for `aic8800_fdrv` and `aicwf_dbg_level_bsp` for
`aic8800_bsp`. Bit values are `1` error, `2` info, `4` trace, and `8` debug.
Per-packet TX, workqueue, and RX logs on the Bluetooth BlueZ path also use bit
`4` (trace) of `aicwf_dbg_level` and are off by default; temporarily set `5` to
keep both error and trace logs, then restore `1` when done. Bluetooth lifecycle
logs use info level, while warnings and errors remain rate-limited to avoid
flooding serial and the journal.

```sh
echo 3 > /sys/module/aic8800_fdrv/parameters/aicwf_dbg_level
```
