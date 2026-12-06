# NanoKVM Pro 硬件 watchdog

[English](../en/nanokvm-pro-watchdog.md) | 简体中文

AX630C 具有独立硬件 watchdog。OneKVM 使用 WDT0，寄存器基址为
`0x04840000`；Linux 驱动为 `drivers/watchdog/axera_wdt.c`，设备树
compatible 为 `axera,ax620e-wdt`。它的寄存器协议与 DesignWare 不同，
不能直接使用 `dw_wdt`。

Pro 的 OE 内核配置内建 `CONFIG_AXERA_WATCHDOG=y`，并启用标准 watchdog
core 和 sysfs 接口。驱动通过时钟框架管理 timer/pclk，通过 reset 框架
解除 WDT 私有复位，不修改启动固件留下的 timer 时钟选择。
支持 32 kHz / 32.768 kHz 慢时钟和 24 MHz 时钟。

## 接管与复位

驱动注册 `/dev/watchdog0`（兼容节点 `/dev/watchdog`），由现有
`onekvm-watchdog.service` 打开并通过标准 ioctl 设置超时、定时喂狗。
默认硬件超时为 60 秒（设备树 `timeout-sec`），用户态正常退出时解除 watchdog。
启动固件已开启 WDT 时（OneKVM U-Boot 以 180 秒启用），驱动接管正在运行的计时器并
改用上述超时，守护进程打开设备前由内核 watchdog core 代为喂狗。
`CONFIG_WATCHDOG_NOWAYOUT` 默认关闭，支持 `WDIOC_SETOPTIONS` 禁用及
magic close；系统正常重启时也会停用计时器。

驱动不安装中断自动喂狗处理函数。用户态无法继续运行或内核无法调度
守护进程时，硬件最终直接复位系统，不依赖软件执行 reboot。
驱动同时提供系统重启的硬件 fallback。

WDT 的 reload 字段是 16 位，每个单位对应 65536 个 timer 时钟周期。
第一次到期锁存中断并重新计数，第二次到期复位；即使屏蔽中断，
仍会执行两轮计数。驱动按两轮总时间计算标准 watchdog timeout，
喂狗时清除锁存中断并重新计数。超时按硬件计数单位向上取整，
向用户态报告可表达的整秒数，避免反复设置时逐次增加超时。
单次硬件 current counter 会在中间重装，无法直接表示完整剩余时间，
因此不提供误导性的 `WDIOC_GETTIMELEFT`。

可只读检查接管状态：

```sh
cat /sys/class/watchdog/watchdog0/identity
cat /sys/class/watchdog/watchdog0/state
cat /sys/class/watchdog/watchdog0/timeout
journalctl -b -u onekvm-watchdog.service
```

`wdctl /dev/watchdog0` 可能因设备已被守护进程独占而无法打开；不要为了
查看信息另启一个喂狗程序。测试停止喂狗会真实重启设备，应先同步数据并
卸载 `/boot`，避免用 FAT 的脏卷标志误判启动分区损坏。

## 开发调试

需要长时间停止 `onekvm.service` 时，先正常停止
`onekvm-watchdog.service`，让其通过标准关闭流程解除硬件计时器。
否则 Core 心跳停止超过 60 秒会触发看门狗恢复，即使这是人工停止服务。
调试完成、Core 恢复运行后重新启动 watchdog 服务，并检查硬件 state 为 active。
不要用 SIGKILL 暂停 watchdog；它会保留已启用的硬件计时器。
