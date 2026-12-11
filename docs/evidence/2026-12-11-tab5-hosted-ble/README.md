# Tab5 ESP-Hosted BLE 与默认 Wi-Fi

**Virtual-device validation**。以独立原生 Device Service 会话运行 P4 固件。P4
SDMMC 槽位 1 将 ESP-Hosted RPC 和 HCI 送入 C6 SDIO，从机固件用 C6 BLE
控制器和虚拟空口完成链路。逐会话的固件、运行时、ROM、从机、证据 ZIP
SHA-256 和停止回执见 [summary.json](summary.json)。

| 会话 | 结果 | 来宾及数据面结果 |
| --- | --- | --- |
| ESP-IDF NimBLE peripheral 探针，C6 2.12.6 固定构建 | PASS | HCI Reset 状态 `0`。虚拟中央设备收到 `nimble-bleprph` 广播，连接并按 UUID 读出 GATT 字节 `00`。P4 串口记录 `connection established; status=0` 及特征读取回调。 |
| 98TAB5 1.3.0 原版，官方 C6 1.4.1 | PARTIAL | 双向 HCI Reset（`0x0c03`）和 LE Scan Enable（`0x200c`）Command Complete 状态为 `0`。原版在 `app_main` 中关闭串口日志，用 SDIO 上的实际应答作为初始化和扫描证据。虚拟对端缺少 HID GATT 外设，键鼠配对及输入为 NOT RUN。 |
| UIFlow2 v2.5.5 默认 Wi-Fi，C6 2.0.13 | PASS | 会话省略 `ble` 和 `network`。原版自动关联 AP，云权限保持 `granted`。同一会话实时程序串口返回 `TAB5_WIFI True` 和匿名 MQTT CONNACK `20020005`。 |

官方 M5Burner Tab5 C6 2.12.6（项目 `1897200000000002917`，版本
`1897300000000006411`）SHA-256
`38669a215f8b290ec53bbbaeda154a77c8ab276c5deeb6beb85248e95986d554`。
原版内含 BLE 和 SDIO HCI，启动时等待 P4 的 controller RPC。最早试跑在
C6 控制器等待 RTC 同步时引发 `ble_ll_task` 看门狗。建模后 HCI Reset 和
广播通过，连接中的接收窗仍随 modem sleep 提前约 0.34 ms/事件，连接超时。
最终夹具用固定的 ESP-Hosted 2.12.6 从机源码和 ESP-IDF v5.5.5 构建，
关闭 BLE modem sleep。两次独立构建产物逐字节一致。
原始失败与后续结果分别保留。
[官方镜像](https://m5burner-cdn.m5stack.com/firmware/56f899501ecd1b536a1fd17f95634b3f.bin)
· [ESP-Hosted 源码及 Apache-2.0 许可](https://components.espressif.com/components/espressif/esp_hosted/versions/2.12.6/license?language=en)

98TAB5 的 P4 端先发送 HCI Reset。配官方 2.12.6 及另一份 C6 2.12.0
组合镜像时，SDIO 上观察到请求，无 HCI Reset 应答。2.12.0 组合镜像
使用 UIFlow2 随附的 OTA 应用与 1.4.1 的启动和分区数据。官方 1.4.1 在开机
时启动控制器，适配这一路径。SHA-256
`1173bf86ab86c8dbd3f9863d10b15c2e46f57000b2b77c803e2b79bd0a3fa38e`。
[官方 1.4.1 镜像来源](https://github.com/m5stack/M5Tab5-UserDemo/tree/fe8aa051beb9385468f7e46b909e764169df3f7a/platforms/tab5/wifi_c6_fw)
· [ESP-Hosted 1.4.1 源码许可](https://github.com/espressif/esp-hosted-mcu/blob/96bea3a48e74ceb4b87b3d128ec5b79e61f5a5a0/LICENSE)

## 复现

1. 根据 [部署指南](../../deployment.md) 构建 C6 从机并安装独立运行时。
   运行 [P4 NimBLE 夹具与 98TAB5 回放](../../../tests/firmware/tab5_hosted_ble/README.md)。
   检查 `fixtures.ble.sidecar_versions`、两份从机的 SHA、虚拟广播及实际 GATT 回调。
2. 导入原版 UIFlow2 v2.5.5，创建 `program_mode: "uiflow-live"` 会话。
   以 `base_firmware_id` 和 `expected_base_sha256` 绑定原版，省略 `ble`
   和 `network`，检查 `/sessions/{id}/network` 的 `cloud_egress.state`。
   下发实时程序时设置 `expected_execution_id: null`。等待原版自动关联
   （`network.WLAN(network.STA_IF).isconnected()`），连接
   `uiflow2.m5stack.com:1883`，发送 MQTT 3.1.1 匿名 CONNECT 并读回 4
   字节 CONNACK。早期程序重复调用 Wi-Fi connect，与启动自动关联竞争，
   原始 `Wifi Internal Error` 保留，同会话 C6 随后实际关联。
3. 每轮在 `DELETE /sessions/{id}?purge=0` 前采集 ZIP，回读停止状态、
   Flash 未保留和租约已释放。

M5TabOS 0.9.2 Bluetooth、UIFlow2 BLE、浏览器 WASM Tab5 BLE、实体硬件
及 Bluetooth Classic 为 NOT RUN。后续原版 2.12.6 的持续连接复验见 [modem sleep 记录](modem-sleep.md)。
