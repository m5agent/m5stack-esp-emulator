# StickS3 Wi-Fi monitor fixture

## esp32sim stock Probe Sniffing

Use the 8 MiB Evil-StickS3 v1.5.1-beta BIN from M5Burner catalog ID
`1897200000000003468`, version ID `1897300000000007519`. The
[original merged BIN](https://m5burner-cdn.m5stack.com/firmware/4807c0b171d6cb75fb585775fc575437.bin)
must match SHA-256
`84582c9b4179b11a6d7fc1e918731e44b066f24ea7fbbfe6f9516a910c44b653`.

Start a dedicated Device Service using the pinned esp32sim runtime provisioned
by [the native bootstrap](../../../docs/deployment.md#部署-esp32sim-设备服务).
Run the stock fixture with the service's private loopback URL and authorization
file.

```sh
python3 tests/firmware/sticks3_wifi_monitor/run_esp32sim.py \
  --service "$DEVICE_SERVICE_URL" --token-file "$DEVICE_SERVICE_TOKEN_FILE" \
  --firmware "$STICKS3_MONITOR_BIN" --out-dir "$OUTPUT_DIR"
```

Both sessions use `network: null`. Thirteen BtnB taps select **Probe Sniffing**.
The runner verifies the selected menu framebuffer before pressing BtnA. It then
waits for `Probe Sniffing Started...` on USB Serial/JTAG. The positive
session queues one fixed directed Probe Request through `/machine/soc/wifi`
while the control session leaves the receiver idle. The oracle checks DMA
delivery, `Found: m5-fixture-07`, the before/after framebuffer, zero worker
leases, and pre-stop evidence ZIPs with history retained. Use an ignored
output directory for those files.

## Historical QEMU fixtures

This virtual-device regression uses the normal Device Service session API and
existing ESP32-S3 MAC. The service verifies a paused VM with one emulated Wi-Fi
NIC and zero host network backends. The positive case enables the fixed
`m5-monitor-lab` AP on channel 1. The negative case disables the virtual radio
on that same controller before boot.

## Build and run

Use Python 3.12+, ESP-IDF v5.5.4 and a project native Xtensa QEMU with
`m5sticks3`, its S3 ROM and the `radio-enabled` QOM property. Follow the
[Device Service setup](../../../docs/device-service-api.md#session) to start a
private loopback instance with its own token and state directory. For a separate
worktree, set `M5_QEMU_XTENSA`, `M5_QEMU_XTENSA_ROM_DIR` and
`M5_SERVICE_ESP_EMU` to the installed runtime files. The latter is required by
service backend readiness. This fixture boots using QEMU.

After loading the ESP-IDF environment, create the source-built monitor probe in
an ignored or external output directory.

```sh
idf.py -C tests/firmware/sticks3_wifi_monitor -B "$OUTPUT_DIR/build" \
  -DSDKCONFIG="$OUTPUT_DIR/sdkconfig" -DIDF_TARGET=esp32s3 \
  merge-bin --fill-flash-size 8MB -o "$OUTPUT_DIR/monitor.bin"

python3 tests/firmware/sticks3_wifi_monitor/run_test.py \
  --service "$PRIVATE_SERVICE_URL" --token-file "$PRIVATE_TOKEN_FILE" \
  --firmware "$OUTPUT_DIR/monitor.bin" --out-dir "$OUTPUT_DIR/probe"
```

The probe uses the unmodified SDK `esp_wifi_set_promiscuous_rx_cb` in
`WIFI_MODE_NULL`. It first requires no matching callback while promiscuous mode
is disabled. After enabling it, the positive guest parses the beacon SSID and
reports the received MPDU. The runner matches that report to the controller's
81-byte management frame, 129-byte RX DMA including RX metadata and guest MAC
IRQ clear. In the negative guest, promiscuous mode starts and no matching
beacon or controller RX DMA is observed.

The positive probe then uses the SDK `esp_wifi_80211_tx` to send one benign
43-byte Probe Request in STA mode. The runner checks the 47-byte controller
frame, TX DMA outlink, MAC TX-complete IRQ, guest clear and the virtual AP's
75-byte Probe Response. The evidence records TX metadata. It does not export
arbitrary raw TX payload bytes.

For the exact public M5Gotchi v0.7 BIN, use the same runner with `--stock` and a
new output directory. It pins the original SHA-256 and its 8 MiB normalized
Flash, reads the unmodified firmware's startup scan results, collects its
frame and evidence ZIP, and stops each guest with retained session history.
The firmware sees one AP in each of two startup scans with the fixture and
zero in each scan with the virtual radio disabled. The stock observation uses
the Arduino scanner. The SDK probe independently establishes the promiscuous
callback path.

## Raw MPDU fixture

With native patch `0176`, run the source-built probe with `--raw`. The
runner injects vendor Action and unprotected QoS Data frames in separate
sessions through the audited Device Service QOM path. The SDK callback
returns every injected byte, including FCS. Wrong-FCS and protected requests
fail before DMA. A third raw session receives no injection and captures no
frame.

Each successful callback drives 12 distinct SDK Probe Requests through TX
DMA. The client polls `raw-tx-window` and checks all 12 complete 53-byte
buffers, in sequence. A late read returns sequences 5–12 from the eight-frame
ring. `raw-tx-latest` returns sequence 12. The four-byte SDK placeholder is
part of the captured buffer. The service retains only injection SHA-256 and
length in its event log and omits raw values from automatic QOM snapshots.

[Latest raw execution summary](raw-window-summary.json) covers the fixed
channel and demonstrated management and unprotected data frames. The exact
original Evil firmware also lists the synthetic SSID in Probe Sniffing.
Its independent no-injection list stays empty. Protected
reception, unbounded capture, PHY/RF and attack outcomes require separate
validation.

[The initial fixture evidence](evidence-2026-11-09.json),
[the first raw exchange](raw-summary.json) and
[the original Evil scan](evil-stock-summary.json) preserve the earlier
execution scopes.
