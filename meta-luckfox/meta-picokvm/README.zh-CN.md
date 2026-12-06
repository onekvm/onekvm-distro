# meta-picokvm

[English](README.md) | 简体中文

`onekvm-picokvm` 的机型配置、启动镜像、磁盘镜像、内核与板级软件包。共享策略保留在 `meta-onekvm-bsp`。

## Lazy CMA

镜像启用了 `onekvm_lazy_cma` 且默认关闭缓冲区保留。内核 DTS 为编码器启用该特性（`rkvenc` 节点上的 `onekvm,lazy-cma`），并将默认 CMA 区域固定为 72 MiB；详见内核中的 `drivers/kmpp/README.onekvm` 及 `onekvm-lazy-cma`。
