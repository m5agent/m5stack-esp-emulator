# Cardputer-ADV 原版 UIFlow2 外接 Unit

使用 Cardputer-ADV 官方 UIFlow2 v2.5.5 的应用和冻结驱动。Device Service
的 live-program bootstrap 只替换文件系统中的启动脚本，再经同一来宾的
USB Serial/JTAG REPL 提交探针。固件、ROM、运行时二进制、程序、总线日志、
帧和 ZIP 的 SHA-256 见[逐会话摘要](summary.json)。
[复现命令、官方驱动与夹具](../../../tests/units/cardputer_adv/README.md)

## Virtual-device validation

九个独立会话覆盖四种 Unit 各两组输入和一个空连接器，第十个会话在同一
运行时上重放首轮 CardKB 的错地址读序列。所有会话通过实际 I²C0 控制器
取证，错地址或缺件用地址探测得到 NACK，设备的 240×135 来宾帧随读值变化。
先取证 ZIP，再以 `purge=0` 停止并确认释放可变 Flash。

| Unit | 初始地址 | 两组来宾结果 |
| --- | --- | --- |
| Joystick2 | `0x63` | `(1234, -2345, True)` / `(0, 2048, False)`，RGB 写入及读回 |
| ENV III | `0x44` / `0x70` | `(27.25, 63.4, 997.0)` / `(19.5, 42.0, 1024.0)`（°C、%RH、hPa） |
| ToF4M | `0x29` | `850` / `2800` mm。改址至 `0x2a` 后读回型号，旧地址 NACK |
| CardKB v1.1 | `0x5f` | 键码 `65` / `122`，FIFO 清空，版本为 1 |

实体硬件、电气和光学特性、浏览器 WASM 来宾、实时 Unit 输入及物理热插拔为 NOT RUN。
每组 Unit 状态由会话创建时的 `initial` 设定。

同一运行时上另跑了两项与本端口无关的回归：默认 UIFlow2 固件在
`M5_ESP32SIM_UIFLOW_CLOUD=1` 下取得 `cloud_egress.state=granted`
（`uiflow2.m5stack.com` 的 TCP 1883/80 授权），会话 `purge=0` 停止并
释放 Flash；Core P4X Port A 的 Joystick2 空挂返回
`COREP4X_PORT_A_NO_ACK status=2`，附挂返回
`x=1234 y=-2345 button=0`。

## 首轮诊断与模型修正

首轮探针的元组展开在本版 MicroPython 编译失败。改为显式解包后，
错地址 `readfrom(address, 1)` 返回 `OSError(259)`，ESP-IDF 同步读
用该值报告失败。无 Unit 会话五个地址均收到该错误并输出屏幕标记。
首轮宿主校验曾把补齐到 8 MiB 的 artifact SHA 与下载文件 SHA 比较，
已按 `artifact_source_sha256` 核对下载身份。

首轮两个 CardKB 会话在错地址读之后运行原版驱动，发生
`StoreProhibited` 并复位（PC `0x4214edeb`，EXCVADDR `0x00200002`）。
该失败有两层原因：

- 原版 ESP-IDF v5.5.5 `i2c_master` 在读 NACK 后保留 `contains_read`、
  `read_buf_pos` 和 `read_len_static`，而 `i2c_master_probe()` 只在栈上
  建立两项 `i2c_ops`；接收 ISR 的 `else` 分支按下标 2 越界取到垃圾
  `data` 指针并写入一个 FIFO 字节。上游 `83b6b876`（2026-10-09）在
  启用事务中断前清除残留 raw 中断和读状态，v5.5.5 标签不含该修复。
- 模型在地址 NACK 时中止命令队列，只置 `NACK_INT`，没有按 ESP32-S3
  TRM §27.4.9（`ack_check_en`）生成控制器自发的 STOP，因而没有该
  STOP 的 `TRANS_COMPLETE`。TRM 原文为“产生 I2C_NACK_INT 中断和一次
  STOP”，§27.6 规定 `TRANS_COMPLETE` 在检测到 STOP 时置位。缺少这个
  完成事件时，残留读状态只能留到下一次探测，才出现越界写。

2026-12-11 按 TRM 修正模型（fork `1f556777`）：NACK 之后按
`SCL_STOP_SETUP`/`SCL_STOP_HOLD` 时延完成该 STOP，期间 `BUS_BUSY`
保持，完成时释放已寻址设备并置 `TRANS_COMPLETE`；错误之后的数据命令
不再执行。`esp-periph` 单测覆盖 NACK 与完成位的时序分离，CLI 回归
改为期望 `NACK | TRANS_COMPLETE`。

同一原版固件在新运行时重放“错地址读 → 官方 CardKBUnit 扫描”：
`readfrom(0x60, 1)` 返回 `OSError(259)` 后驱动正常建立，读到键码 65、
版本 1，无 panic、无复位，会话以 `purge=0` 停止并释放 Flash。因此首轮
FAIL 由**已关闭的模型缺口**诱发，不能作为原版固件在该路径必然失败的
证据；上游 v5.5.5 的残留读状态缺陷与“迟到的 `TRANS_COMPLETE` 落在
禁用中断之后”的跨核竞态仍由上游提交记录，真机重现为 NOT RUN。

```python
bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
try:
    bus.readfrom(0x60, 1)  # OSError(259) on this image
except OSError as error:
    print(error.args[0])
CardKBUnit(bus, mode=CardKBUnit.CardKB_I2C_MODE)
```

[ESP32-S3 TRM §27.4.9](https://documentation.espressif.com/esp32-s3_technical_reference_manual_en.pdf#page=994) ·
[§27.6](https://documentation.espressif.com/esp32-s3_technical_reference_manual_en.pdf#page=1015) ·
[ESP-IDF v5.5.5 I²C 驱动](https://github.com/espressif/esp-idf/blob/v5.5.5/components/esp_driver_i2c/i2c_master.c) ·
[上游修复](https://github.com/espressif/esp-idf/commit/83b6b87669e4caf54dde9f641d64f9afebc563c2)
