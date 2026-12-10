# Device Service 退役路由收口

2026-12-11，SVC-04。本文的来宾结果均为 virtual-device validation。测试使用
隔离 Device Service、固定 esp32sim 构建和 ROM。会话请求均省略 `runtime`。
[结构化摘要](summary.json)记录镜像、二进制、ROM、证据包和观测身份。

| 路径 | 验收结果 |
| --- | --- |
| CoreS3 UIFlow2 v2.5.5 原版云启动 | `uiflow_startup` 选择 esp32sim，测量授权进入 `granted`。来宾原厂画面显示 Access Code。串口同时记录 WebSocket 对端关闭，因此 WebREPL 会话稳定性未通过本轮观察。 |
| StickS3 WiFiManager 原版门户 | `network.profile=sticks3-open-softap-provisioning` 选择 esp32sim。同会话门户 GET 和表单提交、两路 DHCP/ARP 通过，停机后中继已释放。 |
| NanoC6 BLE | 原生 `ble.active_scan=true` 选择 esp32sim。探针读取 ATT 值 `00`，Wi-Fi 在 BLE 链路内继续收发 ICMP。旧 `nanoc6-hci-ble` 返回带 `network.profile` 的 409。 |
| StopWatch 配网 | 本轮验证默认请求选择原生入口。原版来宾数据面见[此前的 StopWatch 虚拟设备复验](../2026-12-10-stopwatch-provisioning/summary.json)。 |
| 拒绝项 | 旧运行时、旧网络档案、身份、环境、任意 NVS、旧 monitor 与 Tab5 文件系统请求均返回带字段名的 409。HTTP 负控前后租约数为零。 |

## 复现

1. 从 [固定运行时安装](../../deployment.md#部署-esp32sim-设备服务)启动隔离实例。
   CoreS3 使用官方 UIFlow2 v2.5.5。先读设备详情的 `uiflow_startup.reference_sha256`，
   再以该值提交 `{"device_id":"cores3","uiflow_startup":{"mode":"cloud","reference_sha256":"<SHA256>"}}`。
   同会话读取 `/network` 的授权状态、串口与 `/frame.png`。记录 Access Code
   是否可见并保留帧哈希，发布时移除号码与设备标识。
2. 按 [StickS3 原版启动段](../2026-11-17-sticks3-portal-page/README.md)组合固定
   固件，请求 `network.profile=sticks3-open-softap-provisioning`。检查
   `/network` 的门户 HTTP、来宾 STA DHCP/ARP 和停机后 `released`。
3. 使用 [NanoC6 共存探针](../../../tests/firmware/c6_coex/README.md)的 `coex`
   模式，检查连接、ATT、断开和同一期间的 ICMP。
4. 运行 [API 审计](../../../tests/uiflow2/api_sweep/README-device-api.md)并检查每个
   409 的字段和前后租约。所有活跃来宾在停止前导出 ZIP，以 `purge=0` 停止后
   核对历史和清场。

Physical hardware、浏览器来宾、常驻服务切换、账号绑定及云端程序下行为 NOT RUN。
退役适配器的历史回执保留。旧版客户端显式请求退役运行时时会收到
`retired_runtime`，其版本联调属于上线验收。
