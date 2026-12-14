# 项目 Backlog

日期：`2026-12-11`

本文是未完成工作、依赖和验收条件的唯一队列。当前能力见
[项目当前状态](project-status.md)，运行历史和精确身份见
[验证证据台账](validation-ledger.md)，入口见[代码地图](code-map.md)。

## 使用规则

- 2026-12-09 起，ESP 固件只推进 esp32sim。QEMU（含 QEMU-WASM）和冻结 esp-emu 已退役。旧入口与配置仍可能存在，原 FAIL、PARTIAL、PASS 和复现条件保留在台账或缺口登记。
- 已完成的子路径只保留必要前置，轮次、SHA、PASS 数量和失败 control 链接台账，不在本页重复。
- 每项验收绑定同一设备、固件、runtime/profile、实际输入、输出、归档和清理；同版本换字节须重验。
- virtual-device validation 与 hardware validation 分开；RF、功耗、声学、光学、机械和电气属性按需实测。
- 模型缺口、fixture 缺口、基础设施失败和固件 FAIL 分开；未知安全状态保持 `unknown`/`REVIEW`。
- 不以关闭 watchdog、延时规避、改原 BIN、放宽门槛或单次未复现替代原失败路径的修复验收。

## 优先级总览

| 优先级 | 工作流 | 未完成范围 | 主要风险 |
| --- | --- | --- | --- |
| P0 | 原版固件审查数据面 | 语义输入、存储、同 guest 网络、Tab5、崩溃与任务观测 | 受理、局部协议和取帧不等于整应用就绪 |
| P0 | 网络产品化 | 物理跨主机、复制/对象存储、NAT 与外部 side-effect fence | 同机 namespace/container 不替代物理多机 |
| P0 | 通用固件安全与运行时 | guest ACL、许可/安全配置、固件覆盖和开放模型缺口 | 只在明确声称物理属性时另验；unknown 不升 PASS |
| P1 | 服务、外设与视觉 | 接管/服务池/编排、未验外设、浏览器与正式托管门禁 | 不从已验组合或原生路径继承 |
| P2 | CardputerZero 与准入归因 | 独立 Linux 后端、更多能力/布局/故障场景 | 不混淆不支持、未建模、环境与应用失败 |

## 文档嵌入（P1）

- 发布启用紧凑模式的 Pages 导出后，从正式 HTTPS 文档验证固定固件启动、父页消息、界面适配及 Worker 清理。
- 在文档仓库本地化示例选择器的名称，验收中英日选项和路由。
- 为多文件 Camera quickstart 绑定完整归档源码与镜像，验收同一来宾的相机输出。
- 为 Tab5 提供经验证的 ESP-Hosted C6 sidecar，验收界面挂接、启动与来宾行为。

