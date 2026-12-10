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

## 复现

1. 安装候选 esp32sim 与锁定 ROM，在自有端口和状态目录启动 Device Service。
   从设备目录读取上表固件，先经 `POST /artifacts` 和 `POST /firmware/import`
   导入，再用 `POST /firmware/uiflow` 与返回的基底 SHA 组合套接字探针。
2. 创建默认原生会话，省略 `network`。在来宾串口记录关联、vendor 域名解析和
   未列名的模拟 DNS 结果。使用来宾 IPv4 套接字测 vendor 允许端口、vendor
   TCP 443、未列入的公网 IP、虚拟网关、宿主 LAN、loopback 与 metadata。
   对 MQTT 仅发送匿名探针并读取协议回复。用 `network: null` 再创建一轮。
3. 同会话读取 `/serial`、`/network` 和 evidence ZIP，随后 `DELETE` 会话并设
   `purge=0`。确认没有遗留 Device Service、来宾或探针监听进程。

策略和退出配置见 [Device Service API](../../device-service-api.md#native-default-wi-fi)。
