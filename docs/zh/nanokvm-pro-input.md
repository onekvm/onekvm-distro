# NanoKVM Pro 本地输入

[English](../en/nanokvm-pro-input.md) | 简体中文

NanoKVM Pro Desk 版带 JD9853 LCD、CST8xxT 系列触摸与旋钮；PCIe 版只有 OLED，
不继承 Desk 版的 LCD、触摸和旋钮节点。内核中 PCIe 设备树仍沿用历史文件名
`ax630c-nanokvm-pro-atx.dts`，不能将它部署到 Desk。OneKVM 不支持 Pro 的
PCIe 版，构建不再编译这份设备树。SG200x 的 NanoKVM PCIe 不是 Pro 的 PCIe 版。

Desk 触摸接线沿用厂商板级设备树：

| 功能 | 配置 |
| --- | --- |
| I²C | I2C7，`0x04857000`，400 kHz，地址 `0x15` |
| SCL / SDA | VI_D8 / VI_D9 |
| 中断 | GPIO2_A15（CDTX_L2P），下降沿 |
| 复位 | GPIO2_A14（CDTX_L2N），低有效 |
| 物理坐标范围 | X 0–171，Y 0–319 |

厂商 CST8xxT 固件声明目标类型 `0xb6`（CST816D）；设备树使用
`hynitron,cst816d`，复用主线 `hynitron-cst816x` 驱动，不移植厂商固件升级
逻辑，也不刷新触摸固件。驱动按标准 `touchscreen-size-x/y` 解析坐标范围，
报告 `ABS_X`、`ABS_Y`、`BTN_TOUCH` 和 `INPUT_PROP_DIRECT`。没有配置
`linux,keycodes` 时不报告硬件手势按键，由屏幕应用处理滑动。

Pro defconfig 和裁剪配置均启用 `INPUT_TOUCHSCREEN` 与
`TOUCHSCREEN_HYNITRON_CST816X`。I2C7 节点需要配套时钟门与复位；SoC 层默认
禁用，只有 Desk 启用。I2C0 / I2C7 使用固定 alias，避免新增触摸总线改变
HDMI 接收器的 I²C 总线编号。

CDTX 引脚还有一层 D-PHY TX 控制：只修改 pad 的 function 位不足以启用 GPIO。
沿用厂商 SDK 的顺序，先通过 DISPC reset 控制器置位 D-PHY TX reset
（`0x046000b8` bit 6），再关闭 `0x023f110c` 的 MIPI enable，最后选择 pad
功能。pinctrl 使用 `axera,dphytx-syscon` 和名为 `dphytx` 的 reset 引用，
只在 CDTX pad 选择非原生功能时执行；不改变其他引脚或启动器。

屏幕服务启动时枚举 ABS evdev 设备，同时保留旋钮。Desk 的 framebuffer
物理尺寸为 172×320，旋转 270° 后逻辑尺寸为 320×172；不要在内核再叠加同一
旋转。`org.onekvm.ScreenDisplay.Get("controls")` 应返回 `touch` 和 `rotary`。

验收需分开记录驱动绑定、evdev 注入的软件导航测试，以及真实手指触摸的中断与
坐标事件。只有创建 evdev 或注入通过，不能证明触摸硬件通信已经通过。
内核和匹配模块只通过 Make 入口在 OE 中构建；更换 Image 时同时重建无线模块，SD 重启
遵循 [SD 启动流程](nanokvm-pro-sd.md#启动方式)，不修改或保存 U-Boot 环境。
