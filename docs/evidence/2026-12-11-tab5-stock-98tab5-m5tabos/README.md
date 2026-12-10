# Tab5 原版 98TAB5 1.3.0 与 M5TabOS 0.9.2 冷启动

2026-12-11 · virtual-device validation · TAB5-01

## 结果

| 原版及介质 | 60 秒内的客体证据 |
| --- | --- |
| 98TAB5 1.3.0，无卡 | 18.747 秒出现兼容 BIOS 的 `No system disk. Insert one and reset.`，720 × 1280 原始 DSI PNG `166763d0d89c…`。无卡菜单的 HDD 为 `Empty`。State Save 在 39.582 秒显示 `No SD card.`（`64d4c1ce7ecd…`）。另一次无卡的镜像选择页显示 `No disk images on the SD card.`（`83cd87a76e92…`）。 |
| 98TAB5 1.3.0，32 MiB FAT16 | 32.593 秒经 USB 键盘 F11 打开 `98TAB5 v1.3.0` 菜单，HDD 栏显示 `HDD.NHD`，同尺寸 PNG `c44b2045132b…`。停机后 FAT16 哈希与输入一致。另一次冷启动的合成 NHD 在 18.750 秒显示 `IDE MASTER OK`，画面 `075e7c0def6d…`，证明兼容 BIOS 从 IDE master 读出并执行 IPL。 |
| M5TabOS 0.9.2，无卡 | 复跑 8.619 秒见欢迎页。离线向导结束后，15.001 秒为 `Início` 主页及状态栏，34.401 秒为点按后的 `Ajustes`，46.616 秒返回同一主页。PNG 依次为 `d0a7aeddfcd4…`、`1414c0bbe092…`、`cbf7604547d9…`、`1414c0bbe092…`。 |

