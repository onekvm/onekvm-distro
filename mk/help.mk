# One level of help at a time. Machine support comes from mk/machines.mk.
HELP_TOPICS := root config build build/image build/package build/extension dev dev/repo feed check check/layers test test/x86 workspace
HELP_CHILDREN_root := config build dev feed check test workspace
HELP_DESC_root/config := 配置机型与内核
HELP_DESC_root/build := 构建内核、固件、镜像、应用和扩展
HELP_DESC_root/dev := 进入构建环境、管理开发源码
HELP_DESC_root/feed := 构建、暂存、发布和提供扩展软件包源
HELP_DESC_root/check := 检查 recipes 和 OE layers
HELP_DESC_root/test := 扩展依赖校验、QEMU 冒烟测试与 x86 验收
HELP_DESC_root/workspace := 准备源码、查看占用、清理构建输出
HELP_CHILDREN_config := machine show kernel
HELP_DESC_config/machine := 选择机型，保存到 .env
HELP_DESC_config/show := 显示选定的机型、构建配置、调试源码、kas 配置和构建目录
HELP_DESC_config/kernel := 配置内核，输出 .oe/menuconfig/<machine>.cfg
HELP_CHILDREN_build := all kernel firmware image package extension core-release
HELP_DESC_build/all := 构建当前机型默认镜像，同 make build image
HELP_DESC_build/kernel := 编译内核及该机型需要的模块
HELP_DESC_build/firmware := 编译当前机型 FSBL/FIP（需机型支持）
HELP_DESC_build/image := 选择镜像类型；不指定类型则构建默认镜像
HELP_DESC_build/package := 生成 IPK：make build package <name> [...]
HELP_DESC_build/extension := 生成扩展 IPK：make build extension <id> [...]
HELP_DESC_build/core-release := 从源码编译 Core 并打成预编译包（需 meta-onekvm-private）
HELP_CHILDREN_build/image := default sd nfs bootstrap-plain kernel-update emmc stage publish
HELP_DESC_build/image/default := 当前机型默认镜像
HELP_DESC_build/image/sd := SD 镜像
HELP_DESC_build/image/nfs := NFS 开发镜像
HELP_DESC_build/image/bootstrap-plain := 旧设备迁移 bundle
HELP_DESC_build/image/kernel-update := 内核更新包
HELP_DESC_build/image/emmc := Pro 整盘 eMMC 镜像
HELP_DESC_build/image/stage := 暂存发布者签名的安装镜像
HELP_DESC_build/image/publish := 签名并上传安装镜像到指定 GitHub Release
HELP_CHILDREN_build/package :=
HELP_CHILDREN_build/extension :=
HELP_CHILDREN_dev := shell repo prune-debug-builds
HELP_DESC_dev/shell := 进入当前机型的 kas shell
HELP_DESC_dev/repo := 创建、查看或关闭开发源码映射
HELP_DESC_dev/prune-debug-builds := 清理当前机型已删除源码目录的调试编译产物，DRY_RUN=1 仅预览
HELP_CHILDREN_dev/repo := create list reset
HELP_DESC_dev/repo/create := 按固定 SRCREV 释放 recipe 源码并启用开发映射
HELP_DESC_dev/repo/list := 显示 .env 中启用的开发仓库
HELP_DESC_dev/repo/reset := 关闭映射，保留源码；可用 RECIPE= 指定配方
HELP_CHILDREN_feed := build stage publish serve
HELP_DESC_feed/build := 构建当前机型的可选网络和诊断软件源包
HELP_DESC_feed/stage := 写出 .oe/feeds/<channel>/<product>/<version>/
HELP_DESC_feed/publish := 构建可选软件源包，stage 后发布到 FEED_DEST
HELP_DESC_feed/serve := 本地 HTTP 提供已暂存的软件包源
HELP_CHILDREN_check := machine parse layers all
HELP_DESC_check/machine := 仅解析当前机型 recipes
HELP_DESC_check/parse := 解析 QEMU x86 与默认 NanoKVM 配置
HELP_DESC_check/layers := 对两个 OE layer 执行 yocto-check-layer
HELP_DESC_check/all := 依次执行 parse 和 layers
HELP_CHILDREN_check/layers := distro bsp
HELP_DESC_check/layers/distro := 检查 meta-onekvm
HELP_DESC_check/layers/bsp := 检查 meta-onekvm-bsp
HELP_CHILDREN_test := extension-policy qemu x86
HELP_DESC_test/extension-policy := 核对所选宿主和 DevKit 调试工作树的扩展依赖策略
HELP_DESC_test/qemu := 对当前机型执行 QEMU 冒烟启动（需机型支持）
HELP_DESC_test/x86 := x86_64/QEMU 测试与验收矩阵
HELP_CHILDREN_test/x86 := smoke boot ab basic edition security storage video power-cut cycles build-paths runtime evidence all
HELP_DESC_test/x86/smoke := 快速冷启动和 A/B 回滚测试
HELP_DESC_test/x86/boot := 完整冷启动测试
HELP_DESC_test/x86/ab := 签名 A/B 更新与自动回滚
HELP_DESC_test/x86/basic := 依次执行 boot 和 ab
HELP_DESC_test/x86/edition := Standard / Pro 版本测试
HELP_DESC_test/x86/security := 签名与访问控制测试
HELP_DESC_test/x86/storage := 存储故障测试
HELP_DESC_test/x86/video := 视频插件安装、协议握手、RTSP 和 RustDesk 单双路收帧与卸载
HELP_DESC_test/x86/power-cut := 断电恢复测试
HELP_DESC_test/x86/cycles := 多轮 A/B 更新回滚循环
HELP_DESC_test/x86/build-paths := sstate、clean 和离线复建验证
HELP_DESC_test/x86/runtime := 完整运行时故障与安全测试矩阵
HELP_DESC_test/x86/evidence := 归档发布产物和测试证据
HELP_DESC_test/x86/all := 依次构建镜像、验证构建路径、验收运行时、归档证据
HELP_CHILDREN_workspace := setup usage clean
HELP_DESC_workspace/setup := 克隆当前机型构建要读的 OneKVM 源码仓库
HELP_DESC_workspace/usage := 显示 .oe 一级目录的磁盘占用
HELP_DESC_workspace/clean := 删除共享构建输出，保留 downloads 和 sstate

