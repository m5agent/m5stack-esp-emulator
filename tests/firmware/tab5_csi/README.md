# Tab5 SC2356 CSI 回归

夹具通过 Tab5 内部 I²C1（GPIO31/32）操作 PI4IOE 0x43 的 P6
（CAM_RST），读取 SC202CS/SC2356 的 SCCB ID，再用原版传感器格式表和
ESP-IDF `esp_cam_ctlr` 收三帧。完成回调返回三个独立的 PSRAM 目标缓冲区，
停流后由来宾输出每帧的 CRC32 与软件 SHA-256。软件摘要让取证独立于 P4
加密 DMA。反对照覆盖 CAM_RST 拉低时的
SCCB NACK，另用不同图案重跑整个会话。

[Tab5 规格](https://docs.m5stack.com/en/core/Tab5) ·
[ESP-IDF CSI 驱动](https://github.com/espressif/esp-idf/blob/b774170ff46c393eeb5e495ea37936038d3f4f4f/components/esp_driver_cam/csi/src/esp_cam_ctlr_csi.c) ·
[SC202CS SDK 支持](https://github.com/espressif/esp-video-components/issues/54)

## 构建

使用 ESP-IDF v5.5.5 `b774170ff46c393eeb5e495ea37936038d3f4f4f`、
`riscv32-esp-elf` `esp-14.2.0_20260121` 与原版 registry 组件。
[esp_cam_sensor 2.0.1 源码](https://github.com/espressif/esp-video-components/tree/52b416934c5ed92f2252e387609f586b1e20b256/esp_cam_sensor)
和 [esp_sccb_intf 0.0.9 源码](https://github.com/espressif/esp-video-components/tree/b18b789b13696fb7526e365db868a824a47a6c37/esp_sccb_intf)
与 M5TabOS 0.9.2 选用的版本一致。
从平台根目录执行：

```sh
source "${IDF_PATH}/export.sh"
export CMAKE_BUILD_PARALLEL_LEVEL=4
export SOURCE_DATE_EPOCH=1796947200
probe="$PWD/.work/tab5-csi"
mkdir -p "$probe"
cp -R tests/firmware/tab5_csi "$probe/source"
idf.py -C "$probe/source" -B "$probe/build" set-target esp32p4
idf.py -C "$probe/source" -B "$probe/build" build
idf.py -C "$probe/source" -B "$probe/build" merge-bin --fill-flash-size 16MB
python3 tests/firmware/tab5_csi/pattern.py "$probe/pattern.ppm"
shasum -a 256 "$probe/build/merged-binary.bin" "$probe/build/tab5_csi.bin" "$probe/pattern.ppm"
```

本次构建 SHA-256

| 产物 | SHA-256 |
| --- | --- |
| 合并 Flash，16 MiB | `3720fe7d864464c157787ee3f0ea37147ab9e19aa5288db872afb42d1348093d` |
| 应用 BIN | `b485e675a6530337a2098b8cec21d626c78664c07e1e562f51fb007ea6657173` |
| ELF | `2527b3139a6cb96a93f815b59cbdc5cc2f1df5c26876e60f4cb98fac7e322d6e` |
| 组件依赖锁 | `5096e552807ee627ffaff4205b4462c4399d368701478a5c7d83fc8f32affc26` |

构建机的 ESP-IDF checkout 含一处 C3 控制器子模块工作区改动，导致版本串为
`v5.5.5-dirty`。本夹具使用 ESP32-P4 构建路径。干净 checkout 的版本串可能改变镜像哈希。

## 运行

先在自有端口启动与平台 lock 匹配的 Device Service，使用独立状态目录和
控制令牌。原生运行时继承 `ESP_EMU_DEBUG=csi` 时，其 stderr 记录 CSI
FIFO 完成与 overrun。每张图案使用新的 Tab5 自动选屏会话，脚本先下载
证据 ZIP，再以 `purge=0` 停机并核对租约和虚拟 Flash 释放状态。

```sh
python3 tests/firmware/tab5_csi/run_service.py \
  --service "$SERVICE_URL" --token-file "$SERVICE_TOKEN_FILE" \
  --firmware "$probe/build/merged-binary.bin" \
  --runtime-commit "$(python3 -c 'import json;print(json.load(open("scripts/esp32sim-runtime.lock.json"))["commit"])')" \
  --out "$probe/results"
```

可用同一镜像和主图案运行 fork 的 `external_tab5_csi_dw_gdma` golden。
它核对串口与三次 FIFO 完成，且要求 `--debug csi` 无 FIFO stall。

验证 P4 硬件 SHA 时，将复制出来的 `sdkconfig.defaults` 中
`# CONFIG_MBEDTLS_HARDWARE_SHA is not set` 改为 `CONFIG_MBEDTLS_HARDWARE_SHA=y`，
用新的构建目录执行上面的构建命令。运行 `run_service.py` 时增加
`--sha-lengths`。每张图案仍校验三帧 RAW8 的 CRC32 和 SHA-256，并额外
比较 PSRAM 中 0、1、63、64、65、4097 字节的 SHA-256 与宿主软件参考值。

### 首帧 BLOCK_TS 和 SHA 完成中断

用上面的硬件 SHA 配置，在新的构建目录启用两项探针。首帧在传感器开始
输出前将 `TT_FC=4` 通道的 `BLOCK_TS` 从 `115199` 改为 `0` 并读回。
原版驱动随后以正常块长重新装载第二、三帧。运行器比较三个缓冲区的完整
CRC32/SHA-256，并核对控制器记录中的帧大小与完成状态。

```sh
export SOURCE_DATE_EPOCH=1796947200
cmake -S "$probe/source" -B "$probe/review-build" -G Ninja -DIDF_TARGET=esp32p4 \
  -DTAB5_CSI_ZERO_BLOCK_TS=ON -DTAB5_CSI_SHA_IRQ=ON
ninja -C "$probe/review-build" -j4
idf.py -C "$probe/source" -B "$probe/review-build" merge-bin --fill-flash-size 16MB
python3 tests/firmware/tab5_csi/run_service.py \
  --service "$SERVICE_URL" --token-file "$SERVICE_TOKEN_FILE" \
  --firmware "$probe/review-build/merged-binary.bin" \
  --runtime-commit "$(python3 -c 'import json;print(json.load(open("scripts/esp32sim-runtime.lock.json"))["commit"])')" \
  --out "$probe/review-results" --zero-block-ts --sha-lengths --sha-irq
```

ESP-IDF v5.5.5 的 mbedTLS SHA DMA 驱动轮询 `SHA_BUSY`。中断探针通过同一
crypto AXI-GDMA 路径提交预填充的 SHA-256 数据，使用 `ETS_SHA_INTR_SOURCE`
的任务通知等待 ISR。描述符就绪后先向 `SHA_DMA_START` 与 `SHA_DMA_CONTINUE`
写 0 并检查 SHA 空闲、回调计数不增加。写 1 启动后，ISR 对
`SHA_CLEAR_IRQ` 写 1。每笔传输需恰好一次回调，
并分别核对 55、56、64、119、120 字节的摘要。120 字节向量跨两个 DMA 描述符。
[IDF SHA 实现](https://github.com/espressif/esp-idf/blob/b774170ff46c393eeb5e495ea37936038d3f4f4f/components/mbedtls/port/sha/core/sha.c)
