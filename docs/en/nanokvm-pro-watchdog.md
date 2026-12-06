# NanoKVM Pro Hardware Watchdog

English | [简体中文](../zh/nanokvm-pro-watchdog.md)

The AX630C includes a dedicated hardware watchdog. OneKVM uses WDT0 at register
base `0x04840000`; the Linux driver is `drivers/watchdog/axera_wdt.c` with
devicetree compatible `axera,ax620e-wdt`. Its register protocol differs from
DesignWare, so `dw_wdt` cannot be used.

The Pro OE kernel config builds in `CONFIG_AXERA_WATCHDOG=y` and enables the
standard watchdog core and sysfs interface. The driver manages `timer`/`pclk`
through the clock framework and releases the private WDT reset through the reset
framework without altering the timer clock source left by boot firmware. Both
32 kHz / 32.768 kHz slow clocks and the 24 MHz clock are supported.

## Takeover and reset

The driver registers `/dev/watchdog0` (with compatibility node `/dev/watchdog`),
which the existing `onekvm-watchdog.service` opens to set the timeout and send
periodic keepalives via standard ioctls. The default hardware timeout is 60 s
(devicetree `timeout-sec`), and the watchdog is disarmed on clean userspace
exit. When boot firmware has already started WDT (OneKVM U-Boot arms it with a
180 s timeout), the driver takes over the running timer, applies the configured
timeout, and lets the kernel watchdog core ping it until the daemon opens the
device. `CONFIG_WATCHDOG_NOWAYOUT` is disabled by default; `WDIOC_SETOPTIONS`
disable and magic close are supported, and normal system reboot also stops the
timer.

The driver does not install an interrupt handler to auto-ping the watchdog. If
userspace hangs or the kernel can no longer schedule the daemon, hardware resets
the system directly without relying on a software reboot path. The driver also
provides a hardware fallback for system restart.

The WDT reload field is 16 bits wide, where each unit equals 65536 timer clock
cycles. The first expiration latches an interrupt and reloads the counter, and
the second expiration resets the system; two full counting passes occur even
when the interrupt is masked. The driver computes the standard watchdog timeout
across both passes, and each ping clears the latched interrupt and restarts
counting. Timeouts are rounded up to hardware counter units and reported back to
userspace as representable whole seconds so repeated configuration does not
creep upward. Because the single-pass hardware current counter reloads midway
and cannot directly represent total remaining time, the driver omits a
misleading `WDIOC_GETTIMELEFT`.

Inspect takeover status read-only:

```sh
cat /sys/class/watchdog/watchdog0/identity
cat /sys/class/watchdog/watchdog0/state
cat /sys/class/watchdog/watchdog0/timeout
journalctl -b -u onekvm-watchdog.service
```

`wdctl /dev/watchdog0` may fail to open the device because the daemon holds it
exclusively; do not start a second keepalive process just to inspect status.
Testing missed pings performs a real hardware reset: sync data and unmount
`/boot` first so a dirty FAT flag is not mistaken for boot partition corruption.

## Development and debugging

Before stopping `onekvm.service` for an extended period, cleanly stop
`onekvm-watchdog.service` first so it disarms the hardware timer through its
normal shutdown path. Otherwise, losing Core heartbeats for more than 60 s
triggers watchdog recovery even when the service was stopped manually. Once
debugging is complete and Core is running again, restart
`onekvm-watchdog.service` and confirm the hardware `state` is `active`. Never
use `SIGKILL` to pause the watchdog, as it leaves the hardware timer armed.
