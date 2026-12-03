# M5Paper

- SKU：`K049`
- 分组：`ESP32 LX6`
- 外壳：`核心主控`
- 运行时：`boot-capable`
- 外设仿真：`partial`
- UIFlow2：`支持`，m5ui：`不支持`
- UIFlow2 固件：v2.5.5 / `1897200000000002120`

## 硬件档案

| 项目 | 值 |
| --- | --- |
| SoC | ESP32-D0WDQ6-V3 |
| 架构 | xtensa-lx6 |
| Flash | 16 MB |
| PSRAM | 8 MB |
| 机身尺寸 | 官方未确认 |
| 重量 | 官方未确认 |
| 显示 | 960×540 epd，尺寸未确认，IT8951，触摸 |
| 控制 | Touch, Left, Push, Right |
| 外设 | rtc:bm8563, temperature:sht30, humidity:sht30, storage:sd-spi, battery:adc, eeprom:fm24c02 |

## 模拟状态

boot-capable：对应 QEMU 后端可启动固件并查看串口，板级显示/外设仍在收口。

- 验证：`native-boot-display-wake-pass` (2026-12-03)
- 本页只保留设备档案、验证状态和当前边界；逐项能力、运行流水与不可继承边界见 [项目当前状态](../../../docs/project-status.md)、[验证证据台账](../../../docs/validation-ledger.md) 和 [项目 Backlog](../../../docs/project-backlog.md)。
- 复现入口与 evidence 路径见 [代码与验证入口地图](../../../docs/code-map.md)。

## 未完成的板级数据面

- Slow Draw artwork and rocker wake pass. Touch, RTC alarms, SHT30 readings and SD media still require their device-local tests.
- Battery ADC and FM24C02 data paths, and physical e-paper waveforms, are outside current coverage.

## 文件

- `device.json`：设备中心与页面使用的完整档案
- `firmware.json`：UIFlow2 固件定位与缓存约定
- `index.html`：打开对应模拟页面
- `web/`：仅设备专属运行时使用
