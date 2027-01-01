# NanoKVM 早期启动

[English](../en/nanokvm-early-boot.md) | 简体中文

本文覆盖 TF 卡引导、initramfs 和 systemd 基础初始化。压缩格式与载入限制见
[启动压缩](nanokvm-boot-compression.md)。

## SG2002 TF 卡兼容性测试

在本地 kas 配置的 `local_conf_header` 中设置 `ONEKVM_NANOKVM_SD_25MHZ = "1"`，
可将 U-Boot 和 Linux 的 SD0 总线频率上限都设为 25 MHz。默认值为 `"0"`。
该选项只影响 `onekvm-nanokvm`，保留 SD1 的 Wi-Fi 设置和 SD0 的控制器输入时钟。

用同一次构建的 `fip.bin` 和启动槽的 FIT 测试。U-Boot 在串口输出
`NanoKVM: SD0 clock limit 25000000 Hz`，Linux 在 mmc0 日志中输出
`f_max=25000000`。两处都显示上限，实际频率可能因分频而更低。
若内核提供 `/sys/kernel/debug/mmc0/ios`，可在这里查看协商结果。

## PCIe 小屏启动诊断

只在 **SG2002 NanoKVM PCIe** 上使用 `ONEKVM_NANOKVM_PCIE_DIAGNOSTICS = "1"`。
默认关闭。诊断镜像直接操作 GPIOA15、22、27，跳过与 SD1 共用引脚的 Cube 探测。
禁止在 Alpha 上使用，GPIOA27 在该机型连接被控主机的复位线。

将同一诊断构建的 FIP 与 FIT 一起写入。C906L 在 DDR 初始化后，先复位小屏并探测
GPIO I²C 的 `0x3c`，最多尝试四次。面板先短暂全亮，再显示文字。请从上电前开始
录制 STA 和小屏，记录最后停留的两行或反复出现的顺序。短暂的阶段可能看不到。

| 小屏 | 已知进度 |
|---|---|
| `ONEKVM / DDR OK` | C906L 已运行并写出第一帧 |
| `UBOOT / SD INIT`、`SD CARD / READ ENV` | U-Boot 尝试选择 SD0、读取启动环境 |
| `SD CARD / LOAD FIT` | U-Boot 已导入环境，进入 sdboot |
| `LINUX / START` | Linux 已进入早期设备树处理，尚不能确认 TF 识别与扩容 |
| `SD ERROR / INIT FAIL`、`ENV READ`、`ENV FORMAT` | 选择卡、读取或导入启动环境失败 |
| `BOOT STOP / CHECK FIT` | sdboot 返回，需检查启动文件与加载过程 |

U-Boot 与 Linux 在 OLED 共享页偏移 `0x800` 发布阶段。C906L 完成整帧 I²C 写入后在
`0x880` 写回结果。上两处物理地址分别为 `0x8fff0800` 和 `0x8fff0880`。
如两值均为 `0x4f4b0004`，Linux 已发布阶段 4，小核写完了该帧。结果高 16 位为
`0xdead` 表示最近一次阶段写入失败。Linux 客户端接管后不再更新启动阶段。
I²C 应答无法确认面板实际发光，平时的 `seq/ack` 只能确认小核接收了命令。

C906L 直接执行 FIP 中的裸二进制，不会处理 ELF 动态重定位。阶段表内联保存
两行文字，诊断固件禁用 PIE。验收时检查 FIP 中实际执行的表和文字，再核对
实机两个阶段值。只在固件中搜索字符串可能漏掉无效指针。

若使用支持 `NANOKVM_PCIE_DIAGNOSTICS=y` 的配套 FSBL 构建，进入 DDR 加载前
STA 短闪一次，DDR 初始化返回后短闪两次。U-Boot 和 Linux 随后会重新控制 STA。
BootROM 尚未载入 FSBL 时无法给出这些提示。诊断构建会选择 ND 时钟档并向 FSBL 传入
`NANOKVM_PCIE_DIAGNOSTICS=y`。旧版 FSBL 忽略此开关，不能用 STA 判断进度。
SD0 限速独立控制。

