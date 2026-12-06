# NanoKVM Pro Local Input

English | [简体中文](../zh/nanokvm-pro-input.md)

The NanoKVM Pro Desk edition has a JD9853 LCD, CST8xxT-series touch controller,
and rotary knob; the PCIe edition has only an OLED and does not inherit the
Desk LCD, touch, or rotary nodes. The PCIe devicetree retains the legacy kernel
filename `ax630c-nanokvm-pro-atx.dts` and must not be deployed to Desk. OneKVM
does not support the Pro PCIe edition, and builds no longer compile that
devicetree. The SG200x NanoKVM PCIe is not the Pro PCIe edition.

Desk touch wiring follows the vendor board devicetree:

| Function | Configuration |
| --- | --- |
| I²C | I2C7, `0x04857000`, 400 kHz, address `0x15` |
| SCL / SDA | VI_D8 / VI_D9 |
| Interrupt | GPIO2_A15 (CDTX_L2P), falling edge |
| Reset | GPIO2_A14 (CDTX_L2N), active-low |
| Physical coordinates | X 0–171, Y 0–319 |

Vendor CST8xxT firmware reports target type `0xb6` (CST816D); the devicetree
uses `hynitron,cst816d` and reuses the mainline `hynitron-cst816x` driver
without porting vendor firmware upgrade logic or flashing touch firmware. The
driver parses coordinates from standard `touchscreen-size-x/y` properties and
reports `ABS_X`, `ABS_Y`, `BTN_TOUCH`, and `INPUT_PROP_DIRECT`. Without
`linux,keycodes`, no hardware gesture keys are emitted and swipe handling is left
to the screen application.

Both the Pro defconfig and the trim config enable `INPUT_TOUCHSCREEN` and
`TOUCHSCREEN_HYNITRON_CST816X`. The I2C7 node requires its clock gate and reset;
it is disabled by default at the SoC level and enabled only on Desk. I2C0 and
I2C7 use fixed aliases so adding the touch bus does not shift the HDMI
receiver's I²C bus number.

The CDTX pins have an additional D-PHY TX control layer: changing pad function
bits alone does not enable GPIO. Following the vendor SDK sequence, assert the
D-PHY TX reset via the DISPC reset controller (`0x046000b8` bit 6), clear MIPI
enable at `0x023f110c`, and then select the pad function. Pinctrl uses
`axera,dphytx-syscon` and a reset reference named `dphytx`, running this
sequence only when a CDTX pad selects a non-native function; other pins and the
bootloader are untouched.

The screen service enumerates ABS evdev devices at startup while keeping the
rotary knob active. The Desk framebuffer is physically 172×320 and becomes
320×172 logically after a 270° rotation; do not apply the same rotation again in
the kernel. `org.onekvm.ScreenDisplay.Get("controls")` should return `touch` and
`rotary`.

Acceptance testing must separately record driver binding, software navigation
via evdev injection, and real finger-touch interrupts and coordinate events.
Creating an evdev node or passing injected events alone does not prove touch
hardware communication. Build the kernel and matching modules only through the
OE Make entry point; rebuild wireless modules whenever `Image` is replaced,
follow the [SD boot flow](nanokvm-pro-sd.md#boot-modes) for SD reboots, and do
not modify or save the U-Boot environment.
