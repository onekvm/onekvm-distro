# NanoKVM Pro 板载无线模块

[English](../en/nanokvm-pro-wireless.md) | 简体中文

NanoKVM Pro 存在不同的板载 SDIO 无线模块，不能只按机型假定芯片型号：

| 模块 | SDIO 功能 ID | 驱动追加的固件子目录 |
| --- | --- | --- |
| AIC8800D80 | `c8a1:0082`、`c8a1:0182` | `aic8800D80/` |
| AIC8801 | `5449:0145`（WLAN）、`544a:0146`（第二功能） | `aic8800/` |
| AIC8800DC / DW | `c8a1:c08d` | `aic8800DC/` |
| AIC8800D80N / LN / WN、D40N / LN / WN | `c8a1:9081` 至 `c8a1:9086` | `aic8800D80N/` |
| AIC8800D80X2 | `c8a1:2082` | `aic8800D80X2/` |

Wi-Fi 和蓝牙都由同一模块提供。AX630C
设备树启用 `mmc1` 的 4 位、3.3 V SDIO；内核启用 cfg80211 和蓝牙核心；
`onekvm-device-nanokvm-pro-wireless-modules` 从
[onekvm/aic8800](https://github.com/onekvm/aic8800)（[radxa-pkg/aic8800](https://github.com/radxa-pkg/aic8800)
的 fork）的 `src/SDIO` 编出 `aic8800_bsp`、`aic8800_fdrv` 和自动加载配置。
Radxa 默认关掉 SDIO 蓝牙，Pro 的构建打开 `CONFIG_SDIO_BT`。固件仍由独立
IPK 安装到 `/usr/lib/firmware/aic8800`。Pro 镜像还包含 `iw`、`wpa-supplicant`、
`bluez5`。机型检测脚本按上述 WLAN SDIO ID 报告 Wi-Fi 存在。AIC8801 支持
2.4 GHz 和 5 GHz；频段能力应读取驱动，不能仅按芯片名推断。

固件 IPK 依赖 `wireless-regdb-static`，安装签名的 `regulatory.db`。Pro 的
cfg80211 编进内核，在挂载根文件系统前读取一次数据库，失败后不再重读，
所以 Pro 的 initramfs 也带这个包；Go 的 cfg80211 是模块，从根文件系统读取。

蓝牙当前仅用于首次初始化前的 BLE 配网。Pro 的 BlueZ 配置使用
`AutoEnable=false`，避免每次开机自动开启控制器；Core 只在尚未初始化时
开启蓝牙并注册配网服务。初始化配置成功保存后，Core 通过配置变更通知
关闭控制器、配对和可发现状态，并注销 GATT、广播与配对代理。
之后每次启动都从持久配置判断初始化状态，保持蓝牙关闭；其他蓝牙功能
留待后续版本启用。此流程不卸载 AIC8800 驱动，不影响同一模块的 Wi-Fi。

SDIO 节点必须配置 Cadence PHY 输入延迟，包括初始化读取 CIS 时使用的
legacy 模式。Pro 沿用原厂时序：`sd-highspeed=4`、`legacy=3`、
`sd-uhs-sdr12=3`、`sd-uhs-sdr25=2`、`sd-uhs-sdr50=1`、
`sd-uhs-ddr50=1`（属性均加 `cdns,phy-input-delay-` 前缀），以及
`cdns,phy-dll-delay-sdclk=0`。SD 卡和 eMMC 控制器的时序不能代替 SDIO 配置。

这 7 项已覆盖当前 Cadence 驱动的 SD/SDIO 延迟配置；其余 4 项是 MMC 高速／DDR
输入延迟和 HS200／HS400 时钟／strobe 延迟，属于 eMMC，不应为凑齐字段复制到 SDIO。
SDR104 使用运行时 tuning，驱动没有独立的 `cdns,phy-input-delay-sd-uhs-sdr104` 属性。
Pro 的 SD 卡节点同样具备 7 项，eMMC 节点具备驱动支持的全部 11 项。
原厂 eMMC FDT 额外包含 `cdns,phy-input-delay-mmc-legacy`，但原厂和当前驱动
均未将其放入 PHY 参数解析表；不能把这个未生效属性当成已配置的时序。

### 固件来源

Pro 和 Go 构建时自动下载固定版本的无线驱动和固件。驱动与固件取
`onekvm/aic8800` `devtool` 分支的同一提交
`309e3c5a29a7620c1256743fb335fff98e0f8de0`，从 `src/SDIO/driver_fw/fw`
安装上述全部 5 个芯片目录中的 `.bin`／`.txt`，不混入 USB／PCIe 固件或归档文件。
目录内上游文件数依次为 AIC8801 13、DC/DW 23、D80 15、D80N 14、D80X2 8。
其中 8 个 D80 板级二进制从 OneKVM 的固件 fork 下载，沿用 Sipeed 固定的提交，
与板上验证过的原厂版本逐字节一致。D80 的 11 个板级文件同时安装到芯片子目录
和平铺路径。[`onekvm/aic8800-sdio-firmware`](https://github.com/onekvm/aic8800-sdio-firmware/tree/c56f910044cc854d6c553bcb9a644f3bca5a4c38/aic8800_and_aic8800D80)
缺少对应子目录时，模块能枚举 SDIO 功能，但 D80 会在加载
`fw_patch_table_8800d80_u02.bin`、AIC8801 会在加载 `fw_patch_table_u03.bin`
时失败，无法创建 `wlan0`／`hci0`。

### 固件再分发

Pro 和 Go 的固件 IPK 安装同一套文件，共 84 个安装路径，按内容去重为 69 份。
只有 1 份确认了许可证，其余 68 份的许可证未知，即未核实再分发授权：

| 文件 | 来源 | 许可证 |
| --- | --- | --- |
| `fw_adid_8800d80_u02.bin` | 本仓库，与 `linux-firmware` 中的同名文件字节一致 | `LICENSE.aic` |
| 8 个 D80 板级二进制：`fmacfw_8800d80_u02.bin`、`fmacfw_8800d80_h_u02.bin`、`fmacfwbt_8800d80_u02.bin`、`fmacfwbt_8800d80_h_u02.bin`、`fw_patch_8800d80_u02.bin`、`fw_patch_8800d80_u02_ext0.bin`、`fw_patch_table_8800d80_u02.bin`、`lmacfw_rf_8800d80_u02.bin` | `onekvm/aic8800-sdio-firmware`，固定提交未附许可证 | 未知 |
| 其余 60 份 `.bin`／`.txt` | `onekvm/aic8800` 的 `src/SDIO/driver_fw/fw` | 未知。Radxa 的 `debian/copyright` 把 `src/*` 标为 GPL-2，但原厂未声明 |

`linux-firmware` 的 [WHENCE](https://gitlab.com/kernel-firmware/linux-firmware/-/blob/139d861f488ee40fdcdf812927dca8463fdee5af/WHENCE)
列出了适用 [LICENSE.aic](https://gitlab.com/kernel-firmware/linux-firmware/-/blob/139d861f488ee40fdcdf812927dca8463fdee5af/LICENSES/LICENSE.aic)
的 AIC 文件。该许可允许将所覆盖的固件原样发布或打包，须保留版权声明和许可证。
源码和固件 IPK 随 `fw_adid_8800d80_u02.bin` 附带 `LICENSE.aic` 与
`LICENSE.aic.SHA256SUMS`，并在打包时核对校验和。配方的 `LICENSE` 保持 `CLOSED`，
不为其余文件声明开源许可。

公开发布含许可证未知文件的 IPK 或镜像前，需取得原厂或其授权方的再分发许可。
替换为已授权的上游版本时，需重新验证目标板的 Wi-Fi 和蓝牙。

### 上游驱动的适用范围

`linux-firmware` 的
[AIC8800D80 U02 固件](https://gitlab.com/kernel-firmware/linux-firmware/-/commit/8d279b943f1f55a9be0dfbe8df7329e4a233791f)
包括 Wi-Fi 固件 `fmacfw_8800d80_u02.bin` 和供独立蓝牙驱动使用的三个文件。
[上游 Wi-Fi 驱动 v5](https://lore.kernel.org/linux-wireless/179481380237.4.13158213034346823800@bedmex.com/)
在固件加载前拒绝 D80 H 修订；使用 `fmacfwbt_8800d80_h_u02.bin` 的 Pro 或 Go
因此需要支持 H 修订的驱动和配套固件。
[上游蓝牙驱动 v5](https://lore.kernel.org/linux-bluetooth/cover.1790235697.git.yanli.yang@bedmex.com/)
经 SDIO 下载固件，经 UART 传输 HCI；迁移前需确认目标板的 UART 接线。
当前驱动经 SDIO 传输 HCI。

### 芯片修订与调试

目录打包完整不代表所有芯片修订均已支持或实测：固定上游未提供 DC／D80 U01 的
完整旧固件；D80X2 在 `CONFIG_SDIO_BT=y` 分支引用
`fmacfwbt_8800d80_h_u02.bin`，其自己的固件目录没有该文件。不能用其他总线或
其他芯片的固件改名掩盖这些缺口。这些分支需要匹配的厂商固件／驱动和对应实机验收。

Pro 的 SDIO 当前采用 4 位、3.3 V、`max-frequency=50000000`、`no-1-8-v`。
AIC8801／DC／DW 的驱动目标时钟也是 50 MHz；D80 系列虽定义了 150 MHz 宏，
其 SDIO v3 初始化中的强制时钟代码位于 `#if 0` 内，不能据此断言实机会运行 150 MHz。
应以 `/sys/kernel/debug/mmc1/ios` 的 actual clock 为准。
50 MHz × 4 位的总线原始速率为 200 Mbit/s（25 MB/s），还未扣除协议开销。
这是当前配置的上限，驱动常量不能单独证明芯片的电气最高频率；
启用更高频率或 1.8 V UHS 模式需要确认芯片规格、板级供电与时序并重新验收。

AIC8801 的当前驱动默认关闭 `use_80`，并将 HE MCS 上限设为 9，链路最高为 40 MHz、
单流、HE MCS9（229.4 Mbit/s）。D80 分支会启用 80 MHz 和更高的 MCS。
`iw phy` 的静态能力位、驱动目标时钟和关联速率都不能代替实际吞吐测试；
也不能只因两台设备都叫 Pro 就使用相同的空口或 SDIO 速率上限。

排查时依次检查 SDIO 枚举、固件加载、机型识别和网络配置：

| 现象 | 检查位置 |
| --- | --- |
| `mmc1: error -84 whilst initialising SDIO card`，没有 SDIO function | SDIO PHY 时序、管脚和 MMC 错误计数；AIC 的后续 `power on fail` 也可能只是等待枚举超时 |
| SDIO ID 存在，但没有 `wlan0`／`hci0` | AIC 驱动日志及芯片对应的固件目录 |
| `wlan0` 存在，但 Core 报告不可用 | 机型检测脚本的 ID 匹配与 `/usr/share/onekvm/machine.json` 的 `detected.wifi` |
| 可扫描、关联但没有地址 | 保存的网络配置、wpa_supplicant、networkd 和 DHCP；关联成功不能代替地址与连通性验证 |

SDIO 初始化错误与 userdata 文件系统创建失败属于不同控制器和阶段；没有启动日志证据时不能归为同一故障。

无线模块（`onekvm-device-nanokvm-pro-wireless-modules`）须与内核 release 匹配；更换内核后
要在同一次构建中重新打包并安装。SD 启动见 [Pro SD 系统镜像](nanokvm-pro-sd.md)。

主机侧 `AICWFDBG` 默认只打错误。需要更多日志时写模块参数，立即生效，
重启后回到默认。`aic8800_fdrv` 用 `aicwf_dbg_level`，`aic8800_bsp` 用
`aicwf_dbg_level_bsp`。位值是 `1` 错误、`2` 信息、`4` 跟踪、`8` 调试。
蓝牙 BlueZ 路径的每包发送、工作队列和接收日志同样使用 `aicwf_dbg_level`
的跟踪位 `4`，默认不输出；临时设为 `5` 可同时保留错误和跟踪，完成后
恢复 `1`。蓝牙生命周期日志使用信息级别，警告和错误保留且限流，避免
串口和 journal 被重复消息占满。

```sh
echo 3 > /sys/module/aic8800_fdrv/parameters/aicwf_dbg_level
```
