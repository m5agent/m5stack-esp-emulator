# Core P4X

- SKU：`C157`
- 分组：`ESP32-P4`
- 外壳：`核心主控`
- 运行时：`backend-required`
- 外设仿真：`partial`
- UIFlow2：`不支持`，m5ui：`不支持`
- UIFlow2 固件：不适用

## 硬件档案

| 项目 | 值 |
| --- | --- |
| SoC | ESP32-P4NRW32X |
| 架构 | riscv32 |
| Flash | 16 MB |
| PSRAM | 32 MB |
| 机身尺寸 | 54 × 54 × 23.5 mm |
| 重量 | 51.7 g |
| 显示 | 480×480 ips，2.64"，ST7102，触摸 |
| 控制 | Touch, Power |
| 外设 | imu:lsm6ds3tr-c, battery:m5pm1, rtc:rx8130ce, ethernet:ip101gri, wireless:optional-esp32c6, audio:es8311, storage:sd, usb-host, camera, ir, io-expander:m5ioe1, microphone:es7210, speaker:aw8737a |

## 模拟状态

backend-required：UIFlow2 不适用，由独立设备后端和外设证据验收；该标签表示固件族分类，不等同于整体完成度。

## 未完成的板级数据面

- EMAC DMA and PHY link are absent
- A172 factory image, BLE and physical RF are unqualified
- I2S PCM and codec audio are absent
- SDMMC media path is absent
- USB host controller and endpoints are absent
- CSI and JPEG paths are absent
- IR board routing and waveform input are unverified
- Board power-button state machine is absent
- I/O expander coverage is limited to factory startup

## 文件

- `device.json`：设备中心与页面使用的完整档案
- `firmware.json`：UIFlow2 固件定位与缓存约定
- `index.html`：打开对应模拟页面
- `web/`：仅设备专属运行时使用

## 外观来源

机身尺寸和重量来自 [Core P4X 官方规格](https://docs.m5stack.com/en/core/CoreP4X)。前玻璃与 LCD 可视区域依据 [C157 官方尺寸图](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1302/C157-CoreP4X_model_size.pdf)。

## 运行与验证

浏览器工作台支持最多五个同时触点。Device Service 通过板级 `contact` 命令支持五个带索引的触点。

- [项目状态](../../../docs/project-status.md)
- [验证台账](../../../docs/validation-ledger.md)
- [后续工作](../../../docs/project-backlog.md)
- [代码地图](../../../docs/code-map.md)
- [固件归档复验](../../../tests/firmware/corep4x/README.md)
