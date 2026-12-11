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

独立复核重建了同一源码 `7ce3034a`。P4 运行时 SHA-256 为
`6291905f33ba922b1f75165825ed1d273b9efcb39304747dbda71937a8c47c8f`。
同一连接于 2.366871 秒和 62.636871 秒读回 `00`，间隔 60.270 秒。
会话 ZIP SHA-256 为
`4184c91a1a8f7b7e0aa4d591d019ea25faf9758fde76bddf3c0c8a5f3e2d3cd1`。
两组各三次错窗的收窗中心偏差和包尾越窗量与首次验收相同。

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

### 剩余收窗缺口

将 `qemu.stderr` 的六个收窗与 `runtime/controller-report.json` 中实际收到的
ATT Find By Type Value 请求对齐，按 30,000 µs 连接间隔和 CSA #1 跳频还原
发包起点。两组收窗的中心均比发包起点晚 83.5 µs，每轮窗宽增加 34 µs。
LE 1M 的 29 字节链路层 PDU 加 8 字节空口开销用时 296 µs。
每组前三次尝试的起点在窗内，包尾比窗尾晚 45、28、11 µs。
虚拟中央设备的整包入窗判定拒绝这些尝试，第四个窗口容纳完整请求。
这个行为仍是空口模型缺口，观测到的六次错过未出现逐轮累积的 MAC 锚点偏移。
[虚拟空口接收判定](https://github.com/m5agent/esp32sim/blob/7ce3034a48c4a5b9237101fe6269338cbd218398/esp32c6/src/ble_air.rs#L236-L267)

## 复现与边界

按 [Tab5 运行时部署](../../deployment.md) 安装固定的 2.12.6 镜像。
使用 [P4 NimBLE 夹具](../../../tests/firmware/tab5_hosted_ble/README.md)
的 `--hold-seconds 60`。复核会话 ZIP 内的运行时及从机身份。
NanoC6 [共存夹具](../../../tests/firmware/c6_coex/README.md) 同时观察到
WPA2、DHCP、4/4 ICMP 应答和来自来宾的 ATT Read Response。

C6 专用 ESP-IDF light/deep sleep 夹具、98TAB5 HID 配对及输入、
M5TabOS 和 UIFlow2 BLE、浏览器 Tab5 Hosted BLE、物理硬件和 RF 为
NOT RUN。历史基线与重建镜像的结果见 [原验收](README.md)。
