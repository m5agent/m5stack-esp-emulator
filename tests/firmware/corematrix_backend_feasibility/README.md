# CoreMatrix C158 backend feasibility

## esp32sim stock replay

Prepare the pinned native runtime with `scripts/bootstrap-esp32sim-runtime.py
--with-c61 --rom-dir "$ROM_DIR"`. Point `M5_ESP32SIM_RUNTIME_DIR`
at the installation and run the stock image through the normal Device Service.

```sh
python3 tests/firmware/corematrix_backend_feasibility/run_stock_service.py \
    --runtime esp32sim --firmware "$COREMATRIX_STOCK" --out-dir "$NATIVE_OUTPUT"
```

The native test omits the runtime in its session request to check the default
and explicitly disables Wi-Fi to check the original offline startup.
The [summary](native-stock-summary.json) binds the guest and frame evidence
to the accepted image, board and runtime. The hardware I²C probe explicitly
clears the IOE1 IO4 high-impedance bit before asserting the matrix rail.

Export a local site with both browser runtimes. With `M5_PUBLIC_SITE`,
`M5_QEMU_UPLOAD` and a fresh `M5_PUBLIC_QEMU_OUT` under the repository's
ignored `.work` directory, run the same stock comparison in Chromium.

```sh
M5_COREMATRIX_ENGINE=esp32sim node platform/tests/test_public_qemu_corematrix_stock.mjs
M5_COREMATRIX_ENGINE=qemu-wasm M5_COREMATRIX_FOLLOW_DEFAULT=0 \
    node platform/tests/test_public_qemu_corematrix_stock.mjs
```

