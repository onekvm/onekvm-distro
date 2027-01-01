# Optional SDIO idle management

English | [简体中文](../zh/nanokvm-sdio-idle.md)

## PCIe wireless modules

After board detection, `onekvm-device-nanokvm-wifi.service` checks enumerated
SDIO WLAN functions under `4320000.wifi-sd` only. Realtek `024C:B733` and
`024C:B73A` use `8733bs`. For AIC `5449:0145` or vendor `C8A1` with device
ID `C08D`, `0082`, `2082`, or `9081` through `9086`, the service loads
`aic8800_bsp` followed by `aic8800_fdrv`. The AIC WLAN class alias also
matches Realtek devices, so both drivers have alias autoloading disabled.
The service skips unknown devices.

After loading the driver, the service waits up to five seconds for a wireless
interface on that controller. Core enumerates the interfaces at startup,
queries radio capabilities with `iw`, and uses `wpa_supplicant` over D-Bus.
Networkd configures addresses. Core can start even if Wi-Fi fails. An empty
slot incurs no interface wait. Wi-Fi NFS root boots skip the service.

Check driver startup with `journalctl -b -u onekvm-device-nanokvm-wifi.service`.
Use `iw dev` to find the station name and `networkctl status wlan0` to inspect
its addresses and routes. SDIO enumeration alone cannot confirm authentication
or a DHCP lease.

## Idle controller

The PCIe variant's optional wireless module has no card-detect line. The shared
device tree sets `broken-cd`, so Linux continuously attempts enumeration when no
module is installed. `onekvm-sdio-idle.timer` runs one check 60 seconds after
boot: it suspends the controller only if `4320000.wifi-sd` uses
`cvitek,cv181x-sdio`, has MMC/SD disabled, and has no enumerated card. Present
cards, other board variants, and Wi-Fi NFS roots are left untouched.

This policy does not depend on whether Wi-Fi is connected and does not wait for
Wi-Fi firmware loading to finish; if an SDIO card has already enumerated, the
controller stays active. It does not periodically unbind and rebind: the current
vendor driver's remove path does not fully reclaim the host and mappings, making
repeated rebinding unsuitable as a backoff mechanism. The service is not
resident and does not modify the device tree, kernel, SD0, or boot firmware.

Unbinding either controller in the current vendor driver also removes the shared
`/proc/cvi/cvi_info` diagnostic entry until the next reboot; SD0 block devices
and I/O are unaffected by that entry. Host/register mappings retained after a
single unbind cannot be counted as memory savings, and explicit retries must not
be called in a loop. These limitations remain until the driver cleanup path is
fixed.

To probe for the module again, run `/usr/libexec/onekvm/onekvm-sdio-idle retry`;
it waits up to 10 seconds, keeps the controller if a card is detected, and
suspends it again otherwise. To restore continuous probing, first run
`systemctl disable --now onekvm-sdio-idle.timer`, then
`/usr/libexec/onekvm/onekvm-sdio-idle resume`. Re-enabling the timer restores
the check after the next boot. Installing a module manually usually requires
powering off; if the wireless interface was not present at boot, restarting
`onekvm.service` after resuming enumeration may also be needed to create the
wireless controller.

Tests must cover an enumerated card without network connectivity, no card, a
mismatched controller, and explicit resume, and verify that SD0, network
configuration, and video still work. `ONEKVM_SDIO_SYSFS` and
`ONEKVM_SDIO_STATE` can point sysfs and runtime directories to temporary
directories to verify the policy without touching hardware.