[部署契约](pages-deployment.md#跨站文档嵌入) · [已有本地验证](validation-ledger.md#2026-12-02-virtual-device-validation-browser-wasm)

## 当前执行顺序

先按以下顺序交付 esp32sim 的 P0 最小项。每项绑定同一固件 SHA、板型、运行时、
实际输入、来宾输出及清理。每个发布版本的正式托管验收仍按同一导出取证。

1. **API-01 · SDK 兼容与板型扩展**。按 [五个交付项](#api-01-剩余交付)逐项验收。
   已完成的 WDT 及 CoreS3 官方 UIFlow2 启动菜单与 USB REPL 见[验证台账](validation-ledger.md#2026-12-10-cores3-原厂启动菜单与-usb-repl)。
2. **RUNTIME-02 · C6 802.15.4 后续夹具**。原版 NanoC6 light 的身份及离网重入已验收。
   NanoC6 的 Wi-Fi/BLE 夹具已用同会话 DHCP ACK 校验租约，并验证两路业务交错。
   [共存探针与 R2 范围](#runtime-02-c6-zigbee802154)
   [原版与对端复验](evidence/2026-12-09-nanoc6-zigbee/summary.json)
3. **RUNTIME-11 · C6 原生 BLE**。NanoC6 已在 Device Service 完成扫描、连接、
   加密启动和同链路 ATT 读取。双向 CCM 密文与 MIC 已验证，错 LTK 以 `0x3D`
   断开。继续补齐基带与 PHY 事件及 `BT_BB`、`BT_BB_NMI`、`BLE_TIMER`、
   `BLE_SEC`（源 5/6/9/10）的来宾证据。[加密会话证据](evidence/2026-12-10-c6-ble-encryption/summary.json)
   · [路由取证与后续触发点](evidence/2026-12-11-c6-ble-irq-routes/README.md)

以下 P0 验收等待外部前置。可独立验证的单机工作照常推进。

| 范围 | 状态与前置 | 前置到位后的首个验收 |
| --- | --- | --- |
| `NET-04` / `SVC-01` 跨主机 | 阻塞，需第二台可独立寻址、断连和 drain 的物理执行主机 | 先验证两台主机上的 esp32sim 租约恢复或确定失败，并核对 evidence 绑定、旧 lease 拒绝与进程清理 |
| `FW-02` 真机安全 | 阻塞，需授权的真机、权威 live eFuse、公钥和获准的生产 key 流程 | 确认设备 trust root 与受信公钥匹配，并核对 bootloader anti-rollback 的实际执行 |
| 固件审查的实体输入对照 | 阻塞，需可用 Dial、Core2 真机及匹配原 BIN | 复验 Dial 快速旋钮计数与 Core2 2048 四向触摸，绑定动作和应用状态 |
| PaperS3 物理时序 | 阻塞，需可取波形的 PaperS3 真机 | 同板核对 ET047TC1 末行锁存和 GT911 INT 波形 |

PaperDIY 的原版 CrossPoint 仍需按原 BIN、实际配置输入和同会话应用输出验证网络。
已具备的原生 STA 板级准入仅关闭关联/DHCP 资格前置，不能替代其 TCP/UDP、
HTTP 或其它应用语义；[精确前置证据](evidence/2026-11-23-paperdiy-native-sta/summary.json)保留范围。
StopWatch Demo Plus 原始空 NVS 的门户提交、退出及 STA DHCP/ARP 已验收。
保存重启随 esp32sim `92fc06f5…`（fork PR #56）解除阻断：断电复位按断电清除
SRAM/RTC 域，中继不把已死 station 的关联带进新会话。门禁要求同一会话的一次显式
复位后直接取得 STA 地址，串口只有一次 `POWERON`，无 panic、任务栈溢出或额外复位；
独立复审冷启动 base 15/15、head 15/15，保存重启 5/5；冷启动的偶发 `sys_evt`
栈余量风险保留在[运行时缺口](runtime-model-gap-register.md#stopwatch-原版空-nvs-配网)。
[重启复验](validation-ledger.md#2026-12-10-stopwatch-原版保存重启修复)
覆盖固定开放实验网络。WPA2、浏览器及外网语义需独立验收。先前
已配网前置、ROI 漂移和空 NVS AP 观察仍保留在[原版对照](evidence/2026-11-23-stopwatch-native-sta/summary.json)。

S3-watch 0.1 (worked) 原版在 native macOS arm64 已完成成熟初态→B 关闭→B
重开的同来宾 WPA2、DHCP/ARP 与只读 HTTP，错误口令被实际 guest 握手拒绝；
[精确正负控](evidence/2026-11-23-s3-watch-native-wpa2/summary.json)只关闭这份原版的
固定原生路径。初始不同 SSID/open 广播的具体启动分支、Reviewer 自动编排、
Linux/浏览器及其它安全模式仍需各自证据，不能从 HTTP PASS 外推。

## 可执行任务板

为保持索引兼容，保留已完成和已退役编号。两者均不参与活动排序。详细开放项和验收在下文。

| ID | 状态 | 下一项最小交付 | 验收 |
| --- | --- | --- | --- |
| `API-01` | 进行中 | [分别交付](#api-01-剩余交付)原版 SDK/绑定、控制器、ADV Unit、legacy Core2 setup/REPL 和完整 factory app | 每项绑定固件与运行时身份，留来宾行为、控制器、串口、帧、ZIP 和清理证据 |
| `RUNTIME-03` | 已完成（virtual-device stock startup） | stock startup 已完成；setup/REPL 与任意 legacy application 由 `API-01` 跟踪 | 保持 normal-WDT startup 与 shared bus 回归，不重开已关闭的 TG0 stage-1 子问题 |
| `RUNTIME-06` | 已完成（virtual-device） | virtual-device ESP-NOW 已完成；物理 controller/RF 边界不继承 | 原生及 wrapper 的 key、peer、replay、路由与生命周期证据保留在台账 |
| `NET-04` | 阻塞（跨主机） | 在第二台物理执行主机就绪后验证 esp32sim executor/reattach 与 evidence 复制 | 断连和 drain 有确定终态；旧 lease 与错误 evidence binding fail closed |
| `NET-08` | 进行中 | 取证 A172 厂配镜像与经典机型剩余 STA 样本 | 每个板型走实际来宾驱动验收入网、DHCP、DNS 与关闭负控 |
| `NET-09` | 待验收 | 原生 UIFlow2 官方配对与云端运行程序 | 同一原装固件和原生会话获取有效配对回复，再验证云端触发的来宾输出 |
| `CORE2-02` | 已退役（QEMU） | 2026-12-09 退役。物理测量边界仍包括 `PSRAM/cache timing` | 历史九实例 FAIL 保留；esp32sim 对应容量未验证 |
| `FW-01` | 进行中 | guest filesystem 运行态 ACL、完整源码/依赖许可和法律审批 | 镜像属性、service ACL、guest 强制执行分开；不支持配置 INVALID，unknown 不升 PASS |
| `FW-02` | 阻塞（真机与授权） | 补权威 live eFuse、公钥和获准的生产 key 流程 | 真机 trust root 与 anti-rollback 执行有证据；敏感值不入库 |
| `FW-03` | 进行中 | 原始私有 Core2 业务复跑、真实 key/云端/音频与更多 firmware family、SD/NVS/网络 fixture | 按实际 BIN 与 fixture 绑定；模型缺口、fixture 缺口、环境故障与固件 FAIL 分开 |
| `RUNTIME-02` | 进行中 | 获取 COEX 到期动作和 RF grant/release 的可执行参考 | [R2 固定负载与定时器探针](evidence/2026-12-12-c6-coex-r2/README.md) · [R1 探针](evidence/2026-12-11-c6-wifi-ble-coex/README.md) · [Zigbee 离网与重入](evidence/2026-12-09-nanoc6-zigbee/summary.json) |
| `RUNTIME-07` | 已退役（QEMU-WASM） | 2026-12-09 退役原多指令 TB 硬复位 PIF 调查 | 历史 FAIL 保留；esp32sim 原固件同场景未验证 |
| `RUNTIME-08` | 已退役（QEMU-WASM） | 2026-12-09 退役 ADV 原 WASM OOB trap 调查 | 历史 FAIL 和 fallback 保留；esp32sim 仅验证重建 Worker |
| `RUNTIME-09` | 已退役（QEMU-WASM） | 2026-12-09 退役 AtomS3 Lite 原启动/复位 PIF 调查 | 历史 FAIL 保留；esp32sim 已验证冷启和重建 Worker，原硬复位场景未验证 |
| `RUNTIME-10` | 单帧 Probe Sniffing 与 BtnA HID 已验收，剩余路径开放 | 其它内置 BLE 构建、BLE Data Length Update、配对与加密 ATT、IMU、PM1 IAP、USB CDC、受保护 Wi-Fi RX 与高吞吐捕获 | 按缺口登记逐路径验收，仍需同一来宾的控制器和应用证据 |
| `RUNTIME-13` | 部分完成（S3、C6） | 按 TRM 补齐 P4/classic 的主机 `RST_POWERON` 断电域 | 同固件在复位前后读取 RTC_NOINIT/STORE，P4/classic 与已验证的 C6/S3 一致。[C6/S3 复位证据](evidence/2026-12-10-c6-reset-domains/summary.json) |
| `RUNTIME-11` | 进行中 | 补齐 C6 基带、PHY 及源 5/6/9/10 的来宾验证 | NanoC6 原控制器通过主动扫描、连接、明文与加密 ATT、断开和错 LTK 负控。[加密会话证据](evidence/2026-12-10-c6-ble-encryption/summary.json) · [剩余缺口](runtime-model-gap-register.md#runtime-11c6-ble-基带phy中断与链路层-ccm415) |
| `RUNTIME-12` | 部分完成（重关联及 DHCP 已验证） | 用授权测试凭据补做 NanoC6 复位后的云端应用会话 | 同固件复位后重新关联、取得租约并完成一次云端会话；复位前后状态一致。现有匿名 MQTT 收到拒绝 CONNACK。[本轮证据](evidence/2026-12-10-c6-reset-domains/summary.json) |
| `SVC-01` | 阻塞（跨主机） | 补 esp32sim 跨主机接管与连续 evidence；单机接管可独立验证 | ownership 完全匹配才 adopt；重启后接管或明确失败，不产生假 running |
| `SVC-02` | 待做 | warm pool、队列/配额、对象存储、审计、多租户隔离和容量指标 | 资源及 GC 可观测；不可信固件使用 disposable VM/copy-on-write，namespace 不是恶意代码沙箱 |
| `SVC-03` | 进行中 | 继续提取请求解析/运行参数，再拆 store、runtime adapter、evidence collector 与生命周期/HTTP 编排 | 每步只移动一个可回滚边界，保持 API、错误码、参数、历史恢复和 evidence 契约 |
| `TAB5-01` | 进行中 | 验证原版应用的 USB MSC 和其它控制器 | 同固件经对应控制器和来宾应用完成验收 |
| `UI-01` | 待做 | 逐设备结构、材质、hitbox 和截图阈值；host 接入战役不重开 | 逐设备视觉回归；仅视觉/组合件不继承独立 host 或硬件结果 |
| `UI-02` | 进行中 | 更多固定固件、浏览器性能/长期稳定性及逐固件 CPU、输入、存储与复位缺口 | 同 Flash/runtime/profile/input/frame 绑定；native 或 compiled_profiles 不授浏览器 PASS |
| `UI-03` | 进行中 | 正式托管同版本完整串行门禁、独立 HTTPS 编辑器/输入与偶发启动/复位故障 | 保留真实输入、输出、清场和历次失败；局部 HTTPS 例不覆盖全设备 |
| `UI-04` | 进行中（esp32sim） | 托管门禁验证 ADV 的 11 键；QEMU-WASM IRQ/QMP 诊断已退役 | 同一 esp32sim 导出保留来宾按下、释放和 Worker 清理证据 |
| `UNIT-01` | 已完成（virtual-device） | 接入战役已完成；仅保留 `UNIT-DEFER-01` 和下文预览/原驱动覆盖的独立余量 | 不把视觉模型、主机通过或已选组合结果转授未验 Unit/主机 |
| `CZ-01` | 待做 | CardputerZero 系统、驱动、USB/网络竞态及摄像头/音频/电源/键盘长期回归 | 独立 Linux 后端的功能与长期边界明确，不继承 ESP32 结果 |

## 原生 Port A Unit

原版 KMeter 的 UIFlow2 v2.5.5 驱动访问私有常量时抛出 AttributeError。
CoreS3 已通过原始 I2C 寄存器验证。后续以修正后的官方驱动复测。
其余主机按实际 Port A 引脚和原版固件分别验收，单板通过结果按已测组合登记。

## P0：固件审查数据面

### 语义输入与应用断言

- **Dial**：保留普通 35 ms 与显式高速输入；继续定位原版 5/8 ms 轮询空档、UIFlow2 RotaryIRQ 和 Arduino 快速整周计数，并对照同一 BIN 的实体旋钮。控制器完整相位不能代替应用计数。[原版漏选与交付](validation-ledger.md#2026-11-19-dial-原版-8-ms-漏选)
- **AtomS3 Spirit Level**：保留原版去抖后计时及最后按住采样语义，验证临界时长和标准审核的应用状态断言，不将一次临界输入推广为稳定阈值。[原版按键与时长](validation-ledger.md#2026-11-19-atoms3-原版实体键与时长)
- **Core2 2048 与通用输入**：扩展按板型的键盘、组合键、触摸和编码器断言；已有四向与底色识别通过不替代同 BIN 的实体触摸对照。取得可用 Core2/触摸条件后再验。[四向与原帧证据](validation-ledger.md#2026-11-19-core2-2048-棋盘底色识别)
- 验收以控制器/guest 驱动读回和实际应用状态为准，接受回执或输入请求成功不能单独关闭语义输入。

### 存储、显示与原版复用

- 扩展 LittleFS 的 SDK/设备、更多原版应用的实际文件读写与断言；内部分区、服务重启、停机导出和新会话复用按原身份保留。[跨芯片与文件断言](../tests/firmware/littlefs_partition/cross-chip-persistence-summary.json)
- 扩展 CardputerDict 版本/设备、原版 SD 读动作与其他板型；StickS3/Dial 外接 SD 需独立接线模型。原生完整 modeled response 不等于固件消费。[SD 读取契约](../tests/firmware/spi_sd_media/read-stats-summary.json)
- **NC1020**：继续定位原版停刷时空完成队列的发生过程，对照真机并验收发布者更新后的固件；保存/G0、冷导入与跨服务恢复通过不关闭完整出帧。保留同原版两种停刷终态及上游 SPI 锁修订重建对照。[当前原版与重建对照](validation-ledger.md#当前运行时的原版停刷与重建对照)
- 验收必须将源介质、动作、指定文件/缺失文件、保留产物和恢复后的应用行为关联到同一次运行。

### 同 guest 网络与常驻 worker

- **#238 review-sta**：便携 profile 与 8 款板卡控制固件已有 virtual-device 结果。审查服务已改用 `review-sta`，当前网络任务不再因命名空间或目录未公布转人工。剩余：这些原版应用需在界面中配置 Wi-Fi，按应用补保存快照的配网输入（键盘/按键序列）后才能得到 PASS/FAIL；Core2 触摸条 B 的 setup 对照；Cardputer 键盘与 PaperS3 触摸的 setup 输入对照；更多原版应用的事件断言。[控制固件证据](evidence/2026-11-24-review-sta-portable/README.md)；2026-11-25 增加驱动初始化判定与 `until=joined`，Monster 3.0.2 在收到 OFFER 后不发 DHCPREQUEST 待查 [证据](evidence/2026-11-25-review-sta-activity/README.md)。esp32sim 候选的独立 Wi-Fi 夹具已覆盖常规 STA 数据面。StopWatch Demo Plus 便携原版已取得 `Got IP`；使用现有授权的托管保存快照完成配网步骤，网络数据面仍为 `E_NETWORK_PARTIAL`。原始控制固件、按应用补配网输入和专用 `native_sta_operation` 仍待验收。
- 扩展更多原版的常驻准入/拒绝、HTTPS/云端协议、SoftAP 门户与应用断言；按板型补 Wi-Fi 事件。保持既有网络授权及隔离约束，固定夹具不转授任意外网能力。[既有保存快照数据面](../tests/network/native_sta_peers/local-streams-saved-review-summary.json)
- 继续验证切换 Worker 时的待恢复绑定、可信冷恢复、持久卷独占及宿主资源回收，以及宿主断电/系统重启；正常同卷重启、运行器退出隔离和单机 VZ 不替代这些范围。[安装与生命周期](macos-linux-review-worker.md) · [既有常驻与隔离证据](validation-ledger.md#2026-11-19-常驻-linux-的-cardputerdict-adv-独立复审)
- 验收关联同 guest 的 DNS/HTTP/TCP/UDP 或 TLS、缓存/介质与 PCM；错误回复、策略拒绝、前置动作不足和环境不能准入分别出结论。更多原版应用仍开放。

### Tab5 启动、输入与控制器

- **98TAB5**：继续原版读卡器 USB device MSC 与其它板型复验。无卡、有卡冷启及菜单见 [esp32sim 同原版证据](evidence/2026-12-11-tab5-stock-98tab5-m5tabos/README.md)。
- **ST7123/GT911 与 M5TabOS**：补原版拖动语义、多点、其他板型电源路径；继续更短输入间隔、联网设置及非正常关机恢复。[0.9.2 自动面板冷启及设置往返](evidence/2026-12-11-tab5-stock-98tab5-m5tabos/README.md)。[既有连续触摸](validation-ledger.md#2026-11-19-tab5-m5tabos-原版连续触摸复验)
- **显示链路**：验收高压下连接保持时的静默丢帧与稀疏差分；断线重连通过不替代长期稳定性。[既有 DSI 重连](validation-ledger.md#2026-11-19-tab5-原版-dsi-重连)
- **音频与启动盘**：补其他固件、格式和多动作审核，以及原版启动盘、C6/SDIO、USB Host、CSI 和其它控制器数据面。UserDemo 专用 Part 的音乐、双麦及回放不转授全部 P4 应用。
- **#227 历史边界**：CarPlay 原版普通启动、匹配板型取帧和实际触摸已有证据；USB/iPhone 数据面仍须独立验收，不回退为未验证 UI，也不扩大为完整 CarPlay。[原版板型与触摸](validation-ledger.md#2026-11-19-tab5-原版-carplay-板型探测复验)
- 取帧未就绪、后端需匹配 ELF、固件 watchdog/reset 和静态受理分别归因，保留 #188、#226 的独立关闭条件。

### 崩溃、任务与睡眠观测

- 扩展其它运行时的任务详情、Flash 转储、保存栈展开及其它 RISC-V 实时 PC；无/错 ELF 不得假展开，实时 PC 不代替保存上下文或应用就绪。[既有诊断身份](../tests/firmware/crash_diagnostics/s3-flash-task-summary.json)
- 在具备显式外部输入的 ESP32-S3 夹具验证 32.768 kHz 慢钟、其他深睡唤醒源与 RTC 保留模式；原版 Watch 菜单、GPIO/定时唤醒与内部慢钟结果只作前置。[睡眠与唤醒台账](validation-ledger.md#2026-11-19-sticks3-原版手表唤醒后操作)
- 验证异常转储写失败时的收据一致性；保留 98TAB5 失败与“已保存”报告冲突，不把串口报告当物理 Flash 成功。[既有写入分类](../tests/firmware/crash_diagnostics/stock-write-report-summary.json)

## P0：社区固件与兼容缺口

| 对象 | 剩余最小交付与关闭条件 | 证据入口 |
| --- | --- | --- |
| UIFlow2 WebREPL | 修复云端未回复标准 WebSocket control Ping/Pong；用原 BIN 跨多个超时周期复验。身份、配对码或文本心跳通过不关闭 | [断开方向回放](validation-ledger.md#2026-11-19-uiflow2-webrepl-断开方向回放) |
| [#216](https://github.com/m5agent/m5stack-esp-emulator/issues/216) Nesso/Launcher/RFID | 原 BIN 不继承 Launcher 重建触摸修复。定位原版 TWDT/IDLE 未喂狗与载荷长度处理，验证真实 PN532Killer 应答、标签读取及独立 Zigbee 数据面；保留有效/错校验 UART1 对照 | [当前原版](../tests/firmware/esp32c6_mwdt_clock/current-main-rfid-summary.json) · [M5GFX #416](https://github.com/m5stack/M5GFX/pull/416) |
| [#223](https://github.com/m5agent/m5stack-esp-emulator/issues/223) StackChan UserDemo/GPT | 当前公开包仍是已失败原 BIN；发布含官方 ESP-IDF I2C 修复的新包并按新身份验收动画、触摸和 UART 舵机。重建正控不关闭原包 FAIL，不用模拟器延时或改原 BIN 隐藏 SDK 竞态 | [问题与原版证据](validation-ledger.md) |
| [#226](https://github.com/m5agent/m5stack-esp-emulator/issues/226) Maker Fighter USB Host | esp32sim 已用原版验证 HID 枚举、报告及菜单。独立探针已验证 USB MSC 枚举、块读取和拔盘，原版 MSC 应用仍待验证。冻结后端的 DWC 条件已退役 | [已有能力接口对照](https://github.com/m5agent/agent-work-logs/blob/cb240b4d96bfa470ff7aa19926c8c9f74931a418/records/esp-emulator/2026-11-14-p4-v1-originals/followups/2026-11-18-maker-fighter-dwc-self-check/followups/2026-11-18-maker-fighter-host-setup/followups/2026-11-18-tab5-226-usb-host-capability/README.md) |
| PaperColor | 定位原版 xTaskPriorityDisinherit 的完整锁操作与共享外设事务；#217 宿主竞争、#220 USB 子路径修复均不关闭 guest 断言 | [无 USB 原版对照](validation-ledger.md#2026-11-19-papercolor-原版启动互斥锁断言) |
| Nesso N1 中断 | BMI270 数据/运动事件与 IRQ 使能，FT6336 模式/脉冲/扫描时序，NMI/source 31、睡眠唤醒/滤波须各经原驱动、真实控制器输入和复位对照；普通 GPIO source 30 不关闭 | [已有 GPIO 路径](evidence/2026-11-14-c6-gpio-irq/README.md) |
| StickC Plus2 / Honeypot | 分别验收 BLE HID 数据面，以及 AP 关联/HTTP 数据面；JIGGLER 看门狗或配置控制台通过不转授这些功能 | [原版边界](evidence/2026-11-14-native-identity-delivery/README.md) |
| [#178](https://github.com/m5agent/m5stack-esp-emulator/issues/178) classic 上传 | 全 classic 多轮高负载冷烧录稳定性；保留 ROM stub 一次有界低速重试及 Atom Lite 已验证的恢复路径 | [历史台账](validation-ledger.md) |

**#234 历史边界**：Cardputer ADV 原版 16 MiB 超容量受理拒绝与官方 8 MiB 正对照已验证。
此结果不判定原固件内容有缺陷，也不授予不兼容布局运行；新布局、板型和后端仍按下方准入归因验收。
见[结构化 Flash 容量归因](validation-ledger.md#2026-11-19-cardputer-adv-flash-容量结构化归因)。

## API-01 剩余交付

| 子项 | 关闭条件 | 证据 | 当前前置或阻塞 |
| --- | --- | --- | --- |
| `API-01-SDK` 原版 SDK 与绑定 | 取得含 requests2、Modbus 转换及 TCP async、BLE UUID32/get_client、StopWatch Canvas triangle 与 RTU async 坏 CRC 修复的正式镜像并逐项复验。若 StickS3 宣布支持 M5UI，按实际 build feature 验收三项绑定 | [v2.5.5 逐项证据](evidence/2026-12-11-uiflow2-v255-sdk/README.md)保留原版、无补丁重建、候选与独立复核的输入、负控、固件、运行时、帧及协议对端 | 两板正式原版 TLS 正确时钟与错钟拒绝通过，StopWatch Image float scale 与 Spinbox step 通过。候选 requests2、Modbus、BLE UUID32/get_client 与 Canvas triangle 已由独立复核复现；RTU 坏 CRC 的 0027 修复镜像及 StopWatch S3 BLE 端到端已在评审实例完成。正式镜像仍待发布；固件归档缺 Core2 v2.5.5 |
| `API-01-CTRL` 未实现控制器与未选外设 | 逐设备补齐排定的控制器和外设，先用原固件验收 StopWatch/StickS3 内部 BLE，再逐项确认端点收发、DMA/FIFO、IRQ 与复位 | 同一会话的原驱动调用、注入、控制器轨迹和串口/应用输出，含缺失或错误输入负控 | 内部 BLE 的原版数据路径仍待证明。其余缺口先锁定原版触发器、规范和模型边界 |
| `API-01-ADV-UNIT` Cardputer ADV Unit | 后续 Unit 逐个锁定连接器和官方驱动，提交同设备读写、状态和地址负控 | [首批 Joystick2、ENV III、ToF4M、CardKB v1.1](validation-ledger.md#2026-12-11-cardputer-adv-portcustom-unit) 已有官方固件、总线、帧和清理收据；错地址读后的官方驱动扫描在新运行时重放通过 | 其余 Unit、真机和上游 `TRANS_COMPLETE` 跨核竞态待验。首批通过范围为 I²C0 / PORT.CUSTOM、创建时夹具和地址探测 |
| `API-01-CORE2-REPL` Core2 legacy setup/REPL | 原版 UIFlow_Core2 v1.15.4 搭配 matching LittleFS2，在 esp32sim 正常 WDT 下进入 setup 并用原生控制确认，再以原串口取得 prompt 和命令结果；同镜像比较 AXP2101/AXP192 | 原版 SHA、配套 ELF/MAP 和 LittleFS2 版本，触摸/I2C、UART、SPI completion/LVGL flush、首帧及复位日志，Core2 UIFlow2 对照 | 需要同版 ELF/MAP 与匹配的 LittleFS2；旧 QEMU `0x40100049` 等待保留为历史，esp32sim 同路径待验 |
| `API-01-FACTORY` 完整 factory app | 从冷启动逐步完成选定原厂应用的功能导航、显示、输入、持久化和所用外设，至少覆盖 Core2FactoryTest 的发布版及正常 WDT 的回归 | 固定原版 BIN 和文件系统、每动作的串口/帧/控制器观察、持久化重启和清理证据 | 需要原版完整应用、资产及 AXP 板型对照；依赖实际使用的 `API-01-CTRL` 控制器与 Core2 初始化证据 |

`RUNTIME-03` 已关闭 stock startup。保留正常 WDT/TIMG、TG0 stage-1 reset、shared bus、
stateful SSI 与 dual-SPI 回归。历史取证见[验证台账](validation-ledger.md)。

## P0：网络与 worker

### NET-08 · 默认 Wi-Fi 剩余设备和固件

- Core P4X 的 A172 重建镜像已通过原版扫描和 Arduino 示例 STA。仍需取得 A172 厂配镜像并核对摘要。
  原版 UserDemo 只提供 Wi-Fi 扫描，原厂固件入网需要具备配网功能的匹配镜像。
- M5Stick 和 StickT2 已复验工厂镜像启动。默认 STA 保持关闭，分别缺 M5Stick 和 StickT2 的同板型公开 STA 样本。
  TimerCamera 官方 Arduino 示例已通过默认 STA、保存 NVS 和关闭负控。
  两份原版均在旧 SCCB 探测阶段失败。复验需覆盖从空地址继续扫描至 OV3660，再完成 STA。
  CardputerZero 的 Linux 无线由 CZ-01 跟踪。
- 针对有已保存配置或其他 NVS 版本的 UIFlow2，继续验证受控更新与加密配置。
  保留用户设置和显式关闭，沿用受限出站策略。

[逐设备审计与测试](evidence/2026-12-10-default-wifi/README.md) · [A172 和经典机型复验](evidence/2026-12-12-net08-a172-classic/README.md)。

### NET-09 · 原生 UIFlow2 云端配对与运行

CoreS3 和 Chain Captain 的 v2.5.5 均已显示六位 Access Code。
[CoreS3 证据](validation-ledger.md#2026-12-11-cores3-uiflow2-access-code) ·
[Chain Captain 证据](validation-ledger.md#2026-12-12-chain-captain-默认-uiflow2-联网)。
用 SHA-256 登记的官方镜像继续验证其他设备的配对回复、账号绑定和云端运行输出。
启用 WebREPL 的参考镜像另验证 TCP 80 连接稳定性和实际输入输出。用受控账号
验证 `URL_RUN` 通过已观察到的 HTTPS 主机下载并运行来宾程序，单独验证 Tab5
EZData 注册和 WSS。下载主机条目保持停用，待具备可验证的存储桶访问边界。
[端点及验收条件](runtime-model-gap-register.md#net-09--原生-uiflow2-云端)。
保留每个会话的固件及运行时身份、未登记镜像的默认拒绝和 DNS 故障的来宾响应。按
[API 的隔离边界](device-service-api.md#native-default-wi-fi)保留退出负控，
逐板验证执行区写入使租约切回本地模式，纯 VFS 保存跨复位保持授权。
官方 UIFlow2 的用户 Python 仍可与该镜像列明的厂商主机及端口通信。

### NET-04

跨主机范围阻塞，需第二台物理执行主机。剩余：物理跨主机 esp32sim executor/迁移/reattach 与持续 evidence 流，queue/session/evidence
复制或对象存储（无共享文件系统），无 discovery seed 的任意 NAT，以及 esp32sim 来宾与设备控制器
状态和 worker 未拥有的外部 side effect。namespace-managed/Tab5/cross-host companion 与容量服务化按 `SVC-01/02` 共同验收。

验收：强杀、重启、失联、迁移、drain 均有确定终态；generation、进程身份、lease、任务和证据可关联；
ownership 不明时停止可达 runtime 并拒绝 stale result。claim response 丢失与 evidence 上传 response 丢失的
同键/同 bytes 重试保持原 job/lease/evidence 绑定，不重复领取第二个任务；异请求、异 bytes、过期 lease 或错误 result binding fail closed。
物理多机与同机 namespace/container/VZ 结果分层，既有前置见[网络与 worker 台账](validation-ledger.md)。

## 已退役：Core2 QEMU native-HCI 容量

### CORE2-02

2026-12-09 随 QEMU 退役。八实例 cold-start 重绑、九实例 ACK 竞态、该 lane
的吞吐和复杂 teardown 停止排期。[工具 hash 重绑](evidence/2026-10-30-core2-toolhash-rebind/README.md)
和[九实例失败](evidence/2026-10-30-core2-concurrent-capacity-boundary/README.md)
保留原判定。esp32sim 的同类并发、吞吐和 teardown 未验证。物理 controller、
PSRAM/cache timing 或真机结论需要另行实测。

## P0：通用固件审查

### FW-01 文件系统、权限与许可

- 补 guest filesystem 运行态 ACL、权限/不可变策略；operator-owned service ACL 不是任意 native firmware 沙箱。
- 补生成代码、包外 vendor 依赖和完整源码/依赖许可，以及法律审批。
- 验收镜像属性与运行态强制执行分层，资源、来源、哈希、声明及结论可审计；不支持配置返回 INVALID，unknown 不升 PASS。

### FW-02 真机安全配置

阻塞，需授权的真机、权威 live eFuse、公钥和生产 key 流程。

- 补包内 summary 的权威来源、公钥 authenticity、live eFuse trust root 和 bootloader anti-rollback。
- 按授权验证真机 Secure Boot、Flash Encryption、生产 key 流程与测试/生产 key 隔离审计。
- 镜像数学验证不替代运行态或物理 trust；生产敏感值不入库/日志，缺权威输入保持 unknown。

### FW-03 跨厂商回归

- 重跑 issues #2/#3 原始私有完整 Core2 应用归档；公开最小启动或 UIFlow2 字形修复不替代私有业务。
- 扩展真实 key、Realtime/音频/云端业务、设备及 ESP32 LX6/P4/vendor/MicroPython family，以及 SD/NVS、输入/网络 fixture。
- 补失败根因闭环与 capability/security evidence 冲突处置；同 ID/version 字节变化重验，模型/fixture/环境/固件失败分层。

## P0：运行时模型缺口

### RUNTIME-02 C6 Zigbee/802.15.4

原版 NanoC6 light 的 IEEE 地址、加入、On/Off、ZDO 离网和重入已在 esp32sim
通过虚拟设备验证。原版打印共存库版本。本用例覆盖单一 Zigbee 业务。
[原版与对端复验](evidence/2026-12-09-nanoc6-zigbee/summary.json)

ESP-IDF v5.5.5 共存夹具 R1 已观察到 WPA2 DHCP、四个 ICMP 回包、BLE 连接
及 ATT 读取交错。这些结果不承诺所有 C6 固件兼容。其他 C6 固件仍需各自夹具。
校正后的端到端门槛及两路负控已通过。[R1 证据](evidence/2026-12-11-c6-wifi-ble-coex/README.md)

[R2 固定负载](evidence/2026-12-12-c6-coex-r2/README.md) 保存了两种 COEX 定时器装载及提前取消读回，
以及同一来宾时间轴上的 UDP、ATT 和控制器事件。剩余验收：

1. 用同一 SDK/ROM 版本取得两种装载各自的到期边沿或硬件动作，以及提前取消
   后相同动作缺席的参考。如果来宾实际配置源 8，一并核对 pending、IRQ 和应答。
2. 将经确认的 grant/release 与 Wi-Fi 和 BLE 控制器占用区间关联。
   用固定负载重放冲突及改相对照，验证有实际让步和下一窗口恢复，再决定模型范围。

## 已退役：QEMU-WASM 专项

2026-12-09 随 QEMU 退役。原复现和关闭条件见[缺口登记](runtime-model-gap-register.md)。

### RUNTIME-09 AtomS3 Lite 工作台首次启动及硬复位 PIF

esp32sim 已验证同 Flash 冷启、重建 Worker 后再执行代码与 Stop 清理。
原硬复位场景未验证。原 PIF FAIL 保留。

### RUNTIME-08 Cardputer 浏览器复位后 WASM OOB

esp32sim 已验证同 Flash 冷启、重建 Worker 后再执行代码与 Stop 清理。
原硬复位场景未验证。原 OOB FAIL 与 fallback 清理保留。

### RUNTIME-07 StamPLC 浏览器硬件复位后 PIF

原多指令 FAIL 和 oneInsn 限定规避均保留。esp32sim 的同固件工作台硬复位未验证。

## P0：其它 esp32sim 模型与夹具

### RUNTIME-11 C6 原生 BLE

2026-12-10 的 NanoC6 复验完成连接、明文 GATT 读取、断开和重新广播，原生 CLI
和 Device Service 均已取证。该轮加密在 `LL_ENC_RSP` 后收到 `LL_REJECT_IND 0x06`。
[连接会话证据](evidence/2026-12-10-c6-ble-connection/summary.json)

同日的加密复验使用原 ESP-IDF v5.5.5 控制器和固定测试 bond。外设发明文
`LL_START_ENC_REQ`，双方分别回加密的 `LL_START_ENC_RSP`。同一连接完成 ATT
读取 `Hello World says Neil`，请求和响应的 MIC 均通过。错 LTK 因首个加密
响应的 MIC 不匹配以 `0x3D` 断开，来宾恢复广播。继续验证基带、PHY 与四个独立
中断源。[加密会话证据](evidence/2026-12-10-c6-ble-encryption/summary.json) · [控制器缺口](runtime-model-gap-register.md#runtime-11c6-ble-基带phy中断与链路层-ccm415)

源 5/6 需要具备对应基带事件和 BB workaround 的镜像，源 9 需要能注册 timer
compare ISR 的固件，源 10 需要启用安全单元完成 IRQ 的固件。取得相应样本后，
在同一会话验证来宾路由、使能、事件、ISR、清除和后继控制器动作，并做 mask 或
无事件对照。[寄存器、库符号与复现入口](evidence/2026-12-11-c6-ble-irq-routes/README.md)

### RUNTIME-10 StickS3 剩余路径

原版 Evil-StickS3 的单帧 Probe Sniffing 已通过 esp32sim 正负对照，满足首条复验门槛。[同一来宾证据](evidence/2026-12-10-sticks3-monitor/summary.json)。
原版 AirMouseS3 v1.0 在 StickS3 的原生 BLE 会话完成 HID 订阅与 BtnA 按下、松开报告。
CoreS3 的 ESP-IDF NimBLE 来宾也已完成 ATT 读取。S3 的 Data Length Update、配对、
加密 ATT、其它 BLE 固件和 IMU 报告分别验收。
[原生 BLE 复现](../tests/firmware/s3_ble_link/README.md)
PM1 IAP、USB CDC、受保护的 802.11 RX 和高吞吐捕获仍需各自的 esp32sim 证据。
详见[运行时缺口](runtime-model-gap-register.md#runtime-10sticks3-固件审查中的-pm1usbble-hid-与-wi-fi-monitor)。

### RUNTIME-06 ESP-NOW 加密与 peer 生命周期

virtual-device 范围已完成，不重开；fixture/guest-key、shared-LMK/per-peer-key、replay、cross-wire、PN exhaustion、
loss/channel/rate 与 peer 生命周期的历史结果见[台账](validation-ledger.md)。物理 RF/controller/电气等价仍独立。

## P1：服务化与代码整理

### SVC-01 活动实例接管

跨主机接管与连续 evidence 流需第二台物理执行主机。单机独立验证 esp32sim 接管与证据连续性。
ownership 全匹配才 adopt，服务重启后接管或明确失败，不产生假 running。

### SVC-02 服务池

补 warm pool、队列/配额、对象存储、审计、多租户与容量指标，资源和 GC 可观测。
不可信固件需 disposable VM/copy-on-write，现有 namespace 不当作恶意代码沙箱。

### SVC-03 编排拆分

按无语义变动顺序继续请求解析/运行参数 → content-addressed store → esp32sim 与网络 adapters →
evidence collector、lifecycle/history → HTTP/orchestration。保持原模块 re-export；每步独立可回滚，
API、错误码、运行参数、历史和 evidence 不回归，按受影响工具身份重绑已有容量/lease 证据。

## P0：TAB5-01

esp32sim 已通过原版 v2.5.4 GT911/ILI9881C 离线主页和 ADC 触摸，以及原版
Maker Fighter HID 枚举、报告与菜单。原版 v2.5.4/v2.5.5 的 DSI RX FIFO
复验见[验证台账](validation-ledger.md#2026-12-09-tab5-原版-dsi-rx-fifo)。
Device Service 的 [USB MSC 探针](evidence/2026-12-11-tab5-usb-msc/summary.json)
通过只读镜像挂载、扇区回读与拔盘。普通会话统一使用 esp32sim。两份 Arduino 音频
夹具、UserDemo 录音和槽位 0 同卡读写已完成[定向虚拟设备验证](evidence/2026-12-11-tab5-audio-sd/README.md)。
Tab5 已通过官方 SC202CS 驱动的 CSI 数字旁路回归和 M5TabOS 0.9.2 Camera 的
ISP RGB565 预览验证。[CSI 证据](evidence/2026-12-11-tab5-csi/summary.json) ·
[ISP 和原版相机证据](validation-ledger.md#2026-12-11-tab5-isp-与-m5tabos-camera)。
98TAB5 与 M5TabOS 的普通冷启见[本轮证据](evidence/2026-12-11-tab5-stock-98tab5-m5tabos/README.md)。
动态 I²C 子项已在同一来宾内经 [Arduino 电源、RTC、IMU 与 PI4IOE](validation-ledger.md#2026-12-11-tab5-动态-i2c)
关闭，IP2326 已覆盖热切换数字 CHG_STAT。继续验证其它原版 I2S/PCM 和 SD
应用、原版 USB MSC 与设备模式、扩展 ESP-Hosted 网络（含 ESP-NOW）及其它
Tab5 板型。PPA 填充已有[原版及探针证据](validation-ledger.md#2026-12-11-tab5-ppa-填充输出格式)。
更广的转换/混合组合、PI4IOE 和 BMI270 IRQ、IP2326 电流调节与终止待验。
冻结 esp-emu 的 CLIC/DSI PHY、Part 回填和 DWC 子路径于 2026-12-09 退役。
[同固件复验](esp32sim-backend-benchmark-2026-11-27.md#旧问题复验)

- **ISP 统计**：补齐锐化数据面及开启锐化时的 AF 统计、AF 场景监测、
  CCM 后 AWB 和其它直方图取样，逐模式对照来宾驱动和独立参考。
  [剩余缺口](runtime-model-gap-register.md#tab5sc2356-csi-与原版-camera)。
- **原生 RS-485**：补齐 UART1 G20/G21、方向 GPIO34 到 SIT3088 半双工宿主
  对端的路径，复验双向字节及发送完成。原 esp-emu 结果保留于台账。
- **ESP-Hosted Bluetooth**：已接通 P4↔C6 SDIO HCI。官方 2.12.6 启用
  modem sleep 通过持续连接与 GATT 读。98TAB5 配官方 1.4.1 已确认开启扫描，
  默认 UIFlow2 的 Wi-Fi 和云 MQTT 已复验。补齐虚拟空口对窗内起包、
  窗外结束的接收语义。继续验证 98TAB5 的 BLE HID 键鼠配对与输入、
  M5TabOS 扫描或连接、UIFlow2 BLE。
  [官方 2.12.6 复验](evidence/2026-12-11-tab5-hosted-ble/modem-sleep.md)
  · [剩余缺口](runtime-model-gap-register.md#tab5esp-hosted-bluetooth)


## P1：其它专项

### 音频与其它外设

- 优先审核侧 Unit 挂载；补 Dial AudioPlayer 多目录、实体介质和更多格式；更多固件/板型的录音与 PCM，播放通过、错误音断言和取证不足分别验收。
- 补 NFC、其它 Joystick 接线、外接 I2C/SPI 收发控制器、IMU/Camera/IR、ADC/PMIC/RTC。
- 常规 USB 设备模式补 HID 枚举/报告和 MSC 读写；PaperColor 原版 LBA0/LBA1 已读回，仍需固件断言、长期读取和写入。
- PaperS3/PaperDIY EPD、前光及电源/音频/存储，CoreS3 Camera/NFC/音频，Atom IR 与无显示路径分别取证。[外设台账](validation-ledger.md)

### UI-01（已完成收口；5 款仅视觉边界保留）

host 接入战役已收口；任务板 `UI-01` 的未完成范围仅为逐设备结构、材质、hitbox 和视觉阈值。
AtomS3R-Ext、StickV 为 boundary-only；AtomS3R-AI Chatbot、AtomS3R-CAM AI Chatbot、AtomS3R-M12 Volcengine Kit 为 composition-only。仅出现准确该板官方固件/新后端时重开，
不以同 SoC 或组合件冒作独立 host。M5Stick EasyLoader FactoryTest 的 legacy I2C FIFO、MPU/按键/最终 UI 仍 blocked/partial。
[边界决策](plans/2026-11-02-host-boundary-decisions.md) · [历史汇总](evidence/2026-11-03-visual-campaign-summary/README.md)

### UI-02 浏览器范围与 UI-03 正式托管

- **UI-02**：补更多固定固件和长期稳定性，在 esp32sim 验收应用启动、触摸延迟与 Flash 持久化。旧 QEMU 的 StackChan Core1 ROM、Factory WDT 与 C Timer 专项于 2026-12-09 退役；对应原固件现象在 esp32sim 未验证。
- 分别验 C6 RISC-V、P4 controller 数据面和 Linux ARM64 浏览器执行；PaperMono 和 StopWatch 原触摸偏差、Cardputer CFG1 时序及 Plus2 USB sleep/EXT0/RTC CRC 的旧路径已退役，对应场景在 esp32sim 未验证。StackChan 运动模式按实际 UART/PWM 数据面验证。
- **UI-03**：完成 esp32sim 正式托管同版本完整串行门禁及独立 HTTPS 编辑器/真实输入。
  逐板验收冷启、热启动性能与长稳。初代 Cardputer 原 QEMU 冷启 PIF 随旧路径退役，对应场景在 esp32sim 未验证。
- **UI-04**：在同一托管 esp32sim 导出验证 ADV 的 11 键，记录来宾按下、释放、帧和 Worker 退出。
  2026-12-09 退役 QEMU-WASM 的 ADV IRQ/QMP、PaperDIY reset 和 Atom Matrix QMP/短按诊断。
  旧按键残留、复位异常和超时保留原判定；这些具体失败在 esp32sim 未验证。
  [失败运行与对照](validation-ledger.md#2026-11-27pages-托管门禁不稳定)。
- 更多固件、短按负载、未取得的用户镜像与自然 PWR 回收仍独立开放。保留真实输入/输出/清场断言、失败对照和同层 Worker 生命周期；原生、编译板型或局部 HTTPS 例不授全板浏览器结果。[本地与托管边界](evidence/2026-11-14-pages-local-qualification/README.md)

### UI-02/03 文档例程 WASM 试点

- 在文档可部署预览按实际 CSP 和跨源资源策略验收 CoreS3 与 Cardputer-ADV 的预设例程、输入、导航或停止回收。esp32sim 的[本地无隔离跨站复验](esp32sim-backend-benchmark-2026-11-27.md#文档-iframe-242)已有实际来宾输入和画面。QEMU-WASM 的隔离路径随旧后端退役。[#242](https://github.com/m5agent/m5stack-esp-emulator/issues/242) · [QEMU-WASM 候选 #277](https://github.com/m5agent/m5stack-esp-emulator/pull/277)
- 保持原始 Arduino、UIFlow2 和 ESP-IDF 例程的源版本与镜像哈希。Cardputer-Adv 正式托管需回归相同的原显示、键盘和参考镜像。[ADV 板型探测](https://github.com/m5agent/m5stack-esp-emulator/issues/245)

- 按例程加入可控网络及其他 Unit。固件固定、真实帧、控制器和资源生命周期一起验收。CoreS3 UIFlow2 Speaker 仍需明确原始 WAV 的授权来源和工作台装配路径，再验证真实播放。[例程预置 #255](https://github.com/m5agent/m5stack-esp-emulator/issues/255) · [Speaker 素材 #271](https://github.com/m5agent/m5stack-esp-emulator/issues/271)
- 排查 Cardputer-Adv 原版 Button 偶发启动异常和 GPIO44 LEDC 的 NEC 脉宽误差。[启动 #268](https://github.com/m5agent/m5stack-esp-emulator/issues/268) · [IR 时序 #258](https://github.com/m5agent/m5stack-esp-emulator/issues/258)
- CoreS3 旧 SDK 旋转时需使目标画面与真实触点使用同一坐标；已验证 v2.5.5 显式预览支持原 Switch。ModuleLLM 原语音助手还需要可控 UART2 对端及原回调验收。[M5UI 坐标 #273](https://github.com/m5agent/m5stack-esp-emulator/issues/273) · [ModuleLLM #274](https://github.com/m5agent/m5stack-esp-emulator/issues/274)

### UNIT-DEFER-01：Unit 剩余 planned/DEFER

- `mini-pdm`（U089）：缺公开 Unit PDM 驱动；板级 SPM1423 PDM RX 不等于 Unit attachment，取得官方协议/驱动及可复现挂载路径前不伪造 PCM。
- 关闭前 catalog/profile 保持 planned；不把主机、模型或其它 Unit 的结果转授。[接入与边界汇总](evidence/2026-11-03-visual-campaign-summary/README.md)

## P2：CardputerZero

### CZ-01

补完整系统回归、USB split timing、网络性能/隔离和摄像头/音频/电源/键盘 soak；
Linux 后端启动、驱动及长期边界独立验收，不继承 ESP32。

### 能力与故障归因

按只读能力与运行模式细化控制器/fixture 受理；扩展其他板型、固件布局和后端故障。
目标不支持、未建模、环境失败与有 guest 证据的应用失败分别归因，保留 #234 Flash 容量、
XIAOZHI 目标受理及磁盘不足/同任务恢复的已验证边界，不回写成固件缺陷。[归因台账](validation-ledger.md)

## 其它开放项：Unit 预览与新增主机

### 实时预览、程序与原驱动覆盖

- 继续未验 Unit/主机的原源码 API、guest 重启恢复、二进制入口/保存开机、完整包/资源及依赖覆盖；已选组合不转授。
- `UNIT-HOST-33`：固件 run-as-main/loader 语义与普通 .mpy 导入分开；扩展固件/主机、reset/重连后的能力恢复与完整清场。
- 继续 AIFlow checkpoint/artifact snapshot/virtual target、SSE、内嵌消费者，以及 program revision 引用保留/有界回收；局域网调用侧实例与产品化仍待验，共享 Bearer 不等于多租户控制权。
- `UNIT-HOST-28`：在 esp32sim 单独验收 Preview 执行资源/推送与 Tab5 帧、reset/stop 的共同生命周期。旧 GDB 帧与 QEMU 缓存路径已退役。
- `UNIT-HOST-29`：非对称逐灯颜色需官方通道到模型位置依据；旋转需独立物理 source、计数/方向标定并核真实 mounted 组件，不把 counter/reset 当轴运动。
- `UNIT-HOST-23`：三主机 HUB 数字 token 换行另行改善，保留 controller 前置。
- 补 ADC app calibration/ADC2 oracle、Thermal fixture、Core2 IMU、新 HUB 拓扑/视觉、原 IR GC 长期风险、原 Buzzer 自然 timer-zero 和完整 PWM 周期语义。
- FlashLight 实时 Web 轮询、动态 S1、PWM 和完整 controller/电气边界仍开放；已关闭的 `UNIT-HOST-35`、`UNIT-HOST-36`、`UNIT-HOST-37` 窄屏、Relay reset 与 cold 路由不重开。
- 2026-12-05 补齐 Unit ID ATECC 命令、Joystick2 映射/改址、Thermal2 0x74/0x76/0x78/0x7C 温度与坐标、EncoderMotor/Encoder4 遥测和 12 款 Grove 主机准入；剩余模型缺口是电机/编码器物理、传感器化学/机械响应，以及 UIFlow2 驱动侧 `IDUnit.randint(0,0)`/`randrange(0,0)` 除零和 Joystick2 有符号 ADC 解码，按上游 issue 处理，不用模型迁就；Unit ID 只建模 AES-128-ECB，AES-GFM 返回未建模错误。
- native/IRQ/thread 不可中断及重连清理保守处理，不承诺低秒级 SLA。[API 指南](unit-agent-api.md) · [AIFlow 计划](plans/2026-10-26-aiflow-live-preview-api.md)

### 新增主机剩余工作

- **CoreMatrix C158**：esp32sim 候选已通过原版离线启动、点阵、USB REPL、
  A/B/C 键及组合键，在浏览器逐帧匹配 QEMU-WASM。原生来宾已验证 PM1、microSD、蜂鸣器
  和 BMI270 唤醒。继续验收 Wi-Fi 数据面以及浏览器硬复位、存储、音频与电源流程。
- **PaperS3**：Factory V0.5 仍间歇漏响应；关联原生 GT911 迟采样与原版前台绘图入队/其它操作，再用稳定帧、浏览器及同板真机对照区分各运行时延迟。旧 QEMU 的扫描周期结果保留历史。[esp32sim 同固件证据](esp32sim-backend-benchmark-2026-11-27.md#旧问题复验) · [既有总线与帧](evidence/2026-11-18-papers3-browser-gt911/README.md)
- PaperDIY、初代 Cardputer 与 PaperS3 的其它电源、音频、存储和外设按上方数据面逐型号验收。

## 已完成，不再作为待办

`RUNTIME-03` stock startup、`RUNTIME-04` ATECC608、`RUNTIME-06` ESP-NOW 与 `UNIT-01` 接入里程碑的限定结果见
[当前状态](project-status.md)和[验证台账](validation-ledger.md)。这些前置不关闭任意应用、物理等价或仍列出的独立需求；原历史证据全部保留。

## 发布门禁

研发恢复后的代码/发布变更按根仓库和 tests 指南执行受影响检查、必要矩阵、同目标重建及相应文档更新；
纯文档整理不启动 guest 或服务。外部功能结论须附 full-commit-SHA 证据并准确标注 virtual-device validation/hardware validation，
不得把静态、构建或一次工具成功替代同路径验证。[仓库规则](../AGENTS.md) · [验证台账](validation-ledger.md)

## Core P4X peripheral qualification

- Implement the Ethernet EMAC DMA and IP101GRI link path and qualify the optional ESP32-C6 module separately.
- Qualify I2S audio, SDMMC, USB host, CSI/JPEG, IR and the power-button state machine.
- Verify electrical behavior, audio and Ethernet link behavior on physical Core P4X hardware.
