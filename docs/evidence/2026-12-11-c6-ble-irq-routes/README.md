# ESP32-C6 BLE IRQ 路由与 RFPLL 电荷泵

## 基线虚拟设备复现

原生 esp32sim `0117a782376a7e91905c79df710de3fc90282528` 上，
NanoC6 固定镜像、原版 MeshCore Unit C6L、Tab5 官方 2.12.6 sidecar 和
NanoC6 Wi-Fi/BLE 共存夹具对源 5/6/9/10 各写一次 0。四个样本均有
BT MAC 源 4 和 LP_TIMER 源 7 的非零映射。Tab5 重放实际进入低功耗
RTC 使能/屏蔽路径，连接后读回 GATT 字节 `00`。

NanoC6 coex 在 `0x420de67a` 读到 101 次 `0x04000e62`，包括 100 次
等待完成和一次 trim 读取。bit 7 始终为 0，串口打印
`chgp_cal no done!!!`。同次重放继续收到 4 个 ICMP Echo Reply 并读回
ATT 值 `00`，因此失败限于校准完成判据。

## 候选虚拟设备复现

完整 BLE 模型收到 `0x05200f62` 启动写入后，按 20 个来宾 µs 的轮询
间隔置完成位。coex 首次轮询读回 `0x04800e62`，下一次是 trim 读取，
串口无超时，仍完成 4 次 ICMP 应答和 ATT `00`。`0x04800e62` 的
低 16 位保留寄存器号与从地址，`[23:16]` 的 `0x80` 表示完成位
置位，`[4:0]` trim 为零（相对于该数据字节）。bit 26 来自来宾的
控制字，在公开 I²C1 头文件中未定义。最初将此行为用于 BLE-off
的候选未满足 ESP-Hosted 缓冲耗尽夹具的 4,271 ms DHCP 时间断言。
修订只在完整 BLE 模型中调度这条校准。公共 `rf_init` 也可在 Wi-Fi
路径执行该校准，BLE-off 的完成位与 SDIO 时序仍是模型缺口。

候选的 NanoC6 扫描/加密、MeshCore 被动广播、共存和 Tab5 SDIO
重放仍各只向源 5/6/9/10 写一次 0。四路无来宾 CPU 映射与使能证据，
因此保持 `OPEN`。这些重放未访问源 9 候选 compare 寄存器。
NanoC6 加密重放读到 `0x600A94C0=1`，完成首包 MIC 校验和加密 ATT
读取。Unit C6L 的 ECB 启动读到 `0x600A94C4=1`，37/38/39 号信道
各观察到 49 个广播。Tab5 侧的 RTC mask/status 使用 bit 18，候选
记录 165 次置位状态读取及后继 ATT `00`。

隔离 Device Service 通过九个场景。NanoC6 在三个主信道完成
150 µs T_IFS 主动扫描，明文和加密 ATT 都返回 `Hello World says Neil`。
错 LTK 首帧 MIC 失败，来宾以 `0x3D` 断开并恢复广播。MeshCore
在会话内三个信道各发出至少 3 个广告。coex 和 no-ble 各收到 4 个
ping 应答，coex 同时读回 ATT `00`。no-wifi 观察到预期的 Wi-Fi
重试与 BLE 数据。Tab5 用官方 2.12.6 sidecar，在同一连接两次读到
`00`，间隔 60.300 个来宾秒。各租约均先取证据 ZIP，再用 `purge=0`
清理，Flash 和运行租约已释放。

真机、物理 RF、浏览器 BLE guest 和源 5/6/9/10 的正向 ISR 及屏蔽
对照为 `NOT RUN`。四路需要能配置对应源的来宾镜像。
[固件、运行时、租约及观测摘要](summary.json)

## 寄存器和符号依据

