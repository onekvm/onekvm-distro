# PicoKVM 的 kTLS 收发卸载

[English](../en/picokvm-ktls.md) | 简体中文

RV1106 的 Crypto Engine v3（CE）可以为 TCP 上的 TLS 1.2 和 1.3 记录执行
AES-128-GCM 和 AES-256-GCM 加密与认证解密。以 PicoKVM 为准，下载用发送
路径（TX），上传用接收路径（RX）。应用可分别请求这两个方向的 kTLS。
OpenSSL 负责协商与 KeyUpdate，Linux kTLS 管理已启用方向的记录和序号。
WebRTC 的 SRTP 协议和设备节点权限保持不变。

## 启用条件

- [PicoKVM 内核配方](../../meta-luckfox/meta-picokvm/recipes-kernel/linux/linux-rv1106_6.18.bb)
  引用共享的 `onekvm-ktls-tx.inc`，再依次应用机型专用的
  [TX 补丁](../../meta-luckfox/meta-picokvm/recipes-kernel/linux/linux-rv1106/0004-crypto-rockchip-gcm-for-ktls-tx.patch)
  和 [RX 补丁](../../meta-luckfox/meta-picokvm/recipes-kernel/linux/linux-rv1106/0005-crypto-rockchip-gcm-for-ktls-rx.patch)。
  检查 `CONFIG_TLS=y` 和 `CONFIG_CRYPTO_DEV_ROCKCHIP_V3=y`，内核和模块须配套。
- 目标 OpenSSL 须启用 `enable-ktls`，应用须主动请求 kTLS。使用下表前请确认
  设备上的 [Core 版本](core-prebuilt.md) 支持 `ONEKVM_KTLS_TX`。只更新内核和
  库不会改变应用的 TLS 策略。
- CE 报告支持 GCM 后，驱动以 `gcm-rv1106-tls` 注册私有算法 `gcm(onekvm)`。
  通用 `gcm(aes)` 的优先级不变。旧版仅支持 TX 的内核也会注册同名算法。
  核实 RX 时还要检查下文的接收计数。

## 应用与接收策略

只请求 TX 的 Core 仍由 OpenSSL 处理接收。在支持 [Core 接收卸载](ktls-tx.md)
的版本上，保留下表中允许尝试 kTLS 的发送策略，设置 `ONEKVM_KTLS_RX=on`
或 `1` 后重启服务。`ONEKVM_KTLS_TX=off` 会关闭两个方向。要保留发送卸载并
恢复用户态接收，移除接收选项。如果其他配置仍启用接收卸载，显式设置
`ONEKVM_KTLS_RX=off`。每次修改后重载 systemd 并重启服务。
OpenSSL 应用可在握手后检查
`BIO_get_ktls_recv(SSL_get_rbio(ssl))`，返回正值表示已启用内核接收。

PicoKVM 默认在首次安装接收密钥时为 AES-GCM 选择同步 RV1106 驱动。
驱动不可用时，内核继续选择通用算法。管理员可读取
`/sys/module/tls/parameters/onekvm_ce_rx`，写入 `N` 可让后续新建的 kTLS RX
连接使用通用算法，写入 `Y` 恢复硬件优先。测试后应恢复原值。
此开关不改变已建立的接收上下文，也不会在 KeyUpdate 时重新选择算法。
要在用户态解密，须让应用关闭该连接的 kTLS RX。

## Core 发送策略

支持自动选择的 Core 在 HTTPS 监听器启动时检查 `/proc/net/tls_stat` 和
`/proc/crypto`。下表适用于这些版本，旧版可能需要显式启用。

| Core 模式 | 对新连接的影响 |
| --- | --- |
| 未设置，检测到 kTLS 和 `gcm(onekvm)` | 请求 kTLS TX，优先选择 AES-128-GCM，其次是 AES-256-GCM 和 ChaCha20-Poly1305 |
| 未设置，任一条件不满足 | OpenSSL 在用户态处理 TLS 记录，优先选择 ChaCha20-Poly1305 |
| `off` 或未知值 | 强制使用用户态 TLS，优先选择 ChaCha20-Poly1305 |
| `on` 或 `1` | 请求 kTLS TX，继续优先选择 ChaCha20-Poly1305 |
| `prefer-aes` | 请求 kTLS TX，依次优先选择 AES-128-GCM、AES-256-GCM，保留 ChaCha20-Poly1305 |

