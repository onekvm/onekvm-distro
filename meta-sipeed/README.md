# meta-sipeed

English | [简体中文](README.zh-CN.md)

Content shared by more than one Sipeed machine: the AX620E machine settings
and kernel source revision (`conf/machine/include/onekvm-ax620e.inc`), the
AX620E kernel (`linux-ax620e`), the AX620E media modules,
EIP-130 firmware, AIC8800 Wi-Fi, the AX620E GStreamer settings and runtime
packages (`recipes-core/packagegroups`), the AX620E NFS root settings
(`recipes-core/images`), the AX620E SoC U-Boot patches in `recipes-bsp/u-boot`
and the TF-A BL31 build in `recipes-bsp/atf`, which NanoKVM Go and NanoKVM Pro
build on. Each board's
U-Boot recipe and board patches are in its own layer; the U-Boot release and
its out-of-tree build are shared with PicoKVM in `meta-onekvm-bsp`.

Each Sipeed board has its own layer in this directory: `meta-nanokvm`,
`meta-nanokvm-pro`, and `meta-nanokvm-go`. A Sipeed machine kas file adds this
layer and the board layer. Content used by one board goes in that board's
layer; content shared with other vendors stays in `meta-onekvm-bsp`.

## Dependencies

This layer depends on OE-Core, `meta-onekvm`, `meta-onekvm-bsp`,
meta-networking, and meta-rauc. The tested revisions are pinned in
`kas/base.yml` at the repository root.

## Patches and maintenance

Send patches as pull requests to <https://github.com/onekvm/onekvm-distro>.
