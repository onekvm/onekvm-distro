# Optional SDIO idle management

English | [简体中文](../zh/nanokvm-sdio-idle.md)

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
