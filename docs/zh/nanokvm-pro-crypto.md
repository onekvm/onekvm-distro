# NanoKVM Pro 硬件加密

[English](../en/nanokvm-pro-crypto.md) | 简体中文

AX630C 有独立的 EIP-130 加密引擎；CPU 本身没有 ARM AES/SHA 指令扩展。
两者是不同的能力。AX630C 的 Cortex-A53 r0p4 只报告 FP、ASIMD、CRC32 和 CPUID，
OneKVM OpenSSL 报告 `OPENSSL_armcap=0x1`，不能通过强制 CPU 指令开关启用加密。

## 厂商接口

厂商 Linux 4.19 提供 `axcipher-*` 和 `/dev/ax_cipher`，可作为移植参考。
OneKVM 使用下述原生 ioctl，不依赖厂商 glibc 库或物理地址接口。
驱动不会自动加速 OpenSSL/TLS。

## 可复用源码与接口缺口

厂商实现不只有二进制库。固定 SDK 子仓库中的实现可作为移植参考：

- [Linux 4.19 驱动](https://github.com/onekvm/ax620e_sdk_kernel/tree/fd3114bfd3f984b5570fa8a5a564f1770cb8f751/linux/linux-4.19.125/drivers/crypto/axera)：EIP-130 固件、mailbox、IRQ、Crypto API 和 misc ioctl。
- [MSP 示例](https://github.com/sipeed/maix_ax620e_sdk_msp/tree/71ca5afe0b7db721c1c95a7488db6d9223060365/sample/cipher)：API 示例及用户态测试。
- SDK 自身的 `boot/uboot/u-boot-2020.04/cmd/axera/cipher/`：裸机接口和测试向量。

Linux 驱动匹配 `axera,cipher`，寄存器位于 `0x04900000`。它提供异步请求队列，
由 IRQ 唤醒 mailbox 等待队列，而非让调用进程持续轮询。原实现还会直接操作
外围时钟和 reset 寄存器；移植时应结合当前设备树的时钟/reset 管理。

现有 Crypto API 注册 AES ECB/CBC/CTR/ICM、DES/3DES、SHA/HMAC、RSA 和 RNG，
没有注册 `gcm(aes)` AEAD。API 头文件出现 GCM/CCM 枚举并不能证明完整的
AAD、认证标签生成和校验已可用。CTR 实现还要求输入按 16 字节对齐，不能直接
套到任意长度网络包上。

OneKVM Core 的 `onekvm-webrtc` 默认选择 `Srtp_Aead_Aes_128_Gcm`，实现位于 Core 仓库的
`rust/third_party/webrtc-srtp/src/cipher/cipher_aead_aes_gcm.rs`。
因此只移植 ECB/CTR 驱动或只启用 OpenSSL，均不足以加速当前 SRTP。

## Linux 6.18 驱动与应用 ABI

`linux-6.18-ax620e/drivers/crypto/axera/axera-eip130.c` 使用当前 Crypto API、
crypto_engine、CCF/reset、DMA 和 IRQ，提供 `axera-eip130-ecb`、
`axera-eip130-cbc`、`axera-eip130-ctr`。AES 支持 128/192/256-bit key；CTR 支持
任意长度、非对齐 scatterlist 和完整 128-bit counter carry。设备树使用
`axera,ax630c-eip130`，时钟/reset 通过框架管理，不直接覆盖外围寄存器组。
固件由固定来源的 `axera-eip130-firmware` 包安装。

应用通过 `/dev/axera-eip130` 的同步 ioctl 调用，权限 root `0600`；
生产插件及诊断不使用 AF_ALG。UAPI 由内核源码
`include/uapi/linux/axera_eip130.h` 唯一定义，固定布局的 ABI 1 提供一次性
`SET_KEY` 和 `RUN`，只接受进程地址，不开放物理地址或原始 token。
每个 fd 管理密钥、缓冲和请求；关闭时擦除秘密材料；每次运行后清理缓存。
底层按精确硬件驱动名选择 Crypto API transform，禁止软件 AES 替代。

`ax630c.so` 对上仍导出通用 OneKVM Crypto Backend ABI v1。
GCM 将多个包的 J0/counter 合并为一次硬件 ECB 提交，OpenSSL 的 GCM 构造仅使用
已经完成的硬件 keystream，负责 GHASH/XOR；这是部分硬件卸载，不是完整硬件 GCM。
支持单次/批量 GCM、CTR、任意长度、AAD 和原地加密；单项输入上限 64 KiB，
batch 最多 32 项。常见 8×1200-byte 包共用一次硬件提交；超过 staging 容量时分组。
详细约定见 [Pro offload ABI](https://github.com/onekvm/onekvm-video-ax630c/blob/master/docs/zh/crypto-offload.md)。

已修正的实现开销包括：token 每个 MMIO word 的重复屏障、IRQ 读取全部响应 words，
以及原先 batch 内逐包系统调用/排队/中断。现在使用 relaxed MMIO 载荷和有序 doorbell，
IRQ 只读取 AES 状态/序号；真实 batch 合并系统调用与硬件请求。关机先停止接收、
排空队列，再与 worker/recovery 互斥地复位和关钟。

100 ms 超时后屏蔽并同步 IRQ，复位包含 AXI master 的引擎并保持 poisoned，
不向应用复制失败结果。root 向平台设备 `recover` 写入 `1` 可在 worker 互斥锁内
重新初始化；恢复失败仍保持隔离。Pro 插件在 EIO/ETIMEDOUT 后请求恢复，
原请求仍返回错误；原 fd/密钥可在成功恢复后继续使用。
`stats` 提供请求、字节、错误、超时、poisoned、提交/完成、异常 IRQ 和恢复计数。
Pro 内置 hwrng 核心（`CONFIG_HW_RANDOM=y`），驱动在固件就绪后
配置 TRNG 并注册为 hwrng `axera-eip130`：提供 `/dev/hwrng`，内核随机数池定期
读取硬件随机数。TRNG 与 AES 共用 mailbox、互斥锁和输出缓冲；配置被固件拒绝时只
告警，AES 照常可用。引擎 poisoned 时读随机数返回错误，`recover` 后的首次读取
重新配置 TRNG。模块在 crng 首次就绪之后才加载，不缩短首次播种时间。
未移植 DES、哈希或 RSA Crypto API。

Core 在 descriptor 声明 `srtp-tx-offload` 后选择硬件 SRTP TX，包括小包；
硬件错误、短输出和会话创建失败均返回错误，不做软件替代。失败批次全部丢弃，
后续发送在 1–30 秒退避期暂停，之后继续尝试硬件。启动 probe 失败仍保持硬件选择，
装载/ABI 错误导致服务明确启动失败。软件基准使用显式测试模式，不是故障回落。

## 验证

`onekvm-crypto-diag` 提供 `onekvm-crypto-bench`。软件路径使用与 SRTP 相同的 Rust
`aes-gcm`，硬件路径使用实际插件；计时外校验密文和标签。测试应覆盖三种密钥长度、
空消息、非对齐、AAD、原地处理、counter carry、混合批次、并发及超时恢复。

固定 CPU governor 和频率，交替测量定码率与饱和吞吐。整机 CPU 从 `/proc/stat`
按全部 CPU 时间归一化，包含 worker、IRQ 与背景服务；进程 CPU 不能替代该值。
小包的系统调用成本可能高于软件路径，不能用不同吞吐下的 CPU 数值比较收益。
实流验证应检查认证、RTP 序号、解码错误和故障后恢复。接收缓冲须容纳至少
1472 字节 UDP 载荷，避免截短合法包。

hwrng 用 FIPS 140-2 的 20000 位分块检验（与 rngtest 相同的四项）对比同样长度的
`/dev/urandom`，同时验证与 AES 请求并发、注入超时后的恢复和读取中卸载模块。
