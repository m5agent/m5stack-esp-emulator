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
