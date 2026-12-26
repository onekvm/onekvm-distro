# Core 的 kTLS 发送

[English](../en/ktls-tx.md) | 简体中文

Core 可以把 HTTPS 和 WSS 的 TLS 记录发送交给 Linux。OpenSSL 管理握手、
证书和 TLS 1.3 换钥，默认还负责接收。支持接收卸载的 Core 可以同时请求
内核接收。WebRTC 的 DTLS/SRTP 和反向代理对外的 TLS 不经过此路径。

## 前提与启用

目标 OpenSSL 需要 `enable-ktls`，运行内核需要 `CONFIG_TLS` 和协商套件对应的算法。
请确认[预编译的 Core](core-prebuilt.md) 支持 `ONEKVM_KTLS_TX`。仅更新内核和库
不会改变旧版应用的 TLS 策略。

[共享内核配置](../../meta-onekvm-bsp/recipes-kernel/linux/files/onekvm-kernel-modules.cfg)
采用 `CONFIG_TLS=y`，将 TLS 记录层编入内核。可以在提供 `/proc/config.gz`
的设备上用 `zcat /proc/config.gz | grep -w CONFIG_TLS` 核对运行中的配置。

若选 `CONFIG_TLS=m`，镜像中需要包含配套的 `kernel-module-tls` 包和依赖。
在 Core 启动前加载 `tls`，自动检测才能看到 `/proc/net/tls_stat`。可通过
`modules-load.d` 安排开机加载，安装模块包仍需单独配置。要在已安装配套
模块的设备上临时试用，可先执行 `modprobe tls`，确认能读取
`/proc/net/tls_stat` 后再按下文重启服务。加载后与内建版使用同一套 TLS 接口。

原内核若关闭了 TLS，还会缺少配套代码，网络结构布局也可能不同。即使
`uname -r` 没变，也要一起更新内核和配套模块。

