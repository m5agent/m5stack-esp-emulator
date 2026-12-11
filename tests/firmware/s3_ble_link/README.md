# CoreS3 native GATT and StickS3 HID

The Device Service enables esp32sim's S3 RWBLE register model with
`"ble": {"active_scan": true}`. The guest's original controller schedules
transmissions, reads and writes its exchange-memory descriptors, and handles
RWBLE interrupt source 8. The virtual central exchanges BLE Link Layer packets
with the controller and reports ATT traffic and guest HID notifications.

## Inputs

- CoreS3 uses the fork's `examples/c3-ble-server` NimBLE peripheral, built for
  ESP32-S3 with ESP-IDF v5.5.4 (`735507283d5b2f9fb363a1901172dbd9e847945d`) and its
  pinned controller submodule. The application prints advertising and
  connect/disconnect markers. Its read callback supplies the verifiable value
  `Hello World says Neil`.
- StickS3 uses the unchanged [AirMouseS3 v1.0 release](https://github.com/Teapot174/AirMouseS3/releases/tag/v1.0).
  SHA-256 `bdb567de990ef5c2a0fd113c033b259acd17e49717c9fdb5e9cc9d3776b208d8`.
  The app descriptor identifies ESP-IDF v4.4.7. The runner checks both the upload
  SHA-256 and the normalized 8 MiB Flash hash.

To build the CoreS3 fixture, activate the pinned ESP-IDF toolchain and copy
the fork's project into a fresh build directory.

```sh
mkdir -p .work/s3-ble/nimble/main
cp "$ESP32SIM_SOURCE/examples/c3-ble-server/CMakeLists.txt" .work/s3-ble/nimble/
cp "$ESP32SIM_SOURCE/examples/c3-ble-server/main/"* .work/s3-ble/nimble/main/
sed -e 's/esp32c3/esp32s3/g' -e 's/FLASHSIZE_4MB/FLASHSIZE_16MB/g' \
  "$ESP32SIM_SOURCE/examples/c3-ble-server/sdkconfig.defaults" > .work/s3-ble/nimble/sdkconfig.defaults
idf.py -C .work/s3-ble/nimble -DIDF_TARGET=esp32s3 reconfigure
cmake --build .work/s3-ble/nimble/build --parallel 4
(
  cd .work/s3-ble/nimble/build
  python -m esptool --chip esp32s3 merge_bin --format raw --fill-flash-size 16MB \
    -o ../merged.bin 0x0 bootloader/bootloader.bin 0x8000 partition_table/partition-table.bin \
    0x10000 ble_server.bin
)
```

## Execute

Provision the pinned [Device Service runtime](../../../docs/deployment.md).
Use an isolated service with a dedicated port, state directory, and token.
With the service already running:

```sh
python3 tests/firmware/s3_ble_link/run_service.py --mode nimble \
  --base-url "$DEVICE_SERVICE_URL" --token-file "$TOKEN_FILE" \
  --image .work/s3-ble/nimble/merged.bin --output .work/s3-ble/cores3-result
python3 tests/firmware/s3_ble_link/run_service.py --mode stock \
  --base-url "$DEVICE_SERVICE_URL" --token-file "$TOKEN_FILE" \
  --image .work/s3-ble/AirMouseS3.bin --output .work/s3-ble/sticks3-result
```

Both cases require actual link-layer traffic, the recognized data bytes, and
fresh advertising after disconnection. The stock case requires discovery of
HID UUID `0x1812`, successful CCCD write, zero HID reports before input, and the
ordered reports `01000000` and `00000000` after BtnA press and release on
the emulated board. The runner requests the evidence ZIP before stopping the
session and leaves a retained stopped record. The run does not cover SMP
pairing, encrypted S3 ATT, IMU motion, RF, or physical hardware.
