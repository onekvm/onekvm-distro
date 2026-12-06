# Core 配置文件引导优化（PGO）

[English](../en/core-pgo.md) | 简体中文

`onekvm-core-pgo.bbclass` 为 Core 配方提供可选的插桩 PGO 支持。常规构建保持不插桩。
所有模式均保留 Core 的 Cargo release 配置（体积优先，并在帧与数据包路径使用
`opt-level = 3`）、fat LTO 和单代码生成单元。`generate` 模式从标准库链接
`profiler_builtins`。官方 aarch64 标准库已包含该组件；其余目标由
`onekvm-rust-toolchain` 仅为 Core 编译带 profiler 的 `libstd-rs`。两者均不对标准库自身插桩。

| 变量 | 取值 |
| --- | --- |
| `ONEKVM_CORE_PGO_MODE:pn-onekvm-core` | `off`（默认）、`generate`、`use` |
| `ONEKVM_CORE_PGO_PROFILE:pn-onekvm-core` | 构建容器内可见的 `.profdata` 绝对路径，不含空白字符 |
| `PACKAGECONFIG:append:pn-onekvm-core = " crypto-diag"` | 构建可选的 `onekvm-crypto-diag` IPK，用于受控 SRTP 对比 |

在 `.oe/` 下使用本地 kas 片段，追加到该机型现有配置中。先使用相同机型和 kas 选择执行
`make config show` 核对配置，再运行
`ONEKVM_DEBUG_WORKTREES=onekvm-core make ... build package onekvm-core`。复用机型常规的构建目录与锁。
切勿提交本地 profile 路径、开发源码覆盖、生成的 profile 或训练后的二进制文件。

## 采集并使用 profile

1. 将模式设为 `generate`，构建应用 IPK 并保留 `${B}/onekvm-core-pgo-identity.json`。
   将对应的应用安装到目标机型，同时保留未插桩的候选 IPK 供 A/B 对比。
2. 仅为用于训练的 Core 进程配置 `LLVM_PROFILE_FILE` 环境变量（例如
   `/run/onekvm-pgo/%m-%p.profraw`），并预先创建该目录。在 `/run` 下创建临时 systemd
   drop-in 即可。只重启 Core。
3. 运行具有代表性的视频会话、编解码器、码率、音频、HID、重连和 API 流量。记录 CPU
   频率、帧率、实际接收码率和会话数。插桩运行产生的是训练数据，不能作为性能结论。不要合并来自不同机型的 profile。
4. 正常退出 Core，使 compiler-rt 写出计数器。遵循设备的看门狗约束；在心跳看门狗已启用时，
   不要让 Core 处于停止状态。移除训练环境并及时恢复 Core 运行。
5. 使用与 rustc 所用 LLVM 版本匹配的 `llvm-profdata` 合并原始文件：默认预编译 Rust 使用
   Core 的 native sysroot 中的 `usr/lib/rustlib/x86_64-unknown-linux-gnu/bin/llvm-profdata`；
   使用 `ONEKVM_RUST_TOOLCHAIN=source` 时使用 OE 的 `llvm-native` 版本。若 Make 没有对应命令，
   在当前机型的 kas shell 和锁内执行此自定义诊断；不要另建构建目录或容器来绕过锁。
6. 将生成阶段保留的 identity 文件复制到合并后的文件旁并命名为 `<profile>.profdata.json`，
   补充包含合并文件 SHA-256 的 `profile_sha256` 字段。将模式改为 `use`，将 profile 变量指向容器内可见路径，
   然后以相同的特性集合与源码重新构建。
7. 部署并在同等负载下对比未插桩版本与 PGO 版本。仅当收益明显超过正常轮次波动时才保留 PGO。
   测试完成后恢复设备原有配置和 CPU 调频策略。

编译前预检会拒绝机型、Rust 目标、调优特性、规范化 Rust 标志、Cargo 构建标志、edition、
编译器版本、源码指纹或校验和不匹配的 profile。源码指纹覆盖 `rust/` 和 `sdk/` 下的 Rust
源码、Cargo 清单/锁文件以及原生 C/头文件输入。该机制用于输入兼容性校验，不代表负载覆盖充分；
上述输入发生变更后需重新采集 profile。

LLVM 插桩不需要内核的 perf-event 支持。它统计的是执行次数和分支边计数，并不直接度量函数
CPU 耗时。仅覆盖无音频 H.264 场景的 profile，无法代表 HEVC、Opus、软件加密回退或多路观看者的表现。
