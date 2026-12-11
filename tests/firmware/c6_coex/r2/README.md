# NanoC6 fixed Wi-Fi/BLE coexistence load

The [R1 example](../README.md) and its runner are independent. This regression
derives one Apache-2.0 fixture from the same pinned ESP-IDF example. It uses
the SDK's Wi-Fi driver, NimBLE, coexistence library and ROM timer functions.
The native CLI runs this checked-in fixture at fixed guest times and records
UART0, C6 COEX MMIO and Wi-Fi DMA, BLE PDUs, and Ethernet pcap.

## Build and replay

Activate ESP-IDF v5.5.5 at the R1 commit with the R1 RISC-V toolchain. From
the platform root:

```sh
python3 tests/firmware/c6_coex/r2/prepare.py "$IDF_PATH" .work/coex-r2/app
(
  cd .work/coex-r2/app
  python "$IDF_PATH/tools/idf.py" -DIDF_TARGET=esp32c6 -DPROJECT_VER=nanoc6-coex-r2 \
    '-DSDKCONFIG_DEFAULTS=sdkconfig.defaults;sdkconfig.coex' reconfigure
  cmake --build build --parallel 4
  python -m esptool --chip esp32c6 merge_bin --format raw --fill-flash-size 4MB \
    -o merged.bin 0x0 build/bootloader/bootloader.bin \
    0x8000 build/partition_table/partition-table.bin 0x10000 build/bleprph_wifi_coex.bin
)
for mode in dual shifted aligned wifi-only ble-only separated timer; do
  python3 tests/firmware/c6_coex/r2/replay.py --runtime "$RUNTIME_DIR" \
    --app .work/coex-r2/app --mode "$mode" --out ".work/coex-r2/$mode"
done
```

Provide the platform-pinned native runtime installation, including the C6
mask ROM. The isolated `restricted` AP answers real DNS/UDP datagrams on
its synthetic subnet. The fixture sends 600 fixed-size queries with a fixed
transaction-ID seed, nominally 5 ms apart, starting at app time 4 s. The
shim samples the NanoC6's boot button after boot to select single-radio
controls or shift UDP generation by 2.5 ms. Each run uses the same image.
The central connects before its 3 s measurement window, subscribes by an
ATT Write Request to the fixed fixture CCCD, and issues 20 ATT Read Requests
for fixture handle `0x001f`, spaced 150 ms apart. The link interval is 30 ms
and the peripheral sends a 4-byte notification every 60 ms when subscribed.
The aligned run keeps the shifted UDP schedule and requests BLE connection
on a later advertisement to expose a different timing phase. The separated
control waits until UDP load and drain complete before connecting the peer. Background Wi-Fi management frames may still be present.

The timer lane uses the SDK ROM API with the R1 group 0 and selectors, loading
5,120 µs and 20,480 µs, then loading 20,480 µs and disabling after 1 ms
of guest time. Sample the register window before and beyond both deadlines
with the COEX clock enabled. The timer proof needs a guest-visible action
that occurs earlier for the short load, later for the long load, and is
absent when cancelled. Source 8 is tested for delivery only if the firmware
routes it.

## Acceptance fixed before the run

- Wi-Fi lanes send 600 queries and receive at least 570 unique replies over
  3 s, with all 600 pcap transmit timestamps matching real C6 MAC TX handling. BLE
  lanes use a 30 ms link interval, complete at least 19/20 ATT reads with no
  ATT error and observe at least 40 distinct notifications in 3 s. Each
  500 ms BLE slice contains a read request. Record packet loss and timing
  distributions for each enabled lane and an explicit absent lane for each
  single-radio control.
- Claim arbitration only when the timer proof holds, Wi-Fi and BLE both
  progress, observed shared occupancy windows never overlap, and at least
  five repeated conflicts show one contender defer and recover by its next
  window. A shifted input must change the measured grant/defer distribution.
- Compute BLE virtual PDU airtime from the runtime's LE 1M frame duration.
  Treat Wi-Fi DMA timestamps and Ethernet pcap as point events. The current
  Wi-Fi MAC completes TX synchronously, so these points cannot measure
  Wi-Fi airtime or an RF gate. Do not substitute packet size divided by a
  guessed Wi-Fi rate. ATT latency is measured on the BLE air trace.
  UDP RTT is available at the Ethernet capture and the guest socket.

## Replay verdict and known R2 gap

The replay reports the individual checks and exits zero for `PASS` or
`EXPECTED-FAIL`. The guest UDP p95 target is 1,000 µs, compared with the
Wi-Fi-only control at 260 / 264 µs median / p95.

In the four modes with both guest stacks enabled, `EXPECTED-FAIL` requires
the recorded failure signature. The guest must submit 600 queries, with only
sequences 598 and 599 absent from TX DMA and pcap. All 598 captured requests
must have a matched DMA timestamp and a guest and pcap reply, with zero
duplicate packets. The RTT failure is expected only within the recorded
upper bounds of 10,255 µs median and 51,217 µs p95. The failed checks remain
false in `checks` and `traffic_passed`. The `expected_failures` object records
the corresponding observations and targets. Other check failures, including
any additional traffic loss, worse RTT, or a failed single-radio control,
produce `FAIL` and a nonzero exit.

[Fixed-library timer analysis and measured outcomes](../../../../docs/evidence/2026-12-12-c6-coex-r2/README.md)
