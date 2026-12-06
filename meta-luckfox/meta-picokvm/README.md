# meta-picokvm

English | [简体中文](README.zh-CN.md)

Machine configuration, boot image, disk image, kernel, and board packages for onekvm-picokvm. Shared policy stays in `meta-onekvm-bsp`.

## Lazy CMA

The image carries `onekvm_lazy_cma` with buffer retention off. The kernel
DTS opts the encoder in (`onekvm,lazy-cma` on `rkvenc`) and fixes the
default CMA area at 72 MiB; see `drivers/kmpp/README.onekvm` in the
kernel and `onekvm-lazy-cma`.
