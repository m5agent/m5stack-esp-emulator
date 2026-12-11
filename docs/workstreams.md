# 工作流总台账

日期：`2026-12-10`

本页只回答“某项工作由哪条代码链负责、当前事实和未完成项应该去哪里看”。
它不保存 PASS 计数、固件 SHA、运行流水或第二份执行顺序。

ESP 固件只推进 esp32sim。旧 QEMU/esp-emu 代码与运行记录用于回查历史。

## 权威顺序

| 问题 | 入口 |
| --- | --- |
| 一页理解产品、代码阅读顺序和下一步 | [工程交接总览](engineering-handoff.md) |
| 当前到底支持什么、边界是什么 | [项目当前状态](project-status.md) |
| 还有什么没完成、验收是什么 | [项目 Backlog](project-backlog.md) |
| 某项结论何时、用什么 evidence 验证 | [验证证据台账](validation-ledger.md) |
| 设备、样本、缺口和 Task 的动态计数 | [自动项目快照](project-snapshot.md) |
| 源码、测试和生成物在哪里 | [代码与验证入口地图](code-map.md) |
| 已知 `runtime_model_gap` 和关闭条件 | [运行时模型缺口登记](runtime-model-gap-register.md) |

发生冲突时，以当前代码、同提交生成物和最新 evidence 为准；当前能力回写
`project-status.md`，未完成范围回写 `project-backlog.md`。

## 工作流路由

| 工作流 | 稳定代码面 | 当前事实 | 未完成 Task |
| --- | --- | --- | --- |
| 设备、板级与统一运行时 | `devices/`、`platform/qemu/`、`patches/`、`tests/uiflow2/` | esp32sim 的板级数据面和 Device Service 取证按板型验收；`qemu-unified` 与 Core2 native-HCI 是历史路径 | 新增设备按 onboarding 流程；不设独立 Task |
| 网络隔离、双 guest fabric 与 worker | `network_*.py`、`worker_*.py`、`evidence_store.py`、`transport_security.py`、`tests/network/` | namespace、controlled DNS/TLS、CNAME、有界 IPv4/IPv6 egress、pcap、双 guest、跨 container 的 worker-local QEMU、同 guest IPv6 TCP/HTTP、generation-pointer credential migration、claim/evidence response-loss 幂等、lease-bound evidence store、lease ownership `409` fencing、network-partition process/QEMU/`qemu-unified` companion fencing 和 companion continuity 已进入统一执行链；`NET-05`、`NET-06` 已完成当前虚拟设备范围 | `NET-04`：物理跨主机 executor/reattach、queue/session/evidence 跨主机复制、无 reachable seed 的任意 NAT traversal、esp32sim 来宾与控制器副作用、namespace-managed/Tab5/cross-host companion 和生产调度 |
| Core2 无线、映射与长稳 | `tests/uiflow2/core2_native_hci/`、`unified_core2/`、`ble_probe.py`、`ble_runtime_limits.py`、`qemu_accel.py` | native-HCI、WiFi/公网/GATT、8 MiB PSRAM QOM、upper-bank MMU、重连、active-stop、post-reset stop；当前 `origin/main` 工具 hash 的双实例回归已重绑，九实例边界已拒绝 | `CORE2-02` 已于 2026-12-09 随 QEMU 退役。esp32sim 容量未验证 |
| 固件导入、静态审查与安全 | `firmware_*.py`、`runtime_acl.py`、`fetch_firmware.py`、`user_firmware_matrix.py`、`platform/web/firmware.*` | FirmwareManifest、WebBurner/M5Burner/ESP-IDF 导入、ZIP/资源/build 选择 fail-closed、capability、文件系统、SD/NVS fixture、SBOM、许可声明、Secure Boot v2 镜像分析和 operator runtime ACL 可执行 | `FW-01`、`FW-02`、`FW-03`：guest filesystem ACL/完整许可、live eFuse/生产 key、真实云端业务和更多固件族 |
| 运行时模型缺口 | runtime coverage、QEMU patches、firmware/runtime evidence | `RUNTIME-01` Flash/PMP、`RUNTIME-03` Core2 legacy stock startup、`RUNTIME-04` Core2 for AWS ATECC608 初始化与 `RUNTIME-05` S3 WPA2 已关闭。`RUNTIME-03` 包含 shared I2C、QIO/stateful SSI、classic RMT、classic WiFi 与 legacy WDT level；`0095` 的三次 normal-WDT Device Service 运行均稳定到 guest virtual `300 s` 以上并保持 API Key/Wi-Fi Connect UI。setup/REPL 与任意 legacy application 转 `API-01`。`0067/0076/0077/0078/0079/0080-0084` 已关闭 ESP-NOW virtual-controller 范围 | `RUNTIME-02`、`RUNTIME-10`、`RUNTIME-11` |
| Device Service 与生命周期 | `serve.py`、`device_service.py`、`device_service_runtime.py`、`storage_policy.py`、docs contract tests | lease、history、artifact upload、QEMU/QMP 与 companion recovery、控制面/本地 runtime API 分离、无状态 runtime 参数/脱敏边界可执行 | `SVC-01`、`SVC-02`、`SVC-03` |
| Tab5 P4 后端 | `platform/runtime/wasm/`、P4 patches、`tests/uiflow2/tab5_*` | 烧录、画面、触摸、RS-485、ESP-Hosted 和部分 I2C 可用，外设仍为 `partial` | `TAB5-01` |
| 设备视觉保真 | `platform/web/device-shell*`、设备 renderer | 功能验证与视觉保真分开；StopWatch 是参考质量外壳 | `UI-01` |
| 外接 Unit 与新外壳 | `platform/units/`、`unit_runtime.py`、`platform/web/model-shell.js`、Unit panel | 视觉主机接入与 Unit 数据面战役已收口（9 host 接入 + 5 边界；Unit 160=158 implemented+2 DEFER；41 层链）；guest 数据面单独验收，物理语义 NOT RUN | `UNIT-01` |
| CardputerZero | `patches/qemu-linux-arm64-cardputerzero/`、`tests/cardputer_zero/` | 独立 Linux ARM64 后端有显示、输入、音频、USB、摄像头和 Ethernet 子集 | `CZ-01` |

