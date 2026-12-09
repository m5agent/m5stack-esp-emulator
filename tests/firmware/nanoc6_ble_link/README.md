# NanoC6 original-controller BLE active scan and virtual central

Run the esp32sim fork's NimBLE GATT-server source on NanoC6 through an opt-in
Device Service session. The application uses the ESP-IDF controller and host
stack. The session enables the C6 BLE model with `--ble full --ble-observe
--ble-scan`, so the virtual central answers the guest's legacy advertisements
with SCAN_REQ and reads the guest's SCAN_RSP through its own RX descriptors.

Build with ESP-IDF v5.5.5 (`b774170ff46c393eeb5e495ea37936038d3f4f4f`), its
pinned submodules, and Espressif RISC-V GCC `esp-14.2.0_20260121`. Use the
fork source pinned by [`scripts/esp32sim-runtime.lock.json`](../../../scripts/esp32sim-runtime.lock.json).
With the SDK environment activated, copy the GATT-server source into ignored
work storage, choose the C6 target, and build:

```sh
mkdir -p .work/c6-ble-server/main
cp "$ESP32SIM_SOURCE/examples/c3-ble-server/CMakeLists.txt" .work/c6-ble-server/
cp "$ESP32SIM_SOURCE/examples/c3-ble-server/main/"* .work/c6-ble-server/main/
sed 's/esp32c3/esp32c6/g' "$ESP32SIM_SOURCE/examples/c3-ble-server/sdkconfig.defaults" \
  > .work/c6-ble-server/sdkconfig.defaults
idf.py -C .work/c6-ble-server -DIDF_TARGET=esp32c6 reconfigure
cmake --build .work/c6-ble-server/build --parallel 4
```

The Device Service admits a merged image. Place the three images at
`0x0`, `0x8000` and `0x10000` in a 4 MiB `0xFF`-filled buffer. Then start a
service with `M5_ESP32SIM_RUNTIME_DIR` pointing at a runtime provisioned by
`scripts/bootstrap-esp32sim-runtime.py` from the pinned commit and run:

```sh
python3 tests/firmware/nanoc6_ble_link/run_service.py \
  --base-url http://127.0.0.1:19180 --token-file /path/to/token \
  --image .work/runs/ble_server-merged-4MB.bin --output .work/runs/nanoc6-ble-link \
  --connect
```

The required scan check reads the guest's `[ble-observer]`/`[ble-central]`
lines, requires an ADV on each of channels 37, 38, 39 followed by SCAN_REQ and
the guest's SCAN_RSP, checks both 150 µs T_IFS gaps, the unchanged AdvA and the
exact SCAN_RSP payload. It also requires the guest's `ble controller
commit:[4adb29e,7f63735]` and `server: advertising` markers.

`--connect` additionally sends the virtual central's `connect` and `read-uuid`
inputs. That path is currently a recorded failure, not a pass: a stock NimBLE
peripheral accepts the CONNECT_IND and then panics with `Load access fault` at
`r_ble_lll_conn_insert_txbuf_ahead` while its host queues the first LL control
PDU, before any data-channel PDU reaches the peer. `--require-connection`
turns that into an error once the issue is fixed.

This case covers legacy advertising and active scanning to a virtual peer.
Links, encryption, physical radio, browser WASM and other firmware builds need
their own evidence.
