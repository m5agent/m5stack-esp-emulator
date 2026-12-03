# TimerCamera

- SKU：`U082`
- 分组：`ESP32 LX6`
- 外壳：`核心主控`
- 运行时：`boot-capable`
- 外设仿真：`partial`
- UIFlow2：`不支持`，m5ui：`不支持`
- UIFlow2 固件：不适用

## 硬件档案

| 项目 | 值 |
| --- | --- |
| SoC | ESP32-D0WDQ6-V3 |
| 架构 | xtensa-lx6 |
| Flash | 4 MB |
| PSRAM | 8 MB |
| 机身尺寸 | 官方未确认 |
| 重量 | 官方未确认 |
| 显示 | 无板载显示屏 |
| 控制 | 无 |
| 外设 | camera:ov3660, rtc:bm8563 |

## 模拟状态

boot-capable：对应 QEMU 后端可启动固件并查看串口，板级显示/外设仍在收口。

- 验证：`native-factory-ap-jpeg-pass` (2026-12-03)
- 本页只保留设备档案、验证状态和当前边界；逐项能力、运行流水与不可继承边界见 [项目当前状态](../../../docs/project-status.md)、[验证证据台账](../../../docs/validation-ledger.md) 和 [项目 Backlog](../../../docs/project-backlog.md)。
- 复现入口与 evidence 路径见 [代码与验证入口地图](../../../docs/code-map.md)。

## 未完成的板级数据面

- Factory AP JPEG capture is validated. RTC wake and battery/power behavior remain unqualified.

## 文件

- `device.json`：设备中心与页面使用的完整档案
- `firmware.json`：UIFlow2 固件定位与缓存约定
- `index.html`：打开对应模拟页面
- `web/`：仅设备专属运行时使用
