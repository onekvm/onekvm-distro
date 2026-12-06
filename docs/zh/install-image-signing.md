# 安装镜像发布者验证

[English](../en/install-image-signing.md) | 简体中文

## 构建与出包

先用 `make ONEKVM_MACHINE=<机型> config show` 核对构建目录，以 `make build image sd`
或 `make build image emmc` 生成原始镜像。OE 构建产物保持原样。用当前机器对应的
部署文件进入签名暂存或发布，例如 NanoKVM SD。

```sh
make ONEKVM_MACHINE=onekvm-nanokvm build image stage \
  IMAGE_PROFILE=nanokvm IMAGE_FILE=/path/to/deploy/onekvm-nanokvm-0.2.0-r50.img \
  IMAGE_COMPRESSION=xz IMAGE_RELEASE_DIR=/path/to/staging \
  IMAGE_SIGNING_KEY=/path/to/signer.key.pem IMAGE_SIGNING_CERT=/path/to/signer.cert.pem
```

| 机型 | 制品 profile | 镜像安装入口 |
| --- | --- | --- |
| NanoKVM Cube / PCIe | `nanokvm` | Installer、Recovery 闲置槽 |
| NanoKVM Pro | `pro-sd`、`pro-emmc` | Installer、Recovery 闲置槽 |
| NanoKVM Go | `nanokvm-go-sd` | 主机验证后写介质、Recovery 串口安装到闲置槽 |
| PicoKVM | `picokvm-sd` | 主机验证后写介质 |

`IMAGE_COMPRESSION=raw` 为默认值，也可选 `gz`、`xz`。XZ 的发布字典为 1 MiB。
每种压缩格式在签名后编码，解压得到带签名的 `.img`。`.sha256` 校验文件对应
上传制品的完整字节，签名随镜像内嵌。不同压缩制品可以用同一原始构建镜像分别暂存。
QEMU x86 的发布构建产出 `.wic.qcow2`。

正式上传用同样参数执行 `make build image publish`，另设
`IMAGE_PUBLISHER_TRUST=/path/to/image-publishers.cert.pem`、
`IMAGE_RELEASE_REPO=onekvm/onekvm-release-nanokvm`、`IMAGE_RELEASE_TAG=<已存在的标签>`。
签名钥与可信证书库的公钥一致时才会上传镜像和校验文件。上传命令保留原有同名制品。
可先上传到 draft，核对正式 Installer 和目标 Recovery 使用同一公钥，再公开 release。

## 信任与兼容

- 正式 Installer 的发布构建从仓库变量 `IMAGE_PUBLISHER_CERTS_PEM` 内置公钥。
  Stable Recovery 从机型构建状态目录 `signing/rauc/image-publishers.cert.pem`
  将公钥固定到 initramfs 的 `/etc/onekvm-recovery/image-publishers.pem`。正式私钥由
  发布方保管并显式传入。部署时通过已有受信渠道提供发布者证书。
- 本地开发复用该机型 `signing/rauc/development-p256.{key,cert}.pem`。Preview
  Recovery 接受同机型的开发公钥。自用 Installer 操作可显式设置
  `ONEKVM_IMAGE_TRUST=/path/to/cert.pem`，或配置 `/etc/onekvm/image-publishers.pem`。
  准备安装时会把当前信任配置装入安装器的恢复 initramfs。
- 签名随镜像进入离线介质。新 Installer 和 Recovery 拒绝无签名的旧版本；
  从受信渠道取得签名版本。以前用 Loader API 2 准备且尚未 arm 的任务需要重新准备。
  旧 Recovery 应先通过受信的 `.fwup` 升级并从已升级槽启动。若还可启动旧槽，须先
  确认旧槽的 Recovery 是否具备同等验证。原始 USB 磁盘导出属于手工写盘通道。
- Go/PicoKVM 可在主机上用 `onekvm-recovery-image verify FILE PROFILE TRUST` 检查已经
  解压的镜像。TRUST 是由受信渠道单独取得的 PEM 证书库。Installer 的只读检查命令为
  `onekvm-installer verify --profile nanokvm --image FILE`。

## 格式与写入

原始镜像（含已有 OneKVM 结构化 trailer）末尾追加 512 字节发布者扇区。前 88 字节
为签名输入，依次是 16 字节 `ONEKVM-IMG-SIG\0\0`、8 字节原始镜像长度
（小端）、32 字节 SHA-256、32 字节以零填充的 ASCII profile。之后是 2 字节小端
签名长度、DER ECDSA P-256/SHA-256 签名及零填充。验证器直接固定受信证书的 P-256
公钥；镜像中没有证书。更换公钥依赖受信的证书更新。

Installer 在一遍解压与暂存中核对发布者和机型，恢复写入从随启动带入的证书配置
再验证进 RAM 的副本。写盘不包含元数据与签名扇区。Recovery 在私有 tmpfs 中保留
完整解码制品，校验签名、摘要和目标，再标记并限长写入闲置槽，回读根文件系统后
更新启动文件。浏览器上传同样使用此入口。Recovery 一次处理一个会改写存储的 Web
操作。大小限制按解码后制品和可用内存计算；Installer 的 XZ 解码需要 `xz`。普通
Recovery 文件系统余量至少 16 MiB，`MemAvailable` 至少再保留 32 MiB。

安装制品的发布者验证与启动时信任链的边界见 [启动信任链](boot-trust.md)。