## 历史证据索引

以下编号只用于定位已记录的历史事实，不代表当前 PASS：

- `0032` TIMG trace 与 `0034` equal-deadline `CCOMPARE` 修复曾分别用于定位
  interrupt-WDT 和最小 `READ_START` probe 的 timer 问题；`0035` 的 WDT mask
  假设后由 `0095` 的 legacy `LEVEL_INT_EN` 语义修正，`0036` 验证 stateful
  SSI 数据面；
- `0037` 统一记录 cross-core、flash-cache、DPORT、SSI、UART 和 TIMG
  timeline，`0038` 增加 exact-time pause，`0039/0040` 分别记录 state sweep
  与 setter trace；normal-WDT reset 前完成约 `4,376` 次 handoff，否定永久
  deadlock，历史 `800 ms` TG1 gap 在后续当前配置检查中为未复现；
- `0041/0042` 将 WDT-off late-state 的 CPU1 `0x40100049` 收敛到 LVGL
  double-buffer flush wait，并验证 SPI `TRANS_DONE/TRANS_INTEN` IRQ level；
  normal-WDT startup 后由 `0095` 关闭，display completion 仍需新证据。
- `0065` 将旧固定双 PC 解释为 TCG icount slice 下的 DPORT start/end
  ordering artifact，并在 level-4/5 `memw`/`retw` 协议点协作让出；
  `0066` 补 classic ESP32 RMT，移除 Neopixel translator 初始化错误并让
  legacy Serial 到达 `APIKEY`。两者都不关闭 normal-WDT、LVGL 或应用帧。

## Task ID 索引

