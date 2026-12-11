# Tab5 ESP-Hosted BLE

Use a dedicated Device Service and the pinned runtime from
[`esp32sim-runtime.lock.json`](../../../scripts/esp32sim-runtime.lock.json).
Run [runtime bootstrap](../../../docs/deployment.md) with `--with-tab5`.
The service selects the official M5Burner C6 merged image only when a Tab5
session specifies `ble`. The images use independent SHA-256 pins.

The BLE sidecar is M5Stack's official Tab5 ESP32-C6 Wi-Fi SDIO v2.12.6,
M5Burner project `1897200000000002917`, version `1897300000000006411`.
It is a C6 image linked from ESP-Hosted and ESP-IDF v5.5.4. The upstream
ESP-Hosted source uses Apache-2.0. The published BIN is fetched from the vendor
and identified by SHA-256. [ESP-Hosted 2.12.6](https://components.espressif.com/components/espressif/esp_hosted/versions/2.12.6/readme) · [Upstream license](https://github.com/espressif/esp-hosted-mcu/blob/main/LICENSE)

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
The virtual air model provides a central for the peripheral probe. A BLE HID
peripheral for pairing and keyboard or mouse input needs separate coverage.
The runner takes a session ZIP before releasing the lease with `purge=0`.
