# 项目当前状态

日期：`2026-12-11`

2026-12-09 起，esp32sim 是 ESP 固件唯一推进的后端。2026-12-30 原生与浏览器同步到 `ae609f38`，两条路径均已通过 [AtomS3R-CAM 的 ESP-DL 图片自检](validation-ledger.md#2026-12-30-esp32sim-上游同步与-atoms3r-cam)。QEMU（含 QEMU-WASM）和冻结 esp-emu 已退役。当前 Device Service 会话及 Preview 只准入 esp32sim。显式旧运行时和不支持的旧请求字段在租约分配前返回 409。历史回执保留原运行时。CardputerZero 仍是独立的 Linux ARM64 系统目标。

`RUNTIME-07`、`RUNTIME-08`、`RUNTIME-09`、`CORE2-02`、`UI-04` 的 QEMU-WASM IRQ 诊断和 Tab5 冻结 esp-emu 的 CLIC/DSI PHY 条件退出排期。原 FAIL 按后端保留。ADV 托管按键继续在 esp32sim 上独立验收。Tab5 DSI RX FIFO 已用原版 v2.5.4/v2.5.5 验证。[验证台账](validation-ledger.md#2026-12-09-tab5-原版-dsi-rx-fifo) · [缺口登记](runtime-model-gap-register.md) · [当前执行顺序](project-backlog.md#当前执行顺序)

Core2、CoreS3、Cardputer、Cardputer-ADV、Dial、StickC Plus SE、Atom Lite、Atom Matrix、Atom Matrix v1.1、AtomU、Atom Echo、M5Stick、StickT2、AtomS3、AtomS3R、Atom EchoS3R、AtomS3U、AtomS3 Lite、AtomS3R-CAM、AtomS3R-M12、Basic v2.7、NanoC6、Nesso N1、PaperColor、PaperDIY、PaperMono、PaperS3、StackChan、StamPLC、StickC、StickC Plus、StickC Plus2 与 StopWatch 的普通 Device Service 会话在源码中默认使用原生 `esp32sim`。 PaperS3 的原生 ET047TC1 模型支持 FastEPD 流水行扫描和逐像素驱动积分。静默或面板断电时提交可见帧，末行锁存仍有待真机验证。见[末行锁存缺口](runtime-model-gap-register.md#papers3fastepd-最后一行锁存)。
PaperDIY 的原生 ET047TC1 与 PaperS3 共用 FastEPD 流水行处理。原版 TRMNL 1.8.20-1 已通过原生出帧复验。见[前后证据](evidence/2026-12-03-paperdiy-fastepd/summary.json)。ESP32-S3 已建模 ESP-IDF 占用的数据缓存堆区，FeiyuOS v0.7.7 通过原版启动出帧。[验证记录](evidence/2026-12-03-m5go-and-cache-heap/summary.json) 原生 PaperDIY 与 PaperS3 已通过 EDC Book 3.2.1 的 EPDiy LCD_CAM RGB 出帧复验。PaperS3 的 UIFlow2 2.5.5 i80 路径也通过出帧回归。[原固件与控制器证据](evidence/2026-12-07-paper-lcdcam-rgb/README.md)
旧版身份、环境和 NVS/文件系统夹具曾用 QEMU 验证。原生 Port A 会话支持地址不冲突的多个 Unit，并按主机目录的引脚连接到 I2C 控制器。PaHub 可为不同通道上的相同地址提供隔离。当前有 94 种 Unit 已通过官方 UIFlow2 v2.5.5 虚拟设备驱动验证。原版 KMeter 另外通过 CoreS3 I2C 寄存器验证，原版驱动在读取温度前触发 AttributeError。[本轮证据](validation-ledger.md#2026-12-05-cores3-final-port-a-ic-units)。Unit 目录中的 33 款 Grove 主机支持原生准入；2026-12-05 新增 Atom Lite、Atom Matrix、AtomS3/Lite、StickC/Plus/Plus2/SE、Tough、Fire/M5GO v2.6 等主机，并在 Atom Lite、AtomS3、StickC 完成 Step16/DDS/Joystick2 设备侧抽查。[本轮证据](evidence/2026-12-05-native-port-a-boards/summary.json)Unit 准入按 esp32sim 板型与接线校验。[验证记录](validation-ledger.md#2026-12-04-native-port-a-model-expansion) StickS3 的普通会话使用 esp32sim。原版 Evil-StickS3 的隔离单帧 Probe Sniffing 通过虚拟设备验收。[正负对照及边界](evidence/2026-12-10-sticks3-monitor/summary.json)。 CoreS3 与 StickS3 可显式启用原生 BLE。CoreS3 NimBLE 完成 GATT 读取，原版 AirMouseS3 v1.0 在 StickS3 完成 HID 订阅和 BtnA 报告。[复现](../tests/firmware/s3_ble_link/README.md)。原版配网审查的旧 `qemu-wifi` 证据保留历史。讯飞 IAT 和 PC 助手仍待验证。StopWatch 专用网络和已保存托管审查沿用原有路径。
Tab5 的普通 Device Service 会话默认使用 esp32sim。原版 M5TabOS 0.9.2 已通过 PPA RGB565 填充自检和离线主页验证，UIFlow2 v2.5.5 启动菜单与基线逐像素一致。[定向验证](validation-ledger.md#2026-12-11-tab5-ppa-填充输出格式)。原生自动档案按来宾首次访问的触控地址选择 GT911/ILI9881C 或 ST7123，已知板型可以显式选择运行时变体。当前 I2S0/1 数字录音、四槽 TDM 麦克风回放和槽位 0 SDMMC 读回见[原生验证](evidence/2026-12-11-tab5-audio-sd/README.md)。v2.5.4 已通过 USB Serial/JTAG REPL 运行 Python 源码、GT911 触摸和重绘。[验证台账](validation-ledger.md#2026-11-30-tab5-uiflow2-v254-实时编程)
Fire v2.6 增加独立的原生 Device Service 档案。原版 Kids Clock 与官方 UIFlow2 均验证启动出帧和 A 键输入，板载外设覆盖仍为 partial。见[验证台账](validation-ledger.md#2026-12-03-fire-v26-原生设备档案)。 Unit C6L 原生档案已用原版 MeshCore repeater v1.18.0 验证启动和 OLED 出帧，板载外设覆盖为 partial。[验证记录](evidence/2026-12-03-unit-c6l/summary.json) M5GO v2.6 使用独立板型，已用官方归档 v0.16 验证启动出帧。[验证记录](evidence/2026-12-03-m5go-and-cache-heap/summary.json) 初代 M5Paper 增加原生 IT8951 板型，Slow Draw 原版应用通过出帧和拨杆唤醒。见[验证记录](evidence/2026-12-03-original-m5paper/summary.json)。 M5GO v2.6 的官方 UIFlow2 v2.5.5 镜像已通过原生实时程序的串口与文字出帧验证。Tab5 v2.5.4 和 v2.5.5 的显式上传镜像均通过 UART0 实时程序、`M5.begin()` 和文字出帧验证。[验证台账](validation-ledger.md#2026-12-03-uiflow2-live-program-follow-up) 具备默认 STA 准入的 ESP32、S3、C6、CoreMatrix C61 及 Tab5 C6 sidecar 会话启用受限虚拟 Wi-Fi，官方 UIFlow2 会话通过工厂 NVS 自动配网。TimerCamera 默认启用受限 Wi-Fi。M5Stick 和 StickT2 默认离线，等待同板型 STA 样本。CoreMatrix v2.5.5 已验证关联、DHCP、来宾 DNS、受控 SNTP 与关闭负控。[同会话证据](validation-ledger.md#2026-12-11-corematrix-原生-wi-fi-sta)。Web 与 API 支持关闭。[逐设备验证与缺口](evidence/2026-12-10-default-wifi/README.md)。按设备核对官方 UIFlow2 完整镜像或组装基底 SHA-256 后，默认原生会话可使用固定 IPv4 地址和端口的云端出站白名单。UIFlow2 推送下载默认关闭。通过官方镜像云门禁的原生会话，可由所有者在工作台开启或关闭，界面同时说明 OSS 的 HTTP Host 存储桶路由边界。开启状态在来宾重启后保留，停止会话、改写受测可执行 Flash 或手动关闭会撤销授权。Chain Captain 同一来宾已验证重启前后的 DNS、TLS SNI 和 HTTPS 响应，以及关闭后的拒绝。[同会话证据](validation-ledger.md#2026-12-14-chain-captain-uiflow2-推送下载重启复核)。未知镜像使用仅本地的受限 AP，并报告拒绝原因。厂商域名解析失败时来宾收到 NXDOMAIN。安全边界、显式关闭方式和宿主解析条件见 [Device Service API](device-service-api.md#native-default-wi-fi)。
原生 `runtime=esp32sim` 板型以[自动项目快照](project-snapshot.md)为准。原版云启动、配网和 C6 BLE 的新会话入口见[运行时准入契约](device-service-api.md#native-esp32sim-sessions)。原生服务提供[双租约无线配对](device-service-api.md#paired-esp32sim-radios)，
受支持的来宾断电会结束租约并保留最终帧。浏览器工作台在 CoreS3、Cardputer-ADV 和 Cardputer K132
之外提供 S3、经典 ESP32、C6 和 Tab5 的逐板 esp32sim WASM 配置。
Cardputer K132、StickS3、Core2、StamPLC 和两版 Atom Matrix 的[双内核来宾对照](validation-ledger.md#2026-11-27esp32sim-wasm-第二轮)
输出一致且 esp32sim 更快，默认选择 esp32sim。Paper 系列、AtomU、初代 Atom Echo、AtomS3R 和 StickC Plus2 也默认使用 esp32sim，K132 门禁验证全部 56 键。[浏览器发布门禁](pages-deployment.md) CoreMatrix C158 候选通过原版 v2.5.4 隔离 Device Service 和本地浏览器默认后端对照。[同固件验证](validation-ledger.md#2026-12-01-corematrix-esp32sim-候选)
[Device Service 候选取证](validation-ledger.md#2026-11-27esp32sim-device-service-控制候选验证)记录来宾 Flash、状态快照、SD 热插拔与 restricted STA。安装、输入、媒体、网络和证据边界见[后端迁移指南](esp32sim-migration.md)及
[板载状态与受限 Wi-Fi 候选验证](validation-ledger.md#2026-11-27板载状态兼容候选)。原生 esp32sim 会话可实时读取[来宾 CPU 指令计数](device-service-api.md#guest-cpu-progress)与 SoC 复位原因。CoreS3 和 Cardputer-ADV 已通过[同会话虚拟设备验证](validation-ledger.md#2026-12-01-esp32sim-guest-cpu-progress)。 Chain Captain C160 原生档案通过官方 UserDemo V0.2 出帧、五个 Chain 节点枚举和编码器读值变化。浏览器 esp32sim-WASM 也通过该固件的 240×240 出帧、五节点枚举、网页注入编码器 0→192 与停止后 Worker 回收。板载外设覆盖仍为 partial。[原生验证记录](evidence/2026-12-03-chain-captain/summary.json) · [浏览器复测步骤](../tests/firmware/chain_captain/README.md)。 有默认虚拟 Wi-Fi 的原生服务接管「自动」模式的原版 UIFlow2 参考固件。Chain Captain v2.5.5 经该入口完成虚拟关联、DHCP、DNS 和云端配对码接收。[同会话证据](validation-ledger.md#2026-12-12-chain-captain-默认-uiflow2-联网)。 TimerCamera 原生档案已用原厂 AP 固件验证 DHCP 和 HTTP JPEG 拍摄，RTC 唤醒与电源行为仍待验证。 原生 UIFlow2 的默认云授权绑定可执行 Flash，改写即撤权，VFS 写入可保留。用户 Python 可访问列明的厂商端口，`M5_ESP32SIM_UIFLOW_CLOUD=0` 可关闭云出站。[会话状态与边界](device-service-api.md#native-default-wi-fi)。 CoreS3 v2.5.5 已显示六位 Access Code，WebREPL 仍记录 TCP 关闭。[同会话证据](validation-ledger.md#2026-12-11-cores3-uiflow2-access-code)。

[项目待办](project-backlog.md)保留未完成需求。[验证台账](validation-ledger.md)保存原版固件、运行时、操作和结果的精确身份。
[工作流总台账](workstreams.md)提供领域分工及相关 Task ID。

| 入口 | 当前结果 |
| --- | --- |
| 原生工作台和审核 Device Service | Tab5 esp32sim 支持已准入固件的 I²S1 双声道捕获和四槽 TDM 麦克风输入。[原生音频验证](validation-ledger.md#2026-12-11-tab5-原生音频sdmmc-与默认路由) · [旧后端 UserDemo 双麦记录](validation-ledger.md#2026-11-19-tab5-userdemo-原版双麦录制与回放) |
| WDT warm reboot | 本轮候选在 CoreS3 与 Nesso N1 上各通过 14 次热复位，主机断电复位的首次启动均读到 RTC_NOINIT 计数 0。[本轮证据](evidence/2026-12-10-c6-reset-domains/summary.json)。较早运行时的 Core2 与 AtomS3 各通过 14 次热复位。Core2 定向探针确认 APP 在 MWDT1 复位后执行 ROM 启动入口，原因码为 `0x0b`，PRO 应用继续运行。ROM 与 bootloader 返回应用，RTC_NOINIT 延续，会话持续可读。CoreS3 官方 UIFlow2 v2.5.5 应用使用 Device Service 的 VFS 编程模式完成两次 TWDT 和帧更新。原厂启动菜单经 FT5x06 选择 `APP. RUN → RUN (ONCE)` 后，已通过原生 Device Service 的 USB OTG CDC 收到提示符和命令输出。[同会话证据](evidence/2026-12-10-cores3-stock-repl/README.md)。 [板型、固件及运行时证据](evidence/2026-12-09-wdt-warm-reboot/README.md#app-reset-delivery)。NanoC6 的同一 v2.5.5 会话在 `machine.reset()` 后首启重新关联并取得 DHCP 租约。云授权仍为 `granted`，已验证匿名 MQTT 往返。带鉴权的云端应用会话待验。[本轮证据](validation-ledger.md#2026-12-10-esp32-c6-wi-fi-与断电复位) |
| 历史便携网络审查 | 1.102.0 的 `qemu-wifi` `review-sta`：每会话 UNIX socketpair 夹具，不需要 Linux 命名空间，返回事件、断言、稳定失败码与 pcap 隔离结论。8 款板卡控制固件 `32/32` 与预期一致；Tab5 报告 `network=unsupported`。审查服务当时已切换；2026-11-25 增加 `wifi_initialized` 判定与 `until=joined` 条件步骤。 [控制固件证据](validation-ledger.md#2026-11-24-便携-review-sta-网络审查控制固件) |
| 审核与 Linux Worker | Reviewer 0.31.1 核对了存储不足后的同任务恢复。托管 Linux 已通过原版 Core2 独立复审与 CardputerDict ADV 的 HTTPS、SD 和 PCM。 [审核证据](validation-ledger.md#2026-11-19-reviewer-磁盘容量归因与同任务恢复) [esp32sim 审核取证对照](validation-ledger.md#2026-11-30esp32sim-审核取证对照) |
| PaperDIY 原生 STA 板级准入 | 精确 `m5paperdiy` 模型在隔离 Linux 会话通过受控关联与 DHCP，开放最小 `generic-observe` STA 声明。未获得双向 TCP/UDP payload，原版 CrossPoint 应用尚未复测。 [限定证据](evidence/2026-11-23-paperdiy-native-sta/summary.json) |
| StopWatch 原版首次配网与重启 | esp32sim 上的 Demo Plus V0.6-OPT 从空 NVS 经过设置、AP 门户 JSON 提交和退出后取得 STA 地址。保存重启随 `92fc06f5…` 修复：断电复位清除 SRAM/RTC 域，中继丢弃已死 station 的关联，复位后首启内回连。独立复审冷启动 base 15/15、head 15/15，保存重启 5/5，无额外复位或 `sys_evt` 栈溢出。[原版冷启动证据](evidence/2026-12-10-stopwatch-provisioning/summary.json) · [修复证据](evidence/2026-12-10-stopwatch-save-reset/README.md) |
| 已知原版边界 | 98TAB5 1.3.0 和 M5TabOS 0.9.2 已在 esp32sim 自动面板档案冷启。M5TabOS 完成离线向导、主页和设置往返。 [原版冷启证据](evidence/2026-12-11-tab5-stock-98tab5-m5tabos/README.md)。Core2 2048 真机对照、UIFlow2 云端控制帧 Pong 和 NC1020 原版完整画面仍需验证。 [待办与关闭条件](runtime-model-gap-register.md) |
| esp32sim 浏览器工作台 | CoreS3 和 Cardputer-ADV 的本地导出在跨站无隔离 iframe 中通过 UIFlow2 编辑器运行、中断、重跑与 Worker 清理。历史双内核导出提供过 QEMU-WASM 选项。 [浏览器实测与边界](validation-ledger.md#2026-11-30esp32sim-浏览器工作台-uart-与文档例程) |
| 文档嵌入 | `embed=1` 提供 esp32sim 浏览器虚拟设备、固定固件及可选 Wi-Fi/NTP 夹具，正式 Pages 部署待验。Tab5 需要浏览器 C6 sidecar，当前未嵌入。Cardputer Zero 使用独立后端。多文件 Camera quickstart 尚未挂接。M5GFX 0.3.0 的方向变化使 17 个归档文档示例画面旋转，跟踪见 docs repo issue #820。 [部署契约](pages-deployment.md#跨站文档嵌入) · [验证记录](validation-ledger.md#2026-12-02-virtual-device-validation-browser-wasm) |
| 线上浏览器 | GitHub Pages 使用独立发布的 WASM 产物。已验证的板型、正式站点版本与适用边界见 [Pages 指南](pages-deployment.md)。 |
| 设备与 Unit | [设备目录](../devices/README.md)和[自动项目快照](project-snapshot.md)提供可用项。[视觉与 Unit 接入汇总](evidence/2026-11-03-visual-campaign-summary/README.md)保存历史里程碑。 |

## 一页结论

UIFlow 实时执行在原 MicroPython VM 经UART REPL部署运行，首次初始化后不重复刷固件；AIFlow/Agent使用Preview/checkpoint/Run协调，普通非托管会话保留`/program`。四款准入主机的PIR/Relay 已验证同 PID/固件/VM、原驱动、应用帧、循环替换与 SyntaxError 恢复。真实 CoreS3 Web 编辑器另验证双向输入/输出和实际帧像素送达屏幕，见[既有程序证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-live-program-web-and-hosts/README.md)。CoreS3/AtomS3R/StickS3/StopWatch 的 HUB 下 ENV III/NCIR/TVOC 与Encoder/8Encoder/Joystick v1.1 已验证同 guest 原驱动、独立leaf输入、I2C/QOM和guest LED写回，见[本轮证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-live-unit-preview/README.md)。QEMU 新增显式 `max_age_ms=1..1000` 的按需共享帧样本和 ETag/304；默认 GET、evidence、wait 与 stop 仍采集新帧。无后台采样或固定FPS保证，Tab5/network不继承。时间与程序身份冻结于真实采集，preview样本序号不代表guest重绘或与Unit状态的原子快照；真实CoreS3的条件请求、程序/重置失效、历史和导出边界已验收。独立有界帧请求与owner/decode隔离、CoreS3 PIR/Relay共享帧与双向控制已验；六leaf另有CoreS3真实网页输入/DOM读回。RGB/Encoder/8Encoder默认全灯同色反馈按排列不变性实现，非对称/不可用时撤色并标unknown；逐灯与旋转binding仍为UNIT-HOST-29 OPEN，范围见[本块证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-uniform-led-and-program-capabilities/README.md)。`/program`支持完整文件/资源和纯字节码`.mpy`依赖，同guest校验发布与托管模块替换；公共完整checkpoint保存/查询及同步revision引用已实现，串口按offset只读有界窗口。program_features明确main.py/fresh-globals/interrupt-only；普通导入不运行if-main，1.44可保存/读取main.mpy checkpoint，四主机双lane拒绝不打断旧程序已验；1.45显式manifest base沿传安全/能力/PSRAM并拒绝CAS来源冲突，CoreS3候选loader同VM重跑/异常/Ctrl-C/PIR诊断已验，1.46受控bootstrap真实bytecode canary后有条件开放main.mpy，gen45 CoreS3 stock保护/兼容固件ordinary与真实Preview Web共14执行（8MPY）已验；gen46最终恢复门禁另验2会话9执行（5MPY），最终平台1218项通过；默认stock仍false，更多固件/主机及完整清场按UNIT-HOST-33继续，见[公共入口验收](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-public-main-mpy/README.md)、[入口研究](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-uniform-led-and-program-capabilities/main-mpy/README.md)、[文件包证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-live-package-and-detent/README.md)和[当前块](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-visual-refresh-and-checkpoints/README.md)。FlashLight U152为partial GPIO/虚拟时钟模型：`0046` 四host路由历史与CoreS3 Web限定验收保留，旧完整矩阵66/67、Core2 IMU仍OPEN。`0047` 补真实pad连续观察与无假边沿冷复位；新`e318b2b7…`四host UIFlow-live均通过原厂constructor、100%/220ms flash、off与同PID Run替换，mounted Web以actual QOM snapshot replay通过，见[四host证据](evidence/2026-10-29-flashlight-cold-route-four-host/README.md)。`UNIT-HOST-37`因此关闭cold constructor/低基线；实时Web轮询、动态S1/PWM、完整OEN/IOMUX、光度/热/电气/真机仍独立。Scroll原驱动/Web按键/RGB/屏幕保留[限定验收](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-scroll-controller/README.md)，RGB队列、轴角、回绕、bootloader/持久化仍开放；其它Unit、更多主机/固件main.mpy、保存开机、Preview恢复/GC、SSE与AIFlow目标继续按[评估计划](plans/2026-10-26-aiflow-live-preview-api.md)维护待办。1.42稳定Preview/异步Run、持久化幂等/latest-wins、真实prompt独立取消、输入drain/帧门禁与保留保护已有[限定验收](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-preview-run-control/README.md)，含PIR包writing中取消后同VM恢复；1.43接通Live sessions托管消费者和完整文件读取，CoreS3 PIR/Relay外部完整包→Web保留MPY/资源编辑→同VM Run/输入输出/选定帧像素、取消恢复/续租关闭/ZIP与清理已验，见[Web验收](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-preview-web-consumer/README.md)。重启恢复/并发仅有宿主负控。新增四主机HUB控制组与U131 2Relay的托管Preview限定验收，原驱动、按键/触摸、双GPIO/蓝灯、取消恢复和清理已通过；2Relay另核精确历史帧SHA。窄屏/长dt构图UNIT-HOST-35限定修复，见[本块证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-preview-controls-and-2relay/README.md)；不继承其它guest/AIFlow/硬件PASS。调用侧另提供[独立 Agent Skills](../skills/README.md)，限定验证见[分发记录](plans/2026-10-29-agent-skills.md)，不继承其它固件或硬件 PASS。interrupt-only 不保证清空 native/定时器/IRQ/线程，断流/重连缺口保持 unknown。启动取消已有生命周期事务、pending自动收尾、停止意图版本、Network child收据和draining所有权门禁，见[取消回归](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-session-cancellation-f309/README.md)。Unit客户端旧请求/队列和装配污染已有[响应隔离](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-preview-client-fencing/README.md)；本客户端隔离不建立多客户端server快照全序，其它后端现场执行不继承宿主回归。`0078/0079` 在 QEMU `ef887469…` 上把单 encrypted external ESP-NOW peer 的 PN guard 从 duplicate drop 升级为 64-frame authenticated replay window：新 PN 推进 bitmap，window 内未见 older PN 接受一次，duplicate/窗口外帧在 MIC 后、RX DMA 前丢弃。UDP replay proxy 重复一帧仍只产生一次 drop；ReorderProxy 交换两帧后 replay drop 为 0 且双向 payload 保持。multi-peer replay window 与 PN lifecycle 后续分别由 `0081-0084` 补齐；RF、bit-exact controller 和真机继续独立登记，见[replay/window 证据](evidence/2026-10-29-espnow-external-ccmp-window/README.md)。stock `espnow.ESPNow` lifecycle runner 在 StopWatch↔StickS3 与 Core2↔StopWatch 完成 encrypted `add_peer`、delete 后 `[0,0]` 与 `get_peer`/`send` NOT_FOUND 负控、`mod_peer`、re-add 后 `[1,1]` 和双向 post-resume payload；`m5espnow.M5ESPNow` wrapper 也完成 peer-list 清空、delete 后 `send_data` no-op、re-add 和恢复传输。Core2 首轮单向 PRE 竞态已用 1.5 秒 hold 修正。`0080` 又在 QEMU `d2f25608…` 上把 classic ESP32/ESP32-S3 WiFi controller 的 crypto key-store MMIO 接入 external bridge：runtime-env 不提供 PMK/LMK 时，只有 guest 通过 stock `set_pmk`/`add_peer` 完整写入 16-byte LMK 且有效位置位后，bridge 才切换到 encrypted 路径。StopWatch↔StickS3 与 Core2↔StopWatch 正控均双向交付；不同 guest LMK 负控两端 `rx_packets=0`；delete/re-add/modify 后轮换到新共享 LMK 的 post-resume 交付也通过，见[guest key-state 证据](evidence/2026-10-29-espnow-guest-key-state/README.md)。`0081` 在 QEMU `de8d5b07…` 上增加三 guest shared-LMK fabric：CCMP 前固定 synthetic peer MAC，RX replay window 按 source-peer 分片 8×64；正控三端 payload 与 replay 负控 PASS。`0082` 在 QEMU `9c36bb52…` 上解析 stock key-entry peer metadata，按 receiver/transmitter 选择 per-peer LMK；三个 pairwise key 六方向 PASS，B/A cross-wire 只让 A↔B 归零，shared-LMK/direct guest-key 回归保持。`0083` 在 QEMU `1f3bb7db…` 上禁止 48-bit CCMP TX PN 回绕：PN 耗尽后 fail-closed；相同 LMK 重写保持 PN/replay 且 post payload 为 `0`，安装新 LMK 后 PN 从 zero 重启并恢复双向 payload；shared-LMK、pairwise 正控和 cross-wire 回归保持。`0084` 在 QEMU `54e7a7f7…` 上给真实 action-frame bridge 增加可校验 channel/rate envelope：受控丢两帧后重试恢复，channel 6 正控与 1↔6 双向 drop 负控 PASS，11/24 Mbps 混合 metadata 互见，60 秒 soak 的 A/B TX/RX 为 `528/527` 与 `527/528` 且无重复/错误；direct/replay/reorder/fabric/cross-wire/PN rekey 回归保持。`RUNTIME-06` 的 virtual-device 验收已闭环；bit-exact controller、RF/天线/实测 channel-rate、电气和真机继续独立登记，见[loss/channel/rate 证据](evidence/2026-10-29-espnow-loss-channel-rate/README.md)、[peer fabric 证据](evidence/2026-10-29-espnow-peer-fabric/README.md)、[per-peer key 证据](evidence/2026-10-29-espnow-per-peer-key-routing/README.md)和[PN exhaustion 证据](evidence/2026-10-29-espnow-ccmp-pn-exhaustion/README.md)。项目已经不是单固件 PoC，而是可执行的多设备 virtual-device 平台：

- Device Service 支持 lease、虚拟 Flash、[串口分源查看和原始下载](device-service-api.md#read-serial-incrementally)、frame/input/QOM、网络故障、
  pcap、evidence、历史恢复和 worker 生命周期； StickS3 原生 PM1、ROM 下载、USB CDC、隔离 Wi-Fi raw RX/TX 与 BLE HID 的证据和待验收范围见[运行时模型缺口](runtime-model-gap-register.md#runtime-10sticks3-固件审查中的-pm1usbble-hid-与-wi-fi-monitor)。
- S3/C6/Core2 的规范整机路径是 `qemu-unified`，同一 lease 和同一 guest
  内组合板级、WiFi、BLE 与 evidence；Core2 使用 `core2-native-hci`；
- 网络覆盖受控 DNS/TLS、exact/domain/CNAME 应答绑定、Host 校验、有界 IPv4/IPv6 出站、
  WPA2、断线恢复、双 guest fabric、隔离 worker、任务领取的响应丢失重试和 pcap。
  同 guest CNAME→HTTP、专用测试构建的 IPv6 TCP/HTTP 和 S3 WPA2-PSK 成对密钥已验证。原厂 UIFlow2 默认未启用 IPv6 link-local。
  [Cardputer 和 ADV 原生 STA](../tests/network/native_sta_peers/linux-session-summary.json)在无外部路由的 Linux namespace 内验证 DHCP、固定 HTTP、受控 DNS 和二进制 UDP。 [经典 Core2](../tests/network/native_sta_peers/core2-linux-summary.json) 使用原生 Open STA 和专用经典无线后端，在同一隔离条件下验证了 DHCP、受控 DNS、二进制 UDP 与审核准入。 [经典 Core2 HTTP](../tests/network/native_sta_peers/core2-http-linux-summary.json)同镜像通过固定正文正控和 Host 白名单拒绝负控。
  审核端可显式挂这些夹具，从同会话终态 pcap 记录传输观测。[Cardputer 和 ADV 固定 POST、TCP](../tests/network/native_sta_peers/local-streams-saved-review-summary.json)已验证保存快照的应用断言与错误回复隔离，任意 HTTPS 和云端协议为 `NOT RUN`。[审核会话重启证据与待验收范围](validation-ledger.md#2026-11-18-reviewer-创建中断恢复)；
- 固件入口包含 FirmwareManifest、WebBurner/M5Burner/ESP-IDF、capability、文件系统、session-isolated NVS/SD fixture、静态审查和 Secure Boot v2 镜像分析；
- Tab5、CardputerZero 和视觉外壳仍是可用子集，不能继承 S3/C6/Core2 的
  完整度。

当前阶段仍是 `PILOT`。`API-01` 的双主机接口审计、QEMU 0051–0067 与 SDK 候选修正见[本轮证据](evidence/2026-10-27-uiflow2-api-sweep/README.md)；最终 runtime 完整矩阵 68/68、零自动重试，stock 失败/配置/模型/可选外设边界继续保留，不能称全接口功能 PASS。2026-10-28 又在 StopWatch、StickS3、Core2 的当前 v2.5.3 镜像上完成三设备复测：system runtime、sockets、MQTT、network、EzData 和候选 HTTP/Modbus 路径稳定，确认并修复 requests2、BLE UUID32、Modbus transform/async、M5UI Canvas/Image/Spinbox 共享缺陷；随后分别重建三台候选 application，QRCode.setText 从旧文本 oracle 失败转为新文本 PASS，TLS epoch 从证书过期转为三台各 5/5 mTLS HTTPS PASS。`Display.drawPixel` 定位为 framebuffer panel 缺少 Python transaction，而非 CO5300 单像素限制；候选三台通过 standalone 奇偶像素、相邻像素保留和显式嵌套事务。三台 Mic `record`/`recordWavFile` 与 Speaker raw、WAV/file 已在最终 QEMU 完成数据面验证；`0062` 修复 ESP32-S3 固定两秒/128 描述符后停止 DMA completion。Core2 A/B/C 经 FT5x06 触控条、PWR 经 AXP2101 事件，四例 `WAS_HOLD` 与 remove 均通过最终 runtime；`0063` 首版曾吞掉 `key:p`，现已修复并由 `test_core2_touch_buttons_patch` 锁定。物理触控、声学、PMIC 电气和真机仍 `NOT RUN`。`0067` 的 opt-in ESP-NOW virtual-peer loopback 已让三台原厂 `espnow`/`m5espnow` 的 unicast、broadcast、recv 和 IRQ 通过正常 controller TX/RX DMA；外部 peer、PMK 加密 payload、跨设备 fabric 与 RF/timing 仍为 `RUNTIME-06`。见[三设备证据](evidence/2026-10-28-multi-board-uiflow2-revalidation/README.md)、[音频证据](evidence/2026-10-28-three-board-audio/README.md)、[Core2 输入证据](evidence/2026-10-28-core2-touch-buttons/README.md)、[QR/TLS 候选固件证据](evidence/2026-10-28-qrcode-tls-candidate-firmware/README.md)、[drawPixel 证据](evidence/2026-10-28-stopwatch-drawpixel-transaction/README.md)和[最终接口复测](evidence/2026-10-28-espnow-and-three-board-interface-retest/README.md)。Core2 UIFlow2 公开最小首帧/WLAN 及 SPI DMA 双消费撕裂已修复，离线 MAC/MMIO/DMA/IRQ、Widgets、字形与显式 WiFi 分别验证；[本轮证据](evidence/2026-10-27-core2-startup/README.md)不关闭旧 UIFlow1 LVGL7 `RUNTIME-03`，原始私有完整应用及物理硬件也不继承通过。 2026-12-11 两板 v2.5.5 原版 TLS 正确时钟与错钟负控通过，StopWatch Image 浮点缩放及 Spinbox 整数步长通过。同版本候选通过 HTTP 编码、Modbus TCP→RTU 与 TCP async、StickS3 BLE UUID32/get_client、StopWatch Canvas 三角形。正式修复版待复验。2026-12-11 独立复核在 `b34c768a` 运行时重跑上述 lane：候选 requests2 线上字节、Modbus TCP→RTU 三帧、StickS3/StopWatch BLE UUID32 与 `get_client`、StopWatch Canvas 三角形均复现通过，原版失败保留；RTU async 坏 CRC 的 0027 候选镜像返回空列表并继续有效读回，StopWatch S3 BLE 准入补入后完成一次端到端会话。正式镜像仍待发布。见[esp32sim SDK 证据](evidence/2026-12-11-uiflow2-v255-sdk/README.md)。

历史过程（以下 `OPEN`/`PARTIAL` 均指当轮，不覆盖后续关闭范围）：runtime `78555183…` 的三设备 system、shared、17 个设备组和通信/音频/候选接口均重绑 PASS 且无 retry；Device Service API 的 81 operations/95 cases 也 PASS。stock HTTP、Modbus async 和 TLS epoch 缺陷继续保留，固定候选分别在相同 runtime 通过 2/2、50/50 和三台各 5/5，见[最新接口复测](evidence/2026-10-28-three-board-uiflow2-latest-runtime/README.md)。`0070` UART virtual-clock trace 进一步证明 legacy Core2 的 BOARD/APIKEY 发生在 normal-WDT 后，shift=2 仍 reset，不能把 accelerator override 当修复；该轮 `RUNTIME-03` 仍为 OPEN，normal-WDT stock startup 后由 `0095` 关闭；setup/REPL 与任意应用仍由 `API-01` 覆盖。
2026-10-29 又在 QEMU `fccfa931…` 上完成 StopWatch、StickS3、Core2 的三设备全接口复测：system 各 `50 PASS + 1 STATE_PASS`、shared 各 `7/7`，通信、EzData、音频、ESP-NOW 和已选设备组稳定。StopWatch/Core2 各完成 28 类、505 个 M5UI 文档方法，stock 仍稳定复现 Canvas triangle、Image float scale 和 integer Spinbox step 三个缺陷；StopWatch candidate 状态和画面均通过，Core2 candidate 状态 `4/4`。该轮当时仍观察到 Core2 全屏刷新条带；后续 `0074` 定位为 DMA descriptor 与 CPU data-register 对同一 panel flush 的双消费，修复后 hash-pinned candidate 的 triangle/image 两个 frame oracle 均为 `FRAME_PASS`，见[M5UI DMA 修复证据](evidence/2026-10-29-core2-m5ui-dma-dedup/README.md)。三台 stock GATT 在该轮因 internal controller/board-ready 边界不可用；后续 Core2 改用 `core2-native-hci` + matching ELF，独立 `ble-nus` session 全部通过，见[Core2 stock BLE 证据](evidence/2026-10-29-core2-stock-ble-native-hci/README.md)。StopWatch/StickS3 stock controller、BLE 安全、RF 和真机仍开放。本轮同时修复 M5UI 设备尺寸与旋转、Core2 超时预算、完整 BLE 身份表和 Core2 blocker 文案，见[三设备全接口证据](evidence/2026-10-29-three-board-uiflow2-full-retest/README.md)；该结果不关闭 Core2 legacy `RUNTIME-03` 或任何真机边界。
随后的 `9bf74439…` 再次复测重新执行三台 system/shared、board display、通信、audio、ESP-NOW 和板级接口；StopWatch/Core2 的 M5UI 文档 widget 方法加 lifecycle 均有可观察结果且没有漏测。stock M5UI 失败保持，hash-pinned candidate 的状态和 frame oracle 通过；requests2/Modbus/TLS candidate 三台重绑通过，Core2 `0021+0025` M5BLE candidate 通过。stock `requests2`、Modbus async、TLS、Core2 `Server.get_client` 失败负控及 StopWatch/StickS3 internal-controller BLE 边界继续保留，精确计数和证据见[接口再次复测](evidence/2026-10-29-three-board-uiflow2-interface-retest-r2/README.md)。当前 QEMU `05a43941…` 的第三轮复测再次得到相同 board/system/shared、协议、audio、ESP-NOW、M5UI 和板级结果；StopWatch/Core2 candidate 的状态及 frame oracle 也保持。Core2 network 在三设备首轮冷启动并发时出现过一次 re-activate 后立即 scan 未看到 fixture AP；隔离及随后并发重复均通过，保留为调度/启动控制，不记作稳定接口回归。见[最新 QEMU 接口复测](evidence/2026-10-29-three-board-uiflow2-interface-retest-r3/README.md)。最新 QEMU `dd4b1b34…` 的 r4 并发复测没有发现新的稳定接口回归：三台 system/shared/board、协议、audio、ESP-NOW、BLE、hardware matrix 和设备本地组保持，StopWatch/Core2 M5UI 仍为 507 结果零漏测；Core2 network 首轮恢复 `14/14`。三台 requests2/Modbus/TLS candidate 及 StopWatch/Core2 M5UI candidate 均通过，stock SDK、StopWatch/StickS3 controller、外部/加密 ESP-NOW、legacy `RUNTIME-03` 和真机边界不变；`0085` 另关闭 AWS ATECC608 初始化并由三次同 SHA session 得到 nonempty frame，见[接口复测 r4](evidence/2026-10-29-three-board-uiflow2-interface-retest-r4/README.md)和[ATECC608 证据](evidence/2026-10-29-core2-atecc608/README.md)。
随后 `0076` 在 QEMU `df0e20f1…` 上补上 ESP-NOW 外部明文 peer 基线：StopWatch↔StickS3 与 Core2↔StopWatch 两对独立 guest 都经正常 controller TX/RX DMA 双向收到对方 action-frame payload，四个 session 均保留 evidence 并完成清理。该 bridge 默认关闭，只使用显式配对的 loopback UDP 端口，拒绝残缺/相同端口和与 `0067` 同 guest loopback 混用。`RUNTIME-06` 仍为 `PARTIAL`，因为 PMK/LMK/CCMP、错误 key、完整 peer 生命周期、丢包/重试、channel/rate、RF 和真机均未覆盖，见[外部明文 peer 证据](evidence/2026-10-29-espnow-external-peer/README.md)。
随后 `0077` 在 QEMU `5340171c…` 上给 external bridge 加入真实 AES-CCMP/MIC：PMK 只保存 wrapped LMK，TX 以新 PN/MIC 加密 action body，RX 在 normal DMA 前验证并在失败时丢弃。StopWatch↔StickS3 完成明文、正确 key、错误 LMK 和 wrong-PMK/same-LMK，Core2↔StopWatch 完成正确 key 与错误 LMK；十二条 session 路径中正确 key 均双向交付，错误 LMK 的所有方向均为 `EXPECTED_DROP` 且 `rx_packets=0`。PMK/LMK 已从 API snapshot 与 persisted session JSON 脱敏。`RUNTIME-06` 仍为 `PARTIAL`，因为该 lane 使用 explicit key fixture，不证明 guest `set_pmk`/`add_peer` 状态传播，peer lifecycle、replay、loss/retry、fabric、channel/rate、RF 和真机仍未覆盖，见[external CCMP 证据](evidence/2026-10-29-espnow-external-ccmp/README.md)。
Core2 legacy 旧裸 QEMU 控制同时缺少 matching LittleFS2 VFS 和 `misc.esp32_wifi` NIC；改用 UIFlow 自带 packer 与 `/api/v1` 的 `runtime=qemu-wifi` 后，120 秒诊断已执行注入的 `CORE2_LEGACY_VFS_BOOT`。随后 `0068` 修复 legacy HSPI/SPI2 与 UIFlow2 VSPI/SPI3 的共享 panel routing，legacy `m5stack`/`lcd` probe 从 0 变为 1422 nonblack pixels；`0069` 修正 protected `WDTPROTECT` 下合法 `WDTFEED` 被丢弃的模型错误，但同固件 60 秒正常 WDT 仍在 `17.2529 s` 触发 TG0 stage-1 reset。原厂 startup UI、setup/REPL 和应用帧仍未完成，`RUNTIME-03` 保持 `OPEN`。`0071`-`0073` 又把 WDT-off 的工作预算收窄到稳定的 `0xBB/64 -> 0x05/1` 循环：`0x05` 主要由 ROM read-command 区间的 `0x4006222c` 发起，`0xBB/64` 主要来自应用 segment 5 的 `0x40093b57`；同一 frozen QEMU 的 normal-WDT 仍在 `17.2536 s` reset。没有 matching legacy ELF/MAP，当前仍不能把 issuer PC 命名成精确应用函数或据此关闭启动问题，见[issuer PC 证据](evidence/2026-10-29-core2-ssi-command-pc/README.md)。旧无 NIC 黑帧不再单独作为显示完成路径结论，见[协作 IRQ/RMT 证据](evidence/2026-10-28-cooperative-highint-rmt/README.md)、[VFS/WiFi fixture 校正](evidence/2026-10-28-core2-legacy-vfs-wifi-fixture/README.md)、[dual-SPI panel routing](evidence/2026-10-28-core2-dual-spi-panel-routing/README.md)和[最终接口复测](evidence/2026-10-28-espnow-and-three-board-interface-retest/README.md)。`0075` 表明 RDSR bit0 始终为 `0`，主要预算位于 `0xBB/64` 后的 scheduler/list 跨核锁竞争；failed-CAS slice yield 没有移动 normal-WDT 的 `17.249 s` TG0 stage-1 reset，`RUNTIME-03` 仍 `OPEN`，见 [status/CAS 证据](evidence/2026-10-29-core2-legacy-status-cas/README.md)。`0086` 修正 episode 诊断在 no-I/O translation block 中读取 virtual clock 导致的 `Bad icount read`，并用同一 public SHA 的 normal-WDT/WDT-off 两个 10 秒 freeze 测得 `0x3ffbf2cc` 分别有 `162/166` 个等待区间、累计 `6.743/6.601 s`、最长 `483/581 ms`。控制流与 public ESP-IDF v3.3.5 匹配后，热锁是 `xTaskQueueMutex`，主要 waiter 为 `xTaskIncrementTick`/`vTaskSwitchContext`；失败 CAS yield 在 10 秒降低 task-queue 等待，但 15 秒时总预算转移到 queue mux `0x3ffb7ab0`，normal-WDT reset 和黑帧不变。exact legacy ELF/MAP、host-vCPU 调度延迟与实际 guest 长临界区仍未区分，该阶段 `RUNTIME-03` 仍为 `OPEN`，后续 stock startup 关闭范围见 `0095`，历史控制见[episode 证据](evidence/2026-10-29-core2-legacy-cas-episodes/README.md)。

`0088` 的同 binary A/B 进一步证明单线程 RR 的 100 ms quantum 会把跨核 spin 放大：5 秒 WDT-off 的 CAS/contended/episode time 从 `1,070,625/984,964/2.240 s` 降到 `91,465/2,702/1.018 s`，SSI 工作近似不变；但 normal-WDT 仍在 `17.248 s` TG0 stage-1 reset。exact legacy ELF/MAP 与启动生命周期仍未闭环，该阶段 `RUNTIME-03` 仍为 `OPEN`，后续 stock startup 关闭范围见 `0095`，历史控制见[episode 证据](evidence/2026-10-29-core2-legacy-cas-episodes/README.md)和[scheduler 证据](evidence/2026-10-29-core2-contended-cas-scheduler/README.md)。
三次同 SHA、同 QEMU 的 `17.2 s` normal-WDT bounded-stack freeze 均把 CPU0 稳定定位到 `spi_flash_op_block_func` 等待循环，CPU1 则在 IPC、队列和调度路径间变化；BIN 控制流与 public IDF source shape 匹配，但没有 exact legacy ELF/MAP。`0089` 修复 PC trace 的 `Bad icount read`；两次 normal-WDT 运行在 reset 前记录 `12.6k` 次正常 handoff，CPU0 wait 约 `57%` 预算、单次最大 `<6.8 ms`。issuer 关联又证明“零 Flash 命令”的 handoff 仍有约 `0.89 ms` 成本，而 initiator IPC 往返 source shape 独占约 `0.616 ms`；`100 us` RR 和临时 immediate-yield 均无改善。`0090` 将 deterministic `-icount` 的双 vCPU budget 默认限制为 `10 us`，同 trace A/B 显著降低 CPU1 initiator 的 `can_start→IPC return` 和 peer block wait，Core2 UIFlow2 设备组回归保持 PASS。但最终 normal-WDT 仍在 `17.2429 s` reset，未到 `BOARD NAME`/`APIKEY`/REPL，302-byte 黑帧不变；这证明跨核调度延迟是可修的放大器而非完整启动根因，`RUNTIME-03` 仍 `OPEN`，见[per-vCPU budget 证据](evidence/2026-10-29-core2-icount-percpu-budget/README.md)。
最后的 normal-WDT 阻断由 `0095-esp32-legacy-wdt-level-delivery.patch` 关闭：legacy ESP-IDF 3.3.5 的 task watchdog 设置 `WDTCONFIG0.LEVEL_INT_EN` 并通过 `esp_intr_alloc` 注册 TG0 WDT interrupt，但不写 `INT_ENA.WDT`；历史 `0035` 把 WDT level 错按普通 masked-status 门控，导致 stage-0 ISR 不可达。`0095` 保留 `INT_ST` 和非 WDT source 的 mask 语义，只让 WDT level 在 `LEVEL_INT_EN=1` 时跟随 `INT_RAW.WDT`。同一 public SHA、`runtime=qemu-wifi`、真实 session Flash/WiFi 路径、默认 `10 us` per-vCPU budget 和 normal WDT 的三次 Device Service 运行均越过原 `15.55 s` reset，完成 BOARD/APIKEY/boot-start/boot-done、至少一轮 reconnect 生命周期，并稳定运行到 guest virtual `300 s` 以上；原厂 API Key startup UI 保持非空，Core2 UIFlow2 设备组通过。另一次同路径运行进入真实 `Wi-Fi Connect` / `Connecting to myssid` 页面；Ctrl-C 没有产生 REPL prompt。见[WDT level delivery 证据](evidence/2026-10-30-core2-legacy-wdt-level-delivery/README.md)。

## 本轮目标盘点

| 目标 | 已经落地 | 当前缺口 | 结论 |
| --- | --- | --- | --- |
| 网络 namespace、DNS/egress、pcap、错误密码、断线和重连 | controlled DNS A/AAAA/CNAME、有界 IPv4/IPv6 egress、TLS/Host policy、pcap、WPA2-PSK 正确/错误密码、radio/AP 恢复、DHCP renewal、双 guest fabric、worker-local QEMU 和 claim response-loss idempotency | `NET-04` 的物理跨主机 executor/reattach、跨主机 queue/session/evidence 存储、无 reachable seed 的任意 NAT、QEMU guest/controller 内部状态和外部 side-effect ownership | 核心虚拟设备路径可用，生产网络仍为 `PILOT` |
| Core2 cache/PSRAM、原生 BT controller、DNS/公网 | QOM `8 MiB` PSRAM、upper-bank MMU、虚拟 PSRAM 压力、OpenMAC WiFi、公网 DNS/HTTP、native-HCI、外部 NUS GATT、重连、长稳、当前容量并发、legacy dual-SPI panel routing 和 normal-WDT startup | 物理 PSRAM/cache timing、bit-exact BT controller/baseband、更大规模和持续吞吐；setup/REPL 与完整 factory application 转入 `API-01`，probe 非空帧不等于任意应用 | 功能级路径和 legacy startup 已可用，物理/controller 等价性仍 `OPEN` |
| FirmwareManifest、WebBurner、安全配置和 capability mismatch | merged/segmented、WebBurner/M5Burner/ESP-IDF、content-stable manifest、ZIP path/casefold/symlink 与资源唯一性、显式 sdkconfig 优先级和 multi-build SoC 选择 fail closed、mandatory capability policy、unknown required capability fail closed、文件系统/NVS/SD、静态审查、Secure Boot v2 镜像数学、aggregate/image/eFuse understatement/key mismatch/secure-version rollback fail closed，以及 Device Service `1.51.0` operator runtime ACL | guest filesystem ACL、完整许可、live eFuse/trust root、生产 key、bootloader anti-rollback 执行、真实云端业务和更多固件族 | 导入、静态审查和 service runtime policy 可用；guest 运行态安全、trust root 和通用兼容性仍为 `PILOT` |

这三组能力已经串进同一个 Device Service lease/evidence 模型，但“同一 guest
完成某条路径”只证明该固件、设备、profile、输入和观察窗口，不等于物理 RF、
电气测量、生产密钥或任意固件兼容。

> 以下 Core2 段落保留 `RUNTIME-03` 关闭前的历史首失败点；`0095` 之后的
> 当前状态只看本页表格、Backlog 和运行时缺口登记。
> `0031-0041` 中被否定的旧假设仍保留，防止 UART storm、永久 handoff
> deadlock、TG1 feed 停止或“Flash 扫描永不结束”回流为当前根因。

Core2 legacy I2C 的 board-bus routing 已修正：AXP `0x34` 与 RTC `0x51`
现在共享 `/machine/soc/i2c0/i2c` 并正常 ACK，原 `I2C bus error (19)` 消失。
同一固件随后由 TG0 stage-1 触发 watchdog system reset，仍没有非空应用帧，
这是 `0095` 之前的阶段。当前 `RUNTIME-03` stock startup 已关闭，PMIC
寄存器或 I2C routing 也不再解释首个失败点。

TIMG watchdog trace 已证明默认单会话能够持续喂狗，而并发 lease 或显式
accelerator 对照会在不同 CPU/PC 触发 interrupt-WDT；这些结果已排除了把问题
归因于单一固定 PC、PMIC 或 RTC 地址的做法，但说明 legacy 路径仍与宿主调度
和启动期同步有关。最小 ESP-IDF 探针又抓到了一个
独立的 generic Xtensa timer 缺陷：timer ISR 在最后的相等窗口写入
`CCOMPARE == CCOUNT` 时，旧减法把下一次到期算成 `2^32` ticks，等价于在
Core2 上延迟约 26.8 秒，足以触发 interrupt-WDT。`0034` 只把相等期限安排到
下一 cycle，其他 32 位回绕语义保持不变；修复后的
`CORE2_FLASH_IPC_READ_START` 首启动门禁已在 trace 开/关和固定/auto icount
对照中通过。此前“flash 读取前 spinlock owner
mismatch”来自探针把 4096-byte 局部数组放进 4096-byte 任务栈，已经作为
harness 缺陷撤销。

在这个历史阶段，legacy UIFlow 仍由 TG0 stage-1 reset、PC `0` 和黑帧
阻断；timer-deadline 子问题当时已 `FIXED`，但 normal-WDT startup 尚未
闭环。后续 `0095` 已关闭 stock startup，setup/REPL 与任意应用转 `API-01`。

后续 high-priority IRQ 诊断确认，早期固定 CPU0 `0x400843…` / CPU1 `0x400864…` 双等待是单线程 TCG slice 造成的调度 artifact：发送端会在 peer handler 观察共享 start/end flags 前开始下一轮。旧 setter trace 在 reset 前记录约 `4,376` 次 completed handoff；`0065` 进一步在 handler `memw` 发布 start 后和 sender `retw` 返回 end 路径时协作让出，五轮首启动均在约 `5 s` 越过旧固定双 PC。

另一个独立失败来自 classic ESP32 RMT 未实现：`conf0.mem_size=0` 会让 Neopixel translator 分配 0-byte buffer 并报 `OSError`。`0066` 补寄存器、RMTMEM、threshold、`TX_END` 与 INTMATRIX source 47 后，同一固件到达 `BOARD NAME`/`APIKEY`，WDT-off 68 秒仍为黑帧。

继续对照后又确认两个独立模型事实：

- TIMG 的 WDT level 输出与普通 `INT_ST` 不同：legacy ESP-IDF 3.3.5 task watchdog 只设置 `WDTCONFIG0.LEVEL_INT_EN`，不写 `INT_ENA.WDT`。`0035` 按 masked status 门控 level 的历史假设因此错误；`0095` 保留 `INT_ST = INT_RAW & INT_ENA`，只修正 WDT level delivery。最终三次 normal-WDT service 运行均越过原 stage-1 reset 并稳定到 guest virtual `300 s` 以上；
- legacy 启动期的 QIO Flash 扫描是明显的逐字节 SSI 成本热点。临时
  `blk_pread` 诊断路径在抽样 cache line 上与后续 SSI 数据流逐字节一致，
  但该路径绕过 SSI 数据阶段；先前一次到达 `Performing initial setup`、
  MicroPython 版本和 `>>>` 的结果在当前重建的 120 秒窗口中未复现；
- `0036` 新增保留 m25p80 命令/地址/dummy/STATE_READ 语义的 SSI 批量
  数据面。抽样批次与原逐字节路径完全一致，Core2 UIFlow2 设备组和共享
  控制器完整 UIFlow2 矩阵都通过；但正常 WDT 下 legacy 仍在观察窗口内
  复位，关闭 WDT 后也没有进入 setup/REPL；
- 直接物理内存 state trace 观察到 `s_flash_op_can_start`、
  `s_flash_op_complete` 和 cross-core reason 反复在 0/1 间变化。CPU0
  会多次位于 `spi_flash_op_block_func` 等待路径，CPU1 位于 cache/DPORT
  或任务切换路径，但这不支持“握手永久不完成”的旧判断。
- `0037` 增加默认关闭的统一 handoff trace，把 virtual time、CPU、guest PC、
  cross-core、DPORT cache、SSI transaction 和 TIMG WDT 写进同一日志格式。
  早期 normal-WDT 配置曾观察到 TG1 最后一次 feed 后恰好
  `800,000,000 ns` 进入 stage-0 timeout；该现象保留为特定 trace 配置下的
  历史观测，不能用它继续断言当前固定配置必然出现 TG1 feed gap。
  WDT-disabled `sample=1024` 与 trace-off 产生相同 Serial SHA，均为
  启动 banner、无 setup/REPL，说明该采样级别没有改变序列结果。
- 额外的 1 ms PC 采样对照仍复现固定 800 ms gap，但更早 reset。最终窗口
  的地址簇是 CPU0 `0x400843ac/af/b1`、CPU1 `0x4008649c/9e`。后续
  BIN/ELF 字节审计否定了此前沿用的 UART ISR/MicroPython VM 符号：local
  UIFlow2 v2.5.3 ELF 与 public UIFlow_Core2 v1.15.4 BIN 在三个 CPU0
  地址上全部不一致。BIN 自身在该区域是包含 CPU ID、DPORT
  `0x3ff000e8/e4` 和 Flash/cache handoff 状态的控制流，但精确函数仍未被
  matching ELF/MAP 绑定。UART storm 解释因此撤回。
- `0038` 增加默认关闭的 `M5SW_ESP32_HANDOFF_PAUSE_NS`：QEMU 在指定
  virtual time 输出 pause marker 后对自身发送 `SIGSTOP`，不启用高频 PC
  采样。两次独立冻结分别落在 `14.800033 s` 和 `15.301447 s`：
  - 早窗口没有固定 PC；
  - 晚窗口中 CPU0 停在 `0x40087980`，CPU1 停在 `0x40084484`；
  - CPU1 `INTSET=0x40`、`interrupt_request=CPU_INTERRUPT_HARD`；
  - BIN 自身在 CPU0 地址附近清零 `0x3ffc7ec8`、置位
    `0x3ffc7ec9` 后循环等待前者，形态与旧 ESP-IDF
    `spi_flash_op_block_func` 的 complete/can-start 握手一致；
  - CPU1 地址附近清零 `0x3ffc7750/54`，调用者位于同族的 cache handoff
    路径。
- `0039` 在 pause 前直接记录 CPU、handoff flag、DPORT/cache、SSI 和
  cross-core counters。14.8/15.3/15.9 s 三点中 CPU0 前两点均停在
  `0x40087980`，CPU1 在 15.9 s 进入不同路径；cache-sync calls 增加
  `16144 → 16180 → 17444`，changed-page 累计值停在 `6679`，而 SSI
  transactions `6984 → 6998 → 7506`、cross-core writes
  `40274 → 40566 → 43584` 继续增加。两核整体永久停止被排除。
- `0040` 用默认关闭的 BIN-bound PC 列表记录 complete/can-start
  set/clear 四个 setter。首轮 normal-WDT 在 `5.913935 s` 出现 stage-0
  timeout、`15.914787 s` 首次 reset；reset 前四个 setter 各命中约
  `4,377` 次。cache handoff 反复返回，不再支持“单次 handshake 永久
  不返回”。
- 新增 `run_wdt_liveness.py` 的三次独立 artifact-bound 对照关闭 PC trace、
  保留 TIMG verbose trace。三次运行都在约 `5.91 s` 观察到 TG0 stage-0
  timeout，此时 WDT 中断被 mask；随后同一 TG0 在约 `15.91 s` 进入
  stage-1 system reset。TG1 每轮仍完成 `6,618-6,807` 次 feed，最大相邻
  间隔 `8.478-10.410 ms`，最后一次 feed 距 reset 仅
  `1.779-4.271 ms`，`0` 次 TG1 interrupt-WDT；stage-0 后也没有 TG0
  feed、reconfigure 或 protect 写入。当前首 reset 分类为
  `BOOTLOADER_TG0_STAGE1_RESET_WITH_TG1_LIVE`，历史 `800 ms` TG1 gap
  为 `NOT_REPRODUCED`。
- WDT-off 只作为诊断 control：新增 `0041` register/pointer/stack dump 后，
  45 秒与 120 秒两个独立 lease 都停在 CPU0 `0x4026306e`（`waiti` idle）和
  CPU1 `0x40100049`（LVGL 双缓冲 flush wait）。flash-cache handoff 计数在两次
  snapshot 中均为 `49,848` calls / `45,847` changed pages，SSI 均为
  `22,554` transactions / `671,936` RX bytes，最后活动停在约
  `43.91-44.00 s`；cross-core writes 仍从 `123,476` 增加到 `139,094`。
  BIN-bound 反汇编把 wait 定位到 LVGL 7 `lv_refr_vdb_flush`：`A2` 是
  `lv_disp_buf_t`，`A2+24` 是 `flushing=1`；`A10` 是 display driver，
  `A10+28` 是可空的 `wait_cb=0`。两次 flush 的显示对象都有两个有效
  buffer，因此这是在等上一帧异步 flush 完成。
- `0x40174758` display `flush_cb` 在 WDT-off trace 中于
  `44.198632 s` 调用一次，但本应调用 `lv_disp_flush_ready()` 的
  `0x40174884` completion callback 没有出现；302-byte 黑帧不变。
  `0042` 补了 `SPI_SLAVE.TRANS_DONE/TRANS_INTEN` 到 SPI IRQ 的模型，
  可观察到 `trans_done=1/trans_inten=1/level=1`，但 50 秒窗口内仍未看到
  completion callback，normal-WDT 仍在约 `15.9157 s` 由 TG0 stage-1
  首 reset。因此后续问题已经从“未知 late object”收敛到 display
  flush -> SPI interrupt -> completion 链。

`0095` 之前的历史 timing 控制：2026-10-30 的 deterministic `-icount` sweep 把当时首失败点继续向后推进：
`shift=2` + `1 us` fairness cap 在 normal WDT 下于 `4.66 s` 输出
BOARD/APIKEY、在 `8.50 s` 执行完 matching 原厂 `/flash/boot.py`；但
`shift=3`/`shift=2` 的 `1 us` 控制都没有产生启动 UI。WDT-off 15/20 秒两份结果都停在双核 Waiti，
最后一次 Flash/cache 同步在 `9.36 s`，而 FRC timer 仍继续回调，因此“无终点 Flash scan”和“全部 timer 停止”都不再支持。
显式 UART 诊断在 guest virtual `9.27 s` 捕获到
`wifiWebCfg.py::_thread_task -> menu/wifi.py -> m5stack_ui.py:526`；
当时观察到的下一阻断是 boot.py 之后的 WiFi 配置/UI 线程等待，随后才是 display
flush completion。`shift=2/3` + `1 us` 只是诊断控制，不是产品修复。
`0091` 另将 TIMG watchdog arm 的 anticipate 语义改为 `timer_mod_ns()`；同固件 8 秒虚拟时点得到 live frame，而 WiFi 配置 stub 后当前 display/LVGL 路径已渲染完整 `320x240` App/Flow/Setup 菜单（`76,760` nonblack / `417` colors），长窗仍 TG0 stage-1 reset。Core2 `qemu-wifi` 随后增加严格的 legacy `deviceCfg` overlay，只更新 session Flash 副本并记录 hashed SSID/base/effective SHA。`0092` 再把 per-CPU instruction-cache-ready 状态送入 INTMATRIX，在 cache disabled 窗口暂存并恢复后重放 WiFi MAC level；同一原厂固件在默认 budget/normal WDT 下不再出现 cache-disabled panic，boot markers 后渲染 API Key 页面，但随后仍进入 TG0 WDT reset。`0093/0094` 又把 classic WiFi beacon/inject/timestamp 固定到 virtual time，并让 station DHCP 与双向 host 数据走正常 slirp 路径；stock Core2 WiFi scan→association→DHCP→HTTP 多轮首启动均 PASS、获得 `10.0.2.15`，Device Service 也开始把 SSID/password/auth 同时传给 classic 与 S3 NIC。legacy normal-WDT 仍复位，剩余 blocker 是 normal-WDT 生命周期、setup/REPL 和完整应用帧；该阶段 `RUNTIME-03` 仍 `OPEN`；当前 normal-WDT stock startup 已由 `0095` 关闭，setup/REPL 和任意应用继续独立验证。历史控制见[legacy WiFi config 证据](evidence/2026-10-30-core2-legacy-wifi-config-overlay/README.md)、[WiFi IRQ cache gate 证据](evidence/2026-10-30-core2-wifi-irq-cache-gate/README.md)和[classic WiFi station 证据](evidence/2026-10-30-core2-classic-wifi-station-time/README.md)。
精确批次、通过率、artifact 哈希和符号化结果见[验证证据台账](validation-ledger.md)。

所有仓库结果默认是 `virtual-device validation`。只有明确标注
`hardware validation` 的同固件路径结果才能描述物理 RF、功耗、声学、光学、
机械、电气或真机安全状态。

## 当前工作与下一门禁

`UNIT-01` 的历史外壳验证固定于公开 `3681a6482aff96501d44659ba5a1603246f1fe1f`：
14主机/113视觉Unit及287张许可PNG通过独立完整浏览器检查，默认配置不外推83项变体；
80款仅视觉；内部协议登记34种，新增U131双GPIO/蓝灯、8Servos HAT/Unit、Joystick2 与 NFC Unit；Scroll及2Relay均保留partial边界；不得继承MCU完整行为、机械或电气等价结论。
见[外壳与checkpoint证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-visual-refresh-and-checkpoints/README.md)及[Scroll证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-scroll-controller/README.md)：新pin下同色灯/Scroll实际Web复测与原I2C/RMT驱动分层验收；九patch冷构建和四主机同VM程序属于前轮控制器证据。新10-patch独立冷构建850426下CoreS3定向7PASS、完整矩阵66/67；Core2 IMU相同marker黑、UART正确，独立单例PASS不回写完整轮，UNIT-HOST-21仍OPEN。34款协议登记可从固定源码栈重建，精确范围见[本块证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-preview-controls-and-2relay/README.md)；视觉和协议保留独立来源。

`UNIT-HOST-36`：`0087` 在共享 GPIO reset 建立电平后先通知 Unit observer，再走正常 listener；AtomS3R 同固件 fixed/pre-fix A/B 对单 Relay 和双通道均复现旧计数跨 reset 泄漏并在 fixed 清零，只覆盖数字 GPIO，不表示机械触点/线圈/负载/电气或其它 Unit reset，见[证据](evidence/2026-10-29-unit-hard-reset-output-boundary/README.md)。

CoreS3 的逐型号功能证据现已通过同 guest/controller、真实浏览器和全型号桥契约三层汇总；每个运行例都有实际 PID→QEMU SHA、同固件、串口、帧、冻结 Unit contract、停止前 ZIP 和保留历史。
显式选择来自 gen7 的 16 个成功记录与 gen8 的 11 个补测记录；原轮失败、中断和未执行项保留，不能称为单次 27 项全绿运行。
见[严格选择与范围](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-final-selection-a8fe/README.md)。
该历史选择中 26 款使用原 Unit 驱动路径，IR 只在明确 opt-in 的 custom callback-root
补丁下闭环；原发布包装驱动的 GC 回调和 uint8/native16 TX 边界仍单列。
后续更严格的 Buzzer 定时检查发现旧断言会接受稍后的手动关闭；原版 once
自动停止现为 FAIL，显式 custom wrapper 结果另列，不能继承该历史汇总。

共享控制器已在冻结 Xtensa `a8fe15db…` / RISC-V `ff6c2ef7…` 的独立完整轮次
通过；初轮失败与 VFS 定向复跑保留为历史。该轮不关闭 Core2 legacy 启动，
后续 `0095` 才关闭 normal-WDT stock startup；setup/REPL 和任意应用仍另验。
服务启动的 QMP 建连竞态和握手异常 socket 清理已修复；真实冷写入会话自然从
flashing 到 running，并在不刷新页面的情况下恢复 Unit 控件和读回。

Button/Relay/ENV III 在 AtomS3R、StickS3、StopWatch 的九个独立 gen9 session
已通过设备本地 guest/controller 与真实 Web 严格功能验证，停止前 ZIP 和历史
均保留。九张 native frame 完整；三张 ENV 浏览器截图的标题上缘被 sticky
header 遮挡，构图单列 `PARTIAL`，不称完整视觉验收。
见[九组合证据与边界](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-host-web-gen9-a8fe/README.md)。
Joystick v1.1、Encoder、8Encoder、CardKB、RFID2 在这三款 S3 主机的显示
修正固件已完成三个独立 gen9 批次、十五个可见 session 的功能验证；原驱动
断言、真实 Web、直接 PID、ZIP 和实际停止历史均绑定。十五张实际最终原生
帧清楚分行，StopWatch 文本在圆内；可读性只覆盖这些捕获帧，未外推到所有
中间态或极值组合。见[新固件三批证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-control-display-gen9-a8fe/README.md)。
精确主机/固件结果已加入 `host_validation`。原批 AtomS3R 的功能 PASS / 原生
多行可读性 `PARTIAL` 保留为[历史证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-atom-controls-r1-a8fe/README.md)，未回写旧记录。
上述八款的主机本地结果保留。整体 runtime 状态保持 `implemented`，具体
固件/主机/浏览器结果单列，不从子批次升级整个工作流。
三主机五款控制类的准备与执行入口已收拢到 `tests/units/`：按真实参考镜像
分区打包，默认离线核对当前源码、工具链、完整准备文件树和 VFS；源码漂移
必须重新准备。显式执行复用原 CONTROL 断言与真实 Web，并直接保存停止后的
历史响应；入口迁移不扩大既有主机准入或已归档功能结论。
三主机六传感器的 `prepare_host_sensors.py` / `run_host_sensor_cases.py`
也已迁入，18 份完整 VFS 镜像与离线候选逐字节相同。原驱动与初始化/负控/
采样链保持；初始 BLOCKED / NOT EXECUTED 与开发准入 NOT RUN 记录保留。
后续完整的 18 组合已通过 gen9/a8fe 可见会话：36 个新鲜串口输入向量、84 次
真实产品 POST、93 条初始化负控和 294 项原控制器断言分别核对。外部精确
scan、内部 BMI before/after/loop、实际字体与布局、直接 PID/固件/worker、
停止前 ZIP 和停止后的历史均绑定。主机结果只登记对应固件，其他组合不继承。
见[传感器三主机实际证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-host-sensors-gen9-a8fe/README.md)。
18 张最终历史原生帧及 Heart 两张不同的早期 controller 帧已逐张看图；可读性
只覆盖这 20 张实际图像。Heart 原驱动在有效样本间出现零值，StickS3/StopWatch
的分次帧也不同，三路采集分别绑定，不声称跨请求原子一致或 BPM/SpO2。
通用 QOM 树截断在 Unit 前，路径证据来自冻结 contract/查询实现与实际 guest-QOM
和 chip 计数。准备工具本身不授予 PASS；其余未准入组合仍在 API 操作前拒绝。
视觉绑定仍分为已映射、待绑定、定性活动和面板展示；未确认的 LED 位置、
轴向/角度和机械响应不能称为已完成动画。物理硬件验证仍为 `NOT RUN`。

异步模型加载现在隔离 DOM 归属；本客户端松开请求失败后保留意图并做一次
有界补偿。23 项确定性故障回归和一个真实 CoreS3 Button 会话均通过；晚到模型
不清空 2D 帧，实际丢失 release 后 controller/guest 自动释放，普通手势不增 POST。
见[前端恢复专项](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-web-recovery-a8fe/README.md)。
该补偿不是服务端多客户端同键仲裁，也不关闭其余视觉与跨主机覆盖范围。

12 款静态 Unit 现通过画布外读数 rail 显示当前控制器标量；来源必须是
running session 的冻结定义与 live guest-QOM，停止、不可用或越界时不显示
未确认数值。模拟输入、固件输出、Thermal fixture readiness 与控制寄存器
状态分别标注。离线语义、反例和四项浏览器回归均通过；真实 CoreS3 ENV III
两向量及 Relay 双输出态的[首批实时读数证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-readout-live-a8fe/README.md)
保持不变。后续显式选择九款成功记录与 Light/Thermal 的新双例批次，11 款
原驱动路径均完成新的 guest/HTTP/QOM/DOM、直接 PID、停止前 ZIP 和历史
检查，见[扩展读数证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-readout-expanded-a8fe/README.md)。
Light 实际五次 POST，首次 false 由首 POST 前的真实 GET 证明；Thermal 两个
raw fixture 均经过 guest 768 像素及 9 样本计算，rail 仍只表示 6401 控制字和
fixture-ready=true。旧 Light 计数失败不回写；大尺寸整页截图只核完整解码，
不等于构图验收，独立帧/轮询也不证明原子快照。

Buzzer 原固件的 once 自动停止失败：natural 镜像到期后真实控制器仍约 50%，
独立 trace 镜像抓到 frozen SoftTimer 调用 Haptic callback 的 TypeError 和
后台线程退出。显式 opt-in 的 custom Buzzer wrapper 适配 timer 参数后，
六个 rail 阶段及手动输出前的自动归零通过；相同新断言下原版仍 FAIL。
默认原版镜像 SHA 不变，QEMU/frozen 模块不改，见
[Buzzer 专项](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-buzzer-once-a8fe/README.md)。
S3 getter 缺支已有 `0037` 受限修复：同固件 SHA 的实际 getter/MMIO A/B
验证稳定 set+update 路径，pending/current-cycle、fade 与其它时钟仍是缺口。
Buzzer 浏览器试听由实际 guest-QOM 驱动、用户启用，停止时关闭音频上下文；
自定义诊断固件的显式零 setter 与静音准备窗均单独标记。原发布驱动的 once
问题与物理声学边界继续开放。该 `29d8f6ec…` 轮尚未修复初始化 QOM 刷新，
完整矩阵为 66/67；Core2 IMU 串口正确但帧标记缺失，单例复测通过，不能
拼成全量 PASS。完整范围与失败保留见[本轮证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-ledc-audio-29d8/README.md)。

三主机十二 IO 的正式入口已完成离线准备与开发准入，原协议/负控/采样/断言和
官方驱动保留；ADC 的 app calibration 与 ADC2 oracle 条件在 API 前阻塞。
这些新准备包不授予功能 PASS，源码合并变化后必须重新准备。用户已将近期
交付聚焦于外部 Agent 的 HTTP 链路：创建虚拟设备、选择 Unit、提交 UIFlow
源码、运行和实时状态/双向控制。已合入最新主线 `f206175`（merge `c53950a`），
新增 `POST /api/v1/firmware/uiflow`：在已知 reference 的真实 LittleFS 中写入
源码、读回并保留其它资源，创建 session 时强制 caller-source SHA pin，
provenance 随历史和 evidence ZIP 保存。当前仅准入 CoreS3/AtomS3R/StickS3/
StopWatch 四主机 reference；源码 HTTP 与解码后累计源码分别限 1 MiB。

CoreS3 的 Button/Relay/ENV III/RGB/Encoder 五例已通过该源码入口实际运行，
包括 Web→guest 输入、guest→Web 输出和 RGB 短帧负控。指南逐字 Button 与
HUB+ENV III+NCIR 另两个 session 也通过，验证自动 boot、两个 leaf 独立
I2C 读写和同 guest 的屏幕反馈。合计覆盖七种 Unit 的源码 API 路径；HUB
是被动接线，不凭其零事务值判失败或虚构控制器。所有八个会话（含单独 Button
预检）停止前取 ZIP、保留历史、PID 退出并释放 Flash。截至该首批，其余三主机
只有源码打包离线检查，不能继承 CoreS3 的此次运行 PASS。调用方式见
[外部 Agent 指南](unit-agent-api.md)，精确 SHA/输入/原始证据见
[本轮归档](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-source-api-29d8/README.md)。

CoreS3 选定源码场景覆盖27种Unit：25种原驱动及IR/Buzzer两种显式custom，
来自多批独立会话，不是单次原版27项全绿。扩展批22个功能PASS与Thermal
missing-fixture负控分列；raw fixture功能例不混计。四控制例保留原驱动/断言，
只作可逆display-only调整。Fan动画限100% duty观测，Heart不证明BPM/SpO2。
原IR为协议观察通过、GC长期风险OPEN；原Buzzer自然timer-zero仍FAIL，手动OFF
不能补PASS。旧harness误要求output-only输入POST的browser_error不算产品故障。
相关固定上游wrapper/native源码保留callback/保活模式，但不外推所有port/发行
固件。caller、fixture、source pin及原驱动/custom精确边界见
[扩展证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-source-api-expanded-29d8/README.md)及
[27种源码指南](unit-agent-api.md#已验证的-27-种源码场景)。

AtomS3R、StickS3、StopWatch各有11种选定源码场景：先前Button/Relay/ENV III
九组合，后续PIR、DualButton、LIMIT、Key、RGB、Fan、RS485、HUB共24组合，
HUB含ENV III/NCIR/TVOC三个leaf。后批Fan3在cba4e3c、rest21在0a6a9a2同步主线后
执行；两批481项源码依赖字节相同，runtime均d1ba/gen12，每份19个caller保留。
同guest的host字体/canvas/BMI内部总线及GPIO/RMT/LEDC/UART/I2C断言、新鲜串口
上下界、真实Web、source pin、PID、停止前ZIP与历史/Flash清理有独审。
指南共60份请求；三HUB原生数字token拆行仍PARTIAL，完整精确数值由UART/QOM
单列验证。非空帧/尺寸不等于所有UI状态可读，也不继承其它组合、ADC/Thermal、
原IR/Buzzer、hotplug或硬件。见[九组合](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-source-hosts-29d8/README.md)、
[后续24组合](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-source-host-io-d1ba/README.md)与
[源码请求](unit-agent-api.md)。

0038关闭初始化GPIO路由观察缺口：route改变时只读重算现有LEDC状态，不重放
MMIO或由Python填值。d1ba来自独立冷构建/八patch重放；同固件/caller/CAS、
无初始化后setter，旧29d8八窗0Hz/0%，新d1ba八窗2000Hz/0%。每组仅约4秒guest
采样，非60秒soak、上电首瞬间连续证明或物理脉冲。独立单次完整回归全量通过，
无重试；精确计数见验证台账，旧失败轮不改写，Core2偶发marker
根因仍OPEN。完整ROM/C6仅mid/end freeze、PaperColor RGB命令静态重构、六IR
mutable Flash hash变化但最终源码相同等限制均保留。完整PWM周期/latch/fade、
原Buzzer定时回调、其它固件和硬件仍OPEN，精确来源见
[PWM修复与回归](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-pwm-route-d1ba/README.md)。

CoreS3 无 DinBase、单层直连 HUB 的紧凑附件布局已加入全尺寸展开与真实端口
线缆布置。ENV III/ToF/Color 四档场景、手机 Button 输入/聚焦和失败回滚共
13 组通过；合入后的 model/panel/bridge/mount/HUB 五项浏览器回归也通过。
可选布局异常不会销毁成功附件或改写兄弟输入归属。其他排列、主机、深层 HUB
和 custom pose 不继承几何通过；手机总览按钮触控舒适度仍为 `PARTIAL`。
见[限定布局与证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-hub-layout/README.md)。
长卡片证据截图改为不二次滚动的完整 document clip，真实标题命中与旧实现
负控通过；历史 ENV 截图的 framing `PARTIAL` 不改写。

| Task / 工作流 | 已具备的可执行面 | 下一项最小交付 | 不可继承边界 |
| --- | --- | --- | --- |
| `RUNTIME-03` Core2 legacy startup（已完成 virtual-device） | shared I2C、timer deadline、WDT level、stateful SSI、pending SPI remap、high-priority DPORT handoff、classic RMT、classic WiFi、normal-WDT startup、API Key startup UI 与真实 Wi-Fi Connect 页面已验证；`0095` 三次稳定到 guest virtual 300 秒以上 | 保持 `0095/0065/0066` 与 Core2 设备组回归；setup/REPL 和完整 factory application 转 `API-01` 继续覆盖 | WDT-off、RMT 初始化、独立 SPI probe、UIFlow2 设备组、startup UI 或 Wi-Fi Connect 页面都不能继承为任意 legacy 应用 PASS |
| 设备与统一运行时 | esp32sim 的板级、控制器和会话证据；`qemu-unified` 结果为历史 | 新固件/profile 的同路径 virtual-device 验证；按新固件重新校验符号/profile | 同 SoC、同设备名或其他固件 SHA 不继承 PASS |
| `NET-04` 网络与 worker | namespace/container worker、discovery、TLS/mTLS、durable claim response-loss idempotency、lease-bound central evidence store、fencing、local QEMU | esp32sim 跨主机恢复与证据连续性，阻塞于第二台物理执行主机 | 单机 namespace/container 不等于物理多机；单 control-plane evidence store 不等于对象存储复制；PID 回收不等于 guest 内部 quiesce |
| `CORE2-02` Core2 QEMU native-HCI | 历史验证含重连、active-stop、post-reset stop 和容量边界。九实例确认批为 8/9，含 NimBLE ACK panic | 2026-12-09 随 QEMU 退役 | esp32sim 对应容量和 teardown 未验证。[九实例证据](evidence/2026-10-30-core2-concurrent-capacity-boundary/README.md) |
| `FW-01`、`FW-02`、`FW-03` 固件审查 | Manifest/WebBurner、capability、文件系统、SD/NVS、SBOM/许可声明、Secure Boot v2 镜像分析；Device Service API `1.51.0` 的外部 runtime ACL/执行策略 | Guest filesystem 自身 ACL、完整许可/法律审批、Live eFuse/生产 key、真实云端业务、更多固件族 | 静态扫描、service runtime ACL、签名数学和包内摘要自洽分别成立，均不等于 guest 文件权限、设备 trust root 或生产沙箱 |
| `RUNTIME-02` C6 Zigbee | 原版 NanoC6 light 通过 IEEE 地址一致性、加入、On/Off、ZDO 离网、重入及蓝灯验证。旧后端的 `RUNTIME-01` Flash/PMP、`RUNTIME-04` ATECC608 初始化和 `RUNTIME-05` WPA2 已关闭。[证据](evidence/2026-12-09-nanoc6-zigbee/summary.json) | ESP-IDF 共存夹具通过同会话 DHCP、网关 ICMP 与 BLE ATT 交错，R2 可重放定时器装载、取消和固定 UDP/ATT 流量。到期动作、Wi-Fi 占用时长及共享时隙仲裁仍待验证。其他 C6 固件仍需逐一验收。[R1](evidence/2026-12-11-c6-wifi-ble-coex/README.md) · [R2](evidence/2026-12-12-c6-coex-r2/README.md) | 冻结后端的历史结果保留 |
| `SVC-01`、`SVC-02`、`SVC-03` | durable queue、HMAC、TLS/mTLS、rotation、trusted-host restart/reattach、companion recovery；`SVC-03` 已拆出 `ServiceError`、首批 parser、QEMU/runtime 内存策略、私有 env 脱敏、network policy/CNAME parsing、设备规格/profile 加载、storage/NVS、esp-emu network execution 和 QEMU WiFi security/env 语义，并保持 re-export | namespace-managed/Tab5/cross-host companion、warm pool、其余请求解析/runtime/evidence/session 拆分 | 单机恢复不能继承为跨主机迁移或生产调度 |
| `TAB5-01` / `UI-01` / `CZ-01` | Tab5 esp32sim 有原版显示、DSI RX FIFO 回读、触摸和 HID 子集。Device Service 已验证 USB MSC 只读镜像、扇区回读和拔盘。[MSC 探针证据](evidence/2026-12-11-tab5-usb-msc/summary.json) · [原版 DSI 证据](validation-ledger.md#2026-12-09-tab5-原版-dsi-rx-fifo) Linux ARM64 有独立子集，StopWatch 为参考外壳 | 其它原版控制器、逐设备视觉回归、CardputerZero 收尾 | 按固件、板型和控制器验收 |

## 能力状态

| 能力 | 当前状态 | 主要边界 |
| --- | --- | --- |
| Device Service 与 Live sessions | 可用 | 当前是可信本地/单机服务，不是恶意多租户 VM 沙箱 |
| 历史公众浏览器 C/QEMU | 固定导出曾发布，HTTPS 两例限定验收通过；正式托管全量仍为 `PARTIAL` | [本轮资格与交付](evidence/2026-11-14-pages-local-qualification/README.md)绑定执行源码 `70ef503f…`、导出与实际 Chrome；本地完整门禁覆盖默认编辑器、公开输入、固定示例和 Worker 清理。全部线上资产字节匹配，两个 CoreS3 示例的实际触摸、串口、帧及清理独立通过；未重跑 hosted 全量。既有 WASM 未重建，原生 C6 修复不转授。历史 #211 原版 CoreS3、四款主机和原版 BIN 双 SHA 等限定结果保留各自身份；初代 Cardputer 冷启 PIF、Cardputer ADV 松开失败与旧 hosted 门禁诊断已退役。[历史线上复验](evidence/2026-11-13-browser-skill-acceptance/README.md) · [正式发布流程与记录](pages-deployment.md) |
| 既有 43 层 C/QEMU 性能 / CoreS3 正常时钟候选 | 旧运行时的限定基准与功能结果 | WASM `9c94a940…cba1` 的共享帧/host poll 修复在同一旧 stock/div8 fixture `78961297…bd3f` 上将 CPU `132.05%→49.95%`、暂停 `105.60%→4.78%`（100% 为一核），触摸到计数像素中位数仍 `966.82 ms`。独立 Flash `e9500994…9554` 才选择 div1 与显式 SDK Python 候选，实际 LVGL 动画/触摸/PIR/帧及清理通过；持续动画实际像素变化约 `8.90/s`，时间接近墙钟，但 CPU `161.97%`、触摸约 `1247 ms`。这是不同负载，不构成同固件提速比较；旧 C Timer、延迟/开销、长期稳定性和 stock frozen SDK 诊断已退役。这是当时的历史配置；2026-11-03 仅精确 `78961297…bd3f` 原始示例升为正常时钟，未知上传仍保留 base div8，不授予任意固件/Unit 或硬件 PASS。[性能与板型](evidence/2026-10-29-wasm-performance-devices/README.md) / [LVGL 候选](evidence/2026-10-29-browser-lvgl-wallclock/README.md) |
| 历史本地 C/QEMU / 10 款 Xtensa 板型 | 10 板、11 个固定示例的最终公开导出门禁通过 | 新增 StopWatch、Cardputer-ADV、StamPLC、StackChan、PaperColor、PaperMono；连同 AtomS3R、StickS3、Core2 与 CoreS3 两例，在完整重建的 46 层 WASM `9d2db548…ac93` 逐例完成真实网页、本地组合、串口、帧、输入、暂停恢复及移除 iframe 前的实际六 Worker 关闭。原直接 UART/MEMFS/QMP 移至独立 engine Worker；修正键盘 qcode、WASM systimer deadline 与 TCA CFG0 W1C。PaperMono 仅固定示例使用官方 raw-point workaround，stock 逻辑校准和 StopWatch 触摸偏差保留为历史限制。313 项实际检查通过；任意应用、其它外设、原生与硬件及本轮正式部署不继承。[本轮证据](evidence/2026-10-29-wasm-remaining-xtensa/README.md) |
| StackChan 跳舞 / Cardputer-ADV 全键 | 精确用户镜像和重建 contract 镜像限定 PASS | StackChan `c854d3ac…` 经 app-bound div6 profile 写出 30 个 SCS 包，present/goal `307..613 × 677..850`；原始 QOM/DOM 保持采样值，3D 关节在相邻样本间插值，两次 2 秒窗口分别输出 15/14 个中间姿态，最大视觉步进约 `9.0°/9.3°`，Stop 清理通过。Cardputer-ADV 重建镜像的 56 个物理键、55 个直接 PC code、修饰键别名、Esc/Delete/Fn 方向和弦、四旋转和正常 Stop 通过。结果均为 `virtual-device`，插值不增加采样，物理舵机/键盘和硬件为 `NOT RUN`。[平滑证据](evidence/2026-10-31-stackchan-servo-smoothing/README.md) / [历史输入证据](evidence/2026-10-30-stackchan-dance-and-cardputer-all-keys/README.md) |
| Cardputer-ADV 用户固件兼容 | 试用固件显示、时钟和输入限定通过 | `Piano Tiles ADV 2.0` 在最终 browser QEMU 中去掉 ADC 循环错误和黑边，135×240 竖屏自动旋转；该 6 月固件因上游 M5GFX `5f8a783f` 之前的探测覆盖缺陷仍报 board 14，受控旧矩阵兼容路径可在其实际执行旧扫描时送入 Enter。5 秒墙钟/虚拟时间比 `0.999856`。兼容路径不是 ADV 原生旧键盘接线，物理显示、电气和真机仍 `NOT RUN`。[证据](evidence/2026-10-29-cardputer-adv-user-firmware/README.md) |
| `qemu-unified` S3/C6 | 已退役 | 功能级 WiFi/HCI；不是 RF/PHY、功耗或电气模型 |
| Core2 non-display（历史 QEMU） | 限定验证 | native-HCI hook 绑定已验证 UIFlow2 build；stock BLEUART NUS 在增加 guest TX settle 后由当前 firmware/ELF/QEMU 三条独立 service lease 保持通过。`m5ble.Server.get_client` 的 stock `set` indexing 错误已有 hash-pinned 候选修复并通过两个独立 session；原厂冻结固件失败继续保留，新固件需重新校验。`0085` 的 ATECC608 wake/Read/Info/CRC 在锁定测试 config 上通过三次公开固件非空帧；ECDSA、生产 trust root、电气和真机不继承 |
| Core2 legacy UIFlow/FactoryTest（历史 QEMU） | `PARTIAL` | I2C、timer、WDT level、SSI、DPORT handoff、classic RMT 与 WiFi station data plane 子问题已修复；`0093/0094` 后 stock Core2 WiFi scan/association/DHCP/HTTP 多轮首启动均 PASS，`0095` 后同一 public legacy SHA 在 normal WDT 下三次稳定运行到 guest virtual `300 s` 以上并保持 API Key startup UI。setup/REPL 独立交互、完整 factory application、exact ELF 映射、PSRAM/cache 与长期应用覆盖仍未闭环；FactoryTest 修复后 `NOT RUN` |
| FirmwareManifest / WebBurner | 可用 | Device Service `1.51.0` operator runtime ACL 可用；guest filesystem 自身 ACL、live trust root、生产 key 和完整云端业务未闭环 |
| 网络隔离与取证 | 可用 | 有界策略不是任意公网解析器；不可信固件仍需 disposable VM |
| Worker 产品化 | 单机/跨容器 `PILOT` | active-token multicast discovery、cross-subnet/NAT unicast seed discovery、credential generation-pointer migration、lease 409 fence、lease-bound evidence store、worker-local StickS3 QEMU 和真实 QEMU PID reap 已可用；物理跨主机、迁移、任意 NAT、evidence 对象存储复制和生产调度未完成 |
| Tab5 | `partial` | esp32sim 已验证设备本地[动态 I²C](validation-ledger.md#2026-12-11-tab5-动态-i2c)、[音频与同卡 SPI/SDMMC](validation-ledger.md#2026-12-11-tab5-原生音频sdmmc-与默认路由)、[USB HID/只读 MSC](validation-ledger.md#2026-12-11-tab5-usb-host-msc-会话拔插)和 [SC2356 数字旁路](validation-ledger.md#2026-12-11-tab5-sc2356-csi)。[CSI 源流控、SHA DMA IRQ 和 MSC 写保护](evidence/2026-12-11-tab5-accuracy/review-fix-summary.json)已通过 Tab5 定向复验。[原版冷启与交互](evidence/2026-12-11-tab5-stock-98tab5-m5tabos/README.md)覆盖 98TAB5 1.3.0 的缺盘提示与 FAT16 IDE 读回、M5TabOS 0.9.2 的离线主页及设置往返。原版 [M5TabOS 0.9.2 Camera](validation-ledger.md#2026-12-11-tab5-isp-与-m5tabos-camera) 通过 SC2356、CSI、ISP/DW-GDMA 和 PPA 的注入图案预览。[AF 锐化数据面](runtime-model-gap-register.md#tab5sc2356-csi-与原版-camera)、Hosted Bluetooth 的剩余用例、IP2326 模拟充电调节与原生 RS-485 见 [TAB5-01](project-backlog.md#p0tab5-01)。 |
| CardputerZero | `partial` | 独立 Linux 后端；完整系统/时序/真机回归未闭环 |
| 设备视觉 | 42 主机、184 Unit | 固定公开模型 `dcb64c3`。当前运行登记与仅视觉差集以[自动项目快照](project-snapshot.md)为准。CardputerZero RJ45 使用独立固定补丁。文档单独固定在 `3681a648`。 |

## 设备矩阵

| 设备 | SoC / 记录后端 | 验证范围（旧 QEMU 与 esp-emu 行属于历史记录） | 主要边界 |
| --- | --- | --- | --- |
| StopWatch | ESP32-S3 / QEMU | 显示、触摸、电源、IMU、音频、振动和外设数据面 | 高保真外观、RF 和真机 `NOT RUN` |
| StickS3 | ESP32-S3 / QEMU | 显示、按键、电源、IMU、音频、IR、WiFi/BLE；Hat2-Bus 8Servos；[原生 RTC 定时深睡与保留](../tests/firmware/sticks3_rtc_deep_sleep/README.md)、[两种内部 RTC 慢钟](../tests/firmware/sticks3_rtc_slowclk/README.md) | 外部慢钟校准、其他深睡唤醒源、RF、舵机机械/电流和真机 `NOT RUN` |
| CoreS3 | ESP32-S3 / QEMU | 显示、触摸、电源、IMU、音频、摄像头、USB Host；Port B 8Servos、双 Joystick2 和 NFC Unit 控制器路径 | 启动菜单透明/调色板图像仍有模拟条纹；新增 Unit 只覆盖寄存器与虚拟 fixture |
| AtomS3R | ESP32-S3 / QEMU | 显示、按键、IMU、磁力计、RGB、IR | 高保真外观和真机 |
| Cardputer-ADV | ESP32-S3 / QEMU | 显示、键盘、IMU、音频、SPI SD、IR；裸板默认，显式 Cap CC1101 提供 NFC 和 CC1101。[原版 MP3 v1.0.0](../tests/uiflow2/api_sweep/cardputer-mp3-review-summary.json)经 FAT32、按键和扬声器 PCM 验证，审核区分播放通过、断言失败和取证不足；初代与 ADV 的 [WAV/PCM API](../tests/uiflow2/api_sweep/cardputer-audio-api-summary.json)支持同会话替换麦克风源和扬声器 DMA 读回；保留精确 app-bound synthetic ADC calibration 与 `0x69` BMI270 官方 API 注入回读。[验证](evidence/2026-11-09-cardputer-adv-model-fix/summary.json) 初代与 ADV 的 GPIO SPI 读回以及 ADV 的 TCA8418 GPIO I2C 经四份原版固件验证。[组合验证](evidence/2026-11-16-cardputer-native-integration/README.md)也记录初代 Cardputer 的 M5Apps 缓存 SRAM、首帧、休眠唤醒和启动菜单。原生 esp32sim 的 I²C0 PORT.CUSTOM 已按 Cardputer-ADV 官方 UIFlow2 v2.5.5 验证 Joystick2、ENV III、ToF4M、CardKB v1.1 的两组输入和地址探测。[来宾证据](evidence/2026-12-11-cardputer-adv-units/README.md) | 高保真外观、物理 IMU/ADC 精度、电气特性和真机 |
| PaperColor | ESP32-S3 / QEMU | Spectra 6、按键、电源、SHT4X、音频、SD、RGB、IR、[原厂 USB MSC 块读](validation-ledger.md#2026-11-19-papercolor-原厂固件-usb-msc-块读取) | USB 长时稳定性与写入、刷新时序和光学真机表现 |
| PaperMono | ESP32-S3 / QEMU | 灰度屏、触摸、电源、IMU、RTC、音频、NFC、LoRa、RGB | 刷新手感和显示真机表现 |
| StackChan | ESP32-S3 / QEMU | 显示、触摸、摄像头、环境/运动传感器、音频、NFC、IR、舵机 | 机械运动、声学和光学 |
| StamPLC | ESP32-S3 / QEMU | 显示、按键、继电器/输入、CAN、RS-485、温度、蜂鸣器 | 工业电气特性和真机 |
| NanoC6 | ESP32-C6 / esp32sim | 无屏控制台、GPIO、RGB、按键、IR。原版 Zigbee light 在双租约通过离网重入和 GPIO20 WS2812 色彩控制。原生 BLE 已验证原控制器初始化、BT MAC 中断、三主信道广播、主动扫描、连接、明文和加密 ATT 读取。固定 LTK 在 Device Service 通过双向 MIC 校验，错 LTK 以 `0x3D` 断开。[Zigbee 用例](../tests/firmware/nanoc6_zigbee/README.md) · [BLE 加密证据](evidence/2026-12-10-c6-ble-encryption/summary.json) | 源 5/6/9/10 在固定样本仅见清零，继续寻找实际启用的固件。浏览器 WASM、COEX 定时器到期、共享时隙和物理 RF 待验证。[路由与 RFPLL 证据](evidence/2026-12-11-c6-ble-irq-routes/README.md) |
| Nesso N1 | ESP32-C6 / QEMU | 显示、触摸、扩展 IO、电源、IMU、LoRa、IR、蜂鸣器、WiFi/BLE | RGB 未验；Meshtastic 独立应用异常待归因 |
| Core2 | ESP32 LX6 / QEMU | 显示、触摸、PMIC、IMU、RTC、音频、WiFi、公网、HCI/native-HCI、PSRAM/MMU、timer/WDT-mask/stateful SSI、pending SPI/INTMATRIX remap fixes | legacy normal-WDT stock startup 已在 virtual-device scope 关闭；setup/REPL、任意 factory application、其它应用路径的 display completion、物理 PSRAM/cache、bit-exact controller 和真机仍独立 |
| Tab5 | ESP32-P4 / esp32sim | GT911/ILI9881C 与 ST7123、P4↔C6 ESP-Hosted Wi-Fi 与可选 BLE HCI、板载 I²C、I2S PCM、USB host、SDMMC 槽位 0、SC2356 CSI 旁路及 PPA 填充。[DSI 与触摸](validation-ledger.md#2026-12-09-tab5-原版-dsi-rx-fifo) · [PPA 填充](validation-ledger.md#2026-12-11-tab5-ppa-填充输出格式) | 逐档案、固件与工作负载验收。通用 PPA 转换/混合覆盖、ISP 统计、HID 键鼠及 RS-485 另验。[官方 2.12.6 BLE modem sleep](evidence/2026-12-11-tab5-hosted-ble/modem-sleep.md) |
| Core P4X | ESP32-P4 rev3 / esp32sim | 480×480 ST7102、CST3530 触摸、RTC、静态 IMU 样本、M5PM1 固定电量（3900 mV、75%、未充电）及原厂 Function 切换。浏览器 WASM 支持最多五个同时触点，Device Service 通过板级 `contact` 命令支持最多五个带索引的触点。PORT.A（GPIO18 SDA、GPIO16 SCL）已通过原生 Joystick2 读回验证，当前只开放该 Unit。[Port A 证据](validation-ledger.md#2026-12-07-core-p4x-native-port-a)。[Device Service 证据](evidence/2026-12-04-corep4x/device-service.json) | 标准配置无 C6。选配 A172 的 ESP-Hosted 重建镜像通过原生 Wi-Fi，厂版 UserDemo 验证扫描。[A172 复验](evidence/2026-12-12-net08-a172-classic/README.md)。Ethernet、PCM、SD、USB Host、CSI/JPEG、IR 和电源键仍待建模 |
| CardputerZero | BCM2837 / Linux ARM64 | 系统、显示、键盘、I2C、PCM、USB Hub、摄像头、Ethernet | 完整系统回归、生产级 USB/时序和真机 |

初代 Cardputer 和 PaperS3 的原生 Device Service 已开放 SPI SD 镜像挂载，[guest 验证](evidence/2026-11-17-spi-sd-admission/README.md)覆盖 FAT32 读写及初代 Cardputer 的跨会话读回。PaperDIY 在具备 CARD_DET 模型的原生后端通过 [GPIO48 有卡／无卡及 FAT32 读写](../tests/firmware/spi_sd_media/paperdiy-sd-detect-api-summary.json)。具备热插拔模型时，[同会话 GPIO48 中断、拔卡超时、重新插卡和 FAT32 内容回读](../tests/firmware/spi_sd_media/paperdiy-hotplug-summary.json)已验证。 原生热插拔后端也提供 SD 写入时间戳与能力预检，同会话实测区分写入与仅读取，验证拔卡拒绝、重新插卡更新介质身份及停机后的文件内容。[虚拟设备证据](../tests/firmware/spi_sd_media/paperdiy-write-stamp-summary.json)浏览器 WASM 准入独立验证；已编译 Xtensa 板型须逐板绑定完整 Flash SHA、ROM/eFuse、真实帧/输入及清理。C6 RISC-V、Tab5 P4、CardputerZero Linux ARM64 是独立浏览器目标，不继承 Xtensa 或 native PASS。动态计数见[自动项目快照](project-snapshot.md)。 PaperS3 Factory V0.5 的浏览器触控已验证图标切换，连续点按仍有漏响应。已观测到按住时 GPIO48 就绪而固件在松手后才清除旧报告。稳定图标区域的双路逐像素对照见[浏览器触控边界](evidence/2026-11-18-papers3-browser-gt911/README.md)。 CardputerDict ADV 0.5.0 的原版查词已验证完整 FAT32 词库读取，以及缺正文和无卡的负对照。[ADV 0.5.0 原生证据](evidence/2026-11-17-cardputerdict-stock/adv-0.5.0-summary.json) 初代和 ADV 的[原生 SPI SD 会话统计](../tests/firmware/spi_sd_media/read-stats-summary.json)无需启用控制器日志。计数覆盖已接受的命令和完整返回的数据块，并区分无卡与旧后端不支持。

## 当前风险

1. **仿真边界**：virtual-device validation PASS 不等于 RF、功耗、声学、光学、机械、
   电气或真机安全 PASS。
2. **Core2 启动兼容性**：`0065` 已关闭旧固定双 PC 的 high-priority
   DPORT handoff 调度死锁；`0066` 已补 classic RMT 并关闭 Neopixel
   translator 初始化错误；`0095` 已修复 legacy task-WDT level delivery。
   同一 firmware/QEMU 的三次 normal-WDT Device Service 运行均越过原
   `15.55 s` TG0 stage-1 reset，完成 boot markers/reconnect，并保持
   非空 API Key startup UI 到 guest virtual `300 s` 以上。setup/REPL 与
   完整 factory application 转入 `API-01`；仍不能把 I2C ACK、RMT
   初始化、probe/UIFlow2 PASS、关闭 WDT、accelerator 或 host 假值当作
   任意 legacy application PASS。同会话崩溃 API 已用 [Core2 探针](../tests/firmware/crash_diagnostics/summary.json) 验证双核 PC、UART dump 状态和匹配 ELF 的函数解析。[原生 Nesso N1](../tests/firmware/crash_diagnostics/riscv_c6/summary.json)已验证精确匹配的 RISC-V ELF32 可解析 abort 地址和 MEPC。实时接口验证了运行和暂停状态下的 Core2 双核 PC 与 [Nesso N1 单核 PC](../tests/firmware/crash_diagnostics/riscv_c6/live-cpu-pc-summary.json)。串口诊断在最新窗口缺少 panic 时可独立保留同会话前缀中的早期故障。Core2 ELF CRC32 UART dump 已经由[同会话 API](../tests/firmware/crash_diagnostics/session-task-context-summary.json)自动核验并提取 FreeRTOS 保存的任务 PC/SP。原生 Nesso N1 的 [UART 转储](../tests/firmware/crash_diagnostics/riscv_c6/session-core-dump-summary.json)也已验证 ELF32 CRC32 和 SHA-256 自动核验、同会话 ZIP 及保存任务上下文。其[匹配 ELF 任务详情](../tests/firmware/crash_diagnostics/riscv_c6/session-task-metadata-summary.json)也已通过原生会话与独立 Espressif RV32 离线工具对照。匹配 ELF 的 [Nesso N1 原生 UART](../tests/firmware/crash_diagnostics/riscv_c6/session-saved-backtrace-summary.json)还支持有界保存栈展开。[原生 Cardputer ADV](../tests/firmware/crash_diagnostics/s3-uart-task-summary.json)已验证 ESP32-S3 的 ELF32 CRC32 和 SHA-256 UART 转储、匹配 ELF 的任务详情及独立双核实时 PC。[同型号原生 Flash 转储](../tests/firmware/crash_diagnostics/s3-flash-task-summary.json)支持两种校验格式，读取需要现有虚拟 Flash 和对应权限。[Core2 任务详情](../tests/firmware/crash_diagnostics/session-task-metadata-summary.json)也可在匹配含 DWARF 的应用 ELF 且可用解析依赖时返回任务名称、优先级和保存栈用量，并经[离线流程](../tests/firmware/crash_diagnostics/README.md)核对。 [All day watch 0.3.8 留存证据](../tests/firmware/crash_diagnostics/watch-retained-rtc-timing-summary.json) 显示两次 CPU1 IWDT 前仍有 SYSTIMER 告警，两路确认均已超过 300 ms。 审核可保留各时间差和同会话字节范围。当前审计的 RTC 模型缺少来宾可见的睡眠唤醒或拒绝完成状态， 后续[原生 GPIO 浅睡对照](../tests/firmware/sticks3_rtc_sleep/README.md)使同一原版经 B 键唤醒并持续出帧，65 秒内未再记录 IWDT。后续[RTC 定时与混合浅睡](../tests/firmware/sticks3_rtc_sleep/README.md)验证了默认慢钟、独立主定时器、按键提前唤醒、暂停、复位清除和重新定时。深睡、非默认慢钟与 RTC 跨复位保留仍待验证。
3. **Core2 等价性**：历史 native-HCI 与 QOM 覆盖各自的虚拟控制器和 PSRAM/MMU。物理 baseband、物理板载 `8 MiB` PSRAM 的 cache timing 和性能需要独立证据。
4. **Worker 隔离**：409/network-partition fence 只覆盖 worker-owned 可达
   runtime。esp32sim 的来宾/控制器及外部副作用仍需单独验证。
5. **固件安全**：Manifest、签名数学、包内 eFuse 摘要和 anti-rollback version
   对照不能替代公钥 authenticity、Live eFuse trust root、bootloader 执行、
   Flash Encryption 和生产 key 流程。
6. **通用兼容性**：同芯片不代表同板级、分区、eFuse、安全模式、外设和控制器
   自动兼容；未知能力必须 fail closed。
7. **视觉与 Linux 后端**：除 StopWatch 外外壳仍是近似模型；CardputerZero
   不能继承 ESP32 结论。

## 证据与文档职责

- 未完成范围、优先级和验收：[项目 Backlog](project-backlog.md)。
- 带日期的运行结果和 evidence：[验证证据台账](validation-ledger.md)。
- 设备、固件样本、模型缺口和 Task 计数：[自动项目快照](project-snapshot.md)。
- 源码、测试和生成物入口：[代码与验证入口地图](code-map.md)。
- 已知模型缺口与关闭条件：[运行时模型缺口登记](runtime-model-gap-register.md)。
- 单 lease/单 guest 验收：[统一设备运行时契约](unified-device-runtime.md)。
- API：[Device Service API](device-service-api.md) 与 [OpenAPI](device-service.openapi.yaml)。
- 网络：[网络模拟方案](network-simulation-plan.md) 与 [网络诊断 lane](network-lane.md)。
- 固件：[FirmwareManifest](firmware-manifest.md) 与 [固件审查工作流](firmware-review-and-simulation-workflow.md)。
- Core2 历史诊断：[cache/panic 调查](core2-cache-panic-investigation.md)、 [QIO/cross-core evidence](../tests/firmware/evidence-2026-10-26-core2-qio-crosscore-diagnostic.json)、 [handoff timeline evidence](../tests/firmware/core2_handoff_trace/evidence-2026-10-26-core2-handoff-timeline.json)、 [state sweep evidence](../tests/firmware/core2_handoff_trace/evidence-2026-10-26-core2-handoff-state-sweep.json)、
  [setter PC trace evidence](../tests/firmware/core2_handoff_trace/evidence-2026-10-26-core2-handoff-pc-trace.json)。
- 文档契约：五个 `platform/tests/test_docs_*_contract.py` 领域模块，以及 `platform/tests/fixtures/stale_doc_claims.json` 结构化退役说法目录。
