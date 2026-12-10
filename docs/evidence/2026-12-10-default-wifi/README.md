# 原生 Device Service 默认 Wi-Fi

日期 `2026-12-10`。主服务目录取自 `4fb930cf9614e41cf50d5263f2f01099e595c0a9`，GET-only。
服务共列出 45 款，44 款可创建 esp32sim 会话。下面的默认和 UIFlow 列是上线前盘点。
候选行为见 [原版、Live 与 Preview](summary.json)、[组合证据](composition-summary.json) 和 [首轮记录](initial-summary.json)。

## 设备盘点

| 设备 | Wi-Fi 硬件 | 主服务模型与显式路径 | 原默认 | UIFlow2 原行为 | 原阻塞 |
| --- | --- | --- | --- | --- | --- |
| atom-echo | ESP32-PICO-D4 | ESP32 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| atom-echos3r | ESP32-S3-PICO-1-N8R8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| atom-lite | ESP32-PICO-D4 | ESP32 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| atom-matrix | ESP32-PICO-D4 | ESP32 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| atom-matrix-v11 | ESP32-PICO-D4 | ESP32 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| atoms3 | ESP32-S3FN8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| atoms3-lite | ESP32-S3FN8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| atoms3r | ESP32-S3-PICO-1-N8R8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| atoms3r-cam | ESP32-S3-PICO-1-N8R8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| atoms3r-m12 | ESP32-S3-PICO-1-N8R8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| atoms3u | ESP32-S3FN8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| atomu | ESP32-PICO-D4 | ESP32 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| basic-v27 | ESP32-D0WDQ6-V3 | ESP32 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| cardputer | ESP32-S3FN8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| cardputer-adv | ESP32-S3FN8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| cardputer-zero | CM0 | 未建模 | 无会话 | 无此 UIFlow2 路径 | 独立 Linux 后端未接入，缺无线模型 |
| chain-captain | ESP32-S3R8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| core2 | ESP32-D0WDQ6-V3 | ESP32 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| corematrix | C61 | 未建模 | 关闭 | 工厂 SSID 为空 | 无 Wi-Fi MAC/PHY 数据面 |
| corep4x | 选配 C6 | 未建模 | 关闭 | 无此 UIFlow2 路径 | 缺板级 C6/SDIO/ESP-Hosted |
| cores3 | ESP32-S3 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| dial | ESP32-S3FN8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| fire-v26 | ESP32-D0WDQ6-V3 | ESP32 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| m5go-v26 | ESP32-D0WDQ6-V3 | ESP32 STA、review-sta | 关闭 | 同族共享 Core 镜像，服务无缓存 | 无默认 AP 与工厂凭据 |
| m5paper | ESP32-D0WDQ6-V3 | ESP32 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| m5stick | ESP32-WROOM32 | ESP32 STA、review-sta | 关闭 | 无匹配 UIFlow2 参考镜像 | 无默认 AP 与工厂凭据，缺 UIFlow2 镜像 |
| nanoc6 | ESP32-C6FH4 | C6 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| nesso-n1 | ESP32-C6 | C6 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| papercolor | ESP32-S3R8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| paperdiy | ESP32-S3-WROOM-1-N16R8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| papermono | ESP32-S3R8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| papers3 | ESP32-S3R8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| stackchan | ESP32-S3 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| stamplc | ESP32-S3FN8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| stickc | ESP32-PICO-D4 | ESP32 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| stickc-plus | ESP32-PICO-D4 | ESP32 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| stickc-plus-se | ESP32-PICO-D4 | ESP32 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| stickc-plus2 | ESP32-PICO-V3-02 | ESP32 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| sticks3 | ESP32-S3-PICO-1-N8R8 | S3 STA、review-sta、可显式门户配网 | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| stickt2 | ESP32-PICO-D4 | ESP32 STA、review-sta | 关闭 | 无匹配 UIFlow2 参考镜像 | 无默认 AP 与工厂凭据，缺 UIFlow2 镜像 |
| stopwatch | ESP32-S3R8 | S3 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| tab5 | 内置 C6 | P4→C6 STA | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| timercamera | ESP32-D0WDQ6-V3 | ESP32 STA、review-sta | 关闭 | 无匹配 UIFlow2 参考镜像 | 无默认 AP 与工厂凭据，缺 UIFlow2 镜像 |
| tough | ESP32-D0WDQ6-V3 | ESP32 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |
| unit-c6l | ESP32-C6 | C6 STA、review-sta | 关闭 | 工厂 SSID 为空，服务未预置 | 无默认 AP 与工厂凭据 |

