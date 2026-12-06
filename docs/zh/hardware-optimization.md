# 用户态编译器与媒体优化

[English](../en/hardware-optimization.md) | 简体中文

| 目标平台 | C/C++ | Rust | Go |
| --- | --- | --- | --- |
| SG2002 / C906（NanoKVM） | OneKVM GCC `-mcpu=thead-c906-nanokvm -mno-fence-tso`：标量 XTHead 与 XTheadVector 0.7，ELEN 上限为 32，用 `fence rw,rw` 替代 `fence.tso` | 标量 XTHead 目标特性；不启用标准 V 1.0；LLVM 对 acquire-release 栅栏仍会生成 `fence.tso` | 兼容 RV64GC 基线；CGO 继承 GCC 调优参数 |
| AX630C、AX620Q / Cortex-A53（NanoKVM Pro、NanoKVM Go） | `cortex-a53+crc`，启用 erratum 843419 链接器规避 | `target-cpu=cortex-a53`，禁用 AES/SHA2 特性，启用相同链接器规避 | ARMv8.0 基线；CGO 继承 A53 调优参数 |
| RV1106 / Cortex-A7（PicoKVM） | `cortexa7thf-neon-vfpv4`：Thumb-2、硬浮点、NEON 与 VFPv4 | `target-cpu=cortex-a7` | `GOARM=7`；CGO 继承 A7 调优参数 |

上述配置位于 `meta-sipeed/meta-nanokvm/conf/machine/include/onekvm-c906-xthead.inc`、
`meta-sipeed/conf/machine/include/onekvm-ax620e.inc` 和
`meta-luckfox/meta-picokvm/conf/machine/onekvm-picokvm.conf`。不要全局启用超出实际硬件能力的
CPU 特性，也不要为了更高的跑分移除针对单个软件包的向量指令规避。

C906 不支持 `fence.tso`：OpenSBI 会通过陷入（trap）逐条模拟，而厂商固件会直接触发 SIGILL。
NanoKVM 调优配置为所有目标 GCC 构建传入 `-mno-fence-tso`，同时 `fence-tso` 软件包 QA 检查
（`meta-sipeed/meta-nanokvm/classes-global/onekvm-fence-tso-qa.bbclass`）会对残留的指令报告所在软件包、
文件及数量（通常来自 Rust 代码）。

## 各组件构建策略

机型调优由所有目标配方共享，但这并不意味着每个组件都使用应用级的 release 优化配置，也不代表其已经过实际负载对比。
评估前请核对所选配方、源码覆盖及实际生成的编译命令。

| 组件 | 构建策略 | 评估边界 |
| --- | --- | --- |
| Core | Cargo release：fat LTO、单代码生成单元，`opt-level = "s"`，对逐帧和逐包 crate（帧分发、WebRTC 封包与 RTCP、SRTP 及 TLS）使用 `opt-level = 3` | Profile 与代码生成改动必须在 NanoKVM 和 NanoKVM Pro 上复测 CPU、内存与延迟；PGO 见 [Core PGO](core-pgo.md) |
| MMF 后端与源码构建的多媒体运行时 | 机型 GCC 调优加 OE `-O2`；配方禁用后端的厂商调优块（`ONEKVM_USE_VENDOR_TUNE_FLAGS=OFF`） | 后端与运行时改动需分开对比；编译选项无法加速硬件采集或硬件编码 |
| AX630C 后端 | 机型 GCC 调优、OE `-O2`、安全加固与 A53 链接器规避 | 仓库内的 Makefile 仅用于宿主机检查；设备构建使用配方的 `CC`、`CFLAGS` 和 `LDFLAGS` |
| Rust 扩展宿主 | `opt-level = "s"`、fat LTO、单代码生成单元 | 在以体积换性能之前，先基于活跃的扩展管理负载做实测 |
| 设备屏幕宿主（`onekvm-device-screen-display`） | `opt-level = "z"`、fat LTO、单代码生成单元 | 性能分析或重新构建时，保持部署的源码覆盖与内嵌 UI 资源配套一致 |
| musl | NanoKVM 使用配方专属 `-O3`；其余目标沿用 OE 策略 | 不要把仅供基准测试的循环展开选项照搬进 libc |
| Opus | meta-oe 配方：`--enable-asm --enable-intrinsics`，AArch64 启用 NE10、ARMv7 启用 NEON；C906 的 Vector 0.7 ISA 无对应 intrinsics | 可选路径被编译进去不等于 CPU 会实际执行；A53 不得执行 dot-product 指令，C906 不得执行 RVV 1.0 |
| OpenSSL 及其他源码构建的系统库 | 机型 GCC 调优加库自身的优化与汇编实现选择 | 保留运行时特性探测，并验证应用实际调用的运算路径 |
| 内核与模块 | 独立的架构/ABI 与优化策略：NanoKVM 使用 `CONFIG_CC_OPTIMIZE_FOR_SIZE`，NanoKVM Pro 使用 `CONFIG_CC_OPTIMIZE_FOR_PERFORMANCE`；关闭内核 LTO | 模块与内核配套规则仍然适用 |

