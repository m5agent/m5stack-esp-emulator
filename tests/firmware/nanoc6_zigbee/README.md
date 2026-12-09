# NanoC6 Zigbee address and lifecycle

The light is the public M5Burner **Zigbee HA On/Off light For NanoC6 v1.0**.
Download the [original merged BIN](https://m5burner-cdn.m5stack.com/firmware/ab33d790e21dfbf941d01ce672aaa324.bin)
and verify its SHA-256 is
`a736daf26ca51983bf6a9bd30dd79c3148631291edf50acea1b8f29600183504`.
Build the coordinator with M5Stack Arduino-ESP32 3.3.10-a from
`tools/c6-zigbee-leave` in the esp32sim commit pinned in
[`scripts/esp32sim-runtime.lock.json`](../../../scripts/esp32sim-runtime.lock.json).

```sh
arduino-cli compile -j 4 \
  -b m5stack:esp32:m5stack_nano_c6:PartitionScheme=zigbee_zczr,ZigbeeMode=zczr,DebugLevel=info \
  --build-path "$COORD_BUILD" "$RUNTIME_SRC/tools/c6-zigbee-leave/c6_zigbee_leave"
```

Set `COORDINATOR` to the resulting `c6_zigbee_leave.ino.merged.bin`, and
`LIGHT` to the original light BIN.

## Device Service paired leases

Use an isolated Device Service with the pinned runtime built via
`scripts/bootstrap-esp32sim-runtime.py --with-c6`. Give the service two
available NanoC6 slots and use a fresh state directory.

```sh
python3 tests/firmware/nanoc6_zigbee/run.py run-service \
  --base "$OWN_SERVICE" --token-file "$TOKEN_FILE" \
  --coordinator "$COORDINATOR" --light "$LIGHT" --out "$OUT/service" \
  --runtime-commit "$RUNTIME_COMMIT" --runtime-sha256 "$SERVICE_BINARY_SHA"
```

The case requires guest join, On/Off/On with GPIO20 WS2812 output transitions, ZDO
Mgmt_Leave success, a second IEEE Address Response from the light with the
same address, and a final Off. It checks the service's board, runtime and
artifact identity before reading both member logs and the Cooja timing trace
from the pair ZIP. The ZIP is captured before deleting the pair, which stops
both leases and releases their mutable Flash.

## Controller frame and register trace

Run the fork's checked-in Cooja regression directly with a native CLI
built from that same commit and the C6 ROM from the platform lock:

```sh
python3 "$RUNTIME_SRC/tools/run-nanoc6-peers.py" "$SIM" "$C6_ROM" \
  "$COORDINATOR" "$LIGHT" "$OUT/direct" --commit "$RUNTIME_COMMIT" \
  --seconds 27 --observe-leds --debug ieee802154,wifi_mac
python3 tests/firmware/nanoc6_zigbee/run.py check-direct "$OUT/direct"
python3 "$RUNTIME_SRC/tools/run-nanoc6-peers.py" "$SIM" "$C6_ROM" \
  "$COORDINATOR" "$LIGHT" "$OUT/isolated" --commit "$RUNTIME_COMMIT" \
  --seconds 12 --observe-leds --isolated
python3 tests/firmware/nanoc6_zigbee/run.py check-direct "$OUT/isolated"
```

The direct checker binds the light stack's ZDO IEEE response to the on-air
association source, eFuse MAC/MAC_EXT and the two MAC register words before
and after the leave. The isolated control must scan without joining, processing
On/Off or changing its LED. Store raw controller captures, serial logs and
service ZIPs privately. The committed [evidence summary](../../../docs/evidence/2026-12-09-nanoc6-zigbee/summary.json)
uses register/address comparisons and frame headers without device identifiers.
