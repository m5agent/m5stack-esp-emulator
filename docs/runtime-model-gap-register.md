# 运行时模型缺口登记

日期：`2026-12-11`

本文是“固件行为与模拟器模型不一致”时的统一登记页。它记录已经复现的
运行时能力缺口、关闭证据、责任边界和剩余验收条件；当前总体能力见
[项目当前状态](project-status.md)，修复排期见
[项目 Backlog](project-backlog.md)，证据历史见
[验证证据台账](validation-ledger.md)。

`runtime_model_gap` 表示模拟器缺少固件实际依赖的运行时能力。它也是
`PARTIAL`，不是固件 `PASS`，也不是固件 `FAIL`。只有排除模型缺口后，
同一串口异常才允许进入固件缺陷结论。

2026-12-09 起，ESP 固件的活动模型缺口只跟踪 esp32sim。QEMU、QEMU-WASM 与
冻结 esp-emu 的后端专属条件标为 `RETIRED`，其原 FAIL/PARTIAL 与证据继续可查。
历史关闭结论绑定原运行时。跨后端的用户现象须有 esp32sim 同场景证据后再登记。

## 分类规则

| 观测 | 结论 | 是否说明固件有缺陷 |
| --- | --- | --- |
| 镜像、芯片、板型、分区或 eFuse 声明不兼容 | `REJECTED` / `unsupported_capability` | 仅说明不匹配，不评价固件 |
| 兼容镜像在目标设备上稳定触发已知固件异常 | `FAIL` | 是，仍需保留错误日志和复现条件 |
| 固件依赖尚未建模的控制器、复位域、无线协议或板级器件 | `PARTIAL` / `runtime_model_gap` | 否，先修模型或明确不支持 |
| Device Service、运行时启动参数、磁盘或网络夹具失败 | `INFRA_ERROR` | 否 |
| 目标设备、runtime 或所需输入没有运行 | `NOT RUN` | 否 |

同芯片、同设备名或同固件家族不能自动继承另一块板或另一个固件 SHA 的
`PASS`。板级装配、Flash/PSRAM、eFuse、复位生命周期、分区和实际外设数据面
都必须与样本匹配。每个模型 issue 的关闭条件由原固件或同实现路径的对照
复验决定。只记录缺口、调整矩阵状态或通过启动检查时，继续保留 issue
开放和待验收功能。

## NET-08 · 默认 Wi-Fi

| 目标 | 缺口 | 关闭条件 |
| --- | --- | --- |
| Core P4X | 选配 A172 的 ESP-Hosted 2.12.9 重建镜像通过槽位 1 SDIO、复位及 STA。原版 UserDemo 验到扫描，无连接入口。 | 取得厂配 A172 镜像，并用可配置 STA 的匹配原版复验。 |
| M5Stick、StickT2 | 原厂应用已启动，缺少验证对应板型 STA 的公开样本。 | 使用同型号固件实测 DHCP、DNS 和关闭负控。 |
| TimerCamera legacy SCCB | TimerCam v1.2 和 TimerCamRTSP v1.0 的旧探测访问 `0x00`、`0x01` 后便向 `0x01` 发送寄存器索引 `0x02`，未到 OV3660 的 `0x3c`，两者均报 `0x20004`。同板官方 Arduino STA 示例从 `0x3c` 读到 `0x3660` 并完成默认 STA。旧 ESP-IDF 控制器兼容缺口已复现，具体 FIFO、NACK 和 STOP/IRQ 的时序尚待定位。 | 对照旧驱动的 NACK 与完成中断，确认空地址探测继续到 `0x3c`，两份原版镜像分别复验相机初始化和 STA。 |
| CardputerZero | CM0 有 Wi-Fi。该设备仍是独立 Linux 目标，主服务未接入；既有以太网验证不覆盖无线。 | 通过 Linux 原驱动和虚拟无线数据面获取租约，完成同会话证据 |

Tab5 的原生默认 STA 使用板载 C6 的 ESP-Hosted SDIO。该结果只覆盖本次
基本联网，其他 P4 外设及 Tab5 整机覆盖仍见 TAB5-01。[样本与边界](evidence/2026-12-10-default-wifi/README.md)。
[A172 和经典设备复验](evidence/2026-12-12-net08-a172-classic/README.md)记录固定镜像、关闭负控与保留的早期失败。
TimerCamRTSP v1.0 的 `LoadProhibited` 是探测失败后的固件错误处理。该镜像在
`0x400d1367` 从空 sensor 指针读取偏移 `0x74`，触发地址 `0x00000074` 的异常。

## NET-09 · 原生 UIFlow2 云端

