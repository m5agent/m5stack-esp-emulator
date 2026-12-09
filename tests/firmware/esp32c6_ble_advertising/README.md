# NanoC6 original-controller BLE advertising

Run the esp32sim fork's NimBLE advertiser source on NanoC6. The application
uses the ESP-IDF controller and host stack. It configures the advertising
payload and all three primary channels through NimBLE. The test boots the
C6 mask ROM and flash bootloader, and the controller reads its scheduling
and transmit descriptors from guest SRAM. A passive receiver observes
the resulting link-layer bytes.

Build with ESP-IDF v5.5.5 (`b774170ff46c393eeb5e495ea37936038d3f4f4f`),
its pinned submodules, and Espressif RISC-V GCC
`esp-14.2.0_20260121`. Use the fork source pinned by
[`scripts/esp32sim-runtime.lock.json`](../../../scripts/esp32sim-runtime.lock.json).
With the SDK environment activated, copy the advertiser source into ignored
work storage, choose the C6 target, and build:

```sh
mkdir -p .work/c6-ble-advertiser/main
cp "$ESP32SIM_SOURCE/examples/c3-ble-advertiser/CMakeLists.txt" .work/c6-ble-advertiser/
cp "$ESP32SIM_SOURCE/examples/c3-ble-advertiser/main/"* .work/c6-ble-advertiser/main/
sed 's/esp32c3/esp32c6/g' "$ESP32SIM_SOURCE/examples/c3-ble-advertiser/sdkconfig.defaults" \
  > .work/c6-ble-advertiser/sdkconfig.defaults
idf.py -C .work/c6-ble-advertiser -DIDF_TARGET=esp32c6 reconfigure
cmake --build .work/c6-ble-advertiser/build --parallel 4
python3 tests/firmware/esp32c6_ble_advertising/run_probe.py \
  --runtime "$ESP32SIM_CLI" --rom "$C6_ROM" \
  --build .work/c6-ble-advertiser/build --output .work/c6-ble-advertising-probe
```

The probe requires the guest's advertising-start marker, BT MAC source-4
interrupt deliveries, and repeated ADV_SCAN_IND PDUs on channels 37, 38
and 39. It checks the access address, packet length, AdvA against the guest’s
Bluetooth address, and the application AD payload byte for byte. The runtime's native CLI uses `--ble full` with
`--ble-observe`. It boots without an application ELF.

The same controller path can also be replayed with the unmodified
[MeshCore v1.19.0 Unit C6L Companion BLE release](https://github.com/cassiofiorin/C6L-Meshcore/releases/tag/c6l-v1.19.0).
The release image SHA-256 is
`db509a04f30af3d5b7de30c9018f44154c3b2b3ff094e56324f8c2bf2a23e451`.

```sh
"$ESP32SIM_CLI" --chip c6 --board m5stack-unit-c6l --boot rom \
  --rom "$C6_ROM" --flash-mb 16 --flash-image "$MESHCORE_IMAGE" \
  --ble full --ble-observe --max-seconds 2 --timeout 30s --no-dump
```

This case covers legacy advertising to a passive virtual receiver. Active scan,
links, encrypted traffic, physical radio, browser WASM and Device Service
integration need their own evidence.