客户端只支持 ChaCha20 时仍可连接。OpenSSL 无法启用 kTLS 时继续在用户态处理记录。
已启用 kTLS 但未取得私有算法时，Linux 可使用通用 GCM。需结合驱动计数判断 CE 是否参与。

如需临时覆盖，管理员可在 `/run/systemd/system/onekvm.service.d/` 下新建
`.conf` 文件，在 `[Service]` 段设置 `Environment=ONEKVM_KTLS_TX=prefer-aes`。
测试后只删除本次新建的文件即可恢复原策略。每次变更后运行 `systemctl daemon-reload`
和 `systemctl restart onekvm.service`。服务重启会断开现有连接，重新连接后检查协商的套件。

在 `onekvm-distro` 下构建配套的内核和模块。如需完整镜像，将第二条命令的
`build kernel` 换成 `build image sd`。部署时保持启动文件、根文件系统与模块的构建标识一致。

```sh
make ONEKVM_MACHINE=onekvm-picokvm config show
make ONEKVM_MACHINE=onekvm-picokvm build kernel
```

## 记录与并发

DMA 门槛默认为 **1 字节**，按单条记录的加密数据长度计算，收发均不计认证标签。只读参数为
`/sys/module/rk_crypto_v3/parameters/ktls_dma_min`。TLS 1.3 会把内部内容类型计入
加密长度，未填充时比应用数据多 1 字节。一个 65536 字节的应用写入通常拆为四条
16 KiB 记录。短尾块和受保护的控制记录也可使用 CE，因此 DMA 计数可多于应用写入次数。

私有实现只将可睡眠、非空、达到门槛且不超过 20 KiB、附加认证数据（AAD）不超过
256 字节、标签为 16 字节的请求交给 CE。接收仅在同步 `recvmsg` 路径允许
硬件请求睡眠。其他请求走同步软件 GCM。

硬件解密结果先留在驱动私有的 DMA 缓冲区。驱动以恒定时间比较完整的 16 字节
认证标签，通过后才写入目的页。标签不匹配时返回 `EBADMSG`，目的页保持不变。

驱动复用 SRTP 的 20 KiB 输入缓冲区。每个 CE 还会尝试为 kTLS 分配一个
20 KiB 的可缓存输出缓冲区。加密长度达到 2048 字节时使用它，并在 CPU 与 CE
交接时同步缓存。未填充时，TLS 1.2 和 TLS 1.3 分别从 2048 和 2047 字节的
应用数据起使用此缓冲区。较短的记录或分配失败时沿用原有的 20 KiB 一致性
输出缓冲区，仍可使用硬件收发。SRTP 的缓冲区选择不变。每个 TLS 上下文
另有密钥和软件变换状态。散列表复制、轮询和清理仍消耗 CPU。

SRTP 的 `/dev/onekvm-crypto-offload` 保持 root `0600`。同一文件描述符的设密钥和
整批请求互斥。SRTP 发送与 kTLS 收发只在访问引擎和共享缓冲区时共用一把锁。
SRTP 的用户空间复制在这把锁之外进行。CE 传输失败会返回错误，不对该记录重试。复位超时后
驱动停用 CE，后续 kTLS 请求走软件，SRTP 硬件请求返回错误。

## 核实实际路径

将[计数脚本](../../scripts/measure-ktls-tx.sh)复制到设备，选择一个方向。
看到开始提示后，在另一台主机上新建 TLS 连接并传输大文件。脚本只读，10 秒后打印差值。

