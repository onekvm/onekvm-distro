# 扩展屏幕 App 构建

[English](../en/screen-app-build.md) | 简体中文

Tailscale、NetBird、ZeroTier、EasyTier 和 Wake on LAN 各自在所属仓库的 `screen-app/src/`
下维护屏幕 App 源码，并将入口、操作配置、业务校验与状态格式化拆分为独立的 TypeScript/TSX 模块。
共享组件、主题/字体槽位、RPC 轮询、触控/旋钮交互以及通用语言包统一维护在
`onekvm-screen-display/packages/screen-ui`（`@onekvm/screen-ui`）。本地开发生成的产物位于被
Git 忽略的 `screen-app/dist/` 目录中。

通过常规 Make 入口构建扩展 IPK：

```sh
make ONEKVM_MACHINE=onekvm-nanokvm-pro build extension tailscale netbird zerotier easytier wake-on-lan
```

相关配方继承 `onekvm-screen-app`。其 `do_compile_screen_app` 任务在配置之后、后端编译之前执行，
在配方现有的构建目录下生成 JS 和 PAK 文件。CMake 与 Make 安装规则显式接收该目录。IPK 只在清单声明的
`screen-app` bundle 目录中安装这两个运行时文件；源码模块保留在 Git 中。帧缓冲加载器继续加载单个编译后的
JS 入口及其 PAK 资源（包括 App 的本地化字体图集）。

`onekvm-screen-ui-native` 在 native sysroot 中提供固定版本的屏幕 UI 源码 SDK，独立于帧缓冲宿主。
共享 Make include 与 Bun 辅助脚本会在现有配方构建目录下创建临时工程，把 App 与 SDK 暂存并完成编译，
随后清理该临时目录。此过程不修改源码工作树，也不引入设备端 SDK 依赖。SDK revision 变更会自动触发所有依赖它的屏幕 bundle 重建。

`pocketjs-native` 在配方 sysroot 中提供编译器、Bun 与 Noto Sans CJK 字体。其 `SRCREV` 固定指向
OneKVM PocketJS 分支仓库的 `onekvm` 分支。更新该 revision 时，屏幕宿主 Cargo 清单和锁文件中的
PocketJS Rust 依赖必须同步更新为同一提交。设备配方使用这些工具和字体构建自身的 bundle、提示图集和回退字体。
Bun 与字体均固定版本及 SHA-256 校验和；PocketJS 依赖使用其冻结的 Bun lock。
该原生编译器配方当前仅支持 x86-64 构建宿主机，属于构建期依赖，不会安装到设备上。

使用工作树源码打包时，按 [debug-build.md](debug-build.md) 说明设置 `ONEKVM_DEBUG_WORKTREES`。
屏幕源码改动会参与对应任务的校验和计算。本地仅构建 App 的方式见各扩展的 `screen-app/README.md`；无需提交生成的 JS 或 PAK 文件。