## initramfs

### 参数解析

`initramfs-framework` 从 `/usr/lib/onekvm/initramfs-bootparams` 加载参数解析函数
（`meta-onekvm/recipes-core/initrdscripts/`）。函数只用 shell 内置操作，不为每个参数
启动 `cut`、`sed` 和管道进程；模块名和备份文件判断同样如此。它保留框架原有的
`bootparam_*` 接口、参数名中点与连字符的转换、裸标志、带空格的双引号值以及后值覆盖规则。

解析器不跳过 installer、存储布局校验、Recovery、只读根或 overlay 挂载。它与 `/init`
同属 `initramfs-framework-base` 包，打包 initramfs 时必须一起更新。

```sh
python3 -m unittest discover -s scripts/tests -p test_initramfs_bootparams.py -v
```

### boot FAT 检查

NanoKVM 与 NanoKVM Pro 的 firstboot（`onekvm-nanokvm-firstboot`，源码在
[onekvm-nanokvm-sg200x-machine](https://github.com/onekvm/onekvm-nanokvm-sg200x-machine) 的
`firstboot/boot-fat.sh`）在首次挂载 boot FAT 前离线检查一次：

| 结果 | 行为 |
| --- | --- |
| `fsck.fat -n` 通过 | `clean` |
| 发现错误 | `fsck.fat -a` 修复一次后再用 `-n` 复检，通过为 `repaired` |
| 修复或复检失败、设备已挂载或检查器缺失 | `failed` |

每次调用限时 15 秒。状态、原因和检查输出写入 `/run/onekvm-boot-fat/`。检查结果不阻止启动；
`failed` 时 Recovery 的 initramfs 本次跳过启动计数和自动 Recovery，主动进入 Recovery
的入口不受影响。`/init` 早期尚未导出 PATH，检查器和 `timeout` 必须用绝对路径调用：musl
上 `timeout` 的默认搜索路径不含 `/sbin`。

### 保留 `/run`

overlayroot 直接切换根目录，会跳过框架的 finish 模块，因此同样要把 `/run` tmpfs 移入新根
（`0007-overlayroot-preserve-runtime-tmpfs.patch`）。该 tmpfs 以 `mode=0755,nodev,nosuid`
创建。`/run/onekvm-boot-fat/` 等 initramfs 状态因此可在正常系统读取，且只在 RAM 中，不写入
持久 overlay。

### 槽健康检查包

`onekvm-rauc-health` 只自动启用 `onekvm-rauc-health.service` 和
`onekvm-boot-success.timer`。`onekvm-rauc-failure.service` 是静态单元，只由 `OnFailure=`
触发；不能列入 `SYSTEMD_SERVICE`，否则生成的安装脚本会在升级时直接启动它，把健康的槽标坏
并重启。

## 用户数据存储

### 只读查看 F2FS

NanoKVM 的 `/mnt/storage` 是 userdata 分区的 `/storage` 子目录，根 overlay 的上层也在
userdata 上。只把一个 bind 挂载改成只读时，其他可写入口仍能写同一分区。

- 正常卸载的 F2FS 以 `ro` 挂载时不启动后台 GC。
- 未正常卸载的卷若底层块设备可写，恢复或孤儿 inode 清理仍可能写盘，卸载时还会提交检查点。
- `ro,norecovery` 跳过 fsync 数据回放，最后一个检查点之后的更新可能不可见，孤儿清理仍可能写盘。
- 正在使用的文件系统从 `rw` 重挂为 `ro` 时会先同步待写数据。

原样检查离线镜像时，先用 `losetup --read-only` 建只读块设备，再以 `ro,norecovery` 挂载。
需要恢复时在可写副本上操作。

### 按需写入

NanoKVM SD 启动时 p4 为 F2FS，挂载在 `/mnt/storage`。早期配置和槽健康检查完成后，
`onekvm-nanokvm-userdata.service` 运行 `onekvm-extension-host storage-mode boot`，默认进入
按需写入：配置保存、RAUC 安装与标记槽、插件与 opkg 事务、应用部署、媒体上传和设备文件
操作共用写入窗口。窗口结束后同步存储；没有写入窗口，也没有插件申请持续写入时，重挂为只读。

- 系统服务和插件的开机自启、自动校时、时区和静态主机名可能由 systemd 代写到
  `/etc`。调用方应持有写入窗口直到 D-Bus 请求完成。仅启停系统服务无需更改自启链接。
- 首次连接 SSH 时，`dropbearkey.service` 在独立的写入窗口内创建主机密钥目录并生成密钥。
  已有主机密钥时沿用原密钥。SSH 连接本身不占用这个窗口。
- 无线开关状态和 DHCP 服务端租约从持久目录恢复到 `/run/onekvm-system-state`，
  文件变化后在短写入窗口内保存。校时服务在 `/run/onekvm-timesync-clock` 更新时间戳，
  仅在时间戳更新且允许写入时保存。强制只读时，这些变化仅在本次运行期间有效。
- 需配套支持 `storage-random-seed` 的扩展宿主。关机时写入服务可能已停，
  宿主在本地持锁运行 systemd 的随机种子工具。强制只读时只将已有种子混入随机池，
  不增加熵计数，也不覆盖种子。
- 扩展宿主按已启用插件的选中版本重建持有者清单。停用时，短写入窗口覆盖最后存档和进程
  退出；安装时已批准的权限保留到下次启用。
- 查询失败、未决的插件事务或其他活动写入窗口都会阻止切回只读。
- RAUC 只在写入事件时打开历史文件（`0002-lease-nanokvm-userdata-for-mutations.patch`），
  历史保存在 `/data/rauc/rauc-history.log`。
- 可写虚拟磁盘或 MTP 连接期间存储保持可写，断开或卸载后可恢复只读。
- 需要持续后台写入的插件声明 `storage-continuous-write` 权限；协议见
  [onekvm-extension-host](https://github.com/onekvm/onekvm-extension-host) 的
  `docs/extension-storage-write-v1.md`。

root 交互登录时，系统信息下方空一行，然后用一行黄色文字提示如何使用 `kvmfs`。登录脚本不会切换策略。
`auto` 空闲时的实际挂载状态通常是 `ro`，此时系统仍可按需申请写入。显式选择
`kvmfs ro` 会拒绝新的持久化请求。检查挂载时，查看 `/proc/self/mountinfo` 中
`/mnt/storage` 对应行的 ` - f2fs` 之后的超级块选项。根 overlay 和挂载点选项
仍可能显示 `rw`。

| 管理员命令 | 作用 |
| --- | --- |
| `kvmfs` 或 `kvmfs status` | 查看策略、实际读写状态和需要持续写入的插件，查询失败时显示错误 |
| `kvmfs --help` | 查看命令和编辑文件的操作步骤 |
| `kvmfs --text` | 显示易读文本，终端默认使用此格式 |
| `kvmfs --json` | 输出 JSON，管道和文件重定向默认使用此格式 |
| `kvmfs rw` | 保持可写，重启后仍生效 |
| `kvmfs auto` | 恢复按需写入 |
| `kvmfs ro` | 强制只读；有活动写入者时拒绝 |
| `kvmfs holders` | 列出需要持续写入的已启用插件及其版本，不含临时写入任务 |
| `onekvm-extension storage-with-write <命令>` | 在写入窗口内运行一条命令，用于从 Shell 修改持久文件 |

调试时若替换了正在运行的 `onekvm-extension-host`，旧进程可能仍占用已删除的文件。
即使 `kvmfs holders` 为空，系统也可能无法切回只读。若回收服务报告 `mount point is busy`
且宿主的 `/proc/<PID>/exe` 指向已删除的文件，在允许短暂中断控制台时重启
`onekvm.service`，再用 `kvmfs` 确认空闲时已恢复只读。

按需模式只在 NanoKVM SD 的 p4 启用（服务以 `overlayrootrwdev=/dev/mmcblk0p4` 为条件）。
根中缺少 userdata 写入协议标记（`/usr/share/onekvm/*userdata-write-protocol`）的旧应用组件
保持可写。Recovery 和网络启动不运行该服务。

## systemd 基础初始化

### 低内存机型的 udev

低内存策略（`meta-onekvm-bsp/recipes-core/systemd/systemd-low-memory-boot.inc`）清空 systemd
服务的凭据导入，udev 规则由镜像和已安装包提供，因此 udevd 不再拉起
`systemd-udev-load-credentials.service`，该服务也不加入 `sysinit.target`。服务本身保留；
若恢复规则凭据导入，须同时恢复启动依赖。

udevd 以 `--resolve-names=late` 运行，规则实际匹配时才解析 OWNER/GROUP 名称，不在启动时
解析全部规则。规则与权限赋值照常生效，显式启动的持续热插拔也一样。

### 静态设备节点

镜像没有编译运行时 `systemd-sysusers.service` 时，用户和组在构建时已确定，只运行一次完整的
`systemd-tmpfiles-setup-dev.service`，不再拉起前一遍 `--graceful` 的
`systemd-tmpfiles-setup-dev-early.service`。保留的任务直接排在 `kmod-static-nodes.service`
之后，仍位于 `local-fs-pre.target`、udevd 和 `sysinit.target` 之前。全部 tmpfiles 声明、
静态节点及权限设置不变，early 单元保留供显式调用。

编译了运行时 sysusers 的镜像保留上游两遍处理。修改此策略时，应比较两种顺序生成的节点、
设备号、权限和属主，不能只看服务耗时。

### 网络配置与 DNS

NanoKVM 准备网络前就要访问持久配置。`prepare-onekvm-device-nanokvm-config` 首次启动时把
`/etc/onekvm` 迁移到持久配置并改为链接，之后保留已有链接；扩展配置目录缺失时创建，权限
不是 `0700` 时修复。通用持久化服务稍后也会检查这两处。

`onekvm-network-config-prepare.service` 先生成 networkd 和 resolved 的 `/run` 配置，并排在
`systemd-networkd.service` 与 `systemd-resolved.service` 之前。resolved 若抢先启动，会保留
未加载全局 DNS 的运行时状态；Core 发现生成的文件内容不变时不会重新加载，即使文件里的服务器
正确也可能无法解析或校时。验证时检查 resolved 的实际 DNS 和重启后的域名解析，不能只回读文件。

## 单核启动顺序

`onekvm-single-core` 机型组（NanoKVM、PicoKVM，见
`meta-onekvm-bsp/conf/machine/include/onekvm-single-core.inc`）从 PID 1 到 Core 启动几乎一直
满载。提前硬件初始化或调整并行顺序不会让 Core 更早启动，只有去掉或推迟 Core 之前的 CPU 工作
才有效。

### 推迟与开机期 idle 权重

| 工作 | 排序 | 开机期 `StartupCPUWeight=idle` |
| --- | --- | --- |
| `systemd-resolved`、`systemd-timesyncd`、`systemd-networkd-persistent-storage` | `After=onekvm-ready.target` | 是 |
| 串口登录 | `After=onekvm-ready.target` | 是 |
| zram；NanoKVM 的 MMF 模块加载和 OLED 模块 | `After=onekvm.service` | 是 |
| NanoKVM 的 GPIO 电源提供者 | `After=onekvm.service` | 否 |
| `onekvm-discovery`、`onekvm-extension-host`、`system-onekvm-extensions.slice` | 原有顺序 | 是 |

排序与权重由 `systemd-single-core-boot.inc` 和各机型的 boot-tuning 配方
（`onekvm-device-nanokvm-boot-tuning`、`onekvm-picokvm-boot-tuning`）安装；NanoKVM 的 MMF
模块单元由 onekvm-video-soph-mmf 组件自带。

- resolved、timesyncd 若只排在 `onekvm.service` 之后，仍会与 Core 处理首个请求争抢 CPU。
  resolved 未启动时，musl 对本地存根的查询立即失败，不会阻塞。
- 网页登录不需要视频。Core 打开视频源前先确认 MMF 模块已加载、LT6911 锁空闲（见
  [onekvm-video-soph-mmf](https://github.com/onekvm/onekvm-video-soph-mmf/blob/main/docs/zh/video-pipeline.md)），
  所以不等模块加载。Core 在后台查找电源提供者，D-Bus 激活会等 Core 启动完成。
- `StartupCPUWeight=idle`（cgroup `cpu.idle`）让这些单元开机期间只用 Core 和首次登录留下的
  空闲 CPU，开机完成后恢复正常权重。常驻服务不能长期处于 idle，否则推流满载时得不到 CPU。
- 不用 `CPUSchedulingPolicy=idle`。任一单元设置 CPU 权重后，systemd 为 `system.slice` 开启
  cpu 控制器，每个服务自成一组；SCHED_IDLE 只在组内让出，组本身仍以权重 100 与 Core 平分 CPU。

### 去掉无用的启动工作

`systemd-single-core-boot.inc` 删除或不启用：

| 类别 | 单元 |
| --- | --- |
| generator | gpt-auto、imds、import、factory-reset、ssh、system-update |
| socket | ask-password、creds、factory-reset、mute-console；NanoKVM preset 另禁用 report-basic、report-cgroup |
| path / mount | 口令代理 path、`sys-fs-fuse-connections.mount`（打开 `/dev/fuse` 时内核仍自动加载 FUSE） |
| sysinit | `systemd-journal-flush`（journal 只在 `/run`）、`dev-mqueue.mount`、`sys-kernel-debug.mount`（无使用者；POSIX 消息队列不依赖该挂载） |

initramfs 已以读写方式挂载 overlay 根，`systemd-remount-fs` 以 `ConditionPathIsReadWrite=!/`
跳过；只读根（如部分 NFS 启动）仍会重挂。fstab generator 即使 fstab 不列根也会拉起它，改
fstab 无效。machined、importd 和 storage provider 保留给容器扩展。

### 防火墙单元

以下规则对所有机型生效：

- onekvm-cli 支持 `--needed` 时，Core 配方为 `onekvm-firewall-modules.service` 和
  `onekvm-firewall.service` 安装 `ExecCondition=+/usr/bin/onekvm-cli request system config apply firewall --prepare --needed`
  （`50-onekvm-firewall-needed.conf`）。防火墙关闭且没有残留 OneKVM 链时开机跳过，试用时再
  启动。旧 CLI 不认识该选项，会在策略启用时误跳过，因此该条件只随支持它的 CLI 安装。`+`
  前缀不为只读检查建立沙箱。防火墙策略见 onekvm-core 仓库的 `docs/firewall.md`。
- `onekvm-firewall-modules.service` 排在 `onekvm-persistence-modules.service` 之后，复用其
  模块索引检查，切槽后首次启动也只运行一次 `depmod`。

## 测量

- 分别记录 `/init` 入口、各模块入口与出口、PID 1 起点、`basic.target` 和 HTTPS listener
  READY。initramfs 用内核原始时间戳，systemd 用服务单调时间戳；早期消息回灌 journal 后的
  接收时间不能代替原始执行时间。
- 首页计时要像浏览器一样：TCP 连上后保持一个请求等待应答。`onekvm.socket` 开机即监听，内核
  在 Core 接受连接前就完成握手；curl 的 `--connect-timeout` 包含 TLS 握手，短超时反复重连
  只会留下 Core 随后要逐个处理的死连接，并把就绪时间误判得更晚。
- 分项测试时保持其他阶段不变，最终比较使用不带调试时间戳的镜像。启动期间的登录、SSH 采集
  和浏览器取流会争抢单核 CPU，应安排在启动任务结束之后。
- 网页 READY、后台任务全部结束和浏览器第一张正确画面需要分别验证。
- 在同一设备、同一根文件系统上交替重启比较。可用 `/etc` 下的 drop-in 或屏蔽单元模拟改动；
  分批测得的结果只比较批内差值。