每个会话均记录 1 次 P4 应用加载、0 次后续 P4 复位与 0 次 panic。ROM 会同时
输出到 UART0 和 USB Serial/JTAG，启动计数按通道去重，并与运行时复位计数核对。
98TAB5 的 USB Serial/JTAG 记录 `pc98tab5`、`1.3.0` 和 `Calling app_main()`。
M5TabOS 同通道记录 `M5Tab5 ST touch FW version 03`、`M5tabOS 0.9.2 iniciado - boot concluido`、
`abrindo 'Ajustes'` 和 `fechando 'Ajustes'`。应用报告
[PPA 填充不符](../../runtime-model-gap-register.md#tab5ppa-填充输出格式)后切换到 CPU 清屏，
本轮画面仍完整。首次手动会话在 74.422 秒进入主页，复跑使用同一原版和新的 Flash
会话完成 60 秒门槛。

IDE 探针会话的控制器遥测记录 82 条 SDMMC 命令（4 条未应答）、3,896 字节读回、SPI SD 0 条命令和 7 次 USB Host SETUP。SDMMC 汇总含 C6 的 SDIO 流量。

设备侧面板 scans、完整帧及像素 SHA-256、触摸/键盘收据、各会话同源 ZIP 哈希、
启动序列和停机回读见 [summary.json](summary.json)。以下缩图供文档阅读，98TAB5
以 90° 顺时针旋转恢复菜单阅读方向，三张图均为实际取帧的 50% 缩图。

- [98TAB5 菜单](../../images/tab5-98tab5-130-menu.png)，来源 `98-fat16`，固件界面 © mochimochi-man。
- [M5TabOS 主页](../../images/tab5-m5tabos-092-home.png)与[设置](../../images/tab5-m5tabos-092-settings.png)，来源 `os-replay`，固件界面 © M5tabOS contributors。

Camera、BLE、ESP-NOW、其它面板档案、浏览器 WASM 和物理 Tab5 均为 `NOT RUN`。
Camera 依赖 CSI 专项，BLE 依赖 [ESP-Hosted Bluetooth](../../runtime-model-gap-register.md#tab5esp-hosted-bluetooth)。
普通冷启与交互覆盖上述原版固件和自动面板档案。

## 固件与运行环境

| 原版 | M5Burner 项目 / 版本 ID | 下载 SHA-256 | 导入后 16 MiB Flash SHA-256 |
| --- | --- | --- | --- |
| 98TAB5 1.3.0 | `2116739475079532546` / `2121976114957991937` | `ea4fb0889e4a2c68d472947137908c52c25a663152d3ff78262ce2605440dc6d` | `35c636324ea1fcebd12f4752e458936c2ac151a9d171a67f1d624d944b96b0ff` |
| M5TabOS 0.9.2 | `2108694717575491586` / `2129156007366799361` | `f880f4cfa22242ce5e9dcce486666c4fd458b751ad94d071151dbb32c432b99b` | `920071099e74e90f1b0bf26c57e8c2e4d0a7a0b99a1c706447e2182f00949f76` |

98TAB5 的 M5Burner 文件与作者发布的合并 BIN、作者公布的 SHA-256 及仓库中历史样本一致。项目自有代码和兼容 BIOS 使用 MIT，其他组件按作者的第三方声明。M5TabOS 源码使用 MIT。证据提交只含文本、测量和哈希。 [98TAB5 许可及第三方声明](https://github.com/mochimochi-man/98TAB5/blob/0b575f0f2d3a3a57b106d08842020061251a46d8/LICENSE.md) · [98TAB5 发布哈希](https://github.com/mochimochi-man/98TAB5/blob/0b575f0f2d3a3a57b106d08842020061251a46d8/firmware/SHA256SUMS.txt) · [M5TabOS 许可](https://github.com/cparadaa/M5TabOS-sistema/blob/6863ad1a28e1abf7637194445c773fb79606e3f2/LICENSE)

平台 `b389de28bfd143d421a01e081a4f787a4fd2322b` 的独立 Device Service，运行时
`7dfcf70e49b823fc0df33ba2ea5f3861b94b54bf`，自动面板 `m5stack-tab5-auto`。
P4 可执行文件 SHA-256 为 `970e9ec49e1595ee7d80b9d429451de6d4d888f3d76a3a5f8b0b7f8195d1ffd8`。
会话使用 16 MiB Flash、32 MiB PSRAM、P4 rev0 ROM 和锁定的 ESP-Hosted 2.0.13 C6 sidecar。
`network:null` 关闭虚拟网络，保留板级 C6。全部会话从刚导入的原版 Flash 创建，使用正常启动调度。

## 复现

1. 在该平台提交上从 [esp32sim Runtime 锁定安装](../../deployment.md) 准备 ROM 和 sidecar。
   将 `M5_ESP32SIM_RUNTIME_DIR` 指向已核验资产，以独立状态目录、回环端口和控制凭据启动
   `platform/tools/serve.py`。检查 `GET /api/v1/devices/tab5` 的 `runtimes.esp32sim.backend_ready`。
2. 用下列公开发布地址取样并核对上表。FAT16 试验使用合成的零数据 NHD。

   ```sh
   curl -fL 'https://m5burner.oss-cn-shenzhen.aliyuncs.com/community/519114/2116739475079532546/2121976114957991937/bin/2121976114957991938.bin' -o 98TAB5.bin
   curl -fL 'https://m5burner.oss-cn-shenzhen.aliyuncs.com/community/2108691574435377154/2108694717575491586/2129156007366799361/bin/2129156007366799362.bin' -o M5TabOS.bin
   shasum -a 256 98TAB5.bin M5TabOS.bin

   python3 platform/tools/sd_image.py --format fat16-superfloppy --size-mib 32 --out 98-fat16.img
   python3 - <<'PY'
   import struct
   from pathlib import Path
   header = bytearray(512)
   header[:15] = b"T98HDDIMAGE.R0\0"
   struct.pack_into("<IIHHH", header, 0x110, 512, 320, 4, 32, 512)
   with Path("HDD.NHD").open("wb") as disk:
       disk.write(header)
       disk.truncate(512 + 320 * 4 * 32 * 512)
   PY
   TZ=UTC touch -t 200001010000 HDD.NHD
   TZ=UTC mcopy -m -i 98-fat16.img HDD.NHD ::/HDD.NHD
   shasum -a 256 HDD.NHD 98-fat16.img
   ```

3. 依 [Device Service API](../../device-service-api.md) 将各 BIN 作为 octet-stream
   `POST /api/v1/artifacts`，再以 `device_id:"tab5"` 和返回的 `artifact_id`
   调用 `POST /api/v1/firmware/import`，核对规范化 SHA-256。从返回的 `firmware_id`
   分别创建 `POST /api/v1/sessions`，指定 `runtime:"esp32sim"`、`runtime_variant:"auto"`、
   `network:null`、`ttl_seconds:240` 和 `storage:null`。第二个 98TAB5 会话上传
   `98-fat16.img`，指定 `storage:{"sd_image_artifact_id":"<artifact_id>"}`。
4. 记录从会话创建请求发出至应用画面的墙钟时间，并连续观察至少 60 秒。
   通过 `/frame.png`、`/serial?offset=0&limit=65536`、`/device-state`、`/crash`
   对照完整 DSI 画面、实际应用输出、复位次数及面板 scans。M5TabOS 通过 `POST /input`
   发送 `{"kind":"touch","action":"click","x":530,"y":1140}`，随实际画面推进向导。
   在第三页点 `(360,580)` 关闭互联网，再点下一页并完成。主页点 `(450,313)` 进入
   设置，再点 `(360,1245)` 返回主页。98TAB5 通过 `kind:"usb-hid"` 连接键盘，
   发送 F11 的 8 字节报告 `[0,0,68,0,0,0,0,0]` 后发送全零报告释放。每个动作
   结合后续完整来宾画面验证。无卡进入 State Save 时，自菜单首行按四次向上（HID `0x52`），再按 Enter（`0x28`），每次短按后释放并立即取帧。
5. 每个会话在停机前下载 `/evidence?include=manifest,serial,frames,logs,qom,telemetry`，随后
   `DELETE /api/v1/sessions/<id>?purge=0&retain_flash=0`，并回读历史。

### IDE 引导块探针

保留同一原版 Flash。复制上面的 NHD，把以下独立的合成 IPL 写入镜像前两个
逻辑扇区的开头，再把文件以 `HDD.NHD` 放入新建的同规格 FAT16。IPL 只在
兼容 BIOS 的 `0000:055d` bit 0 显示 IDE master 已装入时，在 PC-98 字符显存
写入 `IDE MASTER OK`，然后停在 HLT。其余镜像数据为零。
[98TAB5 兼容 BIOS 的 IDE 引导路径](https://github.com/mochimochi-man/98TAB5/blob/0b575f0f2d3a3a57b106d08842020061251a46d8/rom_src/pc98_bios_native/pc98n.asm#L5470)

```sh
cp HDD.NHD probe-HDD.NHD
python3 - <<'PY'
import struct
from pathlib import Path

halt = bytes.fromhex("fa f4 eb fd")
ipl = bytearray(bytes.fromhex("31 c0 8e d8 f6 06 5d 05 01 75 04") + halt)
ipl += bytes.fromhex("b8 00 a0 8e c0")
for i, char in enumerate(b"IDE MASTER OK"):
    pos = 160 + 2 * i
    for offset, value in ((pos, char), (0x2000 + pos, 0xe1)):
        ipl += bytes.fromhex("26 c7 06") + struct.pack("<HH", offset, value)
ipl += halt
with Path("probe-HDD.NHD").open("r+b") as disk:
    disk.seek(512)
    disk.write(ipl)
PY
python3 platform/tools/sd_image.py --format fat16-superfloppy --size-mib 32 --out 98-ide-probe.img
TZ=UTC touch -t 200001010000 probe-HDD.NHD
TZ=UTC mcopy -m -i 98-ide-probe.img probe-HDD.NHD ::/HDD.NHD
shasum -a 256 probe-HDD.NHD 98-ide-probe.img
```
