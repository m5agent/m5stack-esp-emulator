# ESP32-S3 cache occupy 与 LX7 索引向量访问验证

日期 2026-12-07。运行期 esp32sim `d4de76199b811c45c5f222b19810d62bb7ea5ba8`，
binary `ecbd124d251fb074930b906a94f9f5cd8121a6a30e134288b6821faf14c69bfc`，
ROM `c0ce0f338d1de1bdc6efbef1591779a2a42c1ab7d759d3c6ae8ae63a7dd34cfd`。
独立 Device Service 使用自有端口 20871、状态目录和 bearer token，
`--max-program-revisions 4096`。精确身份、会话和帧/串口哈希见
[summary.json](summary.json)。

## #365 Cardputer / FeiyuOS v0.7.7

原版源 BIN `4a3cc46a…07d7`（3,611,440 B），补 `0xFF` 到 8 MiB 后
`8e6317bce1c7736abf80d80cc2cd8092aaa111ef31d9a7ef936b4b0f6305bc8a`。
会话 `ee05da8a0734494b98cce0603955d895` 观察 20 s。串口没有
`StoreProhibited`，也没有 `Rebooting`；ROM 之后出现应用自己的启动事件：

```text
{"millis":1695,"event":"boot","heap":282832,"max_block":200692,"min_heap":264188,"detail":"flash 缺少 Wi-Fi 配置 reset=poweron"}
{"millis":4719,"event":"wifi_nodes","heap":183344,"max_block":104436,"min_heap":183076,"detail":"(scan failed)"}
```

240×135 帧非黑，显示「设置 · WiFi / 首次配置」。`Cache_Occupy_Addr` 的
16 KiB SRAM 背书由 esp32sim `88d850a4`（*Model ESP32-S3 cache lines reserved
for the internal heap*）引入，审查时使用的 `55fb180e` 不含该提交；本次 pin
把它带入 Device Service。首帧哈希
`b0e21709c6365db6a189e5970b2d866623359f895ab33b76292c7c270de689c3`。

## #426 PaperDIY / EDC Book 3.2.1

原版 `4d0d1cb8be62c90576a98bedc1a48f112fe93d296ce89d570d7f08f3d5e3412d`，
会话 `23d5cb5b51094ecfb4981be86cd26ceb` 观察 40 s，附加 64 MiB FAT32 SD
（`553ed21e…7414`）。修复实现 `ee.ldxq.32` / `ee.stxq.32` 后固件越过原
0.165 s 停止点：无 `Unimplemented`、`panic_count=0`、`reboot_requests=0`，
app 完成加载并运行。PIE 单元测试覆盖 EDC Book 的实际指令字、全部
`sel4`/`sel8` 组合、无符号高索引、32 位回绕、对齐、别名/故障保留和 CP3 门控。

首帧仍是白色：guest 在 0.088 s 打开 LCD_CAM RGB 模式，通过 GDMA trigger 5
输出 241×544、8 bpp 帧；PaperDIY/PaperS3 板级模型只处理 i80，ET047TC1 保持
`scans=0`。这是显示数据面的下一个缺口，记入
[运行时模型缺口](../../runtime-model-gap-register.md)，
不计入本 issue 的 PIE 关闭条件，另见 [#432](https://github.com/m5agent/m5stack-esp-emulator/issues/432)。

## 范围

virtual-device validation。物理 Cardputer / PaperDIY、ELF 符号化、RGB 流内容、
EPD 光学/时序、网络及应用功能均为 `NOT RUN`。