ESP32-C6 TRM v1.2 §10.3.3.3 规定向 INTMTX 映射寄存器写 0 会禁用
该外设源。表 10.3-1 将 0–12 列为保留位。以下源名和偏移来自 ESP-IDF
v5.5.5 的中断枚举和寄存器头文件。
[TRM](https://www.espressif.com/sites/default/files/documentation/esp32-c6_technical_reference_manual_en.pdf)
· [中断枚举](https://github.com/espressif/esp-idf/blob/v5.5.5/components/soc/esp32c6/include/soc/interrupts.h)
· [INTMTX 寄存器](https://github.com/espressif/esp-idf/blob/v5.5.5/components/soc/esp32c6/register/soc/interrupt_matrix_reg.h)

ESP-IDF v5.5.5 的 C6 `libble_app.a` 子模块版本为
`e7be018522c85e67c298effc8ffa7f5b84887a7b`，SHA-256 为
`31f5e69a98a5893abbbb21434d6685d886688642bfdcc9d1ddce687be7558d6f`。
`r_ble_phy_init+0x26…0x38` 与 DTM 的初始化将 ISR 注册到源 4。
`r_hal_rtc_intr_init+0x24…0x36` 将低功耗 RTC handler 注册到源 7。
两处均经 `r_ext_funcs_p` 第 1 号槽调用中断分配器。
`r_hal_timer_enable_intr` 和 `r_hal_timer_disable_intr` 对
`0x600AE010/0x600AE014` 写 bit 18，属于同一条低功耗 RTC 路径。
[固定控制器库](https://github.com/espressif/esp32c6-bt-lib/tree/e7be018522c85e67c298effc8ffa7f5b84887a7b/esp32c6)
· [ESP-IDF 控制器适配层](https://github.com/espressif/esp-idf/blob/v5.5.5/components/bt/controller/esp32c6/bt.c)

| 源 | 来宾证据与下一入口 |
| --- | --- |
| 5 `BT_BB`（`0x60010014`） | 已识别的 PHY/DTM ISR 使用源 4。找能配置源 5 的控制器初始化选项或厂商 BB TX/RX 测试镜像，并定位事件的 mask、status 和清除寄存器。 |
| 6 `BT_BB_NMI`（`0x60010018`） | SDK 仅注明 BB workaround 用途。需要有对应芯片修订与已知 handler 的厂商测试镜像，观察 NMI 配置、进入和恢复。 |
| 9 `BLE_TIMER`（`0x60010024`） | `ble_hw_rst_ble_timer_cc_set` 写 `0x600A8520` 并置 `0x600A851C[17]`。事件检查和清除读、写零于 `0x600A8534`。找到实际注册源 9 的镜像后，做 compare 到期和取消对照。 |
| 10 `BLE_SEC`（`0x60010028`） | `r_ble_phy_ccm_encrypt_block+0x120…0x142` 启动 DMA 并轮询 `0x600A94C0[0]`。需要能启用安全单元 IRQ 的镜像，关联真实 DMA 完成或 MIC 状态及 ISR 清除。 |

`rfpll_chgp_cal` 使用模拟 I²C master 1（`0x600AF804`）写从设备
`0x62` 的寄存器 `0x0F`，清 bit 6 和 bit 5 后置 bit 5。
随后每 20 µs 读取 `0x0E[7]`，超时上限为 100 次。这个握手与
ROM 的从设备 `0x62` 寄存器 `0x00/0x07` 校准具有独立状态。
固定 C6 PHY `libphy.a` 的 SHA-256 为
`fdba95c59c03560620c399f43a72a16230a8ab6fced172f3103ac6a29c36f43a`。
[固定 C6 PHY 库](https://github.com/espressif/esp-phy-lib/tree/59c1234e929212aec0fdda75769b759951235536/esp32c6)
·
[模拟 I²C 寄存器](https://github.com/espressif/esp-idf/blob/v5.5.5/components/soc/esp32c6/register/soc/i2c_ana_mst_reg.h)

## 复现入口

用 [NanoC6 固定 bond 夹具](../../../tests/firmware/nanoc6_ble_link/README.md)
和 [Wi-Fi/BLE 共存夹具](../../../tests/firmware/c6_coex/README.md) 重放扫描、
明文 ATT、加密 ATT、错 LTK 以及 coex、no-ble、no-wifi 三个模式。
MeshCore 使用 Unit C6L v1.19.0 companion BLE 发布镜像，以 `0xff` 填满
16 MiB Flash。Tab5 使用 [P4 探针和官方 2.12.6 sidecar](../../../tests/firmware/tab5_hosted_ble/README.md)
并在同一会话保留连接 60 个来宾秒后再次读取 ATT。下载与铺满 Flash 前后的
SHA-256 均需核对。
[MeshCore 固定发布](https://github.com/cassiofiorin/C6L-Meshcore/releases/tag/c6l-v1.19.0)

诊断重放使用上述镜像、ROM 与板型，增加 `--debug mmio`。筛选 INTMTX
对 `0x60010010/14/18/1C/24/28` 的写入，区分清零与非零路由。
对 Tab5，`--coproc c6:rom=ROM,flash=OFFICIAL_IMAGE` 日志和 C6 IRQ 汇总
单独解释。对 coex，沿用夹具的 ELF、虚拟 AP 与 BLE 操作脚本，
核对 `0x600AF804` 的写命令、读回值和后继业务。CLI 诊断和
Device Service 租约分别保留执行身份。
