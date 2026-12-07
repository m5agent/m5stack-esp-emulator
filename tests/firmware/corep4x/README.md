# Core P4X archive firmware

Use the [firmware archive at 31f7d1db](https://github.com/m5agent/m5stack-firmware-archive/tree/31f7d1dbb9e19f08ca6c4ac286d1f6e131eb2468/devices/corep4x). The runner verifies each merged image against [cases.json](cases.json) before upload.

Build the native installation with `scripts/bootstrap-esp32sim-runtime.py --with-corep4x` and the pinned ROM directory. Start an isolated Device Service and run:

```sh
python3 tests/firmware/corep4x/run_service.py --base "$DEVICE_SERVICE_URL" \
  --archive "$FIRMWARE_ARCHIVE" --out .work/corep4x-evidence
```

Each capture includes serial, frames and an evidence ZIP. The six Arduino examples report board ID 31. The factory image reports the expected Ethernet initialization failure and its swipe changes Startup to Function. The [native evidence summary](../../../docs/evidence/2026-12-04-corep4x/device-service.json) records the observed markers.

See the [Pages guide](../../../docs/pages-deployment.md#core-p4x) for the isolated browser run.

## Native Port A Joystick2

Build the Wire probe with Arduino CLI and the M5Stack ESP32 core
`m5stack:esp32@3.3.10-a`. Point an isolated Device Service at the pinned native
esp32sim installation, with its own port, state directory and API credential.

```sh
arduino-cli compile --jobs 1 --fqbn m5stack:esp32:m5stack_corep4x \
  --build-path "$BUILD_DIR" tests/firmware/corep4x/port_a_joystick2
python3 tests/firmware/corep4x/run_port_a.py --base "$DEVICE_SERVICE_URL" \
  --firmware "$BUILD_DIR/port_a_joystick2.ino.merged.bin" --out "$EVIDENCE_DIR"
```

The runner reads `M5_SERVICE_API_TOKEN` from the environment. It checks the
inventory, compares a detached address probe with an attached register read,
captures both ZIPs with controller telemetry, and stops both guests with
`purge=0`. [Validation summary](../../../docs/evidence/2026-12-07-corep4x-port-a/summary.json)