| 方向 | 设备命令 | 确认硬件路径 |
| --- | --- | --- |
| 下载 | `sh measure-ktls-tx.sh 10` | `TlsTxSw` 与 `ktls_dma_calls` 均增加 |
| 上传 | `sh measure-ktls-tx.sh --rx 10` | `TlsRxSw` 与 `ktls_rx_dma_calls` 均增加 |

若连接在采样结束前已关闭，当前连接数的差值可能为零。仅有 `TlsRxSw` 增加
不能确认使用了硬件。成功上传时，检查 `TlsDecryptError`、`ktls_rx_badmsg`
和 `ktls_rx_errors` 均未增加。缺失的 DMA 计数显示为 `unavailable`。

DMA 总数和成功使用可缓存输出缓冲区的请求数分开读取。传输进行时，两次读取之间
仍可能有请求完成，同一窗口内后者的增量可能短暂高于总数增量。比较两者时，在
建立连接前和关闭连接后分别连续读取两次，确认各组读数稳定且没有其他 TLS 流量。

在独占测试窗口内，传输前、连接存活期间和结束后分别采样。驱动计数是整机累计值，
应取同一次启动中的差值。发送大块 AES-GCM 数据时，确认 `TlsCurrTxSw` 在连接期间
增加、`ktls_dma_calls` 随传输增长，且 `ktls_errors` 没有增加。要核实可缓存路径，
可发送一条 16 KiB 记录，比较两项 DMA 计数。若仅 `ktls_dma_calls` 增长，
CE 使用了一致性缓冲区。记录较短或可缓存缓冲区不可用时均可能出现这种情况。

```sh
grep -A5 'gcm(onekvm)' /proc/crypto
cat /proc/net/tls_stat
cat /sys/module/rk_crypto_v3/parameters/ktls_dma_min
cat /sys/module/tls/parameters/onekvm_ce_rx
cd /sys/class/misc/onekvm-crypto-offload
for name in ktls_dma_calls ktls_cached_calls ktls_sw_calls ktls_errors \
    ktls_rx_dma_calls ktls_rx_cached_calls ktls_rx_sw_calls ktls_rx_errors \
    ktls_rx_badmsg tx_packets tx_errors
do
    printf '%s ' "$name"
    cat "$name"
done
```

| 指标 | 含义 |
| --- | --- |
| `TlsCurrTxSw`、`TlsCurrRxSw` | Linux TLS 软件记录层的当前发送、接收连接数。该层可调用片上 CE |
| `TlsTxSw`、`TlsRxSw` | 各方向的累计启用次数 |
| `TlsTxRekeyOk`、`TlsTxRekeyError`、`TlsRxRekeyOk`、`TlsRxRekeyError` | 各方向的密钥更新成功和失败次数 |
| `ktls_dma_calls`、`ktls_rx_dma_calls` | CE 成功完成的发送、接收请求 |
| `ktls_cached_calls`、`ktls_rx_cached_calls` | 成功使用可缓存输出的请求，包含在对应方向的 DMA 计数中 |
| `ktls_sw_calls`、`ktls_rx_sw_calls` | 私有算法交给软件处理的请求。用户态 TLS 和直接选择通用 GCM 的请求不计入 |
| `ktls_rx_badmsg` | CE 解密后认证标签不匹配的次数 |
| `ktls_errors`、`ktls_rx_errors` | CE 路径的其他错误。另查 `dmesg` 中的 DMA 和复位异常 |
| `tx_packets`、`tx_errors` | 既有 SRTP ioctl 路径的计数，与 kTLS 分开 |

验证时固定协议、密码套件和发送量，交错比较至少三轮。分别记录接收端有效吞吐、
整机与进程 CPU、RSS 和完整响应耗时。使用带块号和流号的随机数据校验顺序、
重复、截断和额外数据，覆盖 1–65536 字节、记录边界、错位、并发流和 TLS 1.3
KeyUpdate。接收测试包括带填充的 TLS 1.3 记录，并单独核对认证失败时目的缓冲区
保持不变。另测 SRTP 发送与 kTLS 收发并行。单独报告允许自由协商的结果，百兆链路上
ChaCha20 已可能接近带宽上限。
