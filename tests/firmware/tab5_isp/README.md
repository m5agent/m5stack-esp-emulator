# Tab5 ESP-IDF / esp_video ISP regression

The fixture releases SC2356 CAM_RST through PI4IOE P6 on I²C1 and uses
esp_video 2.0.1 MMAP streaming on `/dev/video0`, as M5TabOS does. It
configures a fixed gamma curve through the public `/dev/video20` controls,
then reads three 1600×1200 RGB565 buffers and two ISP metadata buffers. The
fixed curve makes the RGB565 checksums reproducible. The separately tested
stock binary configures and updates the ISP through its own IPA task.

The linked trace wrappers log entry and return for the CSI controls, ISP
processor, statistics engines, gamma and sensor stream calls without
changing the original Espressif components. The baseline requires the last
trace entry to be `esp_isp_gamma_configure` before the guest can reach
sensor stream-on.

[ESP32-P4 TRM, chapter 34](https://documentation.espressif.com/esp32-p4-chip-revision-v1.3_technical_reference_manual_en.pdf) ·
[esp_video 2.0.1 CSI start](https://github.com/espressif/esp-video-components/blob/231c1311ef8c2b77c607ee4c2fcfa8cb8954ab94/esp_video/src/device/esp_video_csi_device.c#L430) ·
[ESP32-P4 TRM, AF and AWB configuration](https://documentation.espressif.com/esp32-p4-chip-revision-v1.3_technical_reference_manual_en.pdf#page=1576) ·
[ESP-IDF gamma update](https://github.com/espressif/esp-idf/blob/b774170ff46c393eeb5e495ea37936038d3f4f4f/components/hal/esp32p4/include/hal/isp_ll.h#L2420)

## Build

Use ESP-IDF v5.5.5 at `b774170ff46c393eeb5e495ea37936038d3f4f4f`,
riscv32-esp-elf `esp-14.2.0_20260121`, and the checked-in registry
[dependencies.lock](dependencies.lock). Build a copy in ignored storage.

```sh
source "$IDF_PATH/export.sh"
export CMAKE_BUILD_PARALLEL_LEVEL=4 SOURCE_DATE_EPOCH=1796947200
probe="$PWD/.work/tab5-isp-replay"
mkdir -p "$probe"
cp -R tests/firmware/tab5_isp "$probe/source"
cmake -S "$probe/source" -B "$probe/build" -G Ninja -DIDF_TARGET=esp32p4
ninja -C "$probe/build" -j4
idf.py -C "$probe/source" -B "$probe/build" merge-bin --fill-flash-size 16MB
shasum -a 256 "$probe/build/"{merged-binary.bin,tab5_isp.bin,tab5_isp.elf}
```

Recorded build SHA-256 values

| Artifact | SHA-256 |
| --- | --- |
| Merged 16 MiB flash | `a8cb1eaafb38d56cbd04c85b532b8e90bb3c9d2110d7bafbcaab702a64d5e2da` |
| App BIN | `a4bb7f55d67d9f271b5ad4c5294187340cb5185582c688cd7799de6bc5eee094` |
| ELF | `afb6885c1ba6a14f6675c5612696c7ec6fdbad9df5379e184327e4919826b73d` |
| Component lock | `98fe18b37947835fd64fb1905ec7ca4665ede5e1d65bcee52f08c73facf8f898` |

The build used the P4 sources of a v5.5.5 checkout reporting
`v5.5.5-dirty` because of a C3 controller submodule worktree difference.
A clean checkout can produce a different firmware version string and hash.

## Virtual-device validation

Run a dedicated Device Service with the pinned esp32sim runtime, separate
state and control token, and `ESP_EMU_DEBUG=csi,isp,i2c1`. The runner
generates two P6 inputs, checks the guest RGB565 CRC32 and SHA-256 against an
independent oracle. It compares AE, AWB, AF and histogram metadata from
both guest V4L2 metadata buffers with values derived from the same tiles
and statistics windows. The second buffer checks that the driver's
continuous AWB ISR triggered another measurement. The centered 1024×1024
AF window samples post-gamma luma at the sharpen bypass. The edge sum uses
horizontal differences at Bayer-quad granularity. Filtered AF remains an
open model gap.

To reproduce the historical start stall, launch a separate service from
platform `fa8b7b563f7ff2bf27f0b42907acf8cbfd3a2b60` and its pinned
esp32sim `8ddc8860e7532a93eb1564809084cd59e281ca47`. Use the fixture
from platform `a8f09fa8c7ed56590eadb6d33ee31f99404bf2ea`, whose merged SHA-256
is `b45d5a7ae8f8131357894eb883eec8abfb72208a633946b6e5acec790297cc22`,
and add `--baseline` to the runner.

```sh
python3 tests/firmware/tab5_isp/run_service.py \
  --service "$SERVICE_URL" --token-file "$SERVICE_TOKEN_FILE" \
  --runtime-commit "$RUNTIME_SHA" --firmware "$probe/build/merged-binary.bin" \
  --out "$probe/fixture-results"
```

Use the original M5TabOS 0.9.2 P4v1 image with SHA-256
`f880f4cfa22242ce5e9dcce486666c4fd458b751ad94d071151dbb32c432b99b` for
the end-to-end replay. The runner completes first boot in a clean lease,
opens Camera with panel input, checks the rotated tiles on the actual
framebuffer and requires an SCCB stream-on transaction and repeated CSI DMA.

```sh
python3 tests/firmware/tab5_isp/run_stock.py \
  --service "$SERVICE_URL" --token-file "$SERVICE_TOKEN_FILE" \
  --runtime-commit "$RUNTIME_SHA" --firmware "$M5TABOS_092_BIN" \
  --out "$probe/stock-results"
```

Both paths request evidence before stopping the lease with `purge=0`.
This covers the digital RAW8-to-RGB565 path and its modeled ISP statistics
at Bayer-quad granularity. Hardware image quality, sensor analog response,
additional pipeline modes, and other firmware or board profiles require
their own validation.
