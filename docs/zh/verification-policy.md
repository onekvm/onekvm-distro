# 发布验证算法

[English](../en/verification-policy.md) | 简体中文

发行版的签名配置集中在 `meta-onekvm/conf/distro/include/onekvm-verification.inc`。
软件包索引、系统更新、离线扩展包和安装镜像统一使用 ECDSA P-256 + SHA-256，各入口按下表
验证对应制品。

| 对象 | 摘要 | 身份验证 | 实现 |
| --- | --- | --- | --- |
| 发布源的 `Packages` / `Packages.asc` | SHA-256 | ECDSA P-256，OpenPGP 分离签名 | `scripts/publish-feed.sh`、GnuPG、opkg |
| 索引中的 IPK | `SHA256sum` | 签名索引绑定文件名、长度和摘要 | opkg |
| 系统更新 `.fwup` | SHA-256 | ECDSA P-256，CMS；载荷经 dm-verity | RAUC |
| 扩展离线包 `.ipks` v2 | SHA-256 | OpenPGP 分离签名绑定清单原字节；清单绑定根包、完整 IPK 文件名集合与各自摘要 | 扩展宿主的网页预检、安装任务、CLI 离线安装和系统更新附加包 |
| 安装镜像 `.img`、`.img.gz`、`.img.xz` | SHA-256 | 镜像尾部的 ECDSA 签名绑定解压后的长度、内容摘要和目标机型 | Installer、Recovery 写入前验签；写入后按各自存储布局核对 |

正式发布索引不含 `MD5Sum`。OE 内部索引和 IPK 的已安装文件记录可能保留 MD5 兼容字段；
目标 opkg 下载包时优先验证 SHA-256。opkg 上游 CMake 没有把 `WITH_SHA256` 写入
`config.h`，只开 PACKAGECONFIG 不够；`meta-onekvm/recipes-devtools/opkg/files/0002-cmake-export-sha256-option.patch`
补上该宏，否则只有 SHA-256 的索引会被拒绝或回退到 MD5。上述策略不涉及 TLS、SSH 和
源码下载的校验格式。

## 信任库

| 制品 | 设备信任库 | 来源 |
| --- | --- | --- |
| 软件源与离线扩展包 | `/etc/opkg/gpg/pubring.kbx` | `onekvm-feed-key` |
| 系统更新 | `ca.cert.pem`，路径见各机型 RAUC `system.conf` 的 `[keyring]` | `rauc-conf` |
| 安装镜像（Recovery） | initramfs 内的 `/etc/onekvm-recovery/image-publishers.pem` | `onekvm-recovery` |
| 安装镜像（Installer） | `/etc/onekvm/image-publishers.pem` 或正式版内置证书 | Installer |

- 在线自定义源的公钥只用于该源，不能授权离线扩展包。
- 离线上传默认拒绝无签名的 v1 归档和单独的扩展 IPK。开发设备上 root 可创建权限为
  `0600` 的 `/run/onekvm/allow-unsigned-extension-packages` 临时放行这两种输入，删除该
  文件或重启即撤销。v2 仍需验签；涉及内核的 IPK 仍须匹配目标内核的 release 和 magic。
- 更新公钥后，扩展宿主在刷新源前重建 `/run/onekvm/opkg-gpg`；手工调用 opkg 前也应同步
  该目录。
- 开发或离线验收时可为 Installer 进程设置 `ONEKVM_IMAGE_TRUST=/path/publishers.pem`，
  结果只对该信任库有效。安装验签只保护写入入口的制品；固件、加电启动和实际挂载根见
  [启动时信任链](boot-trust.md)。

安装镜像经 `make build image stage` 签名暂存，`make build image publish` 校验签名后上传，
参数见 [安装镜像发布者验证](install-image-signing.md)。

## 密钥

`scripts/prepare-verification-keys.sh` 在 Make 选定机型的状态目录下准备开发密钥：
`signing/gnupg-p256/`（OpenPGP P-256）和 `signing/rauc/development-p256.{key,cert}.pem`。
构建容器把该目录挂载为 `/work/signing`，`scripts/publish-feed.sh` 默认使用同一目录，
避免构建的信任库与发布签名不一致；`SIGNING_DIR` / `GPG_HOME` 可显式指定发布密钥。
重复构建复用已有密钥，不自动轮换。开发密钥不进 Git，正式发布须自行保管私钥。

脚本不覆盖旧的 `signing/gnupg/` 和 `signing/rauc/development.cert.pem`。若存在旧密钥，
其公钥会一并写入设备信任库，旧签名在迁移期间继续有效；撤销旧信任锚须单独安排。
只信任旧密钥的设备须先经现有受信渠道装上新的 opkg/libopkg、`onekvm-feed-key` 和
`rauc-conf`，再切换到 P-256 签名的源，否则更新会被拒绝。公开软件源前须核对实际发布
密钥指纹与设备信任库；各机型不要求共用私钥。

## Recovery 的 SHA-256

C906 只支持 XTheadVector 0.7.1，不能执行 RVV 1.0 或 Zvknha。Recovery 在 C906 上用 `th.*`
向量指令并行计算四个连续 64 字节块的消息调度，其他架构走标量路径，`ONEKVM_SHA256_SCALAR=1`
可强制标量做对照；GnuPG、opkg、OpenSSL、Rust 和 Go 的实现不受影响。P-256 是统一的策略
选择，验签速度并不比原来的 Ed25519 或 RSA 快。

## 变更时的回归检查

- 软件源：受信源可更新和下载；篡改索引或 IPK、缺签、未知公钥均被拒绝。
- 系统更新：RAUC 接受有效 `.fwup`，拒绝 CMS 签名被修改的制品。
- 离线扩展：可信签名通过；载荷篡改、缺签、错签以及用在线自定义源公钥签名均被拒绝。
- 安装镜像：可信镜像写入闲置槽后回读一致；错签、篡改和无签镜像在写入前报错。
- 目标机结果取决于当时实际装入的信任锚，须与发布密钥一并记录。