Use fresh output directories for each run. Both lanes check the same RGB565
cross, nine interaction frames and the 38-pixel “Hi” layout from the
[UIFlow2 quickstart](https://docs.m5stack.com/en/uiflow2/corematrix/program)
against the live 3D device texture. The two user programs run in the same
stock USB REPL session.

## Native Wi-Fi STA

Install the pinned runtime with `--with-c61 --with-c6`. Cache the catalog's
official UIFlow2 v2.5.5 images under
`platform/.cache/firmware/{corematrix,nanoc6}/uiflow2.bin`. The STA runner
checks the exact reference image, then uses its original startup to join the
virtual AP. It observes DHCP in the Ethernet capture and tests DNS and SNTP
through the guest's socket API. CoreMatrix additionally checks `network: null`,
guest NVS writes, `machine.reset()` and saved settings in a subsequent default
session. The UART log and runtime counter verify a warm reset through the C61
LP_AON CPU reset bit used by the ROM.

Start an isolated Device Service on an owned port and set
`M5_ESP32SIM_UIFLOW_CLOUD=0` for the restricted capture. Production cloud
admission continues to use the official image registry.

```sh
python3 tests/firmware/corematrix_backend_feasibility/run_station_service.py \
    --base-url "$SERVICE_URL" --token-file "$TOKEN_FILE" \
    --firmware "$COREMATRIX_255" --output "$STATION_OUTPUT"
```

For a driver-level diagnostic, build the unmodified
[ESP-IDF station example](https://github.com/espressif/esp-idf/tree/b774170ff46c393eeb5e495ea37936038d3f4f4f/examples/wifi/getting_started/station)
for `esp32c61` at v5.5.5, commit
`b774170ff46c393eeb5e495ea37936038d3f4f4f`, with its pinned Wi-Fi library
submodule `22bb3517b08760ed43b889013f8a122db0d46da0` and RISC-V GCC
`esp-14.2.0_20260121`. From an activated SDK environment:

```sh
cp -R "$IDF_PATH/examples/wifi/getting_started/station" "$STA_SOURCE"
cd "$STA_SOURCE"
cat >> sdkconfig.defaults <<'EOF'
CONFIG_ESP_WIFI_SSID="esp32sim"
CONFIG_ESP_WIFI_PASSWORD="esp32sim-pass"
CONFIG_ESPTOOLPY_FLASHSIZE_16MB=y
CONFIG_APP_REPRODUCIBLE_BUILD=y
EOF
idf.py --preview -DIDF_TARGET=esp32c61 -DPROJECT_VER=corematrix-sta-v1 reconfigure
cmake --build build --parallel 4
idf.py --preview merge-bin --fill-flash-size 16MB
shasum -a 256 build/wifi_station.elf build/merged-binary.bin
```

Keep the ELF alongside the merged binary. Use `--elf` for symbol attribution,
`--debug mmio,wifi-frames,net` for register and frame logs, and
`--net restricted --pcap` for the IP capture.
MAC offsets and descriptor layout are cross-checked against C61 `libpp.a`
and the rev100 ROM. See Espressif's [C61 TRM](https://documentation.espressif.com/esp32-c61_technical_reference_manual_en.pdf)
for the SoC memory and interrupt routing.
The recorded SDK checkout reported `v5.5.5-dirty` because of an unrelated BT
submodule working-tree change. The C61 STA example and Wi-Fi library matched
the pinned source revisions.

## QEMU feasibility

This folder records virtual-device validation against the
[isolated C61 build](../../../patches/qemu-esp32c61-corematrix/README.md).
The native probe and pinned stock runner use separate Device Service instances
and firmware identities.

## Reference-only Device Service probe

Build the small C61 program with clean ESP-IDF v5.5.4 at
[`735507283d5b2f9fb363a1901172dbd9e847945d`](https://github.com/espressif/esp-idf/commit/735507283d5b2f9fb363a1901172dbd9e847945d)
and its pinned submodules. It uses 16 MiB Flash and internal RAM. The ESP-IDF
driver exercises real virtual C61 HP I²C transactions.
Pass a trusted local build of this fixture. The evidence records the composed
Flash hash from the tested build.

```sh
source "$IDF_PATH/export.sh"
PROBE_SRC="$SIM_ROOT/tests/firmware/corematrix_backend_feasibility/probe"
mkdir -p "$PROBE_BUILD"
(
    cd "$PROBE_SRC"
    IDF_TARGET=esp32c61 idf.py --preview -B "$PROBE_BUILD" \
        -D "SDKCONFIG=$PROBE_BUILD/sdkconfig" build
)
python3 "$SIM_ROOT/tests/firmware/corematrix_backend_feasibility/run_service.py" \
    --qemu "$QEMU_ROOT/build/qemu-system-riscv32" \
    --rom-dir "$QEMU_ROOT/pc-bios" --build-dir "$PROBE_BUILD" \
    --out-dir "$PROBE_OUTPUT"
```

Use Python 3.12+ with Pillow. Set `SIM_ROOT`, `IDF_PATH`, `QEMU_ROOT`,
`PROBE_BUILD` and `PROBE_OUTPUT` to absolute paths. Choose a short, fresh
output path for the Unix QMP socket. The runner creates a loopback Device
Service with an OS-assigned port, unique state and one reference-only spec.
The running guest uses the normal session, input, serial, QOM, frame and
evidence APIs. A session requesting an uploaded image receives HTTP 409.

The guest checks the unpowered TM1680 address, reads the PM1 and IOE1 identities,
then enables the matrix rail over I²C. Each key is applied through
`/input`. The guest reads PM1 GPIO and IRQ registers, writes the TM1680 over
the same bus, and emits its marker. The runner checks all 256 pixels in nine
fresh frames, including overlapping A+C and separate releases. It requests
the evidence ZIP before stop, retains stopped history, and checks lease and
mutable Flash release. The ZIP, firmware and frames stay in the private output.

### Open the probe in the 3D workbench

Repeat the `run_service.py` command with a fresh `--out-dir` and append
`--workbench`. Open the printed loopback URL. Expand **仿真服务连接**, paste
the contents of the private `workbench-token` file into **访问 Token** and
choose **连接服务**. Expand **服务中的设备会话** and select **在工作台打开**
for the CoreMatrix diagnostic session. Focus the 3D model and hold or release
**A**, **B** or **C** to observe the corresponding white pixels and guest
serial markers. Press Ctrl+C in the runner to stop the guest and remove the
local credential. Closing the browser view detaches from the service session.

The workbench uses a temporary device row and its pre-created reference
session. The listener serves the existing workbench assets and accepts only
the diagnostic session APIs. Firmware import, artifact upload, HTTP session
creation and non-loopback origins are blocked. The production catalogs and
firmware admission rules remain separate.

To repeat the Chrome verification, install the platform test dependencies
and run the script against the printed origin while the service is running.

```sh
npm ci --prefix "$SIM_ROOT/platform/tests"
node "$SIM_ROOT/tests/firmware/corematrix_backend_feasibility/run_workbench.mjs" \
    "http://127.0.0.1:$PORT" "$PROBE_OUTPUT"
```

The script verifies fresh pixels from the real CoreMatrix display texture,
the matching guest serial and PM1 state, the API guard and session cleanup.
The [workbench summary](workbench-summary.json) records the native Device
Service path with a Chrome 3D frontend.

## Unmodified UIFlow2 stock diagnostic

The official M5Burner UIFlow2 CoreMatrix v2.5.4 artifact has firmware ID
`2104482080746106881`, version ID `2116030913772818433`, image chip ID
`0x0014`, and SHA-256
`0bfbe5a4acb467d93a7ded2186a4f73adea37511869328b563c15ab73163a018`.
Its 16,773,120 bytes are unchanged and padded with 4 KiB of erased bytes
to match the QEMU 16 MiB MTD device.

```sh
python3 "$SIM_ROOT/platform/tools/fetch_firmware.py" \
    --firmware-id 2104482080746106881 --device-slug core-matrix \
    --analyze --chip-id 20 --cache "$FIRMWARE_CACHE"
python3 "$SIM_ROOT/tests/firmware/corematrix_backend_feasibility/run_stock.py" \
    --qemu "$QEMU_ROOT/build/qemu-system-riscv32" \
    --rom "$QEMU_ROOT/pc-bios/esp32c61-rom.bin" \
    --firmware "$FIRMWARE_CACHE/community/2104482080746106881.bin" \
    --out-dir "$STOCK_OUTPUT" --corematrix
```

The [pre-fix record](evidence-summary.json) retains the 15-second all-black
frame and repeated reads from `0x600ad800`. The updated build exposes a
virtual-time counter and finishes the relevant idle-radio startup commands.
The M5GFX software I²C probe identifies the board before handing the same
bus to HP I²C for TM1680 traffic.

Replay the exact same stock image through Device Service to verify the
36-pixel missing-SSID cross before any user code, the 12-pixel rectangle
drawn over USB REPL, 216 ordered payload bytes crossing the 64-byte USB
TX packet boundary, and independent plus overlapping A/B/C presses and releases.

```sh
python3 "$SIM_ROOT/tests/firmware/corematrix_backend_feasibility/run_stock_service.py" \
    --qemu "$QEMU_ROOT/build/qemu-system-riscv32" \
    --rom-dir "$QEMU_ROOT/pc-bios" \
    --firmware "$FIRMWARE_CACHE/community/2104482080746106881.bin" \
    --out-dir "$STOCK_OUTPUT"
```

The runner allows only the pinned reference on its isolated loopback
listener. It sends volatile Python through the normal program endpoint and
does not replace the stock filesystem. It exports live evidence and checks
that the stopped session retains history while the lease and Flash are
released. The [new summary](stock-startup-summary.json) binds both runs to
their runtime, ROM and firmware hashes. No physical hardware, Wi-Fi
association or external PSRAM was validated.

## Browser WASM qualification

The [browser qualification summary](browser-qualification-summary.json)
records four separate sessions on the same source-built RISC-V WASM runtime.
The official upload reaches the stock missing-SSID cross. The composed
programming image exercises the MicroPython editor and A/B/C through the
original guest driver. The fixed example checks a fresh display update
after a model button press. The summary binds each session to its exact
firmware and records Worker cleanup.

Run from the simulator checkout with Playwright installed under
`platform/tests` and an isolated site exported with the pinned Xtensa and
C61 WASM runtimes. Select the CoreMatrix candidate when replaying the
recorded candidate source revision.

```sh
mkdir -p .work
export M5_PUBLIC_SITE="$EXPORTED_SITE" M5_PUBLIC_BASE_PATH=/showcase/
export M5_QEMU_DEVICE=corematrix M5_WASM_GPU=hardware
M5_QEMU_UPLOAD="$FIRMWARE_CACHE/community/2104482080746106881.bin" \
    node platform/tests/test_public_qemu_corematrix_stock.mjs
node platform/tests/test_public_uiflow_guest.mjs
node platform/tests/test_public_qemu_buttons_guest.mjs
M5_PUBLIC_UI=1 node platform/tests/test_public_qemu_board_guest.mjs
```
