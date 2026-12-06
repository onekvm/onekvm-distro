# meta-qemux86-64

English | [简体中文](README.zh-CN.md)

Machine configuration, GRUB layout, boot image, kernel fragments, the qcow2 image
and RAUC bundle settings, and the extension lifecycle smoke test for
onekvm-qemux86-64. Shared policy stays in `meta-onekvm-bsp`.

The kernel includes DRM VirtIO GPU and virtual-terminal support for the optional
VirGL desktop. Xvfb remains the default; physical GPU passthrough is unnecessary.
See [virtual target setup](https://github.com/onekvm/onekvm-virtual-target#host-hardware-encoding) for the host render node,
QEMU GL device, desktop service override, and independent host VA-API encoder.
The ivshmem encoder transport additionally requires its own 32 MiB host file and
PCI device; adding a VirtIO GPU alone does not accelerate video encoding.

Build a current-worktree test image through the regular distro entry point:

```sh
ONEKVM_DEBUG_WORKTREES=onekvm-virtual-target,onekvm-core,onekvm-ui \
    make ONEKVM_MACHINE=onekvm-qemux86-64 build image
```

The default QEMU output includes a WIC QCOW2 image. The build also publishes
`onekvm-sim-desktop-<machine>.tar.xz` and its package manifest in the machine's
deploy directory. OE assembles this desktop root from the packages listed in
`recipes-core/images/onekvm-sim-desktop.bb`, including the session and capture
helper built from `onekvm-virtual-target`. The system image includes the
expanded desktop at `/usr/share/onekvm/sim/desktop`. Rebuild the system image
to update the desktop.

| QEMU check | Expected result |
| --- | --- |
| Boot the new QCOW2 with the default display backend. | `onekvm-sim-desktop.service` is active, `/run/onekvm-sim/x11/X0` is a socket, and `/run/onekvm-sim/fb/Xvfb_screen0` contains the XWD framebuffer. The KVM stream shows Openbox and the xterm running htop. |
| Use the KVM keyboard and mouse. | Pointer movement, clicks and keys reach the desktop and xterm. |
| Use power short twice, reset, then power long. | Power short stops and starts the desktop, reset starts a fresh session, and power long stops it. The power LED and video signal follow the service. The socket and XWD disappear on stop and return on start, with the existing video stream recovering. |
| Repeat with the VirtIO GL backend. | The session starts Xorg with modesetting and glamor. `sim-capture` publishes the same XWD path, `glxinfo -B` reports VirGL, and changing RandR resolution updates the live capture. |
