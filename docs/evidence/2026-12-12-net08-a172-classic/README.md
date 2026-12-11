# NET-08 Core P4X A172 与经典 STA

原生 Device Service 虚拟设备验证。运行时源码、二进制、ROM、固件、输入、PCAP、帧和清理的逐会话 SHA-256 见 [summary.json](summary.json)。受限 AP 的 DNS 和 SNTP 在虚拟网络内应答。

## Core P4X

`runtime_variant="a172"` 选择 4 MiB ESP32-C6 模块。P4 的 SDMMC 槽位 1 经 GPIO 矩阵输出，CLK/CMD/D0–D3 使用 G43/G44/G45–48，G42 驱动低有效复位。已核对厂版 ESP-Hosted 2.12.9 配置与 A172 规格。[UserDemo 配置](https://github.com/m5stack/M5CoreP4X-UserDemo/blob/2bd4c4435ccb2d9deebe5783bf3b4fb3aed80923/sdkconfig.defaults) · [A172 产品规格](https://docs.m5stack.com/en/stamp/Stamp-AddOn_C6_For_P4)

A172 原配镜像未取得可核实的公开 SHA。模块镜像为 ESP-Hosted 2.12.9 的 C6 SDIO 从机重建版，使用 ESP-IDF v5.5.5、4 MiB Flash 和 Wi-Fi，关闭 BLE。启动参数未使用 Tab5 的校准跳过地址。[固定构建配方](../../../scripts/build-corep4x-a172.sh) · [从机来源](https://components.espressif.com/components/espressif/esp_hosted/versions/2.12.9/examples/slave)

P4 端使用未改动的官方 UserDemo 源码所构建的归档镜像。UserDemo 启动时将 G42 拉低 100 ms 后释放，ESP-Hosted 的条件恢复路径另配置 3000 ms 的复位后等待。[主机镜像来源及工具链](https://github.com/m5agent/m5stack-firmware-archive/blob/383c946/devices/corep4x/esp-idf/user-demo/firmware.json)

- 原厂 UserDemo 两次冷启动的 P4 UART 记录 G42 拉低和释放，C6 控制台各记录两次 ROM 启动。初次有 23 次 CMD52 和 105 次 CMD53 成功，末次为 23 和 92。主机接收线程通过 DAT1 等待从机中断，串口记录了 `Received INIT event`，点击 Scan AP 后显示一个虚拟 AP。触屏列表只实现扫描和查看信息。[接收线程源码](https://github.com/m5stack/M5CoreP4X-UserDemo/tree/2bd4c4435ccb2d9deebe5783bf3b4fb3aed80923/components/m5_corep4_component)
- 官方 Wi-Fi 示例使用默认虚拟 SSID，并在成功连接后发出 DNS 和 SNTP 探针。串口显示 `WiFi connected` 和 `NET08 SNTP LOCL nonce verified 48`。PCAP 记录 DHCP 四步、`corep4x-net08.test` 问答和 UDP 123 往返。该会话槽位 1 有 23 次 CMD52 和 99 次 CMD53 成功。[官方示例](https://docs.m5stack.com/en/arduino/corep4x/wifi) · [诊断修改](../../../tests/firmware/corep4x/arduino-sta.patch)
- 标准 Core P4X 的原版会话不装载 C6。装载 A172 并显式传入 `network: null` 后，一样完成 ESP-Hosted 初始化，扫描报告零 AP，两组关闭对照均无网络捕获。Tab5 官方 UIFlow2 v2.5.5 继续使用 2.0.13 从机，复验 DHCP 四步及虚拟 DNS。

## 经典 ESP32

- TimerCamera 的官方 Arduino STA 示例到达 `Camera Init Success` 和 `Connected to esp32sim`，PCAP 和串口证实 DHCP、DNS 与 48 字节 SNTP 往返。使用同一份保存 Flash 起两次冷会话，默认模式再次通过，`network: null` 模式无连接及捕获。两次读回的 `nvs` 分区与输入逐字节一致。该结果覆盖官方示例镜像。[固定示例](https://github.com/m5stack/TimerCam-arduino/blob/d0ef48e77eba0a7b9d32f23dfcb9a1f20f21440b/examples/web_cam/sta/sta.ino) · [诊断修改](../../../tests/firmware/timercamera_sta/arduino-sta.patch)
- TimerCam v1.2 原版的可执行区保持原字节。按该版本读取的格式，在 Flash `0x3ff000` 放置长度为大端 16 位、NUL 结尾的 `ssid/pwd/wake_time/image_size` JSON，随后写入前面字节和的低 8 位。两组配置被来宾读回，均在 `esp_camera_init` 返回 `0x20004` 后软件复位，尚未启动 STA。TimerCamRTSP v1.0 的对应配置键为 `wifi_ssid/wifi_pwd`，该样本在 STA 前触发 Core 1 `LoadProhibited`。保留两个失败。[TimerCam 原版](https://m5burner-cdn.m5stack.com/firmware/923618970c98c9684a1cc7bb6bed4796.bin) · [TimerCamRTSP 原版](https://m5burner-cdn.m5stack.com/firmware/vtv1jwpu97lktzw0dngxdnijn94gg3hj.bin)
- 独立复跑两份旧镜像时，SCCB 探测在 `0x00`、`0x01` 后就停住。Arduino 示例在相同模型的 `0x3c` 读取 `0x300a/0x300b`，返回 `0x36/0x60` 并继续联网。RTSP 在相机探测失败后读取空指针偏移 `0x74`，异常 PC 为 `0x400d1367`。旧 I2C 控制器路径的具体状态或中断差异仍待定位。[缺口登记](../../runtime-model-gap-register.md#net-08--默认-wi-fi) · [旧 SCCB 扫描实现](https://github.com/espressif/esp32-camera/blob/0347377b67c2d16996ba6532202f22943018b962/driver/sccb.c#L57)
- M5Stick 官方 EasyLoader FactoryTest 的 `0x1000` 镜像在原板型读到 MPU `0x71`，StickT2 User Demo v1.0 在原板型输出 `M5StickC initializing...OK`。两个应用均未观察到 STA 流量，仍缺各自原板型的公开 STA 样本。复核后，两板默认关闭 STA。[M5Stick](https://docs.m5stack.com/en/core/M5Stick) · [StickT2](https://docs.m5stack.com/en/core/StickT2)

## 复验

使用安装了固定 A172、Tab5 和经典 ESP32 资源的隔离 Device Service。测试时设置 `M5_ESP32SIM_UIFLOW_CLOUD=0`。编译诊断示例使用 Arduino CLI 1.6.0、M5Stack ESP32 3.3.10-a，`TZ=UTC` 和 `SOURCE_DATE_EPOCH=1795651200`。把诊断补丁应用到单独工作目录中的官方示例。

- Core P4X 文件名为 `net08/net08.ino`。官方英文页面代码块的 SHA-256 为 `39a7dcdfaadb0bfc0c43dcafae836b14de056ba33d22c700d6fcc9afcf82fc8e`，补丁后以 LF 结尾，SHA-256 为 `c77ed275694c68f7c753486866b996daf1148c59bc8370091ea44a6920bf6898`。使用 `m5stack:esp32:m5stack_corep4x:PSRAM=enabled,USBMode=hwcdc,CDCOnBoot=cdc,DebugLevel=info`，M5Unified 0.3.1 `fb20bf98` 和 M5GFX 0.3.1 `504242a0`。参照[归档的编译命令](https://github.com/m5agent/m5stack-firmware-archive/blob/383c946/build-records/rebuild-2026-12-04-corep4x.md)，诊断构建使用 `/build-env/corep4x` 与 `/build-env/arduino-data` 两个路径映射。用 `runtime_variant="a172"` 启动诊断合并镜像。
- TimerCamera 文件名为 `sta/sta.ino`，补丁后保持原版的文件结尾（`}`），SHA-256 为 `42cf9ffce66e13c1f9ba9c6857986674ba61487ce274fa7d9e204383b2eeaf38`。使用 `m5stack:esp32:m5stack_timer_cam:PSRAM=enabled,DebugLevel=info` 及 `--library` 指向固定 TimerCam-arduino checkout。上传合并镜像，默认联网。通过 `GET /api/v1/sessions/{id}/flash?format=bin` 导出保存 NVS 的 Flash，再以默认模式和 `network: null` 各重放一次。
- 原版 Core P4X 先使用 [归档镜像](../../../tests/firmware/corep4x/cases.json)创建会话。启动后从 `(390,245)` 拖到 `(90,245)`，点击 `(65,390)` 和 `(375,105)` 进入 Wi-Fi 和 Scan AP。原生诊断日志使用 `--debug sdmmc,sdio,net`。每次执行先导出包含 UART 和 PCAP 的 ZIP，再用 `purge=0` 停机。

实机 RF、电气、浏览器来宾、A172 厂配固件与 BLE 为 NOT RUN。
