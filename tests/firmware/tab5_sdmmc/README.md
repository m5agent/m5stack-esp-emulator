# Tab5 SDMMC 槽位 0

补丁以 ESP-IDF v5.5.4（`735507283d5b2f9fb363a1901172dbd9e847945d`）的
`examples/storage/sd_card/sdmmc` 为基础。esp32sim 复验使用 v5.5.5
（`b774170ff46c393eeb5e495ea37936038d3f4f4f`）和同一补丁。补丁使用官方 Tab5 BSP 的槽位 0、
CLK43、CMD44、D0–D3 GPIO39–42、4-bit 与板载 LDO4。该固件用于验证
原生 SDMMC 控制器和 Device Service 会话。PC98、UIFlow2 和实体卡行为各自验收。
[官方 Tab5 BSP](https://github.com/m5stack/M5Tab5-UserDemo/blob/fe8aa051beb9385468f7e46b909e764169df3f7a/platforms/tab5/components/m5stack_tab5/m5stack_tab5.c#L558-L630)

使用 ESP-IDF 安装的 ESP32-P4 工具链。保留仓库根目录为当前目录，
并使用可丢弃的独立构建目录。

```sh
source "${IDF_PATH}/export.sh"
export IDF_PY_BUILD_JOBS=4
probe_dir="${PWD}/.work/tab5-sdmmc"
mkdir -p "${probe_dir}"
cp -R "${IDF_PATH}/examples/storage/sd_card/sdmmc" "${probe_dir}/source"
(
  cd "${probe_dir}/source"
  patch -p1 < ../../../tests/firmware/tab5_sdmmc/vendor-fixture.patch
)
idf.py -C "${probe_dir}/source" -B "${probe_dir}/build" set-target esp32p4
idf.py -C "${probe_dir}/source" -B "${probe_dir}/build" build
idf.py -C "${probe_dir}/source" -B "${probe_dir}/build" merge-bin --fill-flash-size 16MB
python3 platform/tools/sd_image.py --out "${probe_dir}/blank.img" \
  --format fat16-superfloppy --size-mib 32
```

启动带固定 esp32sim P4、ROM 和 C6 companion 的独立 Device Service。
用 `/artifacts` 上传合并镜像和卡镜像，再以 `/firmware/import` 导入 Tab5 固件。
记录导入结果的规范化 SHA-256。

1. 调用 `POST /api/v1/sessions`，提交 `device_id=tab5`、导入返回的
   `firmware_id` 和 `storage.sd_image_artifact_id`。省略 `runtime` 即使用
   esp32sim。等待槽位接线、FAT 挂载、两个不同文件的写入、读回和卸载标记。
2. 导出包含 `manifest,serial,logs,telemetry` 的证据 ZIP，再以 `purge=0`
   停机。使用停机 SD inventory 核对两个文件，再导出修改后的镜像。
3. 用该导出 artifact 启动第二个会话，核对相同的输入镜像和文件。传入
   `storage: null` 可验证空卡槽。SD 镜像容量必须为非零的 512 KiB 整数倍。
4. 核对原始镜像哈希和停机后的租约。可在同一设备的另一组会话中使用
   esp32sim 的 [SDMMC 读回探针][sdmmc-probe]，从通过 SPI 写入的卡镜像读回
   `/WriteTest.txt`，并在 P4 控制器日志中核对 `CMD17` 与读取字节数。

[sdmmc-probe]: https://github.com/m5agent/esp32sim/blob/7dfcf70e49b823fc0df33ba2ea5f3861b94b54bf/tools/tab5/probes/sdmmc-probe/sdmmc-probe.ino

也可用本仓库的解析工具检查 ZIP 与停机导出：

```sh
PYTHONPATH=platform/tools python3 tests/firmware/tab5_sdmmc/verify_evidence.py   EVIDENCE_ZIP EXPORTED_SD_IMAGE SOURCE_SD_SHA256
```

[历史 esp-emu 会话](summary.json) · [历史容量正反对照](capacity-summary.json) · [Device Service API](../../../docs/device-service-api.md)