SG2002 还需要能注册 `ctr-sg2002-tls` 的 [CryptoDMA 模块](https://github.com/onekvm/linux-sg2002-cryptodma)。
若配方固定的驱动版本缺少该提供者，kTLS 无法使用硬件 AES-CTR。
可把新版驱动检出到本仓库的同级目录，在本仓库根目录运行以下命令。
本地驱动仅用于这次构建。按机型升级流程部署匹配的内核、启动文件、模块、库和应用。

```sh
ONEKVM_DEBUG_WORKTREES=linux-sg2002-cryptodma \
  make ONEKVM_MACHINE=onekvm-nanokvm build package \
  linux-sophgo onekvm-device-nanokvm-boot \
  onekvm-device-nanokvm-kernel-module-spacc-offload openssl onekvm-core
```

| `ONEKVM_KTLS_TX` | 新连接行为 |
| --- | --- |
| 未设置，Core 支持自动检测 | 内核提供 kTLS 且已注册专用算法时按 `prefer-aes` 处理，其他情况按 `off` 处理 |
| `off` | 用户态 TLS，优先 ChaCha20 |
| `on` 或 `1` | 尝试 kTLS，保留原有套件顺序，客户端可能仍协商 ChaCha20 |
| `prefer-aes` | 尝试 kTLS，优先 AES-128-GCM、AES-256-GCM，保留 ChaCha20 |

支持自动检测的 Core 在启动 HTTPS 监听器时检查 `/proc/net/tls_stat` 和
`/proc/crypto` 中的 `ctr(onekvm)` 或 `gcm(onekvm)`。驱动加载较晚时需要重启
`onekvm.service` 重新检测。仅注册通用 `gcm(aes)` 的机型可显式选择测试模式。
新版 Core 将未知值按 `off` 处理，启用自动检测时请移除变量。对照测试显式设置 `off`。

自动检测只检查内核和已注册的算法。若保留未启用 kTLS 的旧 OpenSSL，
即使协商成功并选用了 AES-GCM，也可能全部由用户态处理。请同时更新
`libssl3` 和 `libcrypto3`，再重启 Core。两次构建的包版本号可能相同。
调试时，可在设备上核对服务可见的两个库与本次 IPK 解包后对应文件的 SHA-256。

```sh
pid=$(systemctl show onekvm.service -p MainPID --value)
test "$pid" -gt 0 &&
  sha256sum "/proc/$pid/root/usr/lib/libssl.so.3" "/proc/$pid/root/usr/lib/libcrypto.so.3"
```

在新连接上检查下文的发送和引擎计数。需要暂时强制回退时，
将以下设置中的 `prefer-aes` 改为 `off`，再执行相同的重载与重启命令。

以下操作需要设备管理员权限。两次重启服务都会断开连接。临时设置在系统重启后消失。
在已具备相应内核、模块、库和 Core 的设备上，先启用 AES 优先顺序。

```sh
mkdir -p /run/systemd/system/onekvm.service.d
printf '%s\n' '[Service]' 'Environment=ONEKVM_KTLS_TX=prefer-aes' \
  > /run/systemd/system/onekvm.service.d/90-ktls-tx.conf
systemctl daemon-reload
systemctl restart onekvm.service
```

重新建立 HTTPS 或 WSS 连接并传输足够多的数据。完成后撤销本次设置，恢复原有策略。
如果设备支持自动检测且已加载专用驱动，撤销后仍可能优先 AES。

```sh
rm -f /run/systemd/system/onekvm.service.d/90-ktls-tx.conf
systemctl daemon-reload
systemctl restart onekvm.service
```

### 可选的接收卸载

先确认安装的 Core 支持 `ONEKVM_KTLS_RX`。仅支持发送的版本会继续用 OpenSSL
接收。上表中的策略须允许尝试 kTLS 发送，`ONEKVM_KTLS_TX=off` 会关闭两个方向。

测试上传时，在上面的临时配置文件中保留 `Environment=ONEKVM_KTLS_TX=prefer-aes`，
另起一行添加 `Environment=ONEKVM_KTLS_RX=on`。重载并重启服务后建立新连接。
`on` 和 `1` 请求内核接收，未设置或其他值均由 OpenSSL 接收。此选项不改变套件顺序。

协商的套件和运行环境决定内核能接管哪些方向。分别核对发送和接收计数，
并按机型确认驱动是否参与。上传可参照 [PicoKVM 的收发验证](picokvm-ktls.md)。
接收认证失败会终止连接。

## 分层验证

| 观察位置 | 能确定的事实 |
| --- | --- |
| Core 调试日志中的 `cipher`、`ktls_tx` 和支持接收卸载时的 `ktls_rx` | 该次握手的套件和 OpenSSL 交给内核的方向 |
| `/proc/net/tls_stat` 的 `TlsTxSw`、`TlsCurrTxSw` | 网络命名空间内累计和当前使用内核软件记录层发送的连接数 |
| `/proc/net/tls_stat` 的 `TlsRxSw`、`TlsCurrRxSw` | 累计和当前使用内核软件记录层接收的连接数 |
| `/proc/crypto` | 已注册的算法与模板实例，无法据此判断某条连接是否用了硬件 |
| 加密驱动计数器的传输前后差值 | 驱动收到的请求、软件回退及错误 |

没有可用的 kTLS 时 OpenSSL 可在握手阶段保留用户态处理。内核也可以使用通用软件算法。
切换偏好前应先用相同套件做对照，再与原默认套件比较。CPU 占用须在相同有效码率下比较。
仅启用 kTLS 不保证降低 CPU 占用。

### 用一条连接检查自动选择

在构建主机上用 Python 3 和 OpenSSH 运行[连接检查](../../scripts/check-ktls-tx.py)。
先让设备上的其他 TLS 传输结束。把 `DEVICE` 换成已配置免交互登录且主机密钥已确认的 SSH 目标，
`ADDRESS` 换成同一设备直连 Core 的地址。`CERT_NAME` 应匹配 HTTPS 证书，
`TRUSTED_CERT` 是本机已信任的 PEM 格式公开证书或 CA 文件。使用系统信任时可省略
`--cafile`。HTTPS 端口默认为 443，可用 `--port` 指定其他端口。

```sh
python3 scripts/check-ktls-tx.py DEVICE ADDRESS --server-name CERT_NAME --cafile TRUSTED_CERT
```

脚本在 6 秒计数窗口内发起一次不带登录信息的 HTTPS 首页请求，不修改服务设置。
只在观察到一个新的内核软件发送连接、专用 DMA 增长且未见错误时返回 0 并显示
`hardware`。返回 1 时根据结果检查模式、库、驱动或其他活动连接，返回 2 表示命令或请求失败。
`kernel-only` 表示已看到 kTLS，硬件参与尚未确认。可加 `--aes128` 单独核对 TLS 1.2
AES-128-GCM。两次运行应分开。计数含握手和控制记录，无法据此推断整条业务流量的吞吐或卸载比例。

同一台设备上的不同客户端可能走不同路径。OpenSSL 3.5.9 的 kTLS 发送要求
TLS 最大片段长度为默认的 16 KiB。若客户端通过 `max_fragment_length` 协商
512、1024、2048 或 4096 字节，连接可以继续使用用户态 AES-GCM。
应用单次写入少于 16 KiB 不会自行改变协商上限。请用实际客户端另建连接并核对计数。

### 在传输前后核对计数

在本仓库根目录运行[只读采样脚本](../../scripts/measure-ktls-tx.sh)，将
`DEVICE` 替换为已配置好的设备 SSH 目标。看到传输提示后，从另一台主机
新建一条直连 Core 的 HTTPS 或 WSS 连接，并在采样期间发送大块数据。
示例采样 15 秒，不安装文件，也不重启服务。

```sh
ssh DEVICE 'sh -s -- 15' < scripts/measure-ktls-tx.sh
```

在无其他 TLS 流量的窗口内，`TlsTxSw` 增长说明建立了内核发送连接。
`ktls_dma_calls` 同时增长才能确认专用引擎参与。检查 `ktls_errors` 和
`dma_timeouts` 有无增长。短连接在第二次采样前关闭时，`TlsCurrTxSw`
的差值可以为零。缺失的计数器无法证明硬件空闲。累计值下降时显示
`reset`，请在驱动稳定后重新采样。采样期间需保持驱动加载状态不变。

## 机型与驱动

| 机型 | 如何确认发送路径 |
| --- | --- |
| NanoKVM SG2002 | 按下文检查私有 CTR 驱动、GHASH 和 CryptoDMA 计数 |
| PicoKVM RV1106 | 按 [PicoKVM kTLS 指南](picokvm-ktls.md) 检查独立的 CE 请求计数和回退条件 |
| NanoKVM Pro / Go | 按下文检查标准 GCM 实现和 EIP-130 的全设备计数 |

新机型可以直接使用内核已有的 `gcm(aes)` 实现。若硬件只适用于发送，
在对应机型的内核配方中引入 `onekvm-ktls-tx.inc`，由驱动按能力注册
`gcm(onekvm)` 或供 GCM 模板使用的 `ctr(onekvm)`。已有连接继续使用
原来的算法实例。注册后应重新连接，并在禁用该驱动时复核通用路径。

### AX620E 和 EIP-130

Axera 驱动注册的是 `ctr(aes)`。仅有这个算法名时，Core 自动策略保持关闭。
测试 AES 时可选 `prefer-aes`，新建直连会话，先核对实际协商套件和 `TlsTxSw`。

若能读取 `/sys/class/misc/axera-eip130/device/stats`，发送采样脚本会在传输后
列出已注册的 AES-CTR 和 GCM 驱动。Linux 可能在首次使用时才创建 GCM 实例。
例如 `gcm_base(axera-eip130-ctr,ghash-generic)` 由引擎执行 CTR，CPU 处理 GHASH。
仅看注册列表无法确定某条连接实际使用了哪个实现。

保持其他引擎使用者空闲，比较同一文件、同一套件在用户态和 kTLS 下的
`eip130_requests`、`eip130_bytes`、`eip130_submissions` 和 `eip130_completions`。
前两项统计成功的加密请求及其字节数，可能包含 SRTP。后两项统计硬件提交和完成次数。
一次请求可能拆成多次提交，读取硬件随机数也会增加提交和完成次数。
只看到后两项增加，无法证明 AES 正在使用引擎。

确认 `eip130_poisoned` 保持为零，错误、超时和恢复次数没有增加。
仅有全设备的引擎活动时，单连接检查仍报告 `kernel-only`。

## NanoKVM SG2002

系统启动时通过 `modules-load.d` 加载 `onekvm_crypto_offload`，其 `modprobe.d`
软依赖会先加载 `onekvm_sg2002_ghash_opt` 和 `cvitek_spacc`。
可在首条连接之前检查 `ctr(onekvm)`。内核按需创建 GCM 实例。

调试时若同一内核版本下并存两套同名模块，启动期间重建依赖索引可能改变下次
启动选中的版本。一次性的 `depmod -C` 搜索顺序只对该次生成的索引有效。
每次重启后检查 `/proc/crypto` 中的 `ctr-sg2002-tls` 和下文的
`ktls_dma_calls`。若只有 `/proc/net/tls_stat`，请核对已加载模块。
`modinfo -n` 显示当前索引指向的文件。要确认运行版本，可将三个模块在
`/sys/module/<模块名>/notes/.note.gnu.build-id` 中的 Build ID 与对应构建产物
的 `readelf -n` 输出比较。版本不符时，按机型升级流程安装匹配的内核和模块，
重启后再用新连接验证。

Linux 6.18 在 AES-GCM 发送时优先尝试 `gcm(onekvm)`。正常的组合是
`gcm_base(ctr-sg2002-tls,ghash-sg2002-cryptodma)`。每条记录仍单独认证。
发送缓冲区在取页后对齐密文起点，每条记录最多预留 15 字节页内间隙，线上长度不变。
驱动按最低字节的进位边界成组填入完整计数器，保留跨高位进位。
CryptoDMA 对这些计数器执行 AES，CPU 可在此期间把明文收集到独立缓冲区。
C906 负责 GHASH。新连接未找到板级提供者时沿用内核的 `gcm(aes)` 选择。

如果协商到 ChaCha20-Poly1305，SG2002 内核在未构建
`CONFIG_CRYPTO_CHACHA20POLY1305` 时只尝试已注册的 AEAD 实现，避免每次
建连都查找缺失的模块。仅有 `CONFIG_CRYPTO_LIB_CHACHA20POLY1305` 无法
提供该实现。若没有匹配的算法，OpenSSL 继续使用协商好的套件在用户态发送。
启用内核 AEAD 模板后仍按内核原有规则加载。

与 H.265 并发时保持独立的 DMA 输入输出、完整计数器和已验证的引擎参数。
使用 `coherent_buffers=1 cached_data=1 ctr_explicit_counters=1 read_burst=16
write_burst=6 poll_interval_us=1` 和 `ctr_chain=0 rtos_ghash=0`。
禁止物理原地 DMA 和原生 CTR。

SG2002 的 GHASH 使用与数据相关的查表，无法保证恒定时间。要求恒定时间的
部署需核验所选实现。`ONEKVM_KTLS_TX=off` 让 Core 的新连接使用用户态 TLS。
其他服务仍可使用该驱动。

### 按需自测

更新内核或驱动后，可在构建主机上单独构建[自测模块](../../meta-sipeed/meta-nanokvm/recipes-benchmark/sg2002-ktls-selftest/sg2002-ktls-selftest_1.0.bb)。
正常镜像不安装和加载该模块。

```sh
ONEKVM_DEBUG_WORKTREES=linux-sg2002-cryptodma \
  make ONEKVM_MACHINE=onekvm-nanokvm build package sg2002-ktls-selftest
```

在空闲测试板上确认已启动匹配的内核并加载上述驱动。将构建包中的
`sg2002_ktls_selftest.ko` 复制到设备的 `/run`，以管理员身份执行以下命令。

```sh
insmod /run/sg2002_ktls_selftest.ko && rmmod sg2002_ktls_selftest
dmesg | grep sg2002_ktls_selftest | tail -n 3
```

插入成功时，最新三条自测日志应依次显示 GHASH 与克隆、CTR 往返、GCM
已知答案与无效标签拒绝均通过。缺少专用提供者时测试失败。自测会增加引擎
计数，不能用来判断 HTTPS 是否启用 kTLS。计时前请重新读取基线。

### 检查正在运行的系统

```sh
cat /proc/net/tls_stat
grep -A 2 -E '^name[[:space:]]*:[[:space:]]*(ctr|gcm)\(onekvm\)' /proc/crypto
cat /sys/module/onekvm_crypto_offload/parameters/ktls_dma_min
for f in /sys/class/misc/onekvm-crypto-offload/ktls_* \
         /sys/module/cvitek_spacc/parameters/dma_jobs \
         /sys/module/cvitek_spacc/parameters/dma_timeouts \
         /sys/module/cvitek_spacc/parameters/ctr_inplace
do
    printf '%s ' "${f##*/}"
    cat "$f"
done
```

在无其他负载时采集两次。大块 AES-GCM 传输应使 `ktls_dma_calls` 和
`dma_jobs` 增加。`ktls_sw_calls` 包含建钥和短记录等软件调用。
`ktls_errors`、`dma_timeouts` 和 `ctr_inplace` 的增量应为零。其他应用也能使用
同一引擎。确认换钥时可另查 `TlsTxRekeyOk` 和 `TlsTxRekeyError`。
`ktls_dma_min` 默认 65 字节，按 CTR 请求计，包含 16 字节的 GCM 标签掩码。
对未填充的应用数据记录，TLS 1.2 从 49 字节起使用 DMA，TLS 1.3 因多一个内容类型字节，从 48 字节起使用 DMA。
低于门槛、超过 32 KiB 或无法睡眠的请求在提交前使用同步软件 CTR。
硬件提交后遇到错误将返回给上层，不能原地重新加密。

### 对齐计数和传输边界

SPACC 在启动 DMA 前累加 `dma_jobs`，专用 CTR 在硬件成功返回后才累加
`ktls_dma_calls`。两个文件没有共同的原子快照。传输中即使各自连读两遍都
不变，也可能正好有一次调用尚未完成。精确对账时，隔离其他引擎使用者，
在第一笔请求之前和最后一笔请求完成后分别等计数稳定，再比较增量。

只测正文时，在同一连接上完成握手和预热后再取基线，由接收端确认收齐
计时数据后、关闭连接前取终值。按整条连接计数时还要计入会话票据和
关闭通知等控制记录。票据数量随配置和会话恢复情况而变。

评估批量发送时，记录每次应用写入的大小、TLS 记录数与 DMA 增量。已经就绪的
同一帧分片可在写入 OpenSSL 前合并。TCP 层聚合无法消除已生成的 TLS 记录，
实时视频应及时发送当前帧。
