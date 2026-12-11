# Tab5 ESP-Hosted BLE

Use a dedicated Device Service and the pinned runtime from
[`esp32sim-runtime.lock.json`](../../../scripts/esp32sim-runtime.lock.json).
Follow the [Tab5 runtime bootstrap](../../../docs/deployment.md) with `--with-tab5`
and the local `--tab5-c6-ble-image` built for the NimBLE probe.
The service selects a Bluetooth-capable C6 image when a Tab5 session specifies
`ble`. Each firmware version has an independent SHA-256 pin.

The fixture uses a [pinned build](../../../scripts/build-tab5-c6-ble.sh)
of Espressif's ESP-Hosted 2.12.6 with BLE modem sleep disabled. The official
2.12.6 M5Burner image (project `1897200000000002917`, version
`1897300000000006411`) answered HCI Reset and advertised in the emulator.
Its receive windows advanced early across connection intervals with modem sleep
enabled. [ESP-Hosted 2.12.6](https://components.espressif.com/components/espressif/esp_hosted/versions/2.12.6/readme)
· [ESP-Hosted 2.12.6 license](https://components.espressif.com/components/espressif/esp_hosted/versions/2.12.6/license?language=en)

For 98TAB5 1.3.0, the runner selects the official 1.4.1 image. This version
starts the C6 controller automatically. 98TAB5's Bluedroid startup sends
HCI Reset without first requesting controller startup over RPC.
[Factory binary and source pin](https://github.com/m5stack/M5Tab5-UserDemo/tree/fe8aa051beb9385468f7e46b909e764169df3f7a/platforms/tab5/wifi_c6_fw)
· [ESP-Hosted 1.4.1 source license](https://github.com/espressif/esp-hosted-mcu/blob/96bea3a48e74ceb4b87b3d128ec5b79e61f5a5a0/LICENSE)

Build the P4 host-only peripheral with ESP-IDF v5.5.5 activated and the pinned
submodules. The Apache-2.0 Espressif example uses NimBLE on the P4 with the
Tab5 SDIO wiring and Hosted VHCI. [Host example](https://components.espressif.com/components/espressif/esp_hosted/versions/2.12.6/examples/host_nimble_bleprph_host_only_vhci)

```sh
bash tests/firmware/tab5_hosted_ble/build_probe.sh .work/tab5-ble-probe
python3 tests/firmware/tab5_hosted_ble/run_service.py \
  --url "$DEVICE_SERVICE_URL" --token-file "$CONTROL_TOKEN_FILE" \
  --image .work/tab5-ble-probe/tab5-nimble-probe.bin --out .work/tab5-ble-probe-run
```

Omit `--stock` to require the named advertisement, a virtual-central
connection and a read of the characteristic's initial byte `00`. The
same guest must report its NimBLE connection and GATT access callback.
To check initialization of 98TAB5 1.3.0, use `--stock` and the exact original
BIN from the [firmware record](../../../docs/evidence/2026-12-11-tab5-stock-98tab5-m5tabos/README.md).
98TAB5 disables app logging. The runner reads the status bytes of the C6's
HCI Reset and LE Scan Enable responses on the SDIO data path.
The virtual air model provides a central for the peripheral probe. A BLE HID
peripheral for pairing and keyboard or mouse input needs separate coverage.
The runner takes a session ZIP before releasing the lease with `purge=0`.
