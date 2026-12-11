# 2026-12-11 ESP32-S3 原生 BLE

Virtual-device validation。CoreS3 的 ESP-IDF v5.5.4 NimBLE 例程与原版 StickS3
AirMouseS3 v1.0 分别运行在独立 Device Service 会话中。

| 板型 | 同会话结果 |
| --- | --- |
| CoreS3 | 主广播和扫描响应、连接、服务与特征发现、ATT Read Response `Hello World says Neil`。断开原因 531，随后重新广播。[SHA-256 与 ATT](cores3-summary.json) |
| StickS3 | AirStick 广播 `0x1812`。中心发现 `0x2A4D`，向 `0x001e` 写 CCCD 并收到 `13`。按键前零报告。BtnA 按下和松开在 `0x001d` 收到 `01000000` 和 `00000000`。断开后重新广播。[SHA-256 与 ATT](sticks3-summary.json) |

基线运行时 `8ddc8860e7532a93eb1564809084cd59e281ca47` 的原版 StickS3
普通会话打印 `auto detect board:26`，固定运行时 BLE 功能校验返回 HTTP 409。
首次候选 CoreS3 已收到完整 ATT 值，但脚本错把仅 C6 构建打印的
`server: characteristic read` 设为验收门槛，因而返回 FAIL。同一 CoreS3
镜像复跑以实际 ATT PDU 与来宾连接和断开标记验证。
CoreS3 来宾还记录了 HCI `OGF 0x08 / OCF 0x0022 / hci_err 0x21A`（远端功能不支持）。

S3 和 C3 的 RWBLE 交换内存映射及控制结构由两颗芯片各自的 ROM 核对。
S3 原控制器路径采用 rev0 ROM 和应用内控制器库，不加载应用 ELF 或替换 HCI。
公开摘要移除了广播地址和原始广播 PDU。会话在请求证据 ZIP 后停止并保留记录。

S3 加密 ATT、SMP 配对、其它固件、IMU、物理 RF、真机及浏览器 WASM 为 NOT RUN。
[重放命令与输入](../../../tests/firmware/s3_ble_link/README.md)
