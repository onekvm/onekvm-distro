# meta-nanokvm-go

English | [简体中文](README.zh-CN.md)

Machine configuration and board packages for `onekvm-nanokvm-go`, the Sipeed
NanoKVM Go (AX620QF, AArch64, SD card and Wi-Fi). The AX620E machine settings,
the Linux 6.18 kernel and other content shared with the NanoKVM Pro are in
`meta-sipeed`; shared policy stays in `meta-onekvm-bsp`.

The layer builds the OneKVM SPL, BL31 and chain loader from `ax620e_sdk`, the
official U-Boot with the Go board patches in `recipes-bsp/u-boot/files`, the
per-slot FIT, the read-only A/B root, the SD image and the RAUC update bundle.
The initramfs boots the selected SD slot, or a Wi-Fi NFS root when the boot
partition names one.

```sh
make ONEKVM_MACHINE=onekvm-nanokvm-go build image sd    # SD image and update bundle
make ONEKVM_MACHINE=onekvm-nanokvm-go build image nfs   # NFS root and slot FIT
```

See [NanoKVM Go boot chain and A/B layout](../../docs/en/nanokvm-go-boot.md) for the
hardware, boot chain, memory and SD layout, updates and build outputs, and
[NanoKVM Go recovery](../../docs/en/nanokvm-go-recovery.md) for the BootROM, USB
and OneKVM Recovery entries.
