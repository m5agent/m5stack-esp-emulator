# NanoC6 COEX R2 固定负载

**RUNTIME-02 R2 保持 OPEN。** Virtual-device validation。使用 NanoC6、
ESP-IDF v5.5.5 和原生 esp32sim。固定负载由来宾 Wi-Fi/NimBLE、受限 AP
内部的 DNS/UDP 对端及 30 ms 连接间隔的虚拟中心共同产生。

## COEX 定时器

对原 R1 镜像、mask ROM 和 v5.5.5 的 `libcoexist.a` 核对符号及读写。
`coex_core_request` 进入 ROM 的 `coex_hw_timer_set` 和
`coex_hw_timer_enable`。组 0 的两个低 24 位装载由库换算。定时器探针
沿用 R1 的组和选择值，使用 SDK 的 `coex_module_enable()` 持有时钟，
并通过原 ROM API 装载、启用和取消。同一探针在两个预期到期时间之间及
两者之后取样。

| 来宾装载参数 | `0x600AF400` | `0x600AF404` | `+08/+0C` | 观察 |
| --- | --- | --- | --- | --- |
| 5,120 µs | `0x15001000`（4,096 ticks） | 0 | 1/0 | 越过到期时间，读回保持 |
| 20,480 µs | `0x15004000`（16,384 ticks） | 0 | 1/0 | 越过到期时间，读回保持 |
| 20,480 µs 后在 1 ms 取消 | `0x15004000` | 0 | 0/1 | ROM 禁用写入可读回 |

