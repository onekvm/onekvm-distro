# NanoKVM 启动压缩

[English](../en/nanokvm-boot-compression.md) | 简体中文

参数解析和 systemd 初始化策略见 [早期启动](nanokvm-early-boot.md)。

NanoKVM 的内核 Image 和 initramfs 都用 LZ4，但封装格式不同：

| 载荷 | 压缩格式 | 解压方 | FIT `compression` | 生成位置 |
| --- | --- | --- | --- | --- |
| 内核 Image | LZ4 frame，magic `04 22 4d 18` | U-Boot | `lz4` | `oe-nanokvm-fit-image.sh` 调用 native `lz4 -12` |
| initramfs cpio | legacy LZ4，magic `02 21 4c 18` | Linux | `none` | 机型配置的 `INITRAMFS_FSTYPES = "cpio.lz4"` 与 `CONVERSION_CMD:lz4`（`lz4 -12 -l`） |

initramfs 的 `compression = "none"` 表示 U-Boot 把已压缩的字节原样交给 Linux，不能再包
一层 LZ4。

## 依赖与限制

| 项目 | 要求 | 位置 |
| --- | --- | --- |
| U-Boot LZ4 | `CONFIG_LZ4=y`，由默认启用的 `CONFIG_CMD_UNLZ4` 选中 | `sipeed_licheerv_nano_defconfig` + `onekvm-nanokvm-boot.cfg` |
| Linux initramfs LZ4 | `CONFIG_RD_LZ4=y`（`BLK_DEV_INITRD` 下的内核默认值） | `sg2002_licheervnano_sd_defconfig` |
| FIT 大小 | 小于 16 MiB；载入与入口地址 `0x80200000` | FIT 脚本与镜像配方都检查 |
| SD 安装载体 | FAT 容纳 `fip.bin`、槽 A 的 FIT（`boot.sd`）、`recovery.zip` 和 2 MiB 余量，总计不超过 32 MiB | `onekvm-nanokvm-image-builder_1.0.bb` |

槽 B 的 `boot-b.itb` 由首次启动从槽 A 复制，安装后 boot 分区扩到 128 MiB。产物变大时不能
只看 SD 分区剩余空间。改变压缩不影响内核模块 ABI、设备树或根文件系统格式。

格式和完整性检查需要 native `lz4`、`mkimage`、`dumpimage`、`dtc`，可用 `LZ4_BIN`、
`MKIMAGE`、`DUMPIMAGE`、`DTC` 指定：

```sh
python3 -m unittest discover -s scripts/tests -p test_nanokvm_fit_image.py -v
```

测试从两个槽的 FIT 提取载荷，分别解压核对内核、initramfs 和设备树，并验证超出加载窗口
的 FIT 会被拒绝。

## 测量

比较时使用解压后完全相同的载荷，不混入 installer/recovery 配置或其他版本更新。内核在
U-Boot 中解压，这段时间发生在 Linux 单调时钟开始之前，`systemd-analyze` 不包含它；
initramfs 在 Linux 内解压，可用内核时间戳比较。上电到首帧还包括引导加载、网络、认证和
浏览器取流，不能用 systemd 后台任务全部完成的时间代替。

## 根文件系统

A/B 根文件系统和 RAUC bundle 都是 SquashFS gzip。根镜像由 OE 默认的 `IMAGE_CMD:squashfs`
生成（mksquashfs 默认 gzip、128 KiB 块，`onekvm-nanokvm-image.bb` 不加压缩参数）；bundle 在
`onekvm-nanokvm-bundle.bb` 中以 `-comp gzip` 打包，与 Recovery 的离线解包工具一致。
内核从 `onekvm-nanokvm-nfs.cfg` 获得 `CONFIG_SQUASHFS_ZLIB=y`（defconfig 本身未开），另开
`SQUASHFS_LZ4` 和 `SQUASHFS_XZ`，不开 EROFS。

单核 C906 上 zstd 解压比 gzip 慢，Pro 的 EROFS zstd 参数不适用于本机型。LZ4HC 启动略快，
但根镜像和 OTA 包明显增大，因此保持 gzip。