所有 STA 模型使用 emulated MAC/PHY 的扫描、关联、ARP、DHCP 与本地 DNS。
`review-sta` 是独立的原生隔离审查夹具，支持 DHCP、DNS 和受控应用协议。
`esp32sim-sta` 的宿主 NAT 需要显式 `trusted-host`，候选会话默认采用 `restricted`。
旧 `runtime=network` 和 `qemu-wifi` 仍有显式诊断入口，目录里的历史状态与普通原生会话分开。
Tab5 的数据通过 P4 的 SDIO 与真实来宾 ESP-Hosted C6 固件。板型规格见
[Tab5](https://docs.m5stack.com/en/core/Tab5)、
[Core P4X](https://docs.m5stack.com/en/arduino/corep4x/wifi) 和
[CardputerZero](https://docs.m5stack.com/en/CardputerZero)。

官方 UIFlow2 从 `esp32.NVS("uiflow")` 读取 `net_mode`、`ssid0`、`pswd0`
及 `boot_option`。既有原厂菜单和网络模式由来宾自己处理。
组合器自动生成的 `boot.py` 也使用 ESP32 NVS 和来宾的 `network.WLAN`。
匹配空工厂配置时，仅在会话 Flash 副本上填写 SSID 和密码，保留原固件、
自定义脚本及既有配置。见 [UIFlow2 固定版启动源码](https://github.com/m5stack/uiflow-micropython/blob/2d611096d6fa7b8729d16129e175490e06b010c6/m5stack/modules/startup/__init__.py)。

## 会话验证

Virtual-device validation，runtime commit `6647ee1b0f923af638447b461299b08086451a7a`。
原版上传在 39 款板通过 DHCP。源码组合在 39 款通过 DHCP，其中 39 款收到来宾探针对模拟 DNS 的响应。来宾串口共读回 23 款的连接和地址。
下表按会话记录，摘要包含发布原件、归一化、应用 NVS 后的 Flash、runtime 二进制及 ROM SHA。
IP 来自来宾 UART 或同会话 DHCP 完整事务。串口摘要隐去了虚拟地址，原始 ZIP、
PCAP、固件和 Flash 保留在本地归档。测试不涉及宿主 NAT、物理射频或线上部署。

| 设备 | 入口 | 结果 | DHCP ACK | DNS 响应数 | 串口 IP |
| --- | --- | --- | ---: | ---: | --- |
| atom-echo | composed | PASS | 1 | 1 | 已读回 |
| atom-echos3r | composed | PASS | 1 | 1 | 已读回 |
| atom-lite | composed | PASS | 1 | 1 | 已读回 |
| atom-matrix | composed | PASS | 1 | 1 | 已读回 |
| atom-matrix-v11 | composed | PASS | 1 | 1 | 已读回 |
| atoms3 | composed | PASS | 1 | 1 | 已读回 |
| atoms3-lite | composed | PASS | 1 | 1 | — |
| atoms3r | composed | PASS | 1 | 3 | — |
| atoms3r-cam | composed | PASS | 1 | 3 | — |
| atoms3r-m12 | composed | PASS | 1 | 3 | — |
| atoms3u | composed | PASS | 1 | 1 | — |
| atomu | composed | PASS | 1 | 1 | 已读回 |
| basic-v27 | composed | PASS | 1 | 1 | 已读回 |
| cardputer | composed | PASS | 1 | 1 | — |
| cardputer-adv | composed | PASS | 1 | 3 | — |
| chain-captain | composed | PASS | 1 | 3 | — |
| core2 | composed | PASS | 1 | 1 | 已读回 |
| cores3 | composed | PASS | 1 | 3 | — |
| dial | composed | PASS | 1 | 3 | — |
| fire-v26 | composed | PASS | 1 | 1 | 已读回 |
| m5go-v26 | composed | PASS | 1 | 1 | 已读回 |
| m5paper | composed | PASS | 1 | 1 | 已读回 |
| nanoc6 | composed | PASS | 1 | 1 | 已读回 |
| nesso-n1 | composed | PASS | 1 | 1 | 已读回 |
| papercolor | composed | PASS | 1 | 3 | — |
| paperdiy | composed | PASS | 1 | 1 | — |
| papermono | composed | PASS | 1 | 3 | — |
| papers3 | composed | PASS | 1 | 3 | — |
| stackchan | composed | PASS | 1 | 2 | — |
| stamplc | composed | PASS | 1 | 3 | — |
| stickc | composed | PASS | 1 | 1 | 已读回 |
| stickc-plus | composed | PASS | 1 | 1 | 已读回 |
| stickc-plus-se | composed | PASS | 1 | 1 | 已读回 |
| stickc-plus2 | composed | PASS | 1 | 1 | 已读回 |
| sticks3 | composed | PASS | 1 | 3 | — |
| stopwatch | composed | PASS | 1 | 3 | — |
| tab5 | composed | PASS | 1 | 3 | — |
| tough | composed | PASS | 1 | 1 | 已读回 |
| unit-c6l | composed | PASS | 1 | 1 | 已读回 |
| cardputer-adv | live | PASS | 1 | 3 | 已读回 |
| cores3 | live | PASS | 1 | 2 | 已读回 |
| tab5 | live | PASS | 1 | 2 | 已读回 |
| cores3 | off | PASS | 0 | 0 | — |
| cardputer-adv | override | PASS | 1 | 0 | — |
| cores3 | preview | PASS | 1 | 1 | — |
| cores3 | preview-off | PASS | 0 | 0 | — |
| atom-echo | stock | PASS | 1 | 0 | — |
| atom-echos3r | stock | PASS | 1 | 0 | — |
| atom-lite | stock | PASS | 1 | 0 | — |
| atom-matrix | stock | PASS | 1 | 0 | — |
| atom-matrix-v11 | stock | PASS | 1 | 0 | — |
| atoms3 | stock | PASS | 1 | 0 | — |
| atoms3-lite | stock | PASS | 1 | 0 | — |
| atoms3r | stock | PASS | 1 | 0 | — |
| atoms3r-cam | stock | PASS | 1 | 0 | — |
| atoms3r-m12 | stock | PASS | 1 | 0 | — |
| atoms3u | stock | PASS | 1 | 0 | — |
| atomu | stock | PASS | 1 | 0 | — |
| basic-v27 | stock | PASS | 1 | 0 | — |
| cardputer | stock | PASS | 1 | 0 | — |
| cardputer-adv | stock | PASS | 1 | 0 | — |
| chain-captain | stock | PASS | 1 | 0 | — |
| core2 | stock | PASS | 1 | 0 | — |
| cores3 | stock | PASS | 1 | 0 | — |
| dial | stock | PASS | 1 | 0 | — |
| fire-v26 | stock | PASS | 1 | 0 | — |
| m5go-v26 | stock | PASS | 1 | 0 | — |
| m5paper | stock | PASS | 1 | 0 | — |
| nanoc6 | stock | PASS | 1 | 0 | — |
| nesso-n1 | stock | PASS | 1 | 0 | — |
| papercolor | stock | PASS | 1 | 0 | — |
| paperdiy | stock | PASS | 1 | 0 | — |
| papermono | stock | PASS | 1 | 0 | — |
| papers3 | stock | PASS | 1 | 0 | — |
| stackchan | stock | PASS | 1 | 0 | — |
| stamplc | stock | PASS | 1 | 0 | — |
| stickc | stock | PASS | 1 | 0 | — |
| stickc-plus | stock | PASS | 1 | 0 | — |
| stickc-plus-se | stock | PASS | 1 | 0 | — |
| stickc-plus2 | stock | PASS | 1 | 0 | — |
| sticks3 | stock | PASS | 1 | 0 | — |
| stopwatch | stock | PASS | 1 | 0 | — |
| tab5 | stock | PASS | 1 | 0 | — |
| tough | stock | PASS | 1 | 0 | — |
| unit-c6l | stock | PASS | 1 | 0 | — |
| cores3 | composed（首轮） | FAIL | 0 | 0 | — |
| atom-echo | stock（首轮） | FAIL | 0 | 0 | — |
| atomu | stock（首轮） | FAIL | 0 | 0 | — |

组合首轮 CoreS3 已启动且有 NVS overlay，未观察到 DHCP。根因是自动生成的启动脚本只设置 run-main 标志。
修复后使用同一官方基底重新组合，独立保留原始失败和复测证据。
Atom Echo 与 AtomU 的原版 v2.5.5 首轮报 `ImportError: no module named M5Things`。
仅对两份精确镜像，在受限网络会话的 NVS 选用固件自带的仅联网启动选项。
同 SHA 原版复测有完整 DHCP，源码组合另有 UART 地址与实际 DNS 读回。
Preview 首轮测试脚本漏传关闭所需的 owner epoch，收到 400。随后用真实 owner epoch 关闭，
并使用修正后的测试脚本重跑默认联网和退出负控。

## 未执行

- CoreMatrix、Core P4X 与 CardputerZero 缺相应原生路径。M5Stick、StickT2 和 TimerCamera 缺匹配的 UIFlow2 固件。详见盘点表。
- 宿主 NAT、公网、云端配对、浏览器 WASM 运行、QEMU 和物理硬件不在本轮执行范围。Web 请求和控件路径使用宿主契约测试。

## 复现

使用 [Device Service 安装说明](../../deployment.md) 准备锁定的 esp32sim 可执行文件、ROM 和
Tab5 sidecar。启动独立的服务与状态目录。使用设备目录的 UIFlow2 下载 URL 并核对原件 SHA。
M5GO v2.6 使用 [M5Burner 官方 Core 16 MiB v2.5.5 共享镜像](https://m5burner-cdn.m5stack.com/community/1/1897200000000000786/2122949314256781313/bin/2122949314256781314.bin)，原件 SHA 在 JSON 中。

1. 原版走 `POST /artifacts`、`POST /firmware/import`、`POST /sessions`，只传设备和固件标识。
2. 组合走 `POST /firmware/uiflow`，提交探针作为 `main.py`，保留自动生成的启动脚本。
   创建时用组合返回的固件 ID 与 `uiflow_source_sha256`。
3. 实时编程使用 `program_mode: "uiflow-live"`。进入同一 VM 的 `/program` 后执行下面的探针。
4. 读取 `/serial` 与 `/network`，导出 `/evidence?include=network,serial`，然后 `DELETE /sessions/{id}?purge=0`。
   关闭负控在创建时增加 `"network": null`。Preview 使用 `runtime: "esp32sim"`，并以 owner epoch 结束。

```python
import network
import socket
w = network.WLAN(network.STA_IF)
print("WIFI_PROBE", w.isconnected(), w.ifconfig())
if w.isconnected():
    print("WIFI_DNS", socket.getaddrinfo("wifi-probe.test", 80)[0][-1][0])
```

[API 和隔离边界](../../device-service-api.md#native-default-wi-fi) · [剩余验收](../../project-backlog.md#net-08--默认-wi-fi-剩余设备和固件)