规则：

- 后端默认维持 O2。只有在实测负载表现出可复现收益时才调整组件优化级别；更小的共享库体积不能作为常驻内存更低或视频更快的证据。
- 准确描述真实核心的 CPU 调优（例如 A7 的 VFPv4 与硬件除法）本身不构成提速结论。新指令主要出现在 Opus 等浮点代码及除法运算中，宣称收益前需使用真实音频或实际触发的代码路径实测。
- NanoKVM 内核的体积优化本身并非性能缺陷。对比 O2 需配套更换内核与模块、测量内存与代码体积并在代表性设备负载下测试。严禁将用户态 SIMD 标志复制到内核构建中。
- 闭源固件和预编译目标文件无法通过重新打包获得任何性能提升。
- Go 编译器在纯 Go 代码中会忽略 GCC 的 `-mcpu`，提高 ISA 基线也不能替代 CPU 调度模型。C906 的 XTHead 扩展并未提供更高 Go 基线所需的标准 RISC-V 扩展。调整构建前先对实际运行的插件进行性能剖析；未启用的 VPN、隧道或服务不存在代表性热点。

## 候选方案实测要求

- 对照双方须保持相同源码、CPU 调频策略、输入信号、分辨率、编码器、实际接收码率、视频会话数与音频模式。在两个版本之间交替重启测试并取中位数。
- 记录协商后的 WebRTC 编解码器与 SRTP profile、解码帧数、丢包和卡顿。浏览器渲染丢帧与服务端丢包是不同的计数器；配置的码率上限不等于实际接收码率。
- 在同一个诊断二进制内使用 `ONEKVM_SRTP_SOFTWARE_HMAC=rust|openssl` 对比软件 HMAC 实现。交替执行多轮，并按实际加密的负载比特数对 CPU 时间做归一化。Core 配方的 `crypto-diag` PACKAGECONFIG 会构建 `onekvm-crypto-diag` 软件包；其独立的密文与标签校验全部通过后样本才有效。仅测 CTR 无法反映 SG2002 原生 CTR/HMAC 批量路径的表现，且 AX630C 生产后端继续使用软件 SRTP。
- Annex-B 前缀扫描可使用由目标 GCC 构建的小型原生辅助函数（C906 上使用 XTheadVector 字节加载，其余平台使用 libc 字节搜索）；流所有权与 NAL 分类保留在 Rust 侧。保留可移植实现与旧实现以便受控对比，并针对切片末尾附近的向量加载测试 guard-page 与截断输入。扫描器契约见 `onekvm-core` 仓库的 `docs/codec-scan.md`。
- Core PGO 插桩统计执行边而非采样 CPU 时间，不依赖已部署内核的 perf-event 支持。训练得到的 profile 是与机型和输入强绑定的构建产物，而非源码资产。

## 编译器调度模型实验

仅靠处理器名称无法构成有效的调度模型。应从可追溯的厂商模型出发，将其调度类适配到当前使用的
LLVM 版本；在该模型能够正常构建、遵守板级 ISA 限制并在代表性 Rust 热循环或完整应用上取得超出测量波动的收益之前，不得进入生产编译器。
`llc` 或 `llvm-mca` 等诊断工具应在所选机型的常规构建目录与锁内构建，没有合适 Make 目标时通过
`make dev shell` 进入；严禁另建独立的 BitBake 构建或解析目录。
