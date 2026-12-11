# Cardputer-ADV 原版 UIFlow2 外接 Unit

使用 Cardputer-ADV 官方 UIFlow2 v2.5.5 的应用和冻结驱动。Device Service
的 live-program bootstrap 只替换文件系统中的启动脚本，再经同一来宾的
USB Serial/JTAG REPL 提交探针。固件、ROM、运行时二进制、程序、总线日志、
帧和 ZIP 的 SHA-256 见[逐会话摘要](summary.json)。
[复现命令、官方驱动与夹具](../../../tests/units/cardputer_adv/README.md)

## Virtual-device validation

九个独立会话覆盖四种 Unit 各两组输入和一个空连接器。所有会话通过
实际 I²C0 控制器取证，错地址或缺件用地址探测得到 NACK，设备的
240×135 来宾帧随读值变化。先取证 ZIP，再以 `purge=0` 停止并确认
释放可变 Flash。

| Unit | 初始地址 | 两组来宾结果 |
| --- | --- | --- |
| Joystick2 | `0x63` | `(1234, -2345, True)` / `(0, 2048, False)`，RGB 写入及读回 |
| ENV III | `0x44` / `0x70` | `(27.25, 63.4, 997.0)` / `(19.5, 42.0, 1024.0)`（°C、%RH、hPa） |
| ToF4M | `0x29` | `850` / `2800` mm。改址至 `0x2a` 后读回型号，旧地址 NACK |
| CardKB v1.1 | `0x5f` | 键码 `65` / `122`，FIFO 清空，版本为 1 |

实体硬件、电气和光学特性、浏览器 WASM 来宾、实时 Unit 输入及物理热插拔为 NOT RUN。
每组 Unit 状态由会话创建时的 `initial` 设定。

## 首轮诊断

首轮探针的元组展开在本版 MicroPython 编译失败。改为显式解包后，
错地址 `readfrom(address, 1)` 返回 `OSError(259)`，ESP-IDF 同步读
用该值报告失败。无 Unit 会话五个地址均收到该错误并输出屏幕标记。
首轮宿主校验曾把补齐到 8 MiB 的 artifact SHA 与下载文件 SHA 比较，
已按 `artifact_source_sha256` 核对下载身份。

两个 CardKB 会话在错地址读返回后创建原版驱动，扫描到外接键盘
`0x5f` 时均发生 `StoreProhibited` 和复位。以下操作可重放该顺序，
会话挂载 `cardkb` 并使用 PORT.CUSTOM。

```python
import M5
from machine import I2C, Pin
from unit import CardKBUnit

M5.begin()
bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
try:
    bus.readfrom(0x60, 1)
except OSError as error:
    print(error.args[0])
CardKBUnit(bus, mode=CardKBUnit.CardKB_I2C_MODE)
```

`0x4214edeb` 在 IROM 中的应用段指令为 `s8i a10, a8, 0`：从
I²C0（A11=`0x60013000`）的 RR 取一个字节后写入 A8，而 A8 为异常
地址 `0x00200002`。这是原版 ESP-IDF v5.5.5 `i2c_master` 驱动缺陷，
不是运行时模型缺口，也不属于探针脚本的语法或流程错误：

- 读事务在地址阶段收到 NACK 时 FSM 停止，`i2c_isr_receive_handler()`
  不会运行，软件字段 `contains_read`、`read_buf_pos`、`read_len_static`
  保留到下一笔事务。总线日志显示错误发生在读 NACK 之后、扫描到
  `0x5f` 的那次 ACK 探测完成时。
- `i2c_master_probe()` 只在栈上建立两项 `i2c_ops`（START、STOP）。
  接收 ISR 的 `else` 分支仍按上一笔读的 `read_buf_pos`（2）取
  `ops[2]`/`ops[3]`，越界读栈，再用其中的垃圾 `data` 指针执行
  `i2c_ll_read_rxfifo()` 的一次字节写入，于是 `s8i` 落在
  `0x00200002`。
- 上游已在 `83b6b87669e4caf54dde9f641d64f9afebc563c2`（2026-10-09，
  `fix(i2c_master): clear stale raw interrupts before starting a transaction`）
  修复：每次事务开始清 `contains_read` 并清残留 raw 中断位，提交说明
  明确描述“ISR 以残留读状态处理探测时发生 store access fault”。v5.5.5
  标签不含该修复，`release/v5.5` 分支已含。

因此本项按 stock 固件缺陷保留 FAIL，运行时侧不作模型改动：模拟的
I²C0 只按驱动请求给出 NACK、ACK 与 TRANS_COMPLETE，未伪造接收
字节或完成状态。复验命令改用官方零字节写探测（`writeto(addr, b"")`）
作错地址负控，不再在读 NACK 之后触发该缺陷。带该修复的正式固件
复跑和真机重现为 NOT RUN。

[ESP-IDF v5.5.5 I²C 控制器驱动](https://github.com/espressif/esp-idf/blob/v5.5.5/components/esp_driver_i2c/i2c_master.c) ·
[上游修复](https://github.com/espressif/esp-idf/commit/83b6b87669e4caf54dde9f641d64f9afebc563c2)