HELP_DETAILS_root := '首次使用：make setup [MACHINE=<机型>]，选择并保存机型，克隆它需要的源码仓库。' '用法：make <用途> <子命令> [参数]' '逐层查看：make help build / make build image help / make dev repo help' '常用：make config show / make build kernel / make build image sd' '机型默认从 build.conf 的 machine 或 .env 读取；单次覆盖用 make ONEKVM_MACHINE=<机型> ...。'
HELP_DETAILS_config := '非交互选择：make config machine MACHINE=onekvm-nanokvm' '默认机型、按机型的构建设置和调试分支写在 build.conf，格式见 build.conf.example。' '单次换用配置：make CONF=build.go.conf ...；CONF= 不读配置。' '本地内核：ONEKVM_DEBUG_WORKTREES=linux-6.18-sg200x make config kernel'
HELP_DETAILS_build := '示例：make build kernel / make build image sd / make build package onekvm-core' '当前机型默认镜像：make build all（同 make build image）'
HELP_DETAILS_build/image := '示例：make build image sd / make build image nfs' '不指定类型：make build image 构建当前机型默认镜像。' '镜像类型需由当前机型支持；make config show 可查看默认配置。'
HELP_DETAILS_build/package := '用法：make build package <name> [...]' '示例：make ONEKVM_MACHINE=onekvm-nanokvm-pro build package onekvm-core onekvm-ui' '执行 package_write_ipk，保留调试编译缓存；系统镜像用 build image。' '机型别名：mmf（NanoKVM）、rk-mpp（PicoKVM）；其他名字按 OE recipe PN 传入。'
HELP_DETAILS_build/extension := '用法：make build extension <id> [...]' '示例：make ONEKVM_MACHINE=onekvm-nanokvm build extension samba host' '执行 package_write_ipk，保留调试编译缓存。' '已登记：$(EXTENSION_KEYS) host' '也支持完整 recipe 名，如 onekvm-extension-rustdesk。'
HELP_DETAILS_dev := '源码映射：make dev repo create RECIPE=virtual/kernel DIR=/data/src/linux-sophgo'
HELP_DETAILS_dev/repo := '默认 RECIPE=virtual/kernel；可设置 RECIPE=onekvm-core。' '默认目录：.oe/dev-sources/<实际 PN>/；可用 DIR= 指定。' 'reset 只关闭映射，不删除源码。'
HELP_DETAILS_feed := '构建可选软件源包：make feed build；镜像构建只生成镜像所需依赖。' 'stage 仅暂存已有 IPK；publish 先执行 feed build，再暂存和发布。' '发布：FEED_DEST=/var/www/updates FEED_VERSION=0.2.0 make feed publish'
HELP_DETAILS_check := 'make check machine 仅解析 .env 选定的机型。'
HELP_DETAILS_check/layers := '不指定 layer：make check layers 依次检查 distro 和 bsp。'
HELP_DETAILS_test := '当前机型 QEMU 测试需要对应机型支持；x86 矩阵使用固定的 x86 kas 配置。'
HELP_DETAILS_test/x86 := '覆盖参数：OE_X86_BOOT_RUNS=20 OE_X86_SMOKE_BOOT_RUNS=3 OE_X86_AB_CYCLES=20' '版本：ONEKVM_EDITION=standard|pro' '完整验收：make test x86 all'
HELP_DETAILS_workspace := 'make workspace setup MACHINE=onekvm-nanokvm 同时把该机型保存为默认机型；未选择机型时，在终端运行会先询问。' 'clean 会删除共享构建输出；downloads 和 sstate 保留。'

.PHONY: _help
_help:
	@printf '%s\n' 'OneKVM OpenEmbedded · $(if $(filter root,$(HELP_TOPIC)),命令总览,$(subst /, ,$(HELP_TOPIC)))' \
		'当前机型: $(ONEKVM_MACHINE)' '配置文件: $(ENV_FILE)' ''
	@$(foreach item,$(HELP_CHILDREN_$(HELP_TOPIC)),printf '  make %-30s %s\n' '$(if $(filter root,$(HELP_TOPIC)),help,$(subst /, ,$(HELP_TOPIC))) $(item)' '$(HELP_DESC_$(HELP_TOPIC)/$(item))';) :
	@printf '%s\n' '' $(HELP_DETAILS_$(HELP_TOPIC))
