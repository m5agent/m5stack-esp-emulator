# PaperDIY / PaperS3 LCD_CAM RGB 到 ET047TC1

关联 [#432](https://github.com/m5agent/m5stack-esp-emulator/issues/432) 和
[#426](https://github.com/m5agent/m5stack-esp-emulator/issues/426)。原始
[PIE 修复后复验](../2026-12-07-s3-cache-occupy-pie/README.md)保留当时的白帧结果。

## 原固件总线与接线

EDC Book 3.2.1 使用 EPDiy。相同 16 MiB 原版 BIN 的 guest MMIO 记录显示，LCD_CAM
经 GDMA trigger 5 输出 RGB 扫描。启用发送时的寄存器如下。

| 寄存器 | 值 | 观察 |
| --- | --- | --- |
| `LCD_CLOCK` | `0xc1000a01` | PLL 240 MHz，分频为 24 MHz 模拟 PCLK |
| `LCD_CTRL` | `0xc450f806` | RGB，544 有效行，547 总行 |
| `LCD_CTRL1` | `0x1070f001` | 241 有效采样，264 总采样/行 |
| `LCD_CTRL2` | `0x01020180` | HSYNC 高有效，VSYNC/DE 低有效 |
| `LCD_USER` | `0x0b000000` | 启动 DOUT，8 位总线 |
| RMT TX1 | `0x0032803c` | CKV 每行 6 µs 高、5 µs 低，有限循环 |

guest 将 LCD_DATA_OUT8–15（矩阵选择值 141–148）路由到 GPIO 8、10、9、11、7、12、6、14。ET047TC1 的
DB0–DB7 实际接 GPIO 6、14、7、12、9、11、8、10。GPIO16 是 PCLK/XCL，GPIO13
是 DE/XSTL，GPIO15 是 HSYNC/XLE。GPIO17 软件输出 SPV，GPIO18 由 RMT TX1 输出 CKV。
PaperDIY 的供电门限来自 M5PM1 PYG2 和 GPIO46。接线见
[PaperDIY 原理图](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/1288/K159-B_PaperDIY_sche.pdf)
和 [PaperS3 原理图](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/517/sch_papers3_V1.0.pdf)。
寄存器字段见 [ESP32-S3 TRM v1.8 第 29 章](https://documentation.espressif.com/esp32-s3_technical_reference_manual_en.pdf#page=1077)
及 [ESP-IDF v5.5.2 LCD HAL](https://github.com/espressif/esp-idf/blob/v5.5.2/components/hal/esp32s3/include/hal/lcd_ll.h)。

基线 RGB 路径只向板模型交付整帧，PaperDIY/PaperS3 的 ET047TC1 只接了 i80 回调。
修复按 LCD_CAM 的有效区间送出 GDMA 数据，经 GPIO 矩阵恢复物理数据线次序，
使用 HSYNC 锁存前一行，由 SPV 和 CKV 验证门扫描。每行前置 dummy 采样和扫描末尾的
填充行不作为图像像素，ET047TC1 继续使用已有的逐像素驱动积分模型。

## 同路径复现

以 host runtime lock 构建原生 esp32sim，使用独立 Device Service 启动
`--max-program-revisions 4096`。上传指定原版 BIN 并用 `kind=merged` 注册固件。
PaperDIY 附加原复验的 64 MiB FAT32 卡镜像。先导出同会话帧、串口、QOM 及证据 ZIP，
然后以 `purge=0` 停止，释放活动租约和可变 Flash。记录仅收录哈希及有界摘要，
原始帧、串口和 ZIP 留存于授权工作区。

## 出帧验收

同一原版 EDC Book BIN 的 SHA-256 为
`4d0d1cb8be62c90576a98bedc1a48f112fe93d296ce89d570d7f08f3d5e3412d`。
首次通过出帧的运行时是 esp32sim `99c04c05bb95b81b8b7dbfb73f9dbd5ccb097a30`。完整 binary、ROM、Flash、帧和 ZIP
哈希以及同会话控制器计数见 [summary.json](summary.json)。

| 会话用途 | 模型 | 屏幕观察 | ET047TC1 |
| --- | --- | --- | --- |
| 基线 EDC Book | PaperDIY | 540×960 纯白 | 0 扫描，0 锁存 |
| 首次实现复验 | PaperDIY | 540×960 纯白 | 0 扫描，0 锁存 |
| 修复后 EDC Book | PaperDIY | 「最近阅读」「快速入门指南」，4,736 个非白像素 | 70 扫描，37,800 行锁存 |
| 修复后 EDC Book | PaperS3 | 「A EDC Book v3.2.1」「继续阅读」，16,297 个非白像素 | 76 扫描，41,040 行锁存 |
| 基线 UIFlow2 2.5.5 | PaperS3 | UIFlow / M5PaperS3 启动标识 | 282 扫描 |
| 修复后 UIFlow2 2.5.5 | PaperS3 | CODE INFORMATION，State OFFLINE | 297 扫描，160,919 行锁存 |

首次实现复验已经触发 LCD 完成中断，诊断构建随后观察到有效的 CKV、XLE 和
241 字节 DE 区间。固件所选的矩阵信号实际为 LCD_DATA_OUT8–15。首次实现只
检查了低八位矩阵信号，因此仍未产生锁存。修复后的寄存器级测试固定了该上半组
GPIO 布线和 dummy 采样，覆盖 GDMA 有效行数据、同步与完成中断时机以及面板提交。

EDC Book 两个板型的 UART0 均记录
`I (11) boot: Loaded app from partition at offset 0x10000`。
修复后的三个会话均为零 panic、零复位请求。UIFlow2 源文件由 Device Service
在末尾补 4,096 字节 `0xff` 至 16 MiB。两次 UIFlow2 帧取样的客体时间不同，
回归覆盖了 i80 扫描和可见界面。

## 固定版本复验

合入主分支的 C6 BLE AES 修复后，使用 esp32sim `03364af61329031e887eb508b89b079eae317c6b` 重建原生运行时并重跑以上三个固件会话。EDC Book 使用相同固件和 FAT32 卡镜像，PaperS3 UIFlow2 使用相同源文件。下表的 PNG 与各自证据 ZIP 中保留的帧字节相同。

| 固件 | 模型 | ET047TC1 扫描 | 行锁存 | 非白像素 |
| --- | --- | ---: | ---: | ---: |
| EDC Book 3.2.1 | PaperDIY | 70 | 37,800 | 4,736 |
| EDC Book 3.2.1 | PaperS3 | 76 | 41,040 | 16,297 |
| UIFlow2 2.5.5 | PaperS3 | 297 | 160,919 | 157,355 |

证据等级为 **virtual-device validation**。物理接线测量、灰阶与光学精度、
应用后续操作和联网为 `NOT RUN`。
