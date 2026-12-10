# NanoC6 Wi-Fi/BLE 共存 R1

**校正后 R1 PASS（virtual-device validation）。** 校正轮及两个对照使用同一
固件 SHA。原生虚拟 AP 在同会话 DHCP ACK 中分配 `10.0.2.15`，router
选项为 `10.0.2.2`。串口租约与 ACK 一致，四次 ICMP 回包来自该网关，pcap
记录两端的双向 ICMP。

原判据借用了 SoftAP 的 `192.168.4.x` 假设。旧轮次保留
`192.168.4.2` 地址判定 FAIL，错误归于夹具判据。旧镜像曾 ping
`192.168.4.1`，该地址由 restricted 虚拟网络的 ICMP 路径应答。改用
DHCP 宣告的原生网关后，夹具从当次 pcap 读取租约和 router。两轮地址均为
合成测试网络。

| 检查 | 来宾和对端记录 |
| --- | --- |
| 同会话交错 | ICMP seq 1 → BLE 连接及 ATT 读取 → ICMP seq 2、3、4 → BLE 断开 |
| BLE | 虚拟中心观察到 connectable ADV，来宾记录 `connection established; status=0`。中心收到 ATT `0b 00`，ATT Error Response 为 0 |
| 无 BLE 对照 | 同镜像保留虚拟 WPA2 AP 和四次 ICMP 回复。BLE 模型与虚拟中心均关闭 |
| 无 Wi‑Fi 对照 | 同镜像完成 Wi‑Fi 重试后启动 BLE，记录广播、连接、ATT 值 `00` 及断开。DHCP 和 ICMP 回包为 0 |
| 启动与清理 | 单路 UART0 各有一次上电启动，未见 assert 或 abort。全部在停止前导出 ZIP，停机以 `purge=0` 保留历史 |

首轮合并控制台混有 UART 与 USB 的镜像输出，启动计数器误记为两次。首轮原始
判定及凭据均保留。复验从证据 ZIP 的 `uart0.log` 读取完整标记，现场动作由
独立的 USB Serial/JTAG 日志触发，同一串口上的顺序用于交错判据。

## CLI MMIO 探针

同固件、ROM 和运行时二进制在独立 CLI 重放，使用
`--log-periph --debug wifi,ble,mmio`，以 app ELF 和 mask ROM ELF 的符号
归属访问 PC。[校正轮逐访问摘要](corrected-probe-summary.json)与[原探针](probe-summary.json)列出共存命名函数的所有 MMIO，
以及目标模块中访问过的偏移和存储兜底。存储字段也包括控制器会消费的配置值。

| 地址或模块 | 实测与模型范围 |
| --- | --- |
| `0x600AF008` LPCON 共存低频时钟 | `coex_hw_timer_freq_set` 写 `0x4` 和 `0x314`。计时换算持续回读 `0x314` |
| `0x600AF018` LPCON 时钟使能 | 清理及配置例程切换 bit 1，读回 `0x1` / `0x3`。`0x600AF024` 的 `RST_COEX` 位在本路径无读写 |
| `0x600AF400–0x600AF4D8` | `coex_hw_clear_reg` 写整个四字节步进区间。定时器例程对 `+0x00/+0x04/+0x08/+0x0C/+0x18/+0x1C/+0x28/+0x2C/+0x38/+0x3C` 读改写。当前为寄存器 RAM，计数、到期及硬件动作未验证 |
| `0x600A4CA8`、`0x600A4DD8`、`0x600AD000` | Wi‑Fi 时片超时例程对前者写 `0xE0000`，PTI 初始化对第二处置 bit 5，时片重算从第三处读到 0。当前分别落在 MAC 存储兜底和通用寄存器 RAM |
| `0x600A0000` MODEM_BB、`0x600A1000` BLE_MAC | 两个模块有 PHY 和调度相关访问。共存命名函数的 PC 未直接访问这两个模块。逐偏移清单见 JSON |
| 中断 | Wi-Fi MAC 源 0 和 BT MAC 源 4 的处理程序都运行。INTMTX 源 5/6/8/9/10 只见启动清零，CPU IRQ 报告无相应投递 |

PHY 的 `rfpll_chgp_cal` 每 20 µs 读取一次模拟 I²C 的 calibration done 位，
最多 100 次。首启打印 `chgp_cal no done!!!` 后继续完成 DHCP、ICMP 与 ATT。
MMIO 读重复最长的 modem 路径为 `phy_check_rx_sat` 连续读
`0x600A708C` 100 次，`rate_to_index` 连续读 `0x600A8060` 35 次。
探针到达 9 秒来宾时限，无共存寄存器轮询阻塞。当前两路协议收发无需新增模型。
共享时隙的后续验证由 [R2](../../project-backlog.md#runtime-02-c6-zigbee802154)
跟踪，优先验证定时器到期、时片/优先级及真实相冲突的收发场景。
物理 RF、共享 airtime、WASM 和其他固件为 NOT RUN。

[构建、三会话与 CLI 命令](../../../tests/firmware/c6_coex/README.md) ·
[会话与 SHA-256 摘要](summary.json)