取样时 `0x600AF018=0x3`。
三次从使能写入到禁用写入分别经过 29,158、28,999 和 1,001 µs。未取消样本也没有可观察的到期动作，
因此无法用本轮证明时间随装载移动或取消抑制该动作。来宾对
`INTMTX_CORE0_COEX_INTR_MAP_REG` 仅有启动清零。源 8 的 pending、投递
及应答是 NOT RUN。源 0、4、7 的既有验证见 [RUNTIME-11](../../runtime-model-gap-register.md#runtime-11c6-ble-基带phy中断与链路层-ccm415)。

### 时片回调与硬件请求的调用链

对固定 SHA 的 `libcoexist.a` 使用 `riscv32-esp-elf-objdump -dr`，对来宾
和 mask ROM ELF 使用 `-d`。库和 ROM 的 `coex_core_request` 调用
`coex_hw_timer_set`、`coex_hw_timer_enable` 后返回，`coex_core_release`
调用 `coex_hw_timer_disable`。组内 `+0x08/+0x0c` 的 bit 0 是这些函数的
读改写控制位。分时负载在初始化后对定时器组的读取均来自这三个 ROM
函数的读改写。该执行路径未轮询到期状态位，对应 COEX 源 8 的映射也始终为 0。

`coex_schm_init` 经适配器注册 `coex_schm_timeout_process`，
该回调调用 `coex_schm_change_phase`。Wi-Fi 另将
`pm_coex_slice_wifi_timeout` 注册到 `g_pm+0xf0` 的 `ets_timer`
（ELF `0x420b51dc–0x420b51ea`）。它提交软件事件 4，由
`pp_timer_coex_slice` 调用 `pm_coex_slice_timeout_process`。回调根据
`g_pm` 状态和活动标志处理 Wi-Fi 省电状态，包括清除时片活动字节
并按分支调整省电/唤醒定时器。ESP-IDF 的该适配器使用
`ets_timer_setfn` / `ets_timer_arm_us`，底层 ESP Timer 使用 SYSTIMER
TARGET2。该 IRQ 服务软件定时器。现有证据未找到路由给此回调的 COEX 到期中断。

分时组在 4,000,849 µs 启用组 0，装载低 24 位为 40,960 ticks，
按同一时钟配置约在 4,052,049 µs 到期。TX 间隙从 4,045,839 µs
开始。追踪记录软件定时器在约 4,000,800 µs 装载 46,200 µs，
回调在约 4,047,100 µs 执行，随后在 4,052,144 µs
经 ROM 禁用组 0。这个顺序支持独立的软件时片回调，无法确定硬件
请求的实际到期动作或其对仲裁的影响。
[C6 COEX 适配器](https://github.com/espressif/esp-idf/blob/b774170ff46c393eeb5e495ea37936038d3f4f4f/components/esp_coex/esp32c6/esp_coex_adapter.c) ·
[SYSTIMER 实现](https://github.com/espressif/esp-idf/blob/b774170ff46c393eeb5e495ea37936038d3f4f4f/components/esp_timer/src/esp_timer_impl_systimer.c)。

## 时间轴与模型范围

Wi-Fi TX 描述符的完成时间和对应 Ethernet pcap TX 时间共用来宾时钟。
Wi-Fi RX 日志记录 DMA 交付时间，来宾 UDP 套接字实际接收 DNS 事务回复。
BLE PDU 时间戳和 LE 1M 帧长可形成实际模型占用区间。Wi-Fi MAC 当前同步
完成 TX 并按已有节奏交付 RX，因此 Wi-Fi 时长与比例、grant/release 边沿、
拒绝或推迟次数和时长均缺可测模型。函数入口只证明驱动执行到该调用。
`0x600A4CA8`、`0x600A4DD8` 与 `0x600AD000` 的读写写入同一追踪。

下一步用同 SDK/ROM 的装载与提前取消探针获取独立参考，以已确认的
COEX Debug GPIO 事件或厂商定义的状态信号实测到期与 grant/release，
再与 Wi-Fi 和 BLE 控制器的收发起止时间对齐。先建立有因果证据的计时器
合同，再据此重放请求、冲突、让步及恢复。

[固定阈值、构建及复现](../../../tests/firmware/c6_coex/r2/README.md)

## 固定负载量测

- 来宾镜像 SHA-256 `ecb06663f0e24b9cee8b139a579207ad253bd54ae87f042412c112d664f6e868`
- 来宾 ELF SHA-256 `bacb997bc982bf27e7b6268b3694d733abeb1572e5187e4aa6c4917bbc708ebf`
- 运行时 `e456a479400dc5b8441513c2310e389381655cc8`，服务构建的 CLI 二进制 SHA-256 `b4a9f0060969242f80a37879dc6d6585a6bb18311c919d34057d170902948142`
- C6 mask ROM SHA-256 `788e1d38724aeb8fd974fa10c4a7b089c02627d35342ce84b9e0b12b239f3551`
- ESP-IDF `b774170ff46c393eeb5e495ea37936038d3f4f4f`，`libcoexist.a` SHA-256 `e194a500726fdb14307d03a6bc9d77e6b1cc1682e2e304c7c445bd7d3c5a0c40`

| 负载 | UDP 来宾提交/回包 | UDP 净载荷出/入 B/s | UDP 来宾 RTT 中位/p95 µs | ATT 读/通知 | ATT 中位/p95 µs | BLE PDU 时长/比例 | 落入 BLE PDU 的 Wi-Fi UDP TX 点 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 双路 | 600/598 | 5382/8571 | 10253.5/51216 | 20/20 · 50 | 30230/30230 | 22480 µs · 0.749% | 0 |
| UDP 改相 | 600/598 | 5382/8571 | 10254/51216 | 20/20 · 50 | 30230/30230 | 22480 µs · 0.749% | 0 |
| 重叠相位 | 600/598 | 5382/8571 | 10255/51216 | 20/20 · 50 | 30230/30230 | 22480 µs · 0.749% | 33 |
| Wi-Fi 单路 | 600/600 | 5400/8600 | 260/264 | — | — | — | 0 |
| BLE 单路 | — | — | — | 20/20 · 50 | 30230/30230 | 22480 µs · 0.749% | 0 |
| 分时 | 600/598 | 5382/8571 | 10255/51217 | 20/20 · 50 | 30230/30230 | 22480 µs · 0.749% | 0 |

UDP 净载荷以三秒的发送窗口计。ATT 单字节读值和四字节通知的吞吐量、
丢失、以太网 pcap RTT、来宾 RTT 分布及 Wi-Fi RX 时间戳另见
[机器可读摘要](summary.json)。BLE 列为三秒窗口内观察到的 PDU，订阅至断开
的通知交付/入队计数在双路、UDP 改相和 BLE 单路均为 53/53，在重叠相位和分时均为 53/54。

名义 2.5 ms 的 UDP 改相在该来宾中多表现为约 2 ms 的 TX 平移。在保持
UDP 调度的情况下，改用稍后的广播建立 BLE 连接，得到 33 个 UDP TX DMA
点及 33 个 RX DMA 点落入 BLE PDU 区间，两次重放一致。首次重放的 33 个
RX DMA 点包含 32 个 DNS 回包与一个 beacon。首例的 UDP pcap
与 TX DMA 同为 `4007839` µs，落在 BLE PDU 的 `[4007810, 4007890)` µs。
分时对照的 UDP 数据没有此类交叠。完整仲裁验收还需要可测的 Wi-Fi
占用窗口及 grant/release 边沿。
双路及分时负载的尾部两个 UDP 事务（从零起算的序号 598、599）未到达
TX DMA 或 Ethernet pcap。预设要求 600 个请求均经过 TX DMA，因此该项
为 FAIL。已捕获的 598 个请求均取得回复。

独立复核在没有中央连接或扫描的条件下，分别运行基线
`34b906aac13746f58440e2ad27d3a2b67a12da5c` 和候选
`64da7b96b7391d624fbf8e124cf9115179173104`。候选关闭和开启 COEX/DMA
追踪各运行一次。三轮串口和 Ethernet pcap 的 SHA-256 一致，均缺同样
两个尾部事务，来宾 RTT 中位数和 p95 为 10,255 / 51,217 µs。
分时对照中，4.0471 s 进入来宾 `pm_coex_slice_timeout_process`，
该段的 `ppTxPkt` 走软件排队分支。第一个 TX 间隙为 60,058 µs，
随后来宾集中提交积压帧。实际硬件在同一负载下的时序仍待对照。
[缺口登记](../../runtime-model-gap-register.md#runtime-02c6-zigbee802154-身份与生命周期)。

回放将双栈路径的 598/600、尾部序号 598/599、pcap 与来宾均回
598 笔，以及表中的 RTT 作为 `EXPECTED-FAIL` 签名。600 个 TX 和
来宾 RTT p95 1,000 µs 的检查仍返回失败，BLE 与其他完整性门槛独立生效。
[回放判定](../../../tests/firmware/c6_coex/r2/README.md#replay-verdict-and-known-r2-gap)。

重基到 fork `41c7ea68bfca74b43f50042caee1e6791ca6aab3` 后，使用同一
来宾镜像、ELF 和 ROM 复跑。服务 C6 CLI SHA-256 为
`7a0e8f29a64adbc5e3877dd65d2dee7d6d366cafa61a0d5369aeb38d6972ba2c`。
隔离 Device Service 的六组回放与原生 CLI 七组回放均保持表中计数
和 RTT。重叠相位记录 TX/RX 各 33 点，分时记录 TX 0、RX 1 点。
双栈四组各有 20/20 ATT 读取及 50 条通知。两种单路对照和定时器刺激
检查通过。到期动作、共享占用及 grant/release 仍为 OPEN。

## 复跑与失败保留

R1 原镜像 `eefdd3d44e238f3c95d776a7a4b4af94ac6cf573cc041184e0c99fc811d705ff`
用原 runner 的三组对照均通过。最终候选还通过 NanoC6 加密读取和错 LTK
负控、NanoC6 默认 Wi-Fi 的四步 DHCP，以及 Tab5 官方 2.12.6 从机在同一
连接间隔 60.300 来宾秒的两次 ATT `00`。已有会话在停止前取得证据 ZIP，
以 `purge=0` 释放来宾及临时 Flash。

保留 R1 原 DHCP 子网假设 FAIL。R2 首轮 CLI 在启动前拒绝 ATT 订阅，
首轮 timer 的 COEX 时钟关闭。后续用 SDK 打开时钟后完成有效装载探针。
重复 UUID 发现的双路先导轮只有 6 次读响应，并记录 13 次请求槽忙。
固定句柄的最终回放使用同一固件，持续负载中的 ATT 请求直接走来宾特征。
早期默认 Wi-Fi 回归曾因服务安装与工作区锁的提交不同返回 HTTP 503。
最终以同一候选运行时和锁复跑通过。

物理 RF 和浏览器 R2 来宾为 NOT RUN。源 8 的 pending、投递及应答
缺少配置该路由的固件条件。

## 第二次独立复核

固定版 ESP Timer 初始化把 SYSTIMER TARGET2 设为单次告警，走中断源 59
到 CPU IRQ 5。C6 模型以 16 MHz 推进比较器，空闲跳步受最近设备期限约束，
忙时原生调度轮为 64 个 CPU 周期（0.4 µs）。比较器命中后中断状态保持至来宾清除。
周期模式有独立计数路径，来宾
Wi-Fi 的 46.2 ms 时片由 ETS 软件定时器重装单次告警。

隔离 Device Service 复跑使用 R2 原镜像、匹配 ELF 和 fork
`41c7ea68bfca74b43f50042caee1e6791ca6aab3`，C6 CLI SHA-256 为
`a41e619de5acaa4ad031869d70867a35e62f000811426a4d4ab048b49aee845f`。
分时组 TARGET2 设为单次，未为比较器 2 装载周期模式。采集的 29 次
Wi-Fi 时片从告警目标到 `timer_alarm_handler` 均为 0.750 µs，从 ISR
到 Wi-Fi 回调均约 3.544 µs。首例目标、ISR、回调分别在来宾
4,047,043、4,047,043.750、4,047,047.294 µs。随后经 Wi-Fi 工作
队列进入时片处理，该入口也早于 COEX 组 0 名义到期。相邻时片装载
间隔中位数为 105,000 µs，回调到下一次装载中位数为 58,795.925 µs。
首个 TX DMA 间隙为 60,058 µs，首个 BLE 连接数据 PDU 在 7,330,489 µs。

按事务序号对照 Wi-Fi 单路，分时组 TX 时间位移 p95 为 50,123 µs，
进入 DMA 后的 pcap RTT p95 为 336 µs，来宾 RTT p95 为 51,217 µs。
双栈各组均为 598/600，Wi-Fi 单路 600/600，RTT 中位/p95 为
260/264 µs。已知 RTT 分布的样本来自收到的 598 笔回复。

固定 ELF 的 `pm_coex_recalculate_wifi_time_slice` 会读取
`0x600AD000`，按共存周期与相位计算截止点并装载 ETS 定时器。
`pm_coex_slice_timeout_process` 清除 Wi-Fi 活动标志。随后
`ppTxPkt` 的发送走软件队列，下一轮才成批进入 TX DMA。
该 MMIO 地址在 C6 模型中使用通用寄存器存储，当前轨迹中的相关读值为零。
板上 TBTT 与该块的真实状态仍需要同镜像测量。

无中央对照在关联后将 `coex_schm_interval_set` 设为 `0x400`（每单位
1,024 µs）。停机读取 `coex_schm_env` 指向固定 ELF 的
`coex_schm_ble_default_bt_idle_wifi_conn`，两相位权重各为 50，
`g_pm+0x1b0` 读回 51,200 µs。库的名义周期为 102.4 ms，两相
各为 51.2 ms。Wi-Fi 活动窗口的实际告警为 46.2 ms，比名义相位
早 5.0 ms。新窗口的 105 ms 间距与 5 ms 发送节拍相容，未测真机
TBTT 到实际出队的偏差。

ESP-IDF v5.5.5 的 ESP32-C6 指南给出的已连接 STA 共存周期从 TBTT
开始，超过 100 ms，Wi-Fi 与 BLE 均已连接的示例各占 50%。因此数十
毫秒的队列等待符合分时的量级。广播态的具体分配、RTT 分布及硬件
grant/release 仍缺测量。分时组首个 ~60 ms 间隙在首个 BLE 连接
数据 PDU 之前，单独关闭虚拟中央和扫描也能复现。
[ESP-IDF v5.5.5 C6 共存](https://docs.espressif.com/projects/esp-idf/en/v5.5.5/esp32c6/api-guides/coexist.html#coexistence-period-and-time-slice)
