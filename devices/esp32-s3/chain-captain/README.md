# Chain Captain

- SKU：`C160`
- 分组：`ESP32-S3`
- 外壳：`核心主控`
- 运行时：`boot-capable`
- 外设仿真：`partial`
- UIFlow2：`支持`，m5ui：`不支持`
- UIFlow2 固件：v2.5.5 / `2122581188923047937`

## 硬件档案

| 项目 | 值 |
| --- | --- |
| SoC | ESP32-S3R8 |
| 架构 | xtensa-lx7 |
| Flash | 16 MB |
| PSRAM | 8 MB |
| 机身尺寸 | 官方未确认 |
| 重量 | 官方未确认 |
| 显示 | 240×240 lcd，1.54"，JD9853A，无触摸 |
| 控制 | OK, PREV, NEXT, PWR |
| 外设 | imu:bmi270, rtc:rx8130ce, audio:es8311, microphone, speaker, battery, rgb-led, ir, io-expander:m5ioe1, chain-uart |

## 模拟状态

boot-capable：对应 QEMU 后端可启动固件并查看串口，板级显示/外设仍在收口。

- 验证：`native-userdemo-chain-pass` (2026-12-03)
- 本页只保留设备档案、验证状态和当前边界；逐项能力、运行流水与不可继承边界见 [项目当前状态](../../../docs/project-status.md)、[验证证据台账](../../../docs/validation-ledger.md) 和 [项目 Backlog](../../../docs/project-backlog.md)。
- 复现入口与 evidence 路径见 [代码与验证入口地图](../../../docs/code-map.md)。

## 未完成的板级数据面

- On-board peripheral qualification beyond the UserDemo startup path requires device-local probes.
- IR and analog audio paths lack device-local validation.

## 文件

- `device.json`：设备中心与页面使用的完整档案
- `firmware.json`：UIFlow2 固件定位与缓存约定
- `index.html`：打开对应模拟页面
- `web/`：仅设备专属运行时使用