| Task | 状态 | 一句话范围 |
| --- | --- | --- |
| `API-01` | 进行中 | CoreS3/Cardputer-ADV 双主机接口审计与运行时/SDK修正已交付；stock失败、模型/配置/可选外设缺口继续按审计证据推进 |
| `NET-08` | 进行中 | 原生默认 Wi-Fi 的 C61、选配 C6 和固件覆盖余量 |
| `NET-09` | 待验收 | 原生 UIFlow2 官方配对与云端运行 |
| `NET-04` | 阻塞（跨主机） | esp32sim 跨主机租约恢复与证据连续性 |
| `CORE2-02` | 已退役（QEMU） | QEMU native-HCI 九实例 ACK 与容量诊断，保留历史 FAIL |
| `FW-01` | 进行中 | Guest filesystem 权限/ACL、完整许可与审批；service runtime ACL 已完成 |
| `FW-02` | 阻塞（真机与授权） | 真机安全需 live eFuse、权威公钥及获准的生产 key 流程 |
| `FW-03` | 进行中 | 真实云端业务、更多设备与固件族 |
| `RUNTIME-02` | 进行中 | 原版 NanoC6 地址与双租约离网重入已验收。共存及其他 C6 固件各需独立夹具。[证据](evidence/2026-12-09-nanoc6-zigbee/summary.json) |
| `RUNTIME-07` | 已退役（QEMU-WASM） | StamPLC QEMU-WASM 多指令 TB 硬复位 PIF |
| `RUNTIME-08` | 已退役（QEMU-WASM） | Cardputer-ADV QEMU-WASM 复位 OOB |
| `RUNTIME-09` | 已退役（QEMU-WASM） | AtomS3 Lite QEMU-WASM 启动/复位 PIF |
| `RUNTIME-10` | 单帧 Probe Sniffing 与 BtnA HID 已验收，剩余路径开放 | BLE Data Length Update、配对与加密 ATT、其它 BLE 固件、IMU、PM1 IAP、USB CDC 与其余 Wi-Fi monitor 路径 |
| `RUNTIME-11` | 进行中 | C6 原生 BLE PHY、基带、中断及 CCM |
| `RUNTIME-12` | 部分完成（重关联及 DHCP 已验证） | NanoC6 已通过复位后 STA 重关联与 DHCP，待带鉴权云应用会话 |
| `RUNTIME-13` | 部分完成（S3、C6） | 主机 `RST_POWERON` 的 SRAM/RTC 断电域，P4/classic 待补 |
| `RUNTIME-03` | 已完成（virtual-device stock startup） | high-priority DPORT handoff、classic RMT、classic WiFi 与 legacy WDT level delivery 已验证；同一固件三次 normal-WDT 稳定到 guest virtual 300 秒以上并保持 API Key/Wi-Fi Connect UI。setup/REPL 与任意 legacy application 在 `API-01` 继续 |
| `RUNTIME-04` | 已关闭（virtual-device） | Core2 for AWS ATECC608 wake/Read/Info/CRC、确定性 config 与应用帧 |
| `RUNTIME-06` | 已完成（virtual-device） | controller loopback、plaintext、CCMP、replay/reorder、guest key-state/rotation、多 peer fabric、per-peer routing、PN exhaustion、loss/retry、channel/rate 和 60 秒 soak 均已完成；bit-exact controller、物理 RF/电气和真机仍为独立边界 |
| `SVC-01` | 阻塞（跨主机） | esp32sim 跨主机验收需第二台物理执行主机 |
| `SVC-02` | 待做 | warm pool、配额、对象存储、审计和多机容量 |
| `SVC-03` | 进行中 | 无状态错误/parser、QEMU/runtime 内存策略、私有 env 脱敏、network policy/CNAME、设备规格/profile、storage/NVS、esp-emu network execution 和 QEMU WiFi security/env 边界已拆出；继续拆分 `device_service.py` 编排热区 |
| `TAB5-01` | 进行中 | 复验 Tab5 DSI RX FIFO 和其它原版控制器 |
| `UI-01` | 待做 | 逐设备结构、材质、hitbox 和视觉回归；视觉主机接入已完成 9+5，保真仍开放 |
| `UI-02` | 进行中 | 公众工作台、Pages 分享与浏览器执行可行性；边界见[调研](browser-runtime-feasibility.md)，范围见 Backlog |
| `UI-03` | 进行中 | esp32sim 的正式 HTTPS 同版本完整门禁；旧 QEMU-WASM 执行策略结果保留历史 |
| `UI-04` | 进行中（esp32sim） | ADV 的 11 键依托正式托管门禁，旧 QEMU-WASM IRQ/QMP 诊断已退役 |
| `UNIT-01` | 已完成（virtual-device） | 视觉主机 9 接入 + 5 边界；Unit 160 = 158 implemented/partial + 2 DEFER（mini-bps-v11/mini-pdm），25 c 类边界、184/184；canonical 41 层（0120–0161，41/41 replay）；PR #80–#161；剩余 DEFER 与物理边界只在 Backlog/战役汇总跟踪 |
| `CZ-01` | 待做 | CardputerZero 系统、驱动和长期回归 |

Task 的依赖、下一项最小交付和验收条件只在
[项目 Backlog](project-backlog.md)维护。

## 当前推进顺序

当前排序、最小交付、验收和外部阻塞见[项目 Backlog](project-backlog.md#当前执行顺序)。

完成一轮工作后的固定顺序是：先落 evidence，再更新
`validation-ledger.md`；只有能力或边界变化时才改 `project-status.md`；
开放范围变化才改 `project-backlog.md`；最后重新生成项目快照。

## 状态语义

| 状态 | 含义 |
| --- | --- |
| `DELIVERED` | 主路径已实现，当前契约测试和同路径虚拟设备 evidence 通过 |
| `PILOT` | 功能已跑通，但生产服务或完整控制器仍有距离 |
| `PARTIAL` | 已有可用子集，同时存在明确的数据面或后端 blocker |
| `FAIL` | 同一路径已有可复现失败 evidence；不能被其他 lease 的 PASS 覆盖 |
| `BACKLOG` | 设计或边界已明确，但尚未形成可用实现 |

除非明确标注 `hardware validation`，所有项目结论都是
`virtual-device validation`。QEMU 功能网络不是 RF、天线、安全模式或功耗
模型；“能联网”和“物理无线行为通过”必须分开记录。

## 变更流转

1. 新工作先进入 `project-backlog.md`，分配稳定 Task ID、依赖和验收条件。
2. 在 `code-map.md` 登记代码与测试入口，不在多个页面复制运行计数。
3. 验证后把带日期的检查项和 evidence 追加到 `validation-ledger.md`。
4. 达到验收条件后更新 `project-status.md`，并从 Backlog 删除该项。
5. 运行 `project_snapshot.py --write`，并让 `--check` 通过。
6. 外部结论使用完整 commit SHA 的 work-record permalink，并准确标注
   `virtual-device validation` 或 `hardware validation`。