传输层验收绑定 CoreS3 和 NanoC6 的参考镜像。CoreS3 v2.5.5 原版启动已显示
六位 Access Code，同会话 WebREPL 仍记录对端关闭。账号绑定、云端运行用户程序和
WebREPL 交互仍需逐设备验证。[同会话证据](validation-ledger.md#2026-12-11-cores3-uiflow2-access-code)。
CoreS3 会话的关闭发生在 `ws://uiflow2.m5stack.com/ws/realtime` 的 TCP 80
明文连接。UART0 的 `ESP_ERR_ESP_TLS_TCP_CLOSED_FIN`（`tls_error_code=0`）
是 WebSocket 传输层报告的读 EOF。开放 TCP 443 无法修复这条连接。

Chain Captain v2.5.5 通过工作台「自动」启动原版镜像，来宾显示 Service Online
和六位 Access Code。[同会话证据](validation-ledger.md#2026-12-12-chain-captain-默认-uiflow2-联网)。

两个独立的 HTTPS 功能待验证：

- Tab5 EZData 设备注册和实时连接使用 `ezdata2.m5stack.com:443`。
  仅在验证注册和 WSS 数据往返后，考虑为登记的 Tab5 官方镜像按功能显式启用该端点。
- MQTT `URL_RUN` 下载使用云消息中的 HTTPS URL。先用受控账号实际执行一次下发，
  确认厂商下载域名、端口及是否使用共享 CDN。只有确认实际使用
  `uiflow2.m5stack.com:443` 时才考虑该条目。如果使用专用下载域名，
  评估该确切域名的 TCP 443 条目。不得按消息动态授权域名或放开 CDN 网段。
  未登记域名的 A 查询可以返回模拟 DNS 地址，非白名单 IP 字面量也会
  在 TCP SYN 阶段被拒绝。串口的 reset 不能唯一确定厂商下载地址。
  使用 [会话 TCP 决策事件](device-service-api.md#native-default-wi-fi)
  复核目的 IP、端口和 DNS 关联，再决定是否需要精确放行条目。

如果厂商可提供专用端点，沿用官方镜像 SHA、会话 IPv4 固定、精确 TCP 端口和
可执行 Flash 测量及写入撤权。共享 IP 的站点在 IP/端口层互不可分，
来宾 Python 同样可以访问获准地址。端点共享时需要先设计主机名或应用层约束，
再评估授权。默认允许范围维持 MQTT 1883 和按镜像启用的 WebREPL 80。

默认授权要求对应设备登记的官方镜像或组装基底
SHA-256，并校验会话的启动区与全部应用槽（含空闲 OTA 槽）。OTA 选择扇区属于
启动状态而非可执行字节：它只在已测量的应用槽之间选择，因此无 factory 分区的
ESP-Hosted C6 首次启动时由 bootloader 写入选择（IDF v5.4.2
`set_actual_ota_seq`）不撤权；对启动区或任一应用槽的擦除/编程仍立即撤权，
运行时复位重新测量，普通 VFS 写入可保留授权。官方 UIFlow2 的
用户 Python 仍可向同一厂商主机列明的明文端口发送数据（MQTT TCP 1883、
WebREPL TCP 80）。默认策略拒绝该厂商主机的 TCP 443 和 8883，也拒绝 EZData。
宿主路由和 DNS 解析器属于信任边界。HTTPS DNS 只采纳查询名 CNAME 链终点
的 A 记录，五秒期限内解析失败时该名称返回 NXDOMAIN。核心板卡（经典 ESP32、S3、C6）的 Flash 写入已覆盖
SPI 控制器程序/擦除与映射加载器两条路径；Tab5 的 P4 与 ESP-Hosted C6 共享同一
租约，侧车 bootloader 的选择写入、来宾写 P4 空闲 OTA 槽和 CoreS3/NanoC6 默认
会话已复测。[Tab5 OTA 选择与撤权证据](evidence/2026-12-10-tab5-cloud-grant/README.md)。
使用 `M5_ESP32SIM_UIFLOW_CLOUD=0` 维持本地 AP，或用 `network: null` 离线。
[Device Service API](device-service-api.md#native-default-wi-fi)。

## RUNTIME-12 · C6 复位后 STA 重关联

NanoC6 官方 UIFlow2 v2.5.5 在 `6647ee1b…`、`c0c305c5…` 与 `7d29ed94…`
均复现软复位后无法关联。最新基线在 `rst:0xc (SW_CPU)` 后仍向旧 RX DMA
描述符写入 beacon。来宾发出 75 个 probe request，随后没有 auth、association
或 DHCP ACK。ESP-IDF 在请求 CPU-only reset 之前会脉冲 `MODEM_RST_CONF`。
模型原先只处理该寄存器的 BLE 复位位。C6 的全芯片复位已调用共享 AP 清理，
CPU-only 复位按硬件作用域保留独立外设。
[历史复核](evidence/2026-12-10-native-uiflow-cloud/README.md#第三次复核映射加载器写入与默认板型复测)
· [C6 TRM §8.1](https://documentation.espressif.com/esp32-c6_technical_reference_manual_en.pdf#page=305)。

候选 `0d4c09a9…` 为 `RST_WIFIBB` 和 `RST_WIFIMAC` 实现基带与 MAC 复位。
NanoC6 同固件在第一次软复位后的同一次启动完成关联和 DHCP，云出站保持
`granted`，真实 broker 前后都返回匿名认证拒绝 CONNACK `20020005`。
Nesso N1 的官方 v2.5.5 默认 Wi-Fi 会话也完成冷启关联、DHCP 和 broker 探测。
带鉴权的云端应用会话仍待验证。
[首启与复位后的分段协议计数、固件和运行时哈希](evidence/2026-12-10-c6-reset-domains/summary.json)。

### StopWatch 原版空 NVS 配网

2026-12-10 复验确认现行 esp32sim 的双角色 Wi-Fi 中继支持 Demo Plus 原版门户。
旧平台缺少 StopWatch 的 profile 准入，以及把门户客户端和实验 STA 接入同一私有
socketpair 的服务接线。接入后，原版从空 NVS 完成 JSON 提交、退出、STA DHCP 和
ARP，冷启动串行 10/10 PASS（virtual-device validation）。
[初次配网证据](evidence/2026-12-10-stopwatch-provisioning/summary.json)

保存重启曾在运行时 `8c0f0431…` 的独立复审中为 FAIL：第一次复位后的扫描找到 AP，
来宾触发 `sys_evt` 栈溢出，再由 `RTC_SW_CPU_RST` 恢复；该失败样本保留在
[重启失败证据](validation-ledger.md#2026-12-10-stopwatch-原版保存重启失败)。
根因是 `RST_POWERON` 主机复位保留了内部 SRAM 与 RTC 域，且中继把已死 station 的
关联和队列带进新会话；`92fc06f5…` 按 ESP32-S3 TRM §7.1 交付断电语义并丢弃该会话
状态后，冷启动 15/15、保存重启 5/5（钉住 head `92fc06f5…` 的独立复审；
加上实现者钉住 head 的 1 次历史失败为 18/19），
[修复证据](evidence/2026-12-10-stopwatch-save-reset/README.md)。
独立复审在同一平台、同一镜像和同一受控服务上串行对比冷启动：base `8c0f0431…`
15/15（起跑 1 分钟负载 3.50–4.87），head `92fc06f5…` 15/15（3.40–4.49），
每轮 16.6–17.7 s、只有一次 `POWERON`、无栈溢出。冷启动不执行主机
`RST_POWERON`，本次复位域与中继修改不在该路径上，故无可测差异。剩余单次失败
仍表现为 2816 字节 `sys_evt` 栈余量（实现者 canary：最深窗口溢出写到栈底上方
24 字节）叠加中断落点；中继帧由主机线程按 wall clock 送达，时序并非周期精确，
无真机数据时不能把该比例归给 silicon 或纯固件。冷启动门禁保持一次完成、不重试。
来宾 `sys_evt` 栈在该连接路径上余量很小，其它板型/固件的同类栈余量仍按各自实测
判定。

历史 QEMU `67e78237…` 的两次 trace-off PARTIAL 发生在门户退出后。该后端已退役，
其时序差异保留在[历史台账](validation-ledger.md#2026-11-23-原版-s3-watch-同来宾-wpa2-与只读-http)。

## RUNTIME-13 · 主机断电复位域

主机 `RST_POWERON` 在 `7d29ed94…` 已清除 S3 断电域。Nesso N1（C6）在
同一基线跑完 14 次热复位后请求主机复位，下一启仍为 `WARM_BOOT count=14 raw=1`。
C6 的 `reboot` 当时保留 HP/LP SRAM，并在断电时沿用 LP 寄存器与看门狗。
候选 `0d4c09a9…` 在断电复位清除两个 SRAM bank 并重建 LP 外设。原 Nesso N1
和 CoreS3 的 14 次热复位仍通过，主机断电后的首条读数均为
`WARM_BOOT count=0 raw=1 idf=1 store=00000000`。Rust 回归以非零 STORE7
区分断电、热复位和覆盖 LP 外设的 RWDT system reset。P4/classic 仍需按各自
TRM 实现与复测。
[逐次读数及保留的基线 FAIL](evidence/2026-12-10-c6-reset-domains/summary.json)。

## API-01 · WDT warm reboot

旧 esp32sim 的 TIMG 仅推进普通计时器。CoreS3 的同固件在两次软件 CPU 复位
和两次软件系统复位后，停在首个 TIMG0 MWDT 触发。候选实现按 TIMG 的阶段、
预分频与保护寄存器推进看门狗，向来宾投递中断，并通过 CPU、数字核和 RTC
的对应复位路径返回 ROM。C6 的 MWDT 取 PCR 时钟，RWDT 走 LP_WDT 与 LP_AON。

CoreS3、AtomS3、Core2 和 Nesso N1 已通过独立 Device Service 会话的七种触发，
各验证两次。STORE6 panic hint 由 ESP-IDF 自己读取，STORE7 与 RTC_NOINIT
分别验证寄存器和 SRAM 的保留范围。
CoreS3 官方 UIFlow2 v2.5.5 应用使用 Device Service 的 VFS 编程模式完成两次 TWDT 和帧更新。原厂启动菜单经 FT5x06 选择 `APP. RUN → RUN (ONCE)` 后，已通过原生 Device Service 的 USB OTG CDC 收到提示符和命令输出。[同会话证据](evidence/2026-12-10-cores3-stock-repl/README.md)。

USB OTG CDC 只在 `transfer` 期间轮询 bulk IN。菜单切换后延迟一秒再读时，
独立复审捕获的 traceback 仍有缺字。立即轮询的对照收到完整路径行，主动轮询
期间的 4 KiB REPL 输出也逐字节匹配。[复审证据](evidence/2026-12-10-cores3-stock-repl/README.md#独立复审)。
二次复审发现调度轮结束时 IRQ 标记已清除，Classic MWDT1 的 APP 复位脉冲仍挂起。调度器现独立处理该脉冲。Core2 的 APP ROM 入口计数由 0 变为 1，PRO 保持运行。S3 与 C6 的看门狗截止点通过同固件 CPU 时间复验。[独立复审与同镜像复验](evidence/2026-12-09-wdt-warm-reboot/README.md#app-reset-delivery)

## 社区固件同路径后续

[2026-11-13 的后续证据](evidence/2026-11-13-native-compatibility-followup/README.md)
把模型故障与固件故障分开：Classic SPI 片选/FIFO/DMA、Matrix RX 游标和
RMT 时钟、C6 QIO/射频控制器存在性属于已验证的模型修复子路径；最终组合
运行时已完成[高负载回归](evidence/2026-11-13-native-final-regression/README.md)和[常驻交付](evidence/2026-11-13-native-resident-delivery/README.md)。当时的 Tab5 样本依赖旧后端 P4 CSR/DSI 修复。
StackChan 两款原版 BIN 的 I2C ISR 在 RX 拷贝前通知另一个 CPU，UserDemo 的
公开源码负控重现崩溃，GPT 没有独立未修源码重建负控。仅加入官方 SDK 修复的两款重建版通过连续动画/触摸对照；这不
证明原版 BIN 已修复，也不允许用模拟器时序规避来关闭固件缺陷。
Nesso 原版 Meshtastic 的 MADCTL、长 SPI2 DMA 与休眠唤醒另有同 BIN 对照；
GPIO matrix 片选已补未选中/无线电隔离和硬件 CS 路由；当前 SPI2 单
descriptor/4 KiB 上限不等于完整 DMA 链支持。[恢复后的原版追踪](evidence/2026-11-13-native-runtime-recovery/README.md)
确认 Launcher 的输入任务通过共享触摸配置释放显示任务持有的 SPI mutex；
[完整 Launcher 与固定 M5GFX 源码对照](../tests/firmware/nesso_touch_bus_shared/README.md)
已验证仅修正独立触摸配置即可消除该 owner 断言；原 BIN 不继承通过。
[RFID 时钟对照](../tests/firmware/esp32c6_mwdt_clock/README.md)区分 PCR 未接 MWDT
时钟和应用 IDLE 订阅未喂狗；原 BIN 仍失败。全 OFF 阶段边界修正后，
[fresh C6 定向复验](../tests/firmware/esp32c6_mwdt_clock/final-runtime-summary.json)通过；最终组合运行时与交付结果见上述独立证据。
IRQ 调度状态和 CPU 变频连续性已完成 [fresh 原版复验](../tests/firmware/classic_factory/final-0194-0198-summary.json)，
完整高负载矩阵与常驻发布后验收已完成，但不授予未覆盖的固件或功能。[Tab5 USB DWC 缺口](../tests/firmware/tab5_usb_model_gap/README.md)
按实际 `qemu` 会话元数据、特定自检断言及仍为 planned 的 controller 合同分类；
原应用未就绪，闭源 P4 后端的控制器与 endpoint 缺口没有由分类修正关闭。

[#225 最终原版对照](../tests/firmware/stickc_plus2_bt_lp_clock/bounded-adaptive-evidence-summary.json)在 `5ce7d9f5…` 上通过默认固定步长和两轮有界自适应：原 JIGGLER 进入主界面及设置页，正常看门狗下没有复位。DPORT/RWBT 复位域另有控制器 qtest。旧无界自适应失败保留，其首次 IDLE0 超时的完整事件链尚未定位；BLE HID 数据面不由本次显示/输入结果授予。
[C6 最终原版与控制器对照](../tests/firmware/esp32c6_shared_irq_pad/README.md)记录真实 eFuse、USB endpoint、TSF 与共享 GPIO3 pad 的限定路径。此前 pad 结果不授予 CPU 中断；后续 [GPIO source 30](evidence/2026-11-14-c6-gpio-irq/README.md)已补 raw/masked pending、五种模式、清除/重触发与复位，经 Nano/Nesso 公共 IDF ISR 和原版 UIFlow `Pin.irq` 同镜像新旧对照通过。NMI/source 31、唤醒/滤波、BMI270 IRQ 生成和 FT6336 精确模式/脉冲/扫描时序仍未实现；Honeypot 只通过完整配置输出，AP/HTTP/RF 未验，802.15.4 数据面仍缺失。
Core2 AWS 原版的最终显示复验通过，但串口中的 BMI270 加速度/陀螺仪读取失败
保留，未由介绍页授予传感器或云端功能通过。

## 已关闭缺口

### I2C-01：ACK 校验失败后缺少 STOP 完成

**FIXED（virtual-device validation）。** 2026-12-11 的 Cardputer-ADV
PORT.CUSTOM 复验发现 esp32sim 的 I²C 主控在 `ack_check_en` 的写入命令收到
不匹配 ACK 时只置 `I2C_NACK_INT` 并中止命令队列，没有生成 ESP32-S3 TRM
§27.4.9（`ack_check_en`）所述由控制器发出的 STOP，因此也没有该 STOP 的
`TRANS_COMPLETE`（§27.6）。驱动看不到总线释放后的完成事件，残留的读事务
状态会跨事务泄漏；CardKB v1.1 在同一条错地址读之后进入原版
`i2c_master_probe()` 时触发 `StoreProhibited`（PC `0x4214edeb`，
EXCVADDR `0x00200002`）。

修复（esp32sim `1f556777`）：NACK 之后按 `SCL_STOP_SETUP`/`SCL_STOP_HOLD`
的时延完成控制器自发的 STOP，期间 `BUS_BUSY` 保持，完成时释放已寻址设备
并置 `TRANS_COMPLETE`；ACK 错误之后的数据命令不再执行。`esp-periph` 单测
`checked_ack_mismatch_ends_the_sequence_with_a_stop` 覆盖 NACK 与完成位的
时序分离，CLI 回归改为期望 `NACK | TRANS_COMPLETE`。原版 UIFlow2 v2.5.5
的“错地址读 → `CardKBUnit` 扫描”重放通过（键码 65、版本 1，无复位）。
上游 v5.5.5 `i2c_master` 的残留读状态缺陷与迟到的 `TRANS_COMPLETE` 跨核
竞态仍由 `83b6b876` 记录，修补版固件与真机重现为 NOT RUN。
[证据](evidence/2026-12-11-cardputer-adv-units/README.md) ·
[台账](validation-ledger.md#2026-12-11-cardputer-adv-portcustom-unit)

### Tab5：PPA 填充输出格式

**FIXED（virtual-device validation）。** 原版 M5TabOS 0.9.2 的 P4 PPA 自检在旧
运行时把 `BLEND_FIX_PIXEL=0xFF080C18` 截为 `0x0c18`，随后回退到 CPU 清屏。
候选运行时按 `BLEND_TX_CM` 打包，RGB565 写回 `0x0863`。同一原版串口记录
`limpeza de tela por hardware (PPA) testada e funcionando`，离线主页和设置往返通过。
同固件旧运行时的失败保留。

RGB565 逐通道保留高位。官方 `ppa_transform` 的琥珀色 `0xFFFFD000` 对应
`0xFE80`，与 golden 图的 RGB(255,211,0) 边框一致。P4 ECO5 还接受直接
GRAY8 字节和预打包 UYVY422。ESP-IDF v5.5.5 公共头文件在系数 API 描述中列出
`ppa_do_fill`，其填充配置单独传入灰度值，v6.1 底层说明明确将填充排除在
RGB→GRAY 系数的适用范围之外。
[同会话证据与复现](validation-ledger.md#2026-12-11-tab5-ppa-填充输出格式) ·
[ESP-IDF RGB565/UYVY 实机测试](https://github.com/espressif/esp-idf/blob/b774170ff46c393eeb5e495ea37936038d3f4f4f/components/esp_driver_ppa/test_apps/main/test_ppa.c#L593) ·
[v6.1 底层系数范围](https://github.com/espressif/esp-idf/blob/fff9895c82d744c7237be8847347bdd1b07c6643/components/esp_hal_ppa/esp32p4/include/hal/ppa_ll.h#L131) ·
[IDF 示例 golden](https://github.com/espressif/esp-idf/blob/d59e7cf1e6aae383cfccb41a9c9994a5e9abf47c/examples/peripherals/ppa/ppa_transform/golden_result.ppm)

### RUNTIME-01：C6 软件复位后 chip-id 错误

| 字段 | 当前值 |
| --- | --- |
| 状态 | `FIXED`（virtual-device validation） |
| 影响 | ESP32-C6 QEMU 16 MiB Flash 的读地址模式、legacy program/erase 地址宽度和复位后 PMP 状态 |
| 首次路径 | 固件进入 C6 ROM/application，随后执行 `LP_SW_HPSYS` 软件复位 |
| 复位后现象 | ROM 报 `Invalid chip id. Expected 13 read 12. Bootloader for wrong chip?` |
| 样本 | M5Burner `1897200000000001757`，`Meshtastic unofficial` |
| 固件 SHA-256 | `ef8249ac7930fa51ac5bf03cea52d8de9a59dcbaf2130663ca0d5087a8053744` |
| 根因证据 | [`cross-vendor-runtime-model-gaps.json`](../tests/firmware/evidence-2026-10-24-cross-vendor-runtime-model-gaps.json) |
| 修复证据 | [`c6-soft-reset-flash-addressing.json`](../tests/firmware/evidence-2026-10-24-c6-soft-reset-flash-addressing.json) |

根因：

- C6 16 MiB 配置把 m25p80 全局强制为 4 字节地址；
- `0x20` Sector Erase 和 `0x02` Page Program 等 legacy 命令实际仍发送
  3 字节地址，模型误把首字节数据当成第 4 个地址字节；
- core dump 目标 `0x300000/0x900000...` 被写到 offset `0`，覆盖 C6
  secondary bootloader 头，使下一次 ROM 读到 chip id `0x0c`；
- QEMU 的通用 RISC-V reset 只 unlock PMP entry，没有清除旧地址/权限，
  第二次 ROM boot 还会在 `0x50002000` 触发 PMP Store access fault。

修复：

1. 16 MiB 读路径保留 4-byte address 配置；
2. legacy program/erase opcode 固定使用 3-byte address，显式 4-byte
   program/erase opcode 继续使用 4-byte address；
3. ESP RISC-V CPU 在 C6 复位时清空 PMP table、`mseccfg` 和 TLB；
4. 同一固件重新通过 Device Service 执行后不再出现 `Invalid chip id`，
   `runtime_model_gaps=[]`；
5. Nesso N1 官方外设组 `5/5`、NanoC6 板级探针不回归。

剩余边界：该 Meshtastic 样本仍会在应用启动后触发独立的 Instruction access
fault，因此当前样本状态是 `PARTIAL/fatal_after_application_frame`，不能写成
完整功能 PASS。这个问题不再属于 RUNTIME-01，需要单独确认是固件缺陷还是新的
运行时模型偏差。

### RUNTIME-05：S3 QEMU AP WPA2-PSK 数据面

| 字段 | 当前值 |
| --- | --- |
| 状态 | `FIXED`（virtual-device validation） |
| 影响 | 要求非空密码、WPA2 authmode threshold 或 EAPOL 的 ESP32-S3 固件 |
| 首次路径 | 公开 OpenAI Voice Assistant 从 NVS 读取密码，将 Open threshold 提升为 WPA2 |
| 原现象 | 旧 QEMU AP 只广播 Open auth，guest 持续 retry，不发生 association |
| 修复证据 | [`openai-nvs-precondition.json`](../tests/firmware/evidence-2026-10-25-openai-nvs-precondition.json) |
| QEMU patch | [`0029-esp32s3-wpa2-psk-data-plane.patch`](../patches/qemu-m5stack-peripherals/0029-esp32s3-wpa2-psk-data-plane.patch) |

修复包含：

1. beacon/probe/association response 广告 WPA2-PSK RSN；
2. 从 SSID/password 派生 PMK，并由 M1-M4 推导、安装 PTK/GTK；
3. 验证 M2/M4 MIC；错误密码在 M2 拒绝并 deauthenticate，guest 可重试；
4. S3 RX 在 radio 边界验证 CCMP，并向 closed WiFi firmware 提供其
   hardware-decrypted CCMP 布局；
5. 每次 WPA2 session 由 session id 派生 locally-administered MAC，同时写入
   S3 eFuse fixture 和 QEMU NIC，避免 guest、supplicant 和 DHCP 地址不一致；
6. DHCP reply 在 802.11 层按 pairwise-key unicast 交付，不绕过 guest
   DHCP、ARP、DNS 或 TCP 栈。

同一公开固件、同一 SHA 的结果：

- 正确密码：4-way、associate、CCMP RX、DHCP、`api.openai.com` DNS、
  TCP/443 和 HTTPS 尝试 PASS；
- 错误密码：M2 MIC mismatch、reason 15 deauth、retry、无 association、
  无 DHCP、无 HTTP PASS；
- Open 密码回归仍 PASS；
- pcap、串口、QEMU stderr marker、session-isolated NVS overlay 和清理绑定
  同一 session。

剩余边界：WPA3-SAE、WPA2 group-key multicast、真实 RF/PHY、channel/rate、
漫游和物理网卡行为仍是 `NOT RUN`。该修复是 WPA2-PSK 成对密钥与单播管理/
数据路径，不是完整无线安全栈。

### RUNTIME-04：Core2 for AWS ATECC608

| 字段 | 当前值 |
| --- | --- |
| 状态 | `FIXED`（virtual-device validation） |
| 影响 | `Core2_For_AWS` 及依赖 ATECC608 初始化、locked config 和 Info revision 的固件 |
| 原现象 | ATECC608 地址 `0x35` 全部 NACK，`atcab_init` 返回 `f0`，固件随后 `abort()` |
| 修复 | [`0085-core2-atecc608.patch`](../patches/qemu-m5stack-peripherals/0085-core2-atecc608.patch) 增加 CryptoAuthentication I2C slave、wake/idle/sleep、CRC16、Read 和 Info；同时修正 classic ESP32 DMA descriptor start 与 GPIO DC command/data 分类 |
| 证据 | [ATECC608 validation](evidence/2026-10-29-core2-atecc608/README.md)、[summary.json](evidence/2026-10-29-core2-atecc608/summary.json) |

同一公开 BIN SHA256
`22ee8c0f5d3c9640be370cb1a89496ed265b685d573b0e41d62320cf6288ff3a`
连续三个 `/api/v1` session 均从原 `atcab_init` 失败推进到
`atecc608: ok: 60 02`，并产生一致的 `320x240`、`76,800` nonblack
pixels、`160` colors 应用帧。每轮 evidence ZIP 有效，停止使用
`purge=0`，历史保留、QEMU PID 消失、lease 释放。

fixture 使用已锁定的确定 config/data zone、revision `00 00 60 02` 和测试
serial，不包含生产私钥或证书。`RUNTIME-04` 只关闭初始化/identity 和
virtual-device 应用帧门禁；ECDSA 生成/签名、生产 slot/trust root、
side-channel、电气行为和真机仍为独立 `NOT RUN`。样本自身仍因独立 BMI270
错误和未全验的后续 tab 保持 `PARTIAL`，但不阻塞本模型缺口关闭。

## 当前缺口

2026-11-27 的[同固件对照](esp32sim-backend-benchmark-2026-11-27.md#旧问题复验)
记录 esp32sim 的独立执行结果。旧执行记录的运用范围见下方退役注记。

### PaperS3：FastEPD 最后一行锁存

原生 esp32sim 的 ET047TC1 模型允许符合 FastEPD 时序的最后一行 DMA 数据在下一次
SPV、面板断电或 2 ms 虚拟等待结束时生效。该兼容处理仍缺真机时序证据。
关闭条件是在 ET047TC1 真机上捕获最后一行的 SPV、LE、DMA 与电源切换，
并核对末行显示效果。虚拟帧验证不覆盖物理反射率。

### PaperS3：原厂应用间歇延后读取 GT911

PaperS3 Factory V0.5 原 BIN 在浏览器 QEMU WASM 中已出现完整坐标与松手读回，
300 ms 和 500 ms 均有正确图标切换，也都有漏响应。多数可分类的漏响应只在
松手后走到 GT911 的旧报告清除和空报告读回。已测稳定帧的共享 RGB565 与
QMP 图标区域一致。后续同一镜像的 300 ms 接触有实际虚拟时长下界，
四次漏响应中来宾可见的 GPIO48 已在按住时拉低。原厂驱动从上一次
处理就绪低电平开始计时，达到 128 ms 时会先丢弃旧报告。
在零 ET047 锁存行且浏览器零取帧请求时也复现。在持续扫描的漏响应中，
来宾仍完成 RTC 和 BMI270 读取。原生诊断已用原 BIN 指令确认一次
迟采样在松手前才发生。原生模型已校正配置扫描周期，未读报告保留至来宾清除。
原版同条件对照仍有漏报，候选 7/12、冻结版 9/12 图标正确切换。
冻结 QEMU 的诊断于 2026-12-09 退役。esp32sim 同版首轮没有达到图标判定，等待实际图标后坐标点按使图标区域变化。后续在 esp32sim 按相同刷新阶段区分输入与取帧时序，同板 INT 波形待真机。
[esp32sim 复验](esp32sim-backend-benchmark-2026-11-27.md#旧问题复验)
[原生扫描周期与原版读回](../tests/firmware/paper_runtime/gt911_scan/summary.json)
[冻结固件、总线记录与同帧对照](evidence/2026-11-18-papers3-browser-gt911/README.md)

### Tab5 USB Host MSC 的 Device Service 接入

esp32sim 已通过 Tab5 DWC2 的 USB MSC 枚举、SCSI READ(10) 扇区对比和来宾拔盘事件。
镜像通过会话 artifact 绑定，运行中可拔插。原版 MSC 应用、USB device 模式及
实体接口仍需各自取证。[固定固件和运行时证据](evidence/2026-12-11-tab5-usb-msc/summary.json)。

`USB-MSC-WRITE-PROTECT` 已通过定向虚拟设备验证。历史 WRITE(10) 在 CBW 阶段
STALL，取不到 CSW 或 DATA PROTECT。候选在接收数据后返回 CSW status 1、
residue 512，REQUEST SENSE 返回 `07/27/00`。同一来宾重新读取 LBA 4，
完整镜像的 4096 字节哈希在停机后也一致。WRITE(6) 由模型单测覆盖。
[本轮证据](evidence/2026-12-11-tab5-accuracy/summary.json) ·
[复审复验](evidence/2026-12-11-tab5-accuracy/review-fix-summary.json)。

### Tab5：最新原版应用的旧 P4 CLIC 与 DSI PHY

[11 月 16 日同原版复验](evidence/2026-11-16-tab5-original-startup/README.md)在 0.50.0 确认 CarPlay 板型探测和 M5TabOS USB DWC 断言。两份原版在 1.0.0 的同 CSR 单步进入异常向量。新版 I2C part 可扩展板级器件，闭环仍需兼容旧 P4 CSR 的后端。USB device 模型及独立的触摸读取错误修复均未提供本路径所需的 guest USB host 或 BSP 探测数据面。

2026-12-09，冻结 esp-emu 的 CLIC、DSI PHY、Part 同步回填与旧 GDB mailbox
条件随该后端退役。下文保留历史 FAIL/PARTIAL 和原诊断。esp32sim 原版回读
见[验证台账](validation-ledger.md#2026-12-09-tab5-原版-dsi-rx-fifo)，对应问题为
[#188](https://github.com/m5agent/m5stack-esp-emulator/issues/188)。

冻结后端历史：
同一未改应用字节的 v2.5.4 在 esp-emu 0.51.0 中等待 DSI PHY PLL lock，
1.0.0-rc2 和[正式 v1.0.0 原版复测](evidence/2026-11-14-tab5-stable-originals/README.md)均在旧 P4 `mintstatus` CSR `0x346` 读取处触发非法指令；后者的 Maker Fighter 也未到 USB 初始化，不能据缺少 DWC 断言关闭 USB 缺口。已使用
rev0 ROM 和匹配 revision eFuse。闭源核心未提供可修改实现，需上游补齐
修订版 CLIC 和实际 DSI PHY 状态转换，再从原 BIN 验证 Python/UI/touch。
[官方 esp-emu 1.1.0 同原版复验](evidence/2026-11-18-tab5-stock-frame-comparison/uiflow254-v110-summary.json)
在 GT911 和 ST7123 两个已发布的板型配置都走到 I²C Part。两轮均在端口 1 的
地址 `0x68` 收到 8,205 字节请求，而 Part 缓冲容量为 1,024 字节。后端退出时
没有完整画面或 MicroPython，早期 CSR 异常也没有出现。后续隔离候选直接核对寄存器 `0x5e` 写入的 8,192 字节与原版配置相同。
在候选缓冲区和有限配置初始化模型下，ST7123 取得原版离线主页，GT911
读回初始化状态后仍未检测到面板。当前官方 DSI 读取返回零，未发现可由 DSI
接收端注入真实读回的通道。正式的共享 BMI270 模型通过同一路径。
[1.92.0 同原版读回](https://github.com/m5agent/agent-work-logs/blob/2299e79d00a8ef37bd83b2cd69f1631fd3d99ce9/records/esp-emulator/2026-11-14-p4-v1-originals/followups/2026-11-18-tab5-uiflow254-v110-part-gap/followups/2026-11-18-tab5-bmi270-transport/followups/2026-11-18-tab5-bmi270-native-part/followups/2026-11-18-tab5-gt911-dsi-panel-read/README.md)记录 GT911 无完整帧与命令 `0x00` 读回 `00`。
1.96.0 复验仍无完整帧，原版应用实际读取 `0x00`、`0x01`、`0x02` 得到
`00 00 00`，首字节需为 `0x98`，其后才比较第二字节 `0x81`。
同一原版的 ST7123 离线主页和 I²C Scan 点击通过。关闭条件是实现板型专用
同步读响应及 DSI RX FIFO 回包，在相同原版普通冷启动核对有效帧和 GT911
触摸回执。这是冻结后端当时的验收条件。[同原版板型对照及回执](https://github.com/m5agent/agent-work-logs/blob/6a4fd8c724d6f9b215e900e21fd9787aeaf15900/records/esp-emulator/2026-11-14-p4-v1-originals/followups/2026-11-18-tab5-uiflow254-196-board-compare/README.md)。
[四个原版对照](evidence/2026-11-18-tab5-stock-frame-comparison/uiflow254-native-bmi270-qualification.json)
[配置拒绝及原版接收对照](evidence/2026-11-18-tab5-stock-frame-comparison/uiflow254-bmi270-diagnostic-summary.json)

Device Service 1.99 的原版只读追踪确认 DCS `0x00` 请求到达 DSI 发送寄存器，
状态报告接收 FIFO 非空，原版从该 FIFO 实际读到 `00`。同一原版的 ST7123
页面和触摸通过。官方 1.1.0 Part/TCP 接口可观察发出的读命令，后端仍自行返回零，
需要上游提供可回填 DSI RX FIFO 的同步面板读应答。
[当前原版对照](https://github.com/m5agent/agent-work-logs/blob/e1169639ca094b24e4addc6499802291f9cca1ee/records/esp-emulator/2026-11-14-p4-v1-originals/followups/2026-11-18-tab5-uiflow254-199-dsi-rx-fifo/README.md) ·
[官方 DSI 接口](https://github.com/espressif/esp-emulator/blob/v1.1.0/proto/esp_cosim.proto#L1018-L1045)。

2026-11-27 在 esp32sim 的 GT911/ILI9881C 上，同原版普通冷启动到离线主页，
触摸 `(83,755)` 展示 ADC 管脚。独立同固件 CLI 记录 513 次 DSI scanout
和 0 次 DSI read。当时只验证了原版显示和触摸。
[测试身份与冻结后端对照](esp32sim-backend-benchmark-2026-11-27.md#旧问题复验)

2026-12-09 在 esp32sim，用断开触摸的 ILI9881C 夹具让原版 v2.5.4/v2.5.5
执行面板探测。来宾从 `GEN_PLD_DATA` 分别弹出 `98 81 0c`。
触摸连接的 GT911/ILI9881C 和 ST7123 档案各自选择正确的初始化序列。
超时与清除行为由 P4 MMIO 回归覆盖。
[原版验证台账](validation-ledger.md#2026-12-09-tab5-原版-dsi-rx-fifo) · [证据](evidence/2026-12-09-tab5-dsi-rx/summary.json)。

服务已独立修复完整 Flash/cache 检验、匹配 ELF 与 eFuse 的会话副本以及旧参考
首次触摸发布顺序；后者只是现有 GDB mailbox 诊断路径，不能关闭 controller
触摸缺口。两种原版失败及旧参考正控见[有界证据](evidence/2026-11-13-tab5-service-boundaries/README.md)。

### Tab5：SC2356 CSI 与原版 Camera

**已关闭（virtual-device validation）。** Tab5 已通过 SC2356 SCCB 和 P4 CSI
RAW8 旁路。旧版运行时中的原版 Camera 能选择 1600×1200 RGB565，但停在打开阶段。
点击后 26 秒内，SCCB 流控制寄存器 `0x0100` 仅收到写 0，CSI DMA 完成数为 0。
[首次两条路径的证据](evidence/2026-12-11-tab5-csi/summary.json)

在 `8ddc8860` 上运行同版本 esp_video 2.0.1 夹具，`esp_cam_ctlr_start`、
`esp_isp_enable` 和统计引擎均返回成功，首个未返回的调用为
`esp_isp_gamma_configure`。ESP-IDF v5.5.5 LL 写 `GAMMA_UPDATE` 后轮询
该位清零。补上曲线装载与自清零后，同一夹具穿过启流阶段。原版 M5TabOS
0.9.2 写 `0x0100=1`，通过 DW-GDMA 持续采集并在 PPA 旋转后显示注入图案。
[启流及帧取证](validation-ledger.md#2026-12-11-tab5-isp-与-m5tabos-camera)

P4 模拟的是已验证的 RAW8→RGB565 数字路径。来宾按两种图案校验完整帧与
AE、AWB、锐化旁路 AF 和 Y 模式直方图。统计按 Bayer 2×2 样本计算。

**AF 锐化数据面仍开放。** 锐化旁路按 Bayer 2×2 样本计算 gamma 后亮度，
以横向差分近似锐度。TRM 规定单个窗口最大为 1024×1024。ESP-IDF v5.5.5
只校验坐标范围和端点顺序，仍会写入坐标有效的超限窗口。旁路模式下，模拟器对
超限或端点反序的窗口返回零，这是模拟器定义的行为。启用锐化后，模型仍发出 AF
完成中断，读取结果寄存器会得到上次值。关闭该缺口需要用来宾配置滤波模板与阈值，
并独立验证锐化输出、梯度最大值和三个窗口的 AF 结果。AE 亮度监测、AF 场景监测、
CCM 后 AWB、Y 以外的直方图模式、完整 CCM/BF/降噪滤波及相机光学仍待验证。
[TRM AF 配置](https://documentation.espressif.com/esp32-p4-chip-revision-v1.3_technical_reference_manual_en.pdf#page=1576) ·
[ESP-IDF AF 坐标校验](https://github.com/espressif/esp-idf/blob/b774170ff46c393eeb5e495ea37936038d3f4f4f/components/esp_driver_isp/src/isp_af.c#L89-L100)。

`DW-GDMA-BLOCK-TS` 的独立评审在 `28264c1f` 复现了源流控单拍截断。
`TT_FC=4` 以 CSI 最后一笔请求（帧尾）终止，`BLOCK_TS` 不限制帧长。
DesignWare 的外设流控硬件计数可饱和，传输仍继续到最后一次握手。
`TT_FC=2` 以 `BLOCK_TS + 1` 个源传输拍终止，64 位宽时每拍 8 字节。总线单测覆盖
单拍、跨帧计数与 DMA 可写范围检查。源流控的 DAR 只提供目的地址，来宾
负责分配完整帧缓冲区。模型在写前检查目标范围的每个 DMA 可写映射。
CSI 当前覆盖单块连续传输。多块模式及传输中的 `BLOCK_TS` 进度读回待相应 SDK 用例。
[初次专项证据](evidence/2026-12-11-tab5-accuracy/summary.json) ·
[独立评审](https://github.com/m5agent/agent-work-logs/blob/86077be5377bf954eaeabd0ac3d5ec32e739a429/records/m5stack-esp-emulator/2026-12-11-tab5-accuracy/followups/2026-12-11-independent-review/report.md) ·
[修复后整帧复验](evidence/2026-12-11-tab5-accuracy/review-fix-summary.json)

### ESP32-P4：SHA DMA 输入未接线

首轮 Tab5 CSI 夹具（合并镜像 `8d555850409c547dbf00c0ff0e824d3407a2f58eb0bcf0bb41488316d70cce79`）
在三次 DW-GDMA 完成后停在 `sha_hal_wait_idle`。来宾通过 mbedtls
硬件 SHA 计算 PSRAM 缓冲区的摘要：写 `SHA_DMA_START`（0x1c）后轮询
`SHA_BUSY`（0x18）。`esp-periph/src/sha.rs` 在 DMA_START/CONTINUE 时
置起 `busy`/`dma_pending`，但只有 ESP32-S3、C3 与 C6 的总线调用
`dma_step`；P4（`esp32p4/src`）没有 SHA DMA 服务，`busy` 永不回落，
等待循环因此不返回。这不是 CSI/DW-GDMA 的缺陷：同一次会话的三帧
DMA 完成在卡住前已成立。关闭条件为在 P4 侧按 GDMA/AXI DMA 描述符
链实现 SHA DMA 输入并清除 `SHA_BUSY`，再用同一硬件 SHA 夹具取得与
软件摘要一致的 32 字节结果。当前夹具因此改用软件 SHA-256
（`# CONFIG_MBEDTLS_HARDWARE_SHA is not set`）。

2026-12-11，`P4-SHA-DMA` 用同一历史硬件 SHA 镜像复验通过。P4 SHA 接入
AXI-GDMA OUT 触发器 5，硬件摘要与软件参考值一致。新增硬件 SHA 夹具还覆盖
PSRAM 的 0、1、63、64、65 和 4097 字节。短描述符链、DMA_CONTINUE 和 BUSY
状态由总线单测覆盖。[初次专项证据](evidence/2026-12-11-tab5-accuracy/summary.json)

独立评审同时确认 `28264c1f` 启用 SHA 中断后回调计数为 0。补齐
`ETS_SHA_INTR_SOURCE=70` 和 `SHA_CLEAR_IRQ` 写 1 清除后，成功的
DMA_START/DMA_CONTINUE 会经 P4 中断矩阵报告完成。短描述符链沿用
AXI-GDMA 描述符错误。模型仍同步处理 DMA，硅片缓存可见性和中断时延待验证。
[ISR 等待与摘要复验](evidence/2026-12-11-tab5-accuracy/review-fix-summary.json)

`SHA_DMA_START`（0x1c）与 `SHA_DMA_CONTINUE`（0x20）是写 1 命令：
ESP-IDF v5.5.5 P4 `sha_reg.h` 把它们声明为 WO、bitpos 0，`sha_ll_start_dma`
与 `sha_ll_continue_dma` 只写 1。模型忽略 bit0 为 0 的写入，总线单测先写 0、
再写非零高位，确认 `SHA_BUSY` 保持 0，随后写 1 启动。来宾探针在描述符就绪后
向两个寄存器写 0 并等待一个 tick，要求回调计数不变、SHA 空闲；同一镜像在
`f6f95e2b` 的负控以 `ESP_ERR_INVALID_RESPONSE` 复现写 0 启动。
[写 1 命令探针与负控](evidence/2026-12-11-tab5-accuracy/review-fix-summary.json)

### Tab5：原版 Flash 可见性、跨核暂停与等待

2026-12-09 退役冻结 esp-emu 的 CPU1 交接、缓存窗口、指令批量及 Part 专属诊断。
下列诊断属旧后端。[esp32sim 原版冷启](evidence/2026-12-11-tab5-stock-98tab5-m5tabos/README.md)已覆盖
98TAB5 1.3.0 和 M5TabOS 0.9.2 的自动面板档案。GT911 等其他档案的结果
按原版版本和会话单独验收。UserDemo 已有[esp32sim 自动面板与触摸证据](validation-ledger.md#2026-12-03-tab5-原生自动面板选择)
和[成对播放审查](validation-ledger.md#2026-12-01-tab5-原生播放审查)，各自按原会话及运行时判定。

- **98TAB5** 在 CPU0 应用入口和 CPU1 ROM 交接可读到正确的 DROM/IROM。
  故障样本到 CPU1 启动函数加载前，三个有效 Flash 地址均变为零。
  两轮分段观测同时定位到 CPU0 的 ROM 缓存维护，后续出现独立的 Cache error。
  只读诊断改变启动时序，进入无系统盘画面，也验证了有卡时 FAT16 挂载与
  [合成 NHD 打开](evidence/2026-11-18-tab5-stock-frame-comparison/98tab5-synthetic-hdd-recognition-summary.json)。
  [无调试指令批量对照](validation-ledger.md#2026-11-19-tab5-98tab5-原版指令批量对照)
  在三次原版无卡冷启均复现同一串口复位序列和零完整帧。降低 P4 批量只增加
  观察窗口内的复位次数，不能据此确定缓存根因。
  历史验收条件是用正常冷启动验证缓存映射可见性，复验同一原版两条路径。
  [同原版 Flash 可见性](evidence/2026-11-18-tab5-stock-frame-comparison/98tab5-cache-window-summary.json)
- **M5TabOS** 在 1.1.0 可执行原先失败的 `0x346` CSR 读取。原版只读采样
  [核对了 IDLE0/1、两核 ISR 和调度 tick](evidence/2026-11-18-tab5-stock-frame-comparison/m5tabos-idle-systimer-summary.json)。
  [同原版板型和触摸复验](evidence/2026-11-18-tab5-stock-frame-comparison/m5tabos-stock-board-touch-summary.json)在 GT911 记录 0×0 与 DSI 无视频，
  [ST7123 原版离线设置复验](validation-ledger.md#2026-11-19-tab5-m5tabos-原版设置跨重启)
  完成向导，以真实触摸和 NVS 读回验证正常复位。联网设置和其他板型仍待验证。
- **官方 UserDemo V0.4** 在请求暂停 CPU1 后状态位为零。发布源码的匹配 ELF
  [同源码对照](evidence/2026-11-18-tab5-stock-frame-comparison/userdemo-wfi-source-ab-summary.json)把 ES8388 初始化断言与之后的 panic 等待关联。
  上游移除等待后仍触发该断言，原会话转为反复软件复位。后续定位 HP I²C0
  的 codec 路由，通过仅匹配原版哈希的控制模型恢复启动与数字音频。
  [原版与静音对照](evidence/2026-11-18-tab5-stock-frame-comparison/userdemo-native-speaker-summary.json)已确认出帧和 I²S1 扬声器。[原版双麦录制与回放](validation-ledger.md#2026-11-19-tab5-userdemo-原版双麦录制与回放)覆盖同固件的数字麦克风输入，其他固件及物理接口继续验证。
  [两份原版现场](evidence/2026-11-18-tab5-stock-frame-comparison/tab5-startup-paths-summary.json)

### Tab5：ESP-Hosted Bluetooth

**PARTIAL。** Tab5 的默认 BLE 会话使用启用 modem sleep 的官方 ESP-Hosted
2.12.6。C6 的 MODEM ETM 在 BLE RTC 边沿锁存和恢复 MAC 时间，已通过
P4 NimBLE 后续 GATT 读的持续连接检查。98TAB5 1.3.0 配官方 1.4.1 已收到
HCI Reset 和扫描启用成功回执。默认 2.0.13 从机通过 UIFlow2 Wi-Fi 自动关联
与云 MQTT 复验。

旧模型在 BLE RTC 同步时触发过看门狗。加入 RTC 模型后，官方 2.12.6
连接中的接收窗仍每个事件提前约 0.34 ms。漏建的 MODEM ETM 捕获任务
使固件在休眠回调结束后读到过晚的 MAC 时间。旧超时及关闭 modem sleep
重建镜像的通过记录均保留。
[历史证据](evidence/2026-12-11-tab5-hosted-ble/README.md)
· [官方原版复验](evidence/2026-12-11-tab5-hosted-ble/modem-sleep.md)

两次 ATT 发现各有三次收窗错过。收窗中心比虚拟中央设备的发包起点晚
83.5 µs，相邻中心间隔为 30,000 µs。296 µs 请求在窗内起包，包尾分别越窗
45、28、11 µs，触发虚拟空口的整包入窗判定。继续验证接入地址捕获后
跨窗接收的行为，并复测两次发现和错 LTK 负控。
[时序计算](evidence/2026-12-11-tab5-hosted-ble/modem-sleep.md#剩余收窗缺口)

应用层剩余验收为 98TAB5 HID 配对及键鼠输入、M5TabOS 和 UIFlow2 的实际蓝牙行为。

### CoreMatrix C158：C61 官方固件运行边界

官方 UIFlow2 v2.5.4 原镜像在原生隔离 Device Service 和独立 C61 浏览器 WASM
中通过离线启动。已观察到 36 像素启动画面、216 字节 USB REPL 输出、PM1 按键
和 TM1680 点阵变化。[原生摘要](../tests/firmware/corematrix_backend_feasibility/stock-startup-summary.json)
及[浏览器摘要](../tests/firmware/corematrix_backend_feasibility/browser-qualification-summary.json)
分别记录同路径证据。

esp32sim 候选通过同一原版固件的 Device Service 和浏览器验收。
单独的 ESP-IDF 探针识别 8 MiB Quad PSRAM 并验证 7 MiB 写读。旧 QEMU
[来宾堆查询](validation-ledger.md#2026-11-19-corematrix-原版浏览器外部堆)
记录 32 KiB 写读通过及 1 MiB `MemoryError`。

原生来宾已验证 PM1 定时断电及重启、BMI270 唤醒、microSD 文件读写和数字蜂鸣器输出。
官方 UIFlow2 v2.5.5 经 C61 MAC、DMA 和 CLIC 中断完成原生 STA 关联、DHCP、
DNS 与受控 SNTP 往返。显式关闭网络与保存的 NVS 配置均已复验。
[原生 STA 摘要](../tests/firmware/corematrix_backend_feasibility/native-station-summary.json)
记录本次 NET-08 关闭范围。剩余验收覆盖 BLE、云端配对、物理 RF，以及浏览器的
联网、硬复位、存储、音频与断电重启。
`machine.reset()` 经 ROM 的 LP_AON CPU 复位位触发重启。修复前，该寄存器的完整
地址误与 4 KiB 对齐地址比较，导致复位分支不可达。

## 已退役专项

### RUNTIME-09：AtomS3 Lite 工作台首次启动及硬复位后的 SYSTIMER PIF

| 字段 | 当前值 |
| --- | --- |
| 状态 | `RETIRED`（2026-12-09，QEMU 退役） |
| 退役前判定 | `OPEN / under investigation`，根因未确定 |
| esp32sim | 同 Flash 在 esp32sim 冷启和重建 Worker 后执行代码通过。原硬复位场景未验证。 |
| 影响 | browser runtime75、AtomS3 Lite精确工作台Flash、div1/无icount：原多指令首次启动，以及精确oneInsn硬reset新启动 |
| 首次异常 | 工作台ready前Core1 PC `0x403864c3` 触发PIF，EXCVADDR `0x6002306c`，随后guest复位 |
| 后续复现 | MAIN23d/prod-prefix新导出中，精确oneInsn先执行代码并完成48项检查，硬reset新boot再次在同PC/地址触发Core1 PIF |
| 真实指令 | 同Flash IRAM为 `l32i a8,a7,108`，A7=`0x60023000`；普通对齐32位读已映射的 `SYSTIMER_INT_CLR` |
| 模型依据 | read显式返回INT_CLR初值0，write清raw状态并更新IRQ；实际故障transaction/region/TLB/TB恢复元数据未捕获，不能定为缺控制器或固件缺陷 |
| 清理 | 原首启失败与后续oneInsn reset失败各有normal QMP0、零fallback、五pthread归零、六CDP-before-context关闭；held-iframe独立围栏均未捕获 |
| 证据 | [原执行策略调查](evidence/2026-11-04-s3-workbench-execution-policy/README.md)、[发布资格与复位复现](evidence/2026-11-04-pages-rollout-qualification/README.md) |

原关闭条件（历史）：在同精确固件的首次启动及硬reset路径中定位MMIO transaction、
MemTxResult、命中region、TLB、TB恢复元数据与双核IRQ/复位时序，证明修复
作用于已失败路径；补原多指令/精确oneInsn受影响回归，再恢复同候选导出的完整发布门禁。
既有独立通过不覆盖原FAIL，其它型号的PIF/OOB不自动归为同一根因。
另一环境、诊断片段或执行策略的通过均不关闭原C/事务根因。

### RUNTIME-08：Cardputer 工作台硬件复位后 WASM 越界

| 字段 | 当前值 |
| --- | --- |
| 状态 | `RETIRED`（2026-12-09，QEMU 退役） |
| 退役前判定 | `OPEN / under investigation`，根因未确定 |
| esp32sim | 同 Flash 在 esp32sim 重建 Worker 后运行及清理通过。原硬复位场景未验证。 |
| 影响 | browser runtime75、精确 Cardputer-ADV 工作台镜像、原 div1 多指令 TB 的复位路径 |
| 首次异常 | 完成44项编辑器检查、真实红帧和旧执行取消后，第二次 ROM/application 启动触发 pthread `memory access out of bounds` |
| 清理 | normal QMP exit 未完成，engine fallback 为1；实际六个 CDP Worker 消失只证明失败后清场，不是正常退出 |
| 证据边界 | 原始报告未捕获 WASM function/offset 栈；不能套用 StamPLC 的 guest PIF 或直接归因为并发负载 |
| 证据 | [复位调查](evidence/2026-11-04-cardputer-workbench-reset/README.md) |

原关闭条件（历史）：在原精确固件/策略上捕获实际 WASM trap 栈、对应二进制符号与复位
状态，再给出同一路径的受控失败/修复和受影响回归。独立诊断暂未复现、
连续复位通过或另一执行策略通过均不关闭原内存安全缺口；不以普通重试覆盖
首次 FAIL，不把失败后 Worker 消失写成正常 QMP 退出。

### RUNTIME-07：StamPLC 浏览器多指令 TB 下硬件复位后 PIF 异常

| 字段 | 当前值 |
| --- | --- |
| 状态 | `RETIRED`（2026-12-09，QEMU 退役） |
| 退役前判定 | `OPEN / exact execution-policy workaround validated`，根因未确定 |
| esp32sim | esp32sim 同固件工作台硬复位未验证。 |
| 影响 | browser QEMU runtime75下精确StamPLC UIFlow工作台镜像的原多指令TB复位路径；不泛化其它固件 |
| 固件 / runtime | Flash `0b2b9b4f69dba03a7f764499555bdbf5d2e608c9c1c6496369e8d520186fcb5d`；WASM `96ea9f91956aa80926182ed174ea426f3f4c84e96ca58754fa249063fdda5ca1` |
| 首次异常 | 首启/九段程序/红帧及44项已完成检查通过后，QMP hardware reset第二boot在Core1 PC `0x4038a83a`触发`LoadStorePIFAddrError`，EXCVADDR `0x60023008` |
| 地址与指令 | 已实现的SYSTIMER UNIT1_OP；同Flash字节解码为对齐32位`l32i.n a8,a9,4`，不是atomic、错大小或缺控制器证据 |
| 精确策略结果 | 同Flash/runtime、div1、无icount，绑定startup源/required0027后显式`tcg,thread=multi,one-insn-per-tb=on`，首次实际完整编辑器/reset/新epoch源码执行54/54通过；普通QMP与实际6CDP清场通过 |
| 当前边界 | 原多指令TB失败保留；精确策略PASS不证明C/controller/TCI根因修复，不授未知Flash/源/profile或全矩阵/线上 |
| 证据 | [工作台复位策略与未关闭缺口](evidence/2026-11-04-stamplc-workbench-reset/README.md)、[有界summary](evidence/2026-11-04-stamplc-workbench-reset/summary.json) |

原关闭条件（历史）：

1. 保留精确旧profile的首次失败，完成同Flash/runtime下reset-before-program与
   reset-after-program等有界对照，不能跳过硬件reset或降低原检查；
2. 采集实际MMIO事务的命中region、物理/虚拟地址、访问类型/大小、MemTxResult，
   并关联TB restore元数据、TLB和两核reset/IRQ状态，定位多指令路径的实际偏差；
3. 若修C/复位/事务语义，必须有原多指令策略下同一路径的失败/通过对照及受影响
   设备回归；仅oneInsn策略通过不能关闭本缺口；
4. 每个其它固件SHA、startup main.py和profile单独校验与guest验证，不继承本次
   精确策略准入；物理硬件与线上行为保持独立边界。

### CORE2-02：九实例 native-HCI ACK delivery 未稳定

| 字段 | 当前值 |
| --- | --- |
| 状态 | `RETIRED`（2026-12-09，QEMU 退役） |
| 退役前判定 | `OPEN / capacity rejected` |
| esp32sim | esp32sim 同类并发、吞吐与 teardown 尚未验证。 |
| 影响 | Core2 `qemu-unified/core2-native-hci` 的零错峰九实例准入 |
| QEMU 现象 | 两次独立 `9x120s` 均为 `9/9 PASS`，第三次独立批次为 `8/9`；attempt 8 在 `ble_hs_hci_process_ack` PC `0x402630cc` 触发 `LoadProhibited`，随后复位中的 I2S/memset panic 是次生故障 |
| 退役前策略 | 默认 `max-per-device=8` 保持不变；runner 对 concurrency 9 fail closed。当前 tool hash 下两批 `2x60s` 为 `4/4 PASS`，网络重检支持最多三次有限重试，PSRAM 与 network error 分字段记录 |
| 退役前阻断 | 需要在真实 HLI delivery/order 或 guest preallocation 路径修复 ACK 竞态；不得用更长 GATT timeout、降低 PSRAM sweep 数或忽略一次 guest panic 把九实例写成 PASS |
| 证据 | [容量边界](evidence/2026-10-30-core2-concurrent-capacity-boundary/README.md)、[当前工具 hash 双实例重绑](evidence/2026-10-30-core2-toolhash-rebind/README.md)；旧批次与新 service/tool hash 分开记录 |

原关闭条件（历史）：

1. 至少两批独立零错峰九实例运行均 `9/9 PASS`，无 panic、GATT timeout 和
   HLI error；
2. 失败 control 保留，证明修复前后的同一 `0x402630cc` panic 路径；
3. 结果绑定 firmware/ELF/QEMU/runner/service 哈希，并分别记录 PSRAM、
   WiFi、公网、GATT、frame/QOM、pcap 和 cleanup；
4. 虚拟容量结论不外推为物理 controller、RF、cache/PSRAM 或真机。

## esp32sim 模型与夹具后续

### RUNTIME-10：StickS3 固件审查中的 PM1、USB、BLE HID 与 Wi-Fi monitor

| 字段 | 当前值 |
| --- | --- |
| 状态 | `PARTIAL`（esp32sim 已验原版 Evil-StickS3 单帧 Probe Sniffing 和 AirMouseS3 BtnA HID。BLE Data Length Update、配对、加密 ATT、IMU、其它 Wi-Fi 收发、PM1 IAP 与 USB CDC 仍开放） |

下表保存 StickS3 的旧后端证据。2026-12-09 退役 QEMU 专属 TCG、VHCI hook 和 monitor 夹具条件。未验证的同固件对端功能先在 esp32sim 复验。矩阵对尚缺专用
验收的样本返回 `PARTIAL/runtime_model_gap`，保留启动、帧和输入证据。
固件身份以实际上传的 SHA-256 为准。

2026-12-10 的 esp32sim 复验确认原版 Evil-StickS3 v1.5.1-beta 在隔离虚拟电台的单帧 Probe Request 后，用 USB Serial/JTAG 报告 `Found: m5-fixture-07` 并在画面显示同一 SSID。无注入对照保持空列表。RX DMA 已写入而应用未报告的早期失败保留在证据中。同一固件验证了 RX 头 word 0 第 31 位控制驱动的嗅探接收分支。
2026-12-10 的基线观察到原版 AirMouseS3 v1.0 启动，原生 BLE 准入返回 409。
2026-12-11 新模型通过 S3 RWBLE 调度、交换内存及中断源 8 完成原版固件广播、
连接、HID 服务发现和 CCCD 订阅。BtnA 按下和松开产生通知
`01000000` 和 `00000000`。CoreS3 ESP-IDF v5.5.4 NimBLE 例程在同模型上
完成明文 ATT 读取。虚拟 central 以默认 ATT MTU 运行，仅订阅一个支持 Notify 的
HID Report。S3 Data Length Update、配对、加密 ATT、其它内置 BLE 固件和 IMU
操作仍待验证。
[基线阻断](evidence/2026-12-10-sticks3-monitor/summary.json) ·
[新路径复现](../tests/firmware/s3_ble_link/README.md)

| Issue | 缺口代码与观测条件 | 模型或验证路径关闭条件 |
| --- | --- | --- |
| [#201](https://github.com/m5agent/m5stack-esp-emulator/issues/201) | 旧运行时停在 `FD 1A`。新原生运行时执行 PM1 I²C 升级并从 USB Serial/JTAG 采集 guest 完成标记。长按 PWR 进入 ESP32-S3 ROM 下载，短按恢复 Flash 启动。 | [原固件、坏 CRC 负控与 BOOT_OUT 复验](../tests/firmware/sticks3_pm1/evidence-summary.json)。[固定 CDC 捕获](../tests/firmware/sticks3_pm1/terminal-cdc-evidence-summary.json)把 IN 事务与 SOF 分开，采用统一虚拟时钟；8 个独立原版会话均输出完成标记。墙钟控制组仍有缺失，早期 TCG/guest 失败保留 |
| [#202](https://github.com/m5agent/m5stack-esp-emulator/issues/202) | 旧运行时 TinyUSB 初始化失败。新原生运行时的 Bit Pirate 完成 guest 描述符枚举、CDC 控制传输和 bulk 终端交换。 | [原固件 USB 复验](../tests/firmware/sticks3_usb_otg/README.md)。HID/MSC 交换、主机模式与电气行为需单独验证 |
| [#203](https://github.com/m5agent/m5stack-esp-emulator/issues/203) | 原版 AirMouseS3 v1.0 在 `qemu-ble / sticks3-native-hid` 经 S3 VHCI 完成配对、HID 服务发现和 BtnA 两条报告。默认 UI 矩阵仍保留结构化缺口，原生 BLE 由独立用例验收 | [四次原版会话、控制器计数与 NUS 回归](../tests/firmware/sticks3_native_hid/evidence-summary.json)。其他固件构建、运动输入和物理 BLE 待单独验证 |
| [#204](https://github.com/m5agent/m5stack-esp-emulator/issues/204) | `sticks3_wifi_monitor_not_modeled`。默认矩阵保留原判定 | [隔离夹具](../tests/firmware/sticks3_wifi_monitor/README.md)验证原版扫描及 Evil Probe Sniffing、受控 Action/QoS RX 与有界 TX 捕获。受保护帧、无界捕获与物理 RF 待验 |

原厂 PM1 MCU 指令执行、物理升级与电气、USB PHY、BLE RF 和 Wi-Fi RF
均为 `NOT RUN`。浏览器 WASM 单独验证。剩余工作见
[项目 Backlog](project-backlog.md)。

### RUNTIME-11：C6 BLE 基带、PHY、中断与链路层 CCM（#415）

| 字段 | 当前值 |
| --- | --- |
| 状态 | `OPEN`（NanoC6 原控制器主动扫描、明文及加密 ATT、正常断开和错 LTK 负控通过；独立基带/PHY 事件及中断仍待验证） |
| 影响 | 依赖原生 C6 BLE controller 的固件。已验范围为原生 CLI 和启用 `ble` 的 NanoC6 Device Service 会话。浏览器需要独立取证 |
| 已修复 | `r_ble_hw_encrypt_block` 的 AES-128 ECB 单块 DMA（`0x600A9400`）。原版 MeshCore 越过原 `bt.c:451` 断言。[历史证据](evidence/2026-12-07-unit-c6l-ble-aes/summary.json) |
| 本轮通过 | NanoC6 运行 ESP-IDF v5.5.5 原控制器，经 ROM 的 RFPLL 启停和状态轮询、1 MHz MAC 计数器、SRAM 调度与 TX 描述符，触发 BT MAC 中断源 4。被动接收端在信道 37 / 38 / 39 收到 19 / 19 / 19 个有效 PDU。原版 MeshCore Unit C6L 在同一模式通过广播复验，三个信道计数 27 / 27 / 27。 |
| 主动扫描 | 虚拟中心按 150 µs T_IFS 应答 SCAN_REQ，来宾的 SCAN_RSP 经其自身 RX 描述符返回。CLI 4 秒内 37/38/39 各完成 38 次交换，AdvA 不变、载荷逐字节相符、无从设备断言。Device Service 会话在同一模型上取得每信道 1 次交换。 |
| 本轮通过（连接与 ATT） | 虚拟中心在 30 ms 间隔、150 µs T_IFS 下按 CSA #1 跳频（`36→4→9→…`）与来宾交替收发。来宾应答 `LL_FEATURE_RSP`（opcode 9）与 `LL_VERSION_IND`（opcode 12），中心以 Find-By-Type-Value（ATT 0x06/0x07）、Read-By-Type（0x08/0x09）和 Read（0x0a/0x0b）取得特征值 `48656c6c6f20576f726c642073617973204e65696c`（"Hello World says Neil"）；`LL_TERMINATE_IND` 后来宾打印 `server: disconnected reason=531` 并重新广播。修复点：`0x600A1960`/`0x600A1964`/`0x600A1550[8]` 的实时信息寄存器（`r_ble_lll_sched_get_realtime_info`、`ble_hw_rst_soft_lc_wb`）；连接 RX 游标留在已交付描述符并把 `+20[27]` 解释为「无待收」的取反位；链路状态 `+0` 的 TX 游标按「已暂存缓冲」而非所有权位发送，SN/NESN 取控制器写回值 |
| 本轮通过（加密） | 固定测试 bond 在 NimBLE 初始化默认存储后注册。外设在 `LL_ENC_RSP` 后发明文 `LL_START_ENC_REQ`，中心与外设依次发加密的 `LL_START_ENC_RSP`，双方首帧 MIC 通过。TX 尾描述符完成后由来宾回收，空 PDU 只推进链路序号。Device Service 在同一连接取得加密的 ATT Read Request（`0x0a`）与 Read Response（`0x0b`），计数器均为 3，特征值为 `Hello World says Neil`。错 LTK 导致首帧 CCM DMA 校验失败，来宾以 `0x3D` 断开并恢复广播。 |
| 链路层 CCM | `0x600A9400` CCM 内存搬运路径使用来宾写入的源地址、计数器、方向、IV 和 key。首个中心响应由来宾请求 AES DMA 校验，后续数据由链路控制器校验。Bluetooth Core Vol 6 Part C 的派生密钥与双向 CCM 向量通过，以 OpenSSL 对本次空口密文独立复算亦通过。 |
| RFPLL 电荷泵 | 完整 BLE 模型中，按来宾启动写入与模拟周期完成 `rfpll_chgp_cal` 的 `0x62:0x0E[7]` 轮询。NanoC6 coex 从 100 次超时改为首次轮询完成，后续 Wi-Fi/ATT 通过。[校准前后证据](evidence/2026-12-11-c6-ble-irq-routes/summary.json) |
| 当前缺口 | 固定 NanoC6、MeshCore、coex 与 Tab5 2.12.6 样本只清零源 5/6/9/10，四路保持 `OPEN`。后续需获取能配置 `BT_BB`、`BT_BB_NMI`、`BLE_TIMER` 或 `BLE_SEC` 的样本。[各源的配置与下一触发点](evidence/2026-12-11-c6-ble-irq-routes/README.md)。浏览器、SMP 配对、加密暂停及其他固件路径需要独立验证。 |
| 证据 | [#415](https://github.com/m5agent/m5stack-esp-emulator/issues/415) · [广播证据](evidence/2026-12-09-c6-ble-advertising/summary.json) · [主动扫描与会话证据](evidence/2026-12-09-c6-ble-link-layer/summary.json) · [连接与会话证据](evidence/2026-12-10-c6-ble-connection/summary.json) · [加密会话证据](evidence/2026-12-10-c6-ble-encryption/summary.json) · [设备本地复现](../tests/firmware/nanoc6_ble_link/README.md) |

C6 PHY 的公共 `rf_init` 调用电荷泵校准。完整 BLE 开关限定的是模拟器的
校准模型覆盖。BLE-off 路径沿用原模型，校准完成语义与时序仍待验证。
首版候选在 BLE-off 启用该握手后，ESP-Hosted SDIO 缓冲耗尽夹具未满足
固定的 4,271 ms DHCP 串口断言。后续需用同镜像对照校准读回、SDIO
TOKEN1 轮询与 DHCP 进度，并以可获得的硬件参考确认完成时序。
[首版失败记录](evidence/2026-12-11-c6-ble-irq-routes/summary.json)

关闭条件：

1. 获取能路由源 5 / 6 / 9 / 10 的来宾镜像。按驱动及寄存器证据补齐实际使用的基带或 PHY 事件，在同一会话验证 pending、IRQ handler、清除与后继业务，以及屏蔽或无事件负控。
2. ~~用同一原版控制器固件与受控对端验证主动扫描、连接和数据交换。~~（2026-12-10 两轮完成：扫描、连接、明文及加密 GATT 读取、断开）
3. ~~用 Core CCM 测试向量或真实加密链路验证密文与 MIC。~~（2026-12-10 完成：双向握手、加密 ATT、错 LTK 负控）
4. 物理 RF、时序和电气行为保持独立验证。

### RUNTIME-02：C6 Zigbee/802.15.4 身份与生命周期

| 字段 | 当前值 |
| --- | --- |
| 状态 | `OPEN` |
| 原版 NanoC6 light | `PASS`（virtual-device validation） |
| 影响 | NanoC6 及后续依赖 ESP32-C6 IEEE 802.15.4/Zigbee 控制器的固件 |
| 冻结 QEMU 历史 | `Zigbee_main` 阻塞并触发 task watchdog；当前 QEMU C6 profile 没有对应 radio/controller 数据面 |
| 冻结 esp-emu 历史 | 0.50.0 的 `--thread-sim` 能转发双向 802.15.4 帧；源码构建的 C6 switch/light 对已完成组网与 steering 启动，但未完成 commissioning/join 或 On/Off 命令 |
| 冻结后端退役条件（2026-12-09） | 缺少可验证的 MAC ACK/commissioning 语义；公开 M5Burner Zigbee bin 的 ELF SHA 没有匹配文件，因此不能用 `--thread-sim` 直接验证该公开样本 |
| esp32sim 复验 | C6 MAC 四组 multipan bank 提供两个 extended-address 字的 MMIO 回读、写入与 RX 过滤。原版关联源地址、MAC 字及 ZDO IEEE 响应一致。双租约通过加入、On/Off、ZDO Mgmt_Leave、重入及 GPIO20 WS2812 蓝灯验证。[同固件证据](evidence/2026-12-09-nanoc6-zigbee/summary.json) |
| 共存 R1 | ESP-IDF v5.5.5 在同一 NanoC6 会话取得 DHCP、四个 ICMP 回包、BLE 连接和零 ATT 错误的读取。校正轮以 pcap 的 DHCP ACK 校验串口租约和 ping 网关，主试验及两路负控 PASS。原 `192.168.4.2` 判据 FAIL 保留为夹具判据错误。[夹具和探针](evidence/2026-12-11-c6-wifi-ble-coex/README.md) |
| 待验证的共存控制器路径 | `0x600AF008` 和 `0x600AF018` 经寄存器 RAM 写入及回读，`0x600AF024` 无访问。来宾写入 `0x600AF400–0x600AF4D8` COEX 区间并对四组定时器字段执行读改写。Wi-Fi 时片和优先级访问落在 `0x600A4CA8`、`0x600A4DD8` 和 `0x600AD000`。本夹具的协议收发无需新增模型，定时器到期和共享时隙的语义仍待验证。 |
| 共存 R2 | 固定 NanoC6 负载把 Wi-Fi MAC 描述符时间戳、UDP pcap 和 LE 1M PDU 对齐。COEX 时钟开启时，ROM 定时器写入两种装载，取消控制可读回。到期、grant/release 和 Wi-Fi 时长仍缺可执行参考，仲裁保持 `OPEN`。[量测与复现](evidence/2026-12-12-c6-coex-r2/README.md) |
| C6 STA 软件共存发送排队 | 双栈 R2 的来宾提交 600 次，仅 TX DMA 598 次，缺固定尾部事务 598/599。所有已捕获请求取得回复。来宾 RTT 中位/p95 约 10.25/51.22 ms，Wi-Fi 单路为 0.260/0.264 ms。启用 NimBLE 时，分时对照在 BLE 连接前已出现约 60 ms 的 TX DMA 间隙和随后的成批发送。无中央对照的固定库方案为名义 102.4 ms 周期与 50/50 相位。来宾每约 105 ms 开一轮 Wi-Fi 窗口，`ets_timer` 实际装载 46.2 ms 的单次告警。超时回调清除活动标志，来宾随后把 TX 留在软件队列，距下一轮约 58.8 ms。加上窗口边缘的发包间隔，出现约 60.06 ms 的 DMA 间隙。分时组 29 次告警由源 59 → CPU IRQ 5 进入 ISR，目标到 ISR 仅 0.75 µs。软件回调先于 COEX 组 0 名义到期。回放按已知尾部签名和已收到请求的 RTT 分布报告 `EXPECTED-FAIL`，600 TX 与 RTT p95 ≤ 1 ms 的严格检查仍为 FAIL。待用同一 NanoC6 镜像验证真机广告和连接两种状态的 TBTT、`0x600AD000` 电源/TSF 读数及尾包出队。[时片时序与复跑](evidence/2026-12-12-c6-coex-r2/README.md#第二次独立复核) |
| 共存中断 | Wi-Fi MAC 和 BT MAC 的收发及中断已有证据。源 8 在 R1 和 R2 的矩阵写入只有启动清零，pending、投递和应答待使用该路由的实际来宾。源 5/6/9/10 见 RUNTIME-11。 |
| 证据 | [`cross-vendor-runtime-model-gaps.json`](../tests/firmware/evidence-2026-10-24-cross-vendor-runtime-model-gaps.json)、[`c6-zigbee-thread-sim-feasibility.json`](../tests/firmware/evidence-2026-10-24-c6-zigbee-thread-sim-feasibility.json) |

关闭条件仍以真实来宾驱动和控制器数据面为准。新固件须按实际需要验证 MAC/基带、
DMA 和中断，并核对加入、收发与离网的完整生命周期。未支持的路径保持
`runtime_model_gap`，Wi-Fi/BLE 共存单独取证。上述 NanoC6 验收绑定原版 light、
协调器、板型和运行时。

断开对端转发的负控启动扫描。早期冻结后端的 watchdog 与 commissioning 结果保留在历史证据。原 `run_feasibility.py` 对端实验随旧后端退役。

## 历史已关闭缺口补充

### RUNTIME-03：scheduler/DPORT、classic RMT、legacy WDT 与 stock startup 已闭环

| 字段 | 当前值 |
| --- | --- |
| 状态 | `FIXED`（virtual-device stock startup） |
| 修复进度 | controller-to-physical-bus routing `FIXED`；minimal probe 的 `CCOMPARE == CCOUNT` equal-deadline `FIXED`；TIMG WDT level IRQ 语义由 `0095` 修正为 `LEVEL_INT_EN` 独立门控，legacy task watchdog ISR 可投递；stateful SSI 批量数据面 `VALIDATED`；统一 handoff timeline `VALIDATED`；`0064` 修复 pending SPI/INTMATRIX remap；`0065` 关闭单线程 TCG slice 导致的 high-priority DPORT handoff deadlock，五轮首启动 `5/5 PASS`；`0066` 补经典 ESP32 RMT，移除 Neopixel translator 初始化失败并让 legacy Serial 到达 `APIKEY`；VFS/WiFi fixture 校正后 `qemu-wifi` 120 秒已执行注入的 `/flash/boot.py`；`0068` 修复 legacy HSPI/SPI2 panel routing；`0069` 修复 protected WDTFEED 语义；`0075` 排除 RDSR WIP/busy 错误并把 pre-BOARD 成本定位到 scheduler/list 跨核锁竞争；`0086` 修正 episode 诊断的 `Bad icount read` 并测得长持有区间；`0088` 证明 100 ms RR 放大 contended CAS；`0092` 修复 cache-disabled 窗口的 WiFi level IRQ；`0093/0094` 修复 classic WiFi virtual time 与 station 数据面；`0095` 用同一 public firmware 三次独立 normal-WDT Device Service 运行稳定越过原 stage-1 reset，并保持原厂 API Key startup UI 运行到 guest virtual 300 秒以上；setup/REPL 的独立交互与完整 factory application 流程仍未单独验收 |
| 影响 | Core2 官方 legacy UIFlow、FactoryTest，以及 long-synchronous flash/partition-read workload |
| I2C 根因 | AXP `0x34` chip id `0x4a` 读取成功；controller trace 进一步证明旧固件在 `/machine/soc/i2c0/i2c` 上访问 AXP 和 RTC address `0x51`，而旧板模型只把 AXP/INA 挂在 controller 0，把 RTC/touch/IMU 挂在 controller 1。`0x51` 的 `start_rc=1` 由 controller-to-physical-bus routing 拆分直接解释 |
| I2C 修复 | `0031-core2-shared-board-i2c.patch` 将两个 controller register block 都路由到唯一物理 GPIO21/22 board bus，器件只挂一份 |
| Timer 根因 | 最小探针在 `CORE2_FLASH_IPC_READ_START` 后捕获到 timer ISR 写入 `CCOMPARE == CCOUNT`。旧 QEMU 用无符号减法把它解释成 `2^32` ticks；Core2 下一次 timer 中断因此被推迟约 26.8 秒，超过 interrupt-WDT 窗口，随后两个 CPU 都停在 idle |
| Timer 修复 | `0034-xtensa-ccompare-equal-deadline.patch` 只把相等期限安排到下一 CPU cycle；其他 delta 仍保留原 32 位回绕语义，不增加 catch-up、trace 或 timeout 放宽 |
| WDT level 根因 | `0032` trace 捕获到 `INT_ENA=0x00000002`、`INT_RAW=0x00000004`、masked status `0` 时未投递 WDT level。Legacy ESP-IDF 3.3.5 通过 `esp_intr_alloc(ETS_TG0_WDT_LEVEL_INTR_SOURCE)` 注册 task watchdog，并设置 `WDTCONFIG0.LEVEL_INT_EN`，但不写 `INT_ENA.WDT`；`0035` 把 WDT line 错按普通 `INT_RAW & INT_ENA` 语义门控，导致 stage-0 ISR 不可达，随后 stage-1 系统复位 |
| WDT level 修复 | `0095-esp32-legacy-wdt-level-delivery.patch` 保留 `INT_ST = INT_RAW & INT_ENA` 和所有非 WDT source 的 mask 行为，仅让 WDT level output 在 `LEVEL_INT_EN=1` 时跟随 `INT_RAW.WDT`，WDT edge 路径不变。三次同一 firmware/QEMU 的 normal-WDT Device Service 均观察到 `int_ena=2/int_raw=4/int_st=0`、level raise、`WDTFEED` 和 `INT_CLR=4` 的连续中断链，原 `15.55 s` stage-1 reset 未再出现 |
| QIO 修复/诊断 | `0036-ssi-transfer-buf.patch` 增加通用 byte-buffer SSI 接口和 m25p80 `STATE_READ` 快速路径，保留 command/address/dummy/CS/wrap 状态；前 512 个 64-byte 批次与原逐字节路径完全一致，Core2 UIFlow2 外设组 `6/6 PASS`。临时 `blk_pread` 与 SSI 字节一致，但绕过状态机；旧 REPL 观察在当前重建 120 秒窗口中未复现 |
| cross-core 诊断 | 关闭 WDT reset 后，直接 state trace 观察到 flash-op `can_start`/`complete` 和 cross-core reason 反复在 0/1 间变化；CPU0 会多次位于 `spi_flash_op_block_func` 等待路径，CPU1 位于 cache/DPORT 或任务切换路径。该阶段排除了永久 handshake deadlock，并曾把累计同步 handoff 吞吐列为候选；后续 WDT-off 45/120 秒 late-state 证明 Flash/SSI 活动有终点，候选已退役 |
| handoff timeline | `0037-esp32-handoff-trace.patch` 用默认关闭的 `M5SW_ESP32_HANDOFF_TRACE` 把 virtual time、CPU、guest PC、cross-core、DPORT cache、SSI transaction、UART IRQ 与 TIMG WDT 写入统一格式。早期 normal-WDT 配置曾在 TG1 最后一次 feed 后 `800,000,000 ns` 进入 stage-0 timeout；该结果保留为历史 trace 配置证据，不作为当前固定路径 |
| PC 地址审计 | 早期 1 ms PC 采样对照复现过固定 800 ms gap，但 reset 提前。`audit_elf_bin_mapping.py` 对 public legacy v1.15.4 BIN 与 local UIFlow2 v2.5.3 ELF 做同 VMA 字节比较，CPU0 `0x400843ac/af/b1` 三处全部 mismatch，因此 `uart_rx_intr_handler_default` 与 `mp_execute_bytecode` 符号映射被拒绝 |
| PC 当前解释 | 地址簇本身仍来自同一 public BIN。BIN 自身在 `0x400843ac` 附近读取/写入 cross-core、DPORT `0x3ff000e8/e4` 与 Flash/cache handoff 状态，和旧 IDF cache-disable 控制流一致；但没有 matching ELF/MAP，不能命名精确函数或证明具体等待对象。UART storm 解释撤回 |
| exact-time freeze | `0038-esp32-handoff-pause.patch` 用 `M5SW_ESP32_HANDOFF_PAUSE_NS` 在指定 virtual time 发 `SIGSTOP`，不启用高频 PC sampling。14.800 s 早窗口两核 PC 不固定；15.301 s 晚窗口 CPU0 `0x40087980`、CPU1 `0x40084484`，CPU1 `INTSET=0x40`、`interrupt_request=HARD`。BIN 源码形态与旧 IDF `spi_flash_op_block_func` complete wait 和 cache handshake 一致，证明晚窗口不是 UART，但仍未证明哪个 restore/SSI/DPORT 操作未返回 |
| exact-time state sweep | `0039-esp32-handoff-state-dump.patch` 在 pause 前直接记录两核 PC/IRQ 状态、`0x3ffc7ec8/c9`、`0x3ffc7750/54`、DPORT cache、cache-sync、SSI 和 cross-core counters。14.8/15.3/15.9 s 三轮中 CPU0 前两轮均停在 `0x40087980`，CPU1 在 15.9 s 已进入不同路径；cache-sync calls `16144→16180→17444`，changed-page 累计停在 `6679`，SSI transactions `6984→6998→7506`、cross-core writes `40274→40566→43584` 继续增加。两核永久停止被排除 |
| completed handoff setter trace | `0040-xtensa-handoff-pc-trace.patch` 只记录显式 BIN-bound setter PC。normal-WDT 首轮在 `5.913935 s` 出现 stage-0 timeout，`15.914787 s` 首次 reset；reset 前 complete/can-start 的四个 setter 计数为 `4,377/4,377/4,377/4,376`。说明 cache handoff 反复完成；旧“永久 deadlock”解释不支持，剩余问题是大量完成周期为何仍未产生足够应用进度 |
| WDT liveness 3x | `run_wdt_liveness.py` 关闭 PC trace，保留 TIMG verbose trace，通过三个独立 Device Service lease 观察同一 firmware。TG0 stage-0 在 `5.9107-5.9226 s` timeout 且中断被 mask；TG0 stage-1 在 `15.9119-15.9266 s` 触发首次 reset。TG1 每轮完成 `6,618-6,807` 次 feed，最大相邻间隔 `8.478-10.410 ms`，最后 feed 距 reset `1.779-4.271 ms`，`0` 次 TG1 timeout；stage-0 后没有 TG0 feed/reconfigure/protect 写入。三轮分类统一为 `BOOTLOADER_TG0_STAGE1_RESET_WITH_TG1_LIVE`，历史 `800 ms` TG1 gap 当前为 `NOT_REPRODUCED` |
| WDT-off late state | `0041` 增加 A0-A15、PS、对象前向指针和有界 stack dump。WDT-off 45/120 秒两个独立 lease 均停在 CPU0 `0x4026306e` halted waiti、CPU1 `0x40100049` running spin；cache-sync calls `49,848`、changed pages `45,847`、state updates `49,265` 和 SSI `22,554` transactions / `671,936` RX bytes 在两次 snapshot 中完全相同，最后 Flash/SSI 活动约 `43.91-44.00 s`。cross-core writes 从 `123,476` 增至 `139,094`。BIN-bound 反汇编把地址绑定到 LVGL 7 `lv_refr_vdb_flush`：`A2` 是 `lv_disp_buf_t`，`A2+24` 是 `flushing=1`；`A10` 是 display driver，`A10+28` 是 `wait_cb=0`，两个 buffer 均有效 |
| LVGL flush callback | `0x40174758` display `flush_cb` 在 50 秒 WDT-off PC trace 中于 `44.198632 s` 调用一次；本应调用 `lv_disp_flush_ready()` 的 `0x40174884` completion callback 没有出现，黑帧 SHA 不变 |
| SPI IRQ completion model | `0042` 补上 `SPI_SLAVE.TRANS_DONE/TRANS_INTEN` 和 SPI IRQ level，并记录 `trans_done=1/trans_inten=1/level=1`；该 50 秒窗口内 completion callback/`lv_disp_flush_ready` 未观测。后续 `0095` 关闭 normal-WDT startup；display completion 仍按任意应用路径单独验证 |
| SPI pending remap | `0064` 为 interrupt matrix 保存输入 level，并在 mapping 写入时重新计算 CPU external-interrupt outputs。独立 ESP-IDF SPI3 probe 在同一固件/ELF 上从 pre-fix callback timeout 变为 fixed `3/3 PASS`，显式覆盖 pending source remap、`TRANS_DONE && TRANS_INTEN`、guest post callback 和 queued-result completion。该结果修复通用 SPI/INTMATRIX 子缺口，但 legacy `UIFlow_Core2 v1.15.4` 仍没有非空应用帧 |
| DPORT high-priority handoff | `0065` 跟踪每个 CPU 的 Xtensa level-4/5 handler：handler 在 `memw` 发布 start flag 后让出 TCG slice，sender 经 `retw` 返回 end 路径时再次协作；level-5 返回 level-4 时不清 active，离开 level 4、RFI/RFE 与 reset 才清除。guest 指令、virtual time、中断级别和协议 flag 未修改；状态机只在 TCG icount 启用时工作。五轮独立 early-state 在 `5.000000002-5.000000031 s` 结束，`5/5 PASS`，消除 CPU0 等 start/CPU1 等 end 的调度诱导死锁 |
| Classic ESP32 RMT | `0066` 实现 `0x3ff56000` legacy RMT 的 8 channel、寄存器、2 KiB RMTMEM、`conf0.mem_size` 读回、memory-mode TX、threshold、`TX_END`、INTMATRIX source 47 和有界 symbol capture。修复前 `mem_size=0` 导致 `RMT translator buffer create fail` / Neopixel `OSError`；修复后 trace 四次捕获 channel 7、每次 49 symbols，Serial 到达 `BOARD NAME`/`APIKEY`。只证明控制器内存 TX 初始化，不证明 GPIO waveform 或电气时序 |
| VFS/WiFi fixture 校正 | 通用 LittleFS 镜像不被 legacy guest 接受，guest 会重新格式化正确的 `vfs` 分区；改用 UIFlow checkout 自带 `littlefs2` packer 后注入的 `/flash/boot.py` 首次可执行。裸 QEMU 诊断尚未传 `misc.esp32_wifi` NIC，guest 会在 `0x60033d24` 的 `WIFI_DMA_OUT_STATUS` alias 缺少后端状态。`/api/v1` 的 `qemu-wifi` + matching VFS 在 120 秒执行到 `CORE2_LEGACY_VFS_BOOT`，CPU0/CPU1 为 `0x40249c5d/0x400e1ffd`，旧 `0x40100049` late wait 未复现；setup/main 和 nonblack frame 仍 `NOT REACHED`/`FAIL` |
| Dual-SPI panel routing | 公开 legacy `display.TFT` 默认选择 ESP32 HSPI/SPI2，而板级模型只把 panel sink 接到 VSPI/SPI3；负控有 `412` 次 legacy DMA `addr=104` 写落在非面板控制器、面板 `0` 次。`0068` 将同一面板同时接到 SPI2/SPI3（DC15），Device Service `qemu-wifi` 的 legacy `m5stack`/`lcd` probe 得到 `320x240`、`1422` nonblack pixels、`2` colors；Python API 完成不等于原厂 startup UI 完成 |
| Core2 M5UI panel DMA | `0074` 修复 classic ESP32 panel flush 的 DMA descriptor + CPU data-register 双消费。修复前 48 个 `320x10` strip 应写 `6,400` bytes、实际写 `12,736`，20x60 image window 应写 `2,400`、实际写 `4,736`；修复后 54/54 RAMWR window exact。同一 hash-pinned candidate 的 state `4/4` 与 triangle/image `2/2 FRAME_PASS`，最终 frame `5a074d29…`。MADCTL、rotation 和 READY 后延迟三个控制均未消除修复前条带 |
| WDTFEED protection | ESP-IDF v4.4.8 的 `wdt_hal_feed()` 直接写 `TIMG_WDTFEED`，不会先解锁 `WDTPROTECT`；旧模型把 `A_TIMG_WDTFEED` 整体放在保护条件内。`0069` 只把 feed 路径移出保护条件，配置写入仍要求 key。C 合同和 patch reverse-check PASS；同一 legacy 固件 60 秒正常 WDT 仍在 `7.2528 s` stage-0、`17.2528 s` stage-1 reset，因此该修复是模型语义正确性，不是 startup UI 修复 |
| UART virtual-clock alignment | `0070` 在默认关闭的 `M5SW_UART_TRACE` 中记录每个 TX byte 的 `qemu_clock_get_ns(QEMU_CLOCK_VIRTUAL)`；`run_pause_sweep.py` 将字节重组为带起止虚拟时间的完整行。WDT-off 80 秒中 banner `2.77 s`、BOARD/APIKEY `55.00 s`、boot.py `77.11 s`；状态点两核仍运行，SSI `104,061` transactions、cross-core writes `432,918`。normal-WDT `shift=5` 仍在 `17.2529 s` reset，显式 `shift=2` 在更长墙钟窗口中仍于 `15.5609 s` reset 且未到 BOARD NAME；降低 accelerator 不能作为产品修复 |
| pre-boot phase profile | `run_pause_sweep.py` 新增显式 `--pc-sample-ns`、`--uart-trace` 和 `phase_profile`，修复 UART parser 未启用 trace、PC sampling 元数据恒为 `NOT RUN` 的工具缺口。50 ms 采样 1,599 点的 WDT-off 80 秒控制中，CPU0 31.0% 在 `0x4026306e` waiti、60.4% 在 `0x40087980..8e` handoff 簇；SSI 聚合计数为 103,058 transactions / 3,181,984 RX bytes（平均约 30.9 bytes/transaction），最后记录的 command/payload counter 为 `0xBB/64`。verbose trace 采样间隔 1024，只捕获 108 个 transaction-begin（95 个 `0x05` status read、2 个 `0xBB` 64-byte read、10 个 `0x00`、1 个 `0x02`），全量 command/length 分布仍未知。normal-WDT 仍 stage-0 `7.2536 s`、stage-1 reset `17.2536 s`，TG1 live。全部 high-priority memw/retw、CPU1-only、cross-core-write、SPI-TRANS_DONE 立即切核控制都被否定并丢弃；下一项增加 controller 级聚合直方图并定位 guest driver 请求分布 |
| SSI transaction profile | `0071` 在默认关闭的 handoff metrics 中增加完整 16-bit command、RX-length 和 completion→next-command gap 聚合，并在冻结点输出；runner 校验 command/length 总数等于 transaction 数、gap 总数等于 `transaction-1`。关闭 PC sampling 的同 SHA WDT-off 80 秒控制得到 `104,302` transactions，其中 `0x05` RDSR `49,489`、`0xBB` 64-byte Fast Read `49,586`；RX length `1` 为 `53,054`、`64` 为 `49,586`。`104,301` 个 command gap 合计 `79.699109375 s`，分布集中在 `1-10 us`、`100 us-1 ms` 和 `1-10 ms`；PC sampling 开启时分布和计数相近。结果排除“采样漏掉单个超大 controller 传输”的解释，证明主要工作预算位于 guest 两次 command 之间；command-length 联合配对和具体 guest driver 函数仍未定位 |
| SSI command correlation | `0072` 增加 command-length 联合键、按 command 的 gap 和 command transition；三个有界稀疏表均有 overflow。同 SHA 80 秒控制中 `0x05/1` 为 `50,071`、`0xBB/64` 为 `49,882`；主循环 `0xBB→0x05` `49,582`、`0x05→0xBB` `49,600`。`0x05` 前 gap `65.670563678 s`（`82.398%`、平均 `1.3115489 ms`），`0xBB` 前仅 `0.152263360 s`（`0.191%`、平均 `3.05 us`）。联合、per-command 和 transition 总数分别等于 transaction 或 `transaction-1`，overflow 全为 `0`；normal-WDT 仍 `17.249440926 s` reset。当前预算已定位到 64-byte read 后、下一次 status read 前，但具体 guest driver/IRQ 函数仍未命名 |
| SSI command issuer PC | `0073` 增加 command/CPU/transaction-issuer-PC 稀疏表和 overflow；只输出于显式 freeze。同一 frozen QEMU `e2efbc67…` 的 WDT-off 80 秒控制得到 `105,161` transactions，PC 表总数同为 `105,161`、overflow `0`。`0x05` `49,972` 次中 `49,961` 次来自 `0x4006222c`，该地址位于 IDF ESP32 ROM `esp_rom_spiflash_read_user_cmd=0x400621b0` 与 `esp_rom_spiflash_read_status=0x4006226c` 之间；`0xBB/64` `49,783` 次中 `49,452` 次来自应用 segment 5 的 `0x40093b57`（offset `0x167f`）。没有 matching legacy ELF/MAP，不能命名精确应用函数。同 QEMU normal-WDT 仍在 `17.253607230 s` reset，TG1 live、零 timeout |
| Status/CAS correlation | `0075` 在显式 freeze 中记录 `RDSR(0x05)` 状态字节、前序 `0xBB/64`、cache-counter delta、PS/IRQ，以及有界 `s32c1i` PC/caller/lock/old-owner/holder-PC 桶。同 SHA 20 秒 WDT-off 控制中 status 仅出现 `0x00`/`0x02`，bit0 WIP/BUSY 全为 `0`；主要 gap 仍位于下一次 status read 前。CAS 汇总确认 `0x3ffbf2cc` 的跨核锁竞争，而不是 old-owner 值损坏。默认 normal-WDT 与 failed-CAS slice-yield 控制分别在 `17.24849 s`、`17.24893 s` 触发相同 TG0 stage-1 reset，后者被否定为修复。PC 仍是 BIN-bound 地址，未用不匹配 ELF 命名 |
| CAS hold episodes | `0086` 在 `0075` 的默认关闭 handoff trace 上增加按 CPU、lock、attempt 和 duration 聚合的跨核 CAS episode；在 no-I/O TB 中跳过 virtual-clock 采样，避免诊断自身触发 `Bad icount read`，不改变 guest 指令或 CAS 结果。同 SHA 的 normal-WDT/WDT-off 10 秒 freeze 分别得到 `238/253` 个区间；`0x3ffbf2cc` 为 `162/166` 个、累计 `6.743534018/6.600981470 s`、最长 `482.823328/581.176638 ms`。BIN 指令结构与 public ESP-IDF v3.3.5 匹配为 `xTaskQueueMutex`，主要 waiter 是 `xTaskIncrementTick`/`vTaskSwitchContext`；第二个热点 `0x3ffb7ab0` 是某 `Queue_t + 76` 的 mux，但 matching application ELF/MAP 仍缺失。失败 CAS yield 在 10 秒把 task-queue 等待从 `6.601 s` 降到 `0.446 s`，但 15 秒时主要预算转移到 queue mux（`0.825→4.534 s`），总 episode 仍约 `5.4 s`，正常 WDT reset 边界不变。这否定“yield 完全无效”，也证明它只是重分配等待而非完成修复；host-vCPU 调度延迟与实际 guest 长临界区仍待区分 |
| Contended-CAS RR attribution | `0088` 在真实跨核 failed S32C1I 后缩短下一个单线程 RR quantum 到 `1 ms`；默认关闭，guest CAS、lock owner、icount、WDT deadline 和 peripheral path 不变。同 binary 5 秒 WDT-off A/B 将 CAS `1,070,625→91,465`、contended `984,964→2,702`、episode time `2.239772672→1.017736288 s`，CPU0 从 `0x40087986` handoff-spin 簇移到 `0x400951fe`，而 SSI `0x05`/`0xBB` 只差 8。20 秒控制在两 lane SSI 计数相同时仍把 episode time 从 `15.330116502 s` 降到 `10.449083200 s`。`100 us` 未能带来更好的 guest 位置，因此保留 `1 ms`。normal-WDT control/candidate 仍在 `17.249535709/17.248020126 s` 触发同一 TG0 stage-1 reset，说明它是重要调度放大器而不是启动修复 |
| IPC/flash handoff attribution | 三次同 SHA、同 QEMU、normal-WDT 的 `17.200000 s` bounded-stack freeze 均让 CPU0 停在 `0x40087980..8e` 的 `spi_flash_op_block_func` 等待循环，`A9=0x3ffc7ec8`，稳定栈为 `0x400889c4`/`0x40087950`；CPU1 分别在 `0x40084312`、`0x4008448a`、`0x40095c5c`，并另一次捕获到 `xQueueGenericSend` 的 `A0=0x801ec834` IPC 返回点。BIN 控制流与 public IDF source shape 匹配，但无 exact legacy ELF/MAP。默认 1024 分频 trace 的 begin/end 不能配对；runner 新增显式 `--trace-sample`，2 秒全量控制中 13 对事务均为同步 `0 ns`，排除“单个事务耗时 0.4 秒”的采样误读。normal-WDT、startup UI 和应用帧仍未修复 |
| Flash handoff episode budget | `0089` 让 BIN-bound `M5SW_XTENSA_PC_TRACE` 在匹配 PC 前调用 `translator_io_start()`，并保留 helper 的 `can_do_io` fail-safe，修复 deterministic `-icount` 下的 `Bad icount read`。两次独立 normal-WDT 50 秒 wall-time 运行都在 reset 前完成 `12,645/12,693` 个 handoff episode；CPU1 block wait 累计 `9.851852864/9.828771008 s`，约为 reset 预算 `57.1%/57.0%`，单次 p50 `782/782 us`、最大仅 `6.66/6.78 ms`。两次 episode 频率约 `733-736/s`。这否定单个长 handshake deadlock，并把下一优化入口定位到高频正常 handoff 的累计成本；normal-WDT、startup UI 和应用帧仍 `OPEN` |
| Handoff issuer/phase attribution | 30 秒 wall-time 控制到达约 `10.97 s` virtual，记录 `8,234` 个完整 handoff：`6,806` 个各含一条 `0x93b57` fast-read issuer 和一条 `0x6222c` status issuer，平均 wait `860.591 us`；`1,342` 个完全无这两类 issuer 的 episode 仍平均 `888.354 us`。短窗 initiator phase split 的 `1,974` 个 episode 中，`0x40087a25 -> 0x40087a31` 的 IPC source shape 平均 `615.595 us`，远大于 poll、suspend、priority、两级 cache-disable、Flash work 等阶段；说明固定成本主要位于跨核 IPC wakeup/返回。`100 us` CAS quantum 和临时 `can_start` immediate-yield 候选均无改善并已丢弃。normal-WDT、startup UI 和应用帧仍 `OPEN` |
| deterministic timing sweep | 同一 public legacy firmware、最终 QEMU `568079f3…`、matching VFS 和 `runtime=qemu-wifi` 下，仅调整 deterministic `-icount` shift 与既有 per-vCPU cap。`shift=2` + `1 us` 在 normal WDT 下于 `4.659620404/4.660179256 s` 输出 BOARD/APIKEY，并在 `8.340878020-8.504887849 s` 执行完原厂 boot.py；`shift=3` + `1 us` 为 `8.384395696/8.385523896 s` 和 `14.191426034-14.380873848 s`。两者都没有 factory UI，frame 仍为 `57580743…` black PNG。默认 `shift=5` + `10 us` 仍保持既有 `17.242875841 s` normal-WDT reset 边界，因此 timing 控制不是产品修复 |
| post-boot app wait | `shift=2` + `1 us` 的 WDT-off 15/20 秒独立控制具有相同 serial SHA、双核 Waiti `0x4026306e`；20 秒快照最后一次 Flash/cache sync 停在 `9.358926093 s`，SSI/cache counter 不再推进。FRC timer trace 仍记录到 `9.277506536 s` callback，否定“所有 timer 停止”。显式 UART 诊断在 guest virtual `9.267433433 s` 捕获 `wifiWebCfg.py:84 _thread_task -> menu/wifi.py:22 -> m5stack_ui.py:526`，把当前下一阻断定位到 boot.py 之后的 WiFi 配置/UI 初始化，而不是 Flash scan。UART 输入只用于采样已有等待状态，不是产品路径 |
| TIMG feed rescheduling | `0091` 把 watchdog stage timer 从 `timer_mod_anticipate_ns()` 改为 `timer_mod_ns()`。anticipate API 只允许 deadline 提前，`WDTFEED` 将阶段重置到 0 后不能替换掉更早的旧阶段；普通 mod 才能让成功 feed 推迟 pending stage。patch 正向/反向合同、protected-feed 与 status/CAS 回归 PASS；该里程碑的长窗 stage-1 reset 后续由 `0095` 关闭。见 [feed-reschedule 证据](evidence/2026-10-30-core2-timg-feed-reschedule/README.md) |
| WiFi MAC IRQ during cache handoff | `0092` 从 DPORT 向 INTMATRIX 传递 per-CPU instruction-cache-ready，并在 cache disabled 时只暂存 `ETS_WIFI_MAC_INTR_SOURCE` level；cache restore 后由 INTMATRIX 重算 output。cross-core、timer 与 cache-illegal source 不门控，避免破坏 handoff 和异常路径。同固件默认 budget/normal WDT 不再出现 `Cache disabled but cached memory region accessed`。该里程碑后的 TG0 WDT reset 由 `0095` 关闭；见 [WiFi cache-gate 证据](evidence/2026-10-30-core2-wifi-irq-cache-gate/README.md) |
| classic WiFi station timing/data | `0093/0094` 将 beacon、inject frame 和 802.11 timestamp 改用 virtual time，并让 `ASSOCIATED`/`STA_DHCP`/`STA_ASSOCIATED` 的 guest data、DHCP 和 host reply 统一经过 Ethernet/slirp；收到 DHCP reply 后进入 `STA_ASSOCIATED`。Device Service 将 SSID/password/auth 同时传给 classic 与 S3 WiFi NIC。最终 QEMU `3e61aa64…` 的 stock Core2 WiFi probe `5/5 PASS`，获得 `10.0.2.15` 并完成 controlled HTTP；trace 同时记录双向 `host-tx/host-rx`。legacy normal WDT 仍 TG0 reset，因此只关闭经典 WiFi station 数据面与 timebase 缺口；见 [classic WiFi station 证据](evidence/2026-10-30-core2-classic-wifi-station-time/README.md) |
| WiFi stub menu path | 在 diagnostic QEMU `7d03bb18…` 上只 stub `wifiWebCfg.config_by_web`，不改 QOM/panel/DMA 数据，legacy firmware 即可到达完整 `320x240` App/Flow/Setup 菜单帧：`76,760/76,800` nonblack pixels、`417` colors、SHA256 `a4f68346…`。真实 `deviceCfg` 与 normal-WDT 路径后续由 `0095` 记录到 API Key/Wi-Fi Connect 页面；任意用户应用仍单独验证。见 [WiFi stub 菜单证据](evidence/2026-10-30-core2-wifi-stub-menu/README.md) |
| host flush control | 当 `changed_pages == 0` 时跳过 `memory_region_flush_rom_device()` 的探索性修改仍进入 `TG0WDT_SYS_RESET`，reset PC `0` 和黑帧 SHA 不变。该修改未保留为补丁；host-side 整块 flush 不是已测得的根因 |
| 修复后 | `0x34`、`0x51`、INA3221 `0x40` 均 ACK，原 `I2C bus error (19)` 消失；最小 probe 在 trace 开/关和 `shift=5`/`auto` 对照中通过首启动门禁，进入 `CORE2_FLASH_IPC_PASS` |
| 历史阻断（`0068` 阶段） | 当时 legacy `m5stack`/`lcd` probe 已有 1422 nonblack pixels，但原厂 startup UI 未完成，normal-WDT 仍复位；后续 `0095` 关闭 stock startup，不能将此行当成当前阻断 |
| 当前判断 | `0065` 证明旧固定双 PC deadlock 是 scheduler artifact，`0066` 证明 Neopixel 初始化失败是缺失 classic RMT，VFS/WiFi fixture 校正排除了输入污染，`0068` 证明 legacy HSPI panel 数据面可工作，`0069` 排除了 protected feed 被模型丢弃，`0070` 证明 normal-WDT 的 first failure 早于 BOARD/APIKEY，而 WDT-off 在同一时间点仍有真实 SSI/cache 进度。`0071/0072` 确认 `0xBB→0x05→0xBB` 主循环；`0073` 将高频 issuer 绑定到 ROM read-command 区间和应用 segment 5；`0075` 证明 status bit0 与 old-owner 正常；`0086` 匹配到 `xTaskQueueMutex`/queue mux；`0088` 证明 100 ms RR 会放大跨核 spin；`0089` 修复 PC trace 的 `Bad icount read`；`0090` 把默认 per-vCPU cap 降到 `10 us`；`0092` 关闭 WiFi IRQ/cache-handoff panic；`0093/0094` 关闭 classic WiFi station timebase 和双向 DHCP/host 数据面；`0095` 修复 legacy task-WDT level delivery。最终三次 normal-WDT service 运行均越过原 `15.55 s` reset，到 guest virtual `300 s` 以上，保留 boot markers、reconnect 生命周期和原厂 API Key startup UI；附加运行进入真实 Wi-Fi Connect 页面。setup/REPL 和任意 legacy application 转入 `API-01` 的后续覆盖，不再是 stock startup 模型缺口 |
| 证据 | [`per-vCPU budget`](evidence/2026-10-29-core2-icount-percpu-budget/README.md)、[`budget summary`](evidence/2026-10-29-core2-icount-percpu-budget/summary.json)、[`0090 patch`](../patches/qemu-m5stack-peripherals/0090-icount-percpu-fairness-cap.patch)、[`handoff issuer/phases`](evidence/2026-10-29-core2-handoff-issuer-phases/README.md)、[`issuer summary`](evidence/2026-10-29-core2-handoff-issuer-phases/summary.json)、[`flash handoff episode budget`](evidence/2026-10-29-core2-handoff-episode-budget/README.md)、[`budget summary`](evidence/2026-10-29-core2-handoff-episode-budget/summary.json)、[`0089 patch`](../patches/qemu-m5stack-peripherals/0089-xtensa-handoff-pc-trace-io-boundary.patch)、[`IPC/flash handoff attribution`](evidence/2026-10-29-core2-ipc-handoff-attribution/README.md)、[`handoff summary`](evidence/2026-10-29-core2-ipc-handoff-attribution/summary.json)、[`contended-CAS scheduler`](evidence/2026-10-29-core2-contended-cas-scheduler/README.md)、[`scheduler summary`](evidence/2026-10-29-core2-contended-cas-scheduler/summary.json)、[`0088 patch`](../patches/qemu-m5stack-peripherals/0088-xtensa-contended-cas-fair-yield.patch)、[`0088 contract`](../platform/tests/test_core2_legacy_status_cas.py)、[`CAS hold episodes`](evidence/2026-10-29-core2-legacy-cas-episodes/README.md)、[`episode summary`](evidence/2026-10-29-core2-legacy-cas-episodes/summary.json)、[`0086 patch`](../patches/qemu-m5stack-peripherals/0086-esp32-legacy-cas-episode-profile.patch)、[`status/CAS correlation`](evidence/2026-10-29-core2-legacy-status-cas/README.md)、[`status/CAS summary`](evidence/2026-10-29-core2-legacy-status-cas/summary.json)、[`0075 patch`](../patches/qemu-m5stack-peripherals/0075-esp32-legacy-status-cas-correlation.patch)、[`Core2 M5UI DMA dedup`](evidence/2026-10-29-core2-m5ui-dma-dedup/README.md)、[`M5UI DMA summary`](evidence/2026-10-29-core2-m5ui-dma-dedup/summary.json)、[`0074 patch`](../patches/qemu-m5stack-peripherals/0074-esp32-spi-panel-dma-dedup.patch)、[`SSI command issuer PC`](evidence/2026-10-29-core2-ssi-command-pc/README.md)、[`issuer PC summary`](evidence/2026-10-29-core2-ssi-command-pc/summary.json)、[`0073 patch`](../patches/qemu-m5stack-peripherals/0073-esp32-ssi-command-pc.patch)、[`SSI command correlation`](evidence/2026-10-29-core2-ssi-command-correlation/README.md)、[`SSI transaction profile`](evidence/2026-10-29-core2-ssi-transaction-profile/README.md)、[`0071 patch`](../patches/qemu-m5stack-peripherals/0071-esp32-ssi-transaction-profile.patch)、[`classic WiFi station`](evidence/2026-10-30-core2-classic-wifi-station-time/README.md)、[`dual-SPI panel routing`](evidence/2026-10-28-core2-dual-spi-panel-routing/README.md)、[`0068 patch`](../patches/qemu-m5stack-peripherals/0068-core2-dual-spi-panel-routing.patch)、[`VFS/WiFi fixture 校正`](evidence/2026-10-28-core2-legacy-vfs-wifi-fixture/README.md)、[`0066 RMT patch`](../patches/qemu-m5stack-peripherals/0066-esp32-classic-rmt-legacy.patch)、[`0065 cooperative patch`](../patches/qemu-m5stack-peripherals/0065-xtensa-high-priority-irq-cooperative-yield.patch)、[`state sweep runner`](../tests/firmware/core2_handoff_trace/run_pause_sweep.py)、[`0037 handoff trace patch`](../patches/qemu-m5stack-peripherals/0037-esp32-handoff-trace.patch) |

关闭条件：

1. 保持 `0034` 的最小 probe 门禁可重放，业务补丁不得夹带 IRQ ring/trace；
2. 保持 `0095` 的 WDT 专用 level 语义：`INT_ST` 仍为
   `INT_RAW & INT_ENA`，其他 TIMG source 仍受 `INT_ENA` 门控，WDT level
   由 `LEVEL_INT_EN` 和 `INT_RAW.WDT` 驱动；
3. 保持 `0036` 的 stateful SSI byte-buffer 数据面与 byte equivalence，
   禁止重新引入直接 `blk_pread` bypass；
4. 对同一 legacy firmware SHA 记录 TG0/TG1 watchdog feed/clear、stage0/
   stage1、`INTSET`、`INTENABLE`、timer expiry、IDLE/service task 进度和
   reset 前最后一个有效 PC；三次 WDT liveness 已满足 TG0 stage0/stage1、
   TG1 feed 间隔和 reset 顺序，后续需补启动 phase 归属；
5. 使用 `0037` timeline 把 TG0 stage-1 前的 flash-cache pause、
   cross-core call/ack、DPORT high-interrupt 和 guest 清标志按启动 phase
   关联；历史 `800 ms` 窗口仅在相同 trace 配置重放后才能重新作为候选；
6. 取得 public legacy v1.15.4 的 matching ELF/MAP；byte audit 已证明 local
   UIFlow2 v2.5.3 ELF 在 CPU0 三个采样地址上全部不等，不得继续使用该
   UART/VM 符号映射；
7. 在 matching 符号缺失时，用 BIN 自身字节和中低频事件确认
   cross-core/DPORT/cache-disable 区域，并直接区分 CPU0 vCPU 未获调度、
   guest spin 与 handoff 永久等待；
8. `0071`/`0072` 已建立 controller-level command、RX-length、gap、
   command-length、per-command gap 和 transition 聚合；主循环为
   `0xBB/64 -> 0x05/1 -> 0xBB/64`，主要 gap 位于下一次 `0x05` 前。
   `0073` 已把高频 issuer 绑定到 ROM read-command 区间 `0x4006222c`
   和应用 segment 5 `0x40093b57`。`0075` 已排除 RDSR busy 位并定位到
   scheduler/list 跨核锁竞争；下一步结合 matching symbols、
   tick/IRQ rate 与最长锁持有区间解释该路径；
9. 保持 `0x40100049` 的 BIN-bound 语义：LVGL `lv_refr_vdb_flush`
   双缓冲 wait，`A2+24` 为 `flushing`，`A10+28` 为可空 `wait_cb`；
10. 保持 `0064` 的 pending SPI remap、`TRANS_DONE && TRANS_INTEN` 和
   guest callback 回归；继续解释最新 legacy runtime 为何在 display
   `flush_cb` 之前停止或 reset，直到 completion callback
   `0x40174884` 与 `lv_disp_flush_ready` 可观测；
11. 同一 legacy 固件 SHA 在正常 WDT、真实 SSI/m25p80 数据面下渲染非空
   应用帧并保持运行，不得依赖 WDT 关闭、bulk bypass 或 retry；
12. 回归现有 UIFlow2 Core2 设备组，确保 shared bus 不破坏 touch/IMU/RTC/
   audio/mic 路径；
13. 保持 `0065` 的 level-4/5 handler `memw`/`retw` 协作点和 RFI/reset
   active-state 清理，并继续以零 retry 首启动证明 DPORT handoff 不再固定
   双 PC 死锁；
14. 保持 `0066` 的 classic RMT 寄存器、`mem_size`、RMTMEM、threshold、
   `TX_END` 和有界 capture 契约；RMT 初始化通过不能替代 GPIO waveform、
   Neopixel 光学或 legacy 应用帧 PASS；
15. 更广的 setup/REPL 与任意 legacy application 路径由 `API-01`
   继续覆盖；stock normal-WDT startup、API Key UI 与 Wi-Fi Connect UI
   已满足 `RUNTIME-03` 的虚拟设备关闭范围。

当前调查边界：shared bus、equal-deadline timer、WDT level、stateful SSI、
统一 timeline、pending SPI remap、high-priority IRQ 协作和 classic RMT
都已形成可重放控制。`0065` 关闭调度诱导 DPORT deadlock，`0066` 关闭
Neopixel RMT translator 初始化失败，`0095` 关闭 normal-WDT TG0 stage-1
reset；最终运行保持原厂 API Key startup UI，并有一次真实 Wi-Fi Connect
页面。setup/REPL 独立交互、完整 factory application 与 display completion
仍需新证据。matching ELF/MAP 缺失时不得从不同版本固件借用符号；
`Core2FactoryTest` 修复后仍未重跑。

### RUNTIME-06：ESP-NOW virtual-controller 功能边界已闭环

| 字段 | 当前值 |
| --- | --- |
| 状态 | `FIXED`（virtual-device validation） |
| 影响 | 原厂 `espnow.ESPNow`、`ESPNowBase`、`m5espnow.M5ESPNow` 的 payload、receive、IRQ、independent-guest plaintext/CCMP/replay、stock guest key-state/rotation、native/wrapper lifecycle、三 guest shared-LMK fabric、pairwise-LMK routing、PN 耗尽 fail-closed、受控 loss/retry、channel 门禁、rate metadata 和 60 秒双向 soak；物理 RF/controller 等价性不属于该 `FIXED` 结论 |
| 当前模型 | `0067` 提供同 guest controller loopback；`0076` 用显式配对的 IPv4 loopback UDP 端口连接两个独立 controller；`0077` 在 bridge 边界执行真实 AES-CCMP/MIC；`0078` 拒绝 duplicate PN；`0079` 提供单 peer 64-frame authenticated replay window；`0080` 映射 classic ESP32/S3 controller key store；`0081` 组成三 guest fabric；`0082` 按 stock key-entry peer MAC 选择 per-peer LMK；`0083` 禁止 48-bit TX PN 回绕；`0084` 在真实 action frame 外加 8-byte channel/rate envelope，RX 在 CCMP/DMA 前校验 channel/rate，并把被交付 frame 的 envelope channel/rate 写入 controller RX metadata。该 envelope 是受信测试 fixture、位于 CCMP 外，不作为 authenticated security field。Python host 不合成 key、payload、MIC 或 callback |
| 已验证 | controller loopback、independent-guest plaintext、CCMP 正负控、duplicate drop、64-frame reorder、native add/delete/modify、M5ESPNow wrapper add/delete/re-add、guest key-state/key rotation、三 guest shared-LMK fabric、pairwise-LMK 六方向 payload、B/A cross-wire、PN 耗尽正控、same-LMK stale-rekey 负控、受控两帧丢失后的应用重试、channel 6 正控、channel 1↔6 双向拒绝、11/24 Mbps 混合 metadata 和 60 秒双向 soak 均已通过 |
| 未覆盖 | bit-exact controller/baseband、RF propagation、天线、实测 channel/rate、电气时序和 physical hardware |
| 证据 | [`loss/channel/rate 证据`](evidence/2026-10-29-espnow-loss-channel-rate/README.md)、[`0084 patch`](../patches/qemu-m5stack-peripherals/0084-esp32-espnow-loss-channel-rate.patch)、[`PN exhaustion 证据`](evidence/2026-10-29-espnow-ccmp-pn-exhaustion/README.md)、[`0083 patch`](../patches/qemu-m5stack-peripherals/0083-esp32-espnow-ccmp-pn-exhaustion.patch)、[`per-peer key 证据`](evidence/2026-10-29-espnow-per-peer-key-routing/README.md)、[`0082 patch`](../patches/qemu-m5stack-peripherals/0082-esp32-espnow-per-peer-key-routing.patch)、[`peer fabric 证据`](evidence/2026-10-29-espnow-peer-fabric/README.md)、[`0081 patch`](../patches/qemu-m5stack-peripherals/0081-esp32-espnow-peer-fabric.patch)、[`guest key-state 证据`](evidence/2026-10-29-espnow-guest-key-state/README.md)、[`replay-window 证据`](evidence/2026-10-29-espnow-external-ccmp-window/README.md)、[`native lifecycle 证据`](evidence/2026-10-29-espnow-peer-lifecycle/README.md)、[`M5ESPNow lifecycle 证据`](evidence/2026-10-29-espnow-m5espnow-lifecycle/README.md)、[`lifecycle/fabric runner`](../tests/uiflow2/api_sweep/run_espnow_pair.py) |

关闭条件：

1. loss/retry、channel/rate 和更完整长稳生命周期可重放（`0084` 已满足）；
2. loopback、external plaintext、env-key fixture、shared-LMK/per-peer-key fabric、cross-wire 和 PN exhaustion 负控分开记录，不能互相替代；
3. 物理 RF/controller 等价性另行验证，不从 QEMU 结果推论；该独立边界不阻塞当前 virtual-device `FIXED` 状态。

## 与固件矩阵的关系

跨厂商矩阵的状态语义由
[热门用户固件矩阵](user-firmware-simulation-matrix.md)定义。S3/C6 的
18 样本历史快照中有两个缺口进入本页，其中一个现已关闭；当前合并后的
21 个公开非基线样本还纳入了 Core2 PMIC/AWS 历史缺口；AWS ATECC608
初始化缺口已单独关闭，但该 firmware 仍保持 `PARTIAL`。它们绑定当时的 artifact
SHA；公开 CDN 的当前 BIN 会变化，刷新后必须重新执行，不能继承历史 FAIL
或 PARTIAL。其余 `PARTIAL`
仍按首帧、输入、串口生命周期或
仅串口设备等独立原因记录，不能因为页面放在同一个矩阵中就合并为模型缺陷。
`RUNTIME-05` 来自后续 OpenAI 首次启动对照，不属于那 21 个历史样本的原始
`runtime_model_gap` 计数；它已由独立三组 Open/WPA2/错误密码证据关闭。

新增 `runtime_model_gap` 时必须同时：

1. 在 evidence 中保留 bounded serial/error、firmware SHA、profile 和检查项；
2. 在本页增加受影响的控制器/复位域、已知边界和关闭条件；
3. 在 Backlog 建立 Task ID；
4. 修复后用新 evidence 关闭任务，旧诊断 evidence 不得静默改写。

## 浏览器固定示例的输入边界（2026-10-29）

这些是 QEMU-WASM 固定示例的历史限制。旧路径于 2026-12-09 退役，以下特定校准/IRQ 条件在 esp32sim 未验证。ADV 的 esp32sim 托管输入门禁由 `UI-04` 跟踪。

- PaperMono 的固定 UIFlow2 v2.5.3 基底在 portrait 原始点 `(240,650)` 上，
  stock `M5.Touch.getX/getY` 实际返回 `(90,400)`。浏览器示例经官方
  `getTouchPointRaw(0)` 和原 FT/I2C 路径做命中，并保留逻辑坐标和释放缓存
  标记；这不是 frozen SDK 校准修复。SDK offset 候选只有源码/host C++ 控制，
  未构建执行对应固件，不授予其 PASS。
- StopWatch 的 SDK 逻辑尺寸为 468²、当前 QEMU 面板为 466²；圆内显示标记
  可完整观察，但原始触摸 `(233,233)` 到 guest 逻辑 `(239,239)` 的校准偏差
  仍开放。显示和触摸不能由相同芯片名称推定为逐坐标精确。
- Cardputer-ADV 的固定示例通过原 KeyboardI2C 的 FIFO/ASCII decoder 轮询
  确认按下和释放。`0016` 是明确物理矩阵映射；`0018` 只修 TI SCPS215G
  规定的默认 `INT_CFG=0` 锁存/W1C 语义。`INT_CFG=1` 的 50 µs 脉冲、
  `KEY_IEN` 门控、其它中断源、自动 GPIO IRQ 交付和一般 modifier/chord
  应用仍需各自执行证据，不能从该固定轮询路径继承。

2026-10-30 的独立 Arduino 原 BSP/image 已补普通 GPIO11 IRQ reader、56 个
物理键、双 Shift/grave/Fn-Up，以及四旋转和局部刷新证据。`0022/0023` 关闭
该路径的窗口方向误判和 ADV 玻璃倒置；CFG1 脉冲、其它中断源、更多应用及
旧 Piano Tiles 当前复测仍不继承。见[输入修复证据](evidence/2026-10-30-cardputer-stackchan-input/README.md)。

固定源码、官方 API/数据手册来源和范围见
[逐板浏览器 fixture](../tests/browser-qemu/board_display/README.md) 与
[QEMU WASM 补丁](../patches/qemu-wasm-probe/README.md)。

## StackChan 运动边界（2026-10-29）

由 `UI-02` 跟踪。UART1 SCS 的定时位置模型有真实命令与反馈数据面；
仅指定速度的命令仍没有速度到运动时间的模型，PWM 连续转动也只提供寄存器
观测。网页分别提示这两个限制，不能将瞬时位置或静止的 PWM 外壳当作真实
机械速度、负载或惯性验证。关闭条件是固定官方协议依据、同固件 UART 输入、
按时间变化的实际反馈、同浏览器几何读回及反向/扭矩/断电负控。

同一固件的目标变化、实际反馈变化和模型角度变化应分别记录。扭矩未使能、
供电关闭和 UART 接线错误属于可观测的运行条件，不能由网页自动使能来掩盖。
用户保存的 SDK 零位与外壳机械零位不同；NVS 校准不能直接重写 host 外壳零位。

2026-10-30 已确认原默认参考的同步 UART/整条绘图阻塞前台 Touch 轮询；
原 API 后台 UART 线程与微小重画后，运动中实际约 105/302/803ms 点按通过。
最大观察轮询间隔仍有 187ms，短脉冲可靠性、任意用户固件及长期负载继续
独立验证，不能把应用不调用 update 的漏采样描述为屏幕与舵机硬件互斥。
本轮控制器命令边沿修复与可重建诊断见
[Arduino 行为说明](stackchan-arduino-browser.md)及
[运动合约探针](../tests/firmware/stackchan_motion_contract/README.md)。
