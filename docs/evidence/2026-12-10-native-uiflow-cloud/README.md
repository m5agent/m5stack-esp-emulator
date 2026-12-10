# 原生 UIFlow2 云端出站白名单

平台基线 `f3f88f2e907ffdaf0b03000e45dc894999fb9a53`，候选 esp32sim
`5ef1a27b7caf532aafc70fed677ab5c2e88937d6`。前序受限 Wi-Fi 的
[复核](https://github.com/m5agent/agent-work-logs/blob/96d0065d7218abf70216cf9e307aba961be8c4e2/records/m5stack-esp-emulator/2026-12-10-default-wifi/followups/2026-12-10-independent-pr447/README.md)
证明 AP、DHCP、模拟 DNS 和 SNTP 可用，真实公网 TCP 被拒。

## 固件端点

读取两份目录参考镜像的 factory 应用分区。应用描述符均为 MicroPython
`V2.5.5`。官方配置把 MQTT server 写入 UIFlow NVS。两份应用均含
`mqtt://uiflow2.m5stack.com:1883` 和同一端口的 NVS server 格式串。
CoreS3 的应用另外包含设备 WebREPL 启动任务和 `/ws/realtime` URI，
NanoC6 的应用没有这些项。
[官方 NVS](https://github.com/m5stack/uiflow-micropython/blob/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/m5stack/partition_nvs.csv)
· [WebREPL 实现](https://github.com/m5stack/uiflow-micropython/blob/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/m5stack/components/webrepl/webrepl.c)
· [CoreS3 构建](https://github.com/m5stack/uiflow-micropython/blob/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/m5stack/boards/M5STACK_CoreS3/mpconfigboard.cmake)
· [NanoC6 构建](https://github.com/m5stack/uiflow-micropython/blob/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/m5stack/boards/M5STACK_NanoC6/mpconfigboard.cmake)。

| 路径 | 端点 | 授权 |
| --- | --- | --- |
| 两款板的配对与程序下行 | `uiflow2.m5stack.com:1883/TCP`，明文 MQTT | 匹配固件时允许 |
| CoreS3 的云端 WebREPL | `uiflow2.m5stack.com:80/TCP`，明文 WebSocket | 编入对应 URI 时允许 |
| 启动前时钟同步 | 默认 `ntp.aliyun.com`，NVS 还包含 `jp.pool.ntp.org`、`pool.ntp.org`，SNTP UDP 123 | emulated SNTP 仅本地处理 |
| UIFlow 网页 HTTPS | TCP 443 未进入上述固件路径 | 拒绝 |

| 设备 | M5Burner 原件 SHA-256 |
| --- | --- |
| CoreS3 | `60441fe0dc16ab08865ad3cb4f83bd246a6efae61536103bd915109786bd3833` |
| NanoC6 | `7f7026279984787095c5a9d5a0d8dc77bcc8fa18f2c3919ef173ca7e825219b9` |

两份镜像还冻结了 EZData 和蜂窝模组示例 API。其 URL 字符串属于显式应用调用，
默认配对和程序下行不使用这些服务。
[官方 EZData](https://github.com/m5stack/uiflow-micropython/blob/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/m5stack/libs/ezdata/__init__.py)
· [官方蜂窝模组驱动](https://github.com/m5stack/uiflow-micropython/blob/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/m5stack/libs/driver/simcom/sim7020.py)。

## 同会话虚拟设备验证

设备均通过原生 Device Service 的 `uiflow-live` 入口执行串口探针。平台执行提交
`6555daac49fab54036daee4c64c9af796cf839fd`，运行时二进制 SHA-256
`9793a69013baf4555003538743494751fc0d4c09e251c745f212d6d4bd6f2619`。
DNS 使用策略文件的默认 HTTPS 解析器。两款设备真实解析到 `104.208.113.224`，
未列入的域名收到模拟 DNS。匿名 MQTT CONNECT 均收到 `20020005`，
即 broker 以未授权响应确认传输链路。

| 会话 | 实际测试镜像 SHA-256 | 串口要点 |
| --- | --- | --- |
| CoreS3 | `e6dbb1cf5c027462c83398c3f69ceabf71c73a1708c629c1eac50e849c3b1a2c` | `CLOUD_ALLOWED_MQTT TCP_CONNECTED`、`CLOUD_MQTT_REPLY 20020005`，TCP 80 连接成功 |
| CoreS3 关闭 | `e6dbb1cf5c027462c83398c3f69ceabf71c73a1708c629c1eac50e849c3b1a2c` |  `CLOUD_WIFI False`，API 返回 `DISABLED` |
| NanoC6 | `48071928567eed0d067d5d2cca3c95b652811a332f9d81fe681505099b68f43d` | `CLOUD_ALLOWED_MQTT TCP_CONNECTED`、`CLOUD_MQTT_REPLY 20020005`，TCP 80 返回 `ECONNRESET` |

两款默认会话的其他公网 IP、vendor TCP 443、虚拟网关、宿主 LAN、loopback 和
metadata 均返回 `ECONNRESET`。宿主 LAN 负控使用同一测试持有的可达监听器，
全程收到零条来宾连接。三个会话先取证再停止并保留历史。
[脱敏串口、运行时、ROM、固件与证据 ZIP 哈希](summary.json)。

首轮 CoreS3 组合镜像没有产生可采集的探针串口标记。首次切换实时编程时，
测试脚本也在收到 REPL START 后过早读取，未等到结束标记。修正串口轮询后
才得到上表 PASS。完整配对、云端触发来宾程序、WebREPL 交互、其他板型、
线上服务与物理硬件为 NOT RUN。

## 复现

1. 安装候选 esp32sim 与锁定 ROM，在自有端口和状态目录启动 Device Service。
   从设备目录读取上表固件，先经 `POST /artifacts` 和 `POST /firmware/import`
   导入。以返回的 `base_firmware_id` 与 `expected_base_sha256` 创建
   `program_mode: "uiflow-live"` 会话，并省略 `network`。
2. 等待会话运行，经 `POST /sessions/{id}/program` 提交探针代码并轮询串口到其
   结束标记。在来宾串口记录关联、vendor 域名解析和
   未列名的模拟 DNS 结果。使用来宾 IPv4 套接字测 vendor 允许端口、vendor
   TCP 443、未列入的公网 IP、虚拟网关、宿主 LAN、loopback 与 metadata。
   对 MQTT 仅发送匿名探针并读取协议回复。用 `network: null` 再创建一轮。
3. 同会话读取 `/serial`、`/network` 和 evidence ZIP，随后 `DELETE` 会话并设
   `purge=0`。确认没有遗留 Device Service、来宾或探针监听进程。

策略和退出配置见 [Device Service API](../../device-service-api.md#native-default-wi-fi)。

## 复审修复与复测

默认云授权现按设备核对官方整镜像或组装基底 SHA-256。官方 CoreS3 和
NanoC6 v2.5.5 的实时编程会话，以及使用串口启动脚本的 CoreS3 组装会话，
均收到 `FOLLOWUP_MQTT_REPLY 20020005`。保留描述符的 CoreS3 改动镜像
经 merged 上传与实时编程均得到 `restricted` 和 `unrecognized_image`。

慢速 TLS 解析器只收到一次请求。其响应不断送出且未完成，服务触发五秒整段
解析期限，stub 在 5.531 秒时下一次写入中观测到断开。来宾继续关联并输出
`FOLLOWUP_DNS_ERROR -202`，运行时以 NXDOMAIN 回答且无出站授权。
`network: null` 在独立会话返回 `DISABLED`。首轮运行包缺失 capability
和额外组装启动探针结束标记未观察到的失败记录均保留。

运行时源码 `d740b492428d3ed0ba857c3232864067410bb48f`。
运行时二进制 SHA-256 为 `f167de1f8e606adc695f07ae8dbb46465149ac9366caa210e6533e94ee6c01ac`。
[复测固件、ROM、串口与证据 ZIP 哈希](review-fix-summary.json)。

## 执行区写入撤权与复位复测

默认授权现在绑定会话实际安装的可执行区：启动区与分区表扇区、OTA 选择数据、
全部应用槽（含空闲槽）。运行时在启动时测量这些区域；来宾经模拟 SPI 控制器
编程或擦除其中任一区域，运行时立即撤权并复位已放行的 TCP 流。每次复位重新
测量，撤权对同一租约不可恢复。

本机自有端口的隔离 Device Service 上按运行时 `6938ce622dd31b3b09ad5410ed98ad5e2bf48078`
（二进制 SHA-256 `7be39b220e1ec64ddeb5a1f591b58db0e769320f64fd4e45cd716b1ee43f3d99`）
复测六个会话。CoreS3 和 NanoC6 的官方 UIFlow2 v2.5.5 默认会话初始
`granted` 并收到匿名 MQTT `20020005`。来宾用 `esp32.Partition` 向空闲 OTA
应用分区写一个 4 KiB 块后，服务立即返回 `revoked: executable_flash_modified`，
运行时输出 `cloud egress revoked: executable_flash_modified (active TCP flows
reset: 1)`，已打开的 MQTT 套接字收到 `ECONNRESET`，随后 DNS 只返回模拟网关
地址、TCP 连接被拒。`machine.reset()` 后状态保持 `revoked`，CoreS3 的复位后
探针再次被拒。只写 VFS 分区的会话撤权条件不成立，复位后仍为 `granted` 并再次
收到 `20020005`。篡改镜像得到 `denied: unrecognized_image`；`network: null`
会话返回 `disabled`，来宾输出 `FLASH_GATE_WIFI False`。

| 会话 | 实际镜像 SHA-256 | 状态变化 | 串口要点 |
| --- | --- | --- | --- |
| CoreS3 写空闲应用槽 | `6a1d369a277be3e064b3b45d94922c545c25bce673e7ff188af37622313ee295` | `granted` → `revoked` → 复位后 `revoked` | `FLASH_GATE_MQTT 20020005`、`FLASH_GATE_FLOW_ERROR [Errno 104] ECONNRESET`、`FLASH_GATE_LOCAL_DNS True`、`FLASH_GATE_REBOOT_BLOCKED [Errno 104] ECONNRESET` |
| CoreS3 只写 VFS | `e6dbb1cf5c027462c83398c3f69ceabf71c73a1708c629c1eac50e849c3b1a2c` | `granted` → 复位后 `granted` | `FLASH_GATE_VFS flash-gate-vfs`、`FLASH_GATE_VFS_REBOOT flash-gate-vfs`、`FLASH_GATE_MQTT_REBOOT 20020005` |
| NanoC6 写空闲应用槽 | `79a55eb2fcfe8eceaf94f0c843677250bc0bbdd3411545200ff4283fe69bbfd1` | `granted` → `revoked` → 复位后 `revoked` | `FLASH_GATE_FLOW_ERROR [Errno 104] ECONNRESET`、`FLASH_GATE_LOCAL_DNS True` |
| NanoC6 只写 VFS | `48071928567eed0d067d5d2cca3c95b652811a332f9d81fe681505099b68f43d` | `granted` → 复位后 `granted` | `FLASH_GATE_VFS flash-gate-vfs` |
| CoreS3 篡改镜像 | `b0e842200b6a32a797b35bedc5aab2fb9859ca43f31c0d421a4a255bb9d85d95` | `denied: unrecognized_image` | `FLASH_GATE_LOCAL_DNS True`、`FLASH_GATE_BLOCKED [Errno 104] ECONNRESET` |
| CoreS3 `network: null` | `e6dbb1cf5c027462c83398c3f69ceabf71c73a1708c629c1eac50e849c3b1a2c` | `disabled` | `FLASH_GATE_WIFI False` |

两个“写空闲应用槽”会话使用测试专用镜像：保留官方启动区和 factory 应用
字节，仅在分区表末尾追加一个空 OTA 应用槽。该镜像的摘要只登记在本次运行的
策略副本（`M5_ESP32SIM_UIFLOW_CLOUD_POLICY`），未进入仓库内登记表。
CoreS3 槽位于 `0xFFF000`，NanoC6 位于 `0x37C000`。

NanoC6 复位后状态字段仍为 `revoked`，但来宾自己在 `machine.reset()` 后未能
再次关联虚拟 AP，因此其复位后的来宾侧探针未验证；只写 VFS 的 NanoC6 会话
同样在复位后失联，说明该现象与撤权路径无关，属 C6 复位后的关联模型边界。
CoreS3 的复位前后均为同一会话，撤销条件、复位复测和复位后拒绝都已验证。

首次尝试（15:54）在复位后的编程握手上超时，四个设备会话的云状态转移已经
符合预期；本轮在等待来宾 REPL 横幅并重试粘贴后重新测量。
[逐会话固件、运行时、串口标记、证据 ZIP 哈希与说明](flash-gate-summary.json)。

## 第三次复核：映射加载器写入与默认板型复测

复核发现经典 ESP32 与 C3 的映射加载器（`load_bytes` 经缓存 MMU 写入 Flash）
未通知执行区监视，撤权可能漏掉这一类写入；S3 与 C6 的加载器路径已通知。
修复提交 `d7386ba85d896c530141dc5c8c97a34bfe9ef07f` 把该写入接入同一通知，
并为两片补回归：授权撤销、复位复测保持撤销、写回相同字节不重开租约。该提交
经 `c0c305c5e49be0c9373cfb7cb7ca08bc4396a620` 合并进 `m5/main`，合并树与
提交树一致，同补丁重建的二进制 SHA-256 相同。

在自有端口与状态目录的隔离 Device Service 上，按运行时
`c0c305c5e49be0c9373cfb7cb7ca08bc4396a620`（二进制 SHA-256
`03c5752dc7a3162236b69f385e1b8873e58ee48674f80473223a8bcddb4becba`）复测
九个会话。CoreS3、NanoC6 与 Core2 的官方 UIFlow2 v2.5.5 默认会话均为 `granted`，
匿名 MQTT 均收到 `20020005`；CoreS3 与 NanoC6 只写 VFS 后复位仍为 `granted`
并再次连通；CoreS3 与 NanoC6 写空闲应用槽后立即 `revoked`、已放行 TCP 流收到
`ECONNRESET`，复位后仍为 `revoked`，CoreS3 复位后的新连接同样被拒。篡改镜像与
Core2 Arduino 固件为 `denied: unrecognized_image`，`network: null` 为 `disabled`。

| 会话 | 实际镜像 SHA-256 | 结果 | 串口要点 |
| --- | --- | --- | --- |
| CoreS3 VFS | `e6dbb1cf5c027462c83398c3f69ceabf71c73a1708c629c1eac50e849c3b1a2c` | 复位前后 `granted` | `R3_MQTT 20020005`、`R3_VFS_REBOOT review3-filesystem`、`R3_MQTT_REBOOT 20020005` |
| NanoC6 VFS | `48071928567eed0d067d5d2cca3c95b652811a332f9d81fe681505099b68f43d` | 复位前后 `granted` | `R3_VFS_REBOOT review3-filesystem`、`R3_WIFI_REBOOT False` |
| Core2 官方镜像 | `8dab59ae01c2d269dbbd3662c67382e27449b38c0caff82d28ea29553dbb1a55` | `granted` | `R3_MQTT 20020005` |
| CoreS3 写空闲槽 | `6a1d369a277be3e064b3b45d94922c545c25bce673e7ff188af37622313ee295` | `revoked` → 复位后 `revoked` | `R3_FLOW_ERROR [Errno 104] ECONNRESET`、`R3_REVOKED_TCP [Errno 104] ECONNRESET`、`R3_REBOOT_BLOCKED [Errno 104] ECONNRESET` |
| NanoC6 写空闲槽 | `79a55eb2fcfe8eceaf94f0c843677250bc0bbdd3411545200ff4283fe69bbfd1` | `revoked` → 复位后 `revoked` | `R3_FLOW_ERROR [Errno 104] ECONNRESET`、`R3_REVOKED_TCP [Errno 104] ECONNRESET` |
| CoreS3 篡改镜像 | `b0e842200b6a32a797b35bedc5aab2fb9859ca43f31c0d421a4a255bb9d85d95` | `denied: unrecognized_image` | 无来宾探针 |
| CoreS3 `network: null` | `e6dbb1cf5c027462c83398c3f69ceabf71c73a1708c629c1eac50e849c3b1a2c` | `disabled` | 无来宾探针 |
| Core2 Arduino | 用户 demo | `denied: unrecognized_image` | 无来宾探针 |

Core2 的来宾级执行区写入未验证：官方镜像在 `esp32.Partition` 与 `esp.flash_write`
两种写法下都在写调用内 `abort()`（`reset_count` 2）。用撤权前的运行时
`6647ee1b0f923af638447b461299b08086451a7a`（未绑定监视）在同一 Core2 镜像上
执行同一写入，同样 `abort()`，因此属镜像/板型既有行为，不是本 PR 引入。
Core2 的默认授权与 broker 连通仍由上表验证，撤权路径由经典 ESP32 单元回归覆盖。
[逐会话固件、串口标记与证据 ZIP 哈希，含两项既有行为对照](final-review-summary.json)。

NanoC6 在 `machine.reset()` 后不重新关联虚拟 AP 的问题，用撤权前的运行时
`6647ee1b0f923af638447b461299b08086451a7a` 在同一镜像上复现：复位前
`R3_WIFI True`，复位后 `R3_WIFI_REBOOT False`，与云端撤权无关，已登记为
C6 复位后 STA 重关联的模型缺口，不作为本 PR 的阻塞项。
