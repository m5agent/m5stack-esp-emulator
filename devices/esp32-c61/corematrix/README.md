# CoreMatrix

- SKU：`C158`
- 分组：`ESP32-C61`
- 外壳：`核心主控`
- 运行时：`reference-ready`
- 外设仿真：`partial`
- UIFlow2：`支持`，m5ui：`不支持`
- UIFlow2 固件：v2.5.5 / `2104482080746106881`

## 硬件档案

| 项目 | 值 |
| --- | --- |
| SoC | ESP32-C61HR8 |
| 架构 | riscv-rv32 |
| Flash | 16 MB |
| PSRAM | 8 MB |
| 机身尺寸 | 54 × 54 × 11.6 mm |
| 重量 | 45.1 g |
| 显示 | 16×16 white-led-matrix，尺寸未确认，TM1680，无触摸 |
| 控制 | A, B, C, PWR |
| 外设 | battery:m5pm1, charger:m5ioe1, io-expander:m5ioe1, imu:bmi270, buzzer, storage:microsd, wireless:esp32c61 |

## 模拟状态

reference-ready：真实固件、画面和输入已打通。

- 验证：`stock-station-and-offline-display-pass` (2026-12-11)
- 本页只保留设备档案、验证状态和当前边界；逐项能力、运行流水与不可继承边界见 [项目当前状态](../../../docs/project-status.md)、[验证证据台账](../../../docs/validation-ledger.md) 和 [项目 Backlog](../../../docs/project-backlog.md)。
- 复现入口与 evidence 路径见 [代码与验证入口地图](../../../docs/code-map.md)。

## 未完成的板级数据面

- 原生 STA 通过虚拟 AP。BLE、硬件 RF 和浏览器联网待验证。
- 原生来宾已验证 microSD、BMI270 中断与唤醒、数字蜂鸣器和 PM1。浏览器的存储、音频及断电重启尚未验收。

## 文件

- `device.json`：设备中心与页面使用的完整档案
- `firmware.json`：UIFlow2 固件定位与缓存约定
- `index.html`：打开对应模拟页面
- `web/`：仅设备专属运行时使用
