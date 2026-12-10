# Tab5 原生音频、SDMMC 与默认路由

Virtual-device validation 经独立 Device Service 的普通 `/api/v1/sessions`
入口执行。请求省略 `runtime`，并用 `network: null` 关闭虚拟网络。固件
上传后由 `/firmware/import` 绑定，来宾证据再核对 `firmware_sha256` 和
ZIP 内的 `runtime/identity.json`。基线为 esp32sim `7dfcf70e…`。
Arduino 夹具使用 I2S0，基线服务立体声出口只取 I2S1。候选为这两个固件
选择原生 I2S0 立体声出口，UserDemo 使用 I2S1。运行时、ROM 和固件的完整
SHA-256 见 [summary.json](summary.json)。

## 结果

- `speaker-1-corrected` 的 48 kHz 双声道 PCM 左槽依次为 10、8、6、4、2 kHz，
  每秒投票分别为 5、4、5、5、5，右槽为零。首轮分析把窗口移到了第一个非零样本，
  随后用同一次录制的原始字节从偏移 0 复算。
- `mic-1` 对有声输入和静音输入分别显示 REC，再经触摸进入 PLAY。有声回放
  有 19 个有效窗口，中位数为 730 Hz。静音对照的两个输出槽峰值均为零。
- UserDemo V0.4 的 I2S1 启动音频为 48 kHz 双声道，最强整秒 RMS 为左 1762、右 1761。
  同固件复跑匹配 Music Test 的 PLAY 和 STOP 画面锚点，触摸前双声道 RMS 为零，
  触摸后分别达到 4440 和 4963。
- `microsd-1` 经 SPI 写入 6 个块。停机后导出卡镜像，SDMMC 探针用同一 SHA
  重新挂载并核对 `/WriteTest.txt` 的 39 字节，打印 `TAB5_SDMMC_SPI_FILE_OK`。
  槽位 0 记录 5 次 `CMD17`，控制器共读取 2,768 B。ESP-IDF 夹具的写入、读取、
  卸载和导出复用也通过，两次使用同一固件 SHA。
- Tab5 默认路由的五组不支持选项均在分配租约前收到带字段名的 409。九个来宾
  会话均选择 esp32sim，证据 ZIP 校验通过，停止后活动租约归零。

## 复现

1. 按 [Device Service 部署说明](../../deployment.md#部署-esp32sim-设备服务)
   准备平台 pin 的二进制、ROM 与 C6 companion。用独立端口、状态目录和控制凭据
   启动服务。SD 控制器取证时启用 `ESP_EMU_DEBUG=sdmmc,spi2`。
2. 从 [板卡固件归档][archive] 取 `speaker-1-corrected`、`mic-1` 和
   `microsd-1` 的原合并镜像。通过 `/artifacts` 上传，再用
   `/firmware/import` 导入 `device_id=tab5`。对官方
   [UserDemo V0.4][userdemo] 执行同样的操作，并单独检查原始与填充 Flash 的 SHA。
3. 扬声器会话启用 `speaker_capture: true`。按
   [fork checker][checker] 每 10 ms 统计正向过零次数，保留至少 225 个非零样本
   的窗口。逐秒核对 10、8、6、4、2 kHz，且每秒的主频至少出现于四个窗口。
4. 给 `mic-1` 分别上传四通道、48 kHz、10 秒的 s16le WAV。音频样本在
   TDM 槽 0 和 2 为 733 Hz、峰值 4096 的正弦，在槽 1 和 3 为零。静音对照
   的四槽均为零。创建时用 `microphone_wav_artifact_id` 绑定输入，启用
   `speaker_capture` 捕获回放。取录制画面后，在面板坐标 `(360,350)`
   触摸 250 ms。按 checker 对峰值大于 300 的 100 ms 窗口统计过零频率，
   至少十窗且中位数与 733 Hz 的误差不超过 10 Hz。
5. 给 UserDemo 启用 `speaker_capture`。记录启动画面和音频游标，保留
   双声道 PCM 并按一秒窗口计算两个声道的 RMS。额外验证 Music Test 时，
   用 [原版审核的画面锚点](../2026-11-18-tab5-stock-frame-comparison/userdemo-reviewer-speaker-summary.json)
   门控两个按键并把 PCM 绑定到播放操作。首轮在启动屏过早点按，样本只证明启动音频。
6. 使用 [fork 夹具生成器][prepare] 的 `sd_seeds` 生成 FAT32 卡。用
   `microsd-1` 在该卡写入 `/WriteTest.txt`，停机导出并核对文件字节；
   然后把输出 artifact 输入同一设备的 [SDMMC 读回探针][sdmmc]。该探针
   以 `m5stack:esp32:m5stack_tab5`、板卡包 `3.3.10-a`、
   M5Unified `0.2.22` 和 M5GFX `0.2.29` 编译。在串口
   查 `TAB5_SDMMC_SPI_FILE_OK`，在 runtime 日志查 slot 0 `CMD17`，
   由 ZIP 的 `runtime/controller-report.json` 核对至少读取 512 B。
   ESP-IDF 槽位 0 写入、读回与复用见 [SDMMC 示例说明](../../../tests/firmware/tab5_sdmmc/README.md)。
7. 每次先请求证据 ZIP（`manifest,serial,logs,frames,events,telemetry`），
   再用 `DELETE /sessions/{id}?purge=0&retain_flash=0` 停机。音频用
   `audio.pcm?format=cursor` 绑定现场录制，停机后从 `audio.pcm` 按
   `expected_recording_id` 读取对齐的 PCM，并保留 `manifest,audio` ZIP。

实体板卡、声学、电气与浏览器 WASM 各为 NOT RUN。

[archive]: https://github.com/m5agent/m5stack-firmware-archive/tree/9803a2ebb182082470cf9bc8485822e93bfd5a8e/devices/tab5/arduino-docs
[userdemo]: https://github.com/m5stack/M5Tab5-UserDemo/releases/tag/V0.4
[checker]: https://github.com/m5agent/esp32sim/blob/7dfcf70e49b823fc0df33ba2ea5f3861b94b54bf/tools/tab5/check_tab5.py
[prepare]: https://github.com/m5agent/esp32sim/blob/7dfcf70e49b823fc0df33ba2ea5f3861b94b54bf/tools/tab5/prepare_inputs.py
[sdmmc]: https://github.com/m5agent/esp32sim/blob/7dfcf70e49b823fc0df33ba2ea5f3861b94b54bf/tools/tab5/probes/sdmmc-probe/sdmmc-probe.ino
