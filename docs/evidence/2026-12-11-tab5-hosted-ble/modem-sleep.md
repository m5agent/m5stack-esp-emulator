# Tab5 ESP-Hosted 2.12.6 官方从机的 BLE modem sleep

**PASS，virtual-device validation。** 独立原生 Device Service 执行同一
P4 NimBLE 探针和官方 M5Burner 从机。P4 通过 ESP-Hosted SDIO 启动 C6
控制器，虚拟中央设备连接并按 UUID 发起两次 ATT 读。

| 运行 | 总收窗错过数 | 结果 |
| --- | ---: | --- |
| 基线 `8ddc8860`，在会话资产锁中显式选用官方 2.12.6 | 67 | 30,000 µs 连接间隔内，连续错过窗口的起点每轮提前约 0.34 ms，未取得 GATT 值。 |
| 候选 `7ce3034a`，默认 BLE 选用官方 2.12.6 | 6 | 同一连接于 2.366871 秒和 62.666871 秒读取 `00`，间隔 60.300 秒。P4 串口记录一次连接成功、两次特征读取回调。 |

候选会话及证据 ZIP 都报告 `image_origin=m5stack-official`、
`ble_modem_sleep=true`，从机 Flash SHA-256 为
`38669a215f8b290ec53bbbaeda154a77c8ab276c5deeb6beb85248e95986d554`。
停止前取得 ZIP，停止后所有租约已释放。
[两版镜像、运行时、ZIP 的 SHA-256 及清理回执](modem-sleep-summary.json)

## 时序

C6 ECO1 使用主 XTAL 路径的 500 kHz 源除以 5。来宾写入
`MODEM_LPCON_LP_TIMER_CONF_REG=0x44`，BLE RTC 为 100 kHz。
TIMG0 测量的是系统 RC_SLOW，1024 周期返回 273066 个 XTAL 周期。
按 ESP-IDF 标称 136 kHz 换算为约 301176 个。BLE RTC 使用另一时钟源。

每轮休眠前，控制器记录下一个 RTC tick 并使能 MODEM ETM MAC 捕获。
基线在休眠回调返回后读出仍在运行的 MAC 计数。与 RTC 边沿相比，
27.00–29.00 ms 和 55.36–65.39 ms 两组休眠的 MAC 锚点提前量中位数均为
328 µs。基线模型的 RTC 到期比较至来宾清除中断为 0.8 µs。
首个连接事件的到期比较至恢复 MAC 时间为 120 µs。候选通过 ETM 在边沿执行
捕获与恢复。此测量使用虚拟时间。
[ESP-IDF 时钟选择](https://github.com/espressif/esp-idf/blob/b774170ff46c393eeb5e495ea37936038d3f4f4f/components/bt/controller/esp32c6/bt.c#L650)
· [ESP32-C6 TRM](https://documentation.espressif.com/esp32-c6_technical_reference_manual_en.pdf#page=425)

## 复现与边界

按 [Tab5 运行时部署](../../deployment.md) 安装固定的 2.12.6 镜像。
使用 [P4 NimBLE 夹具](../../../tests/firmware/tab5_hosted_ble/README.md)
的 `--hold-seconds 60`。复核会话 ZIP 内的运行时及从机身份。
NanoC6 [共存夹具](../../../tests/firmware/c6_coex/README.md) 同时观察到
WPA2、DHCP、4/4 ICMP 应答和来自来宾的 ATT Read Response。

C6 专用 ESP-IDF light/deep sleep 夹具、98TAB5 HID 配对及输入、
M5TabOS 和 UIFlow2 BLE、浏览器 Tab5 Hosted BLE、物理硬件和 RF 为
NOT RUN。历史基线与重建镜像的结果见 [原验收](README.md)。
