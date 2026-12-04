# Core P4X archive firmware

Use the [firmware archive at 31f7d1db](https://github.com/m5agent/m5stack-firmware-archive/tree/31f7d1dbb9e19f08ca6c4ac286d1f6e131eb2468/devices/corep4x). The runner verifies each merged image against [cases.json](cases.json) before upload.

Build the native installation with `scripts/bootstrap-esp32sim-runtime.py --with-corep4x` and the pinned ROM directory. Start an isolated Device Service and run:

```sh
python3 tests/firmware/corep4x/run_service.py --base "$DEVICE_SERVICE_URL" \
  --archive "$FIRMWARE_ARCHIVE" --out .work/corep4x-evidence
```

Each capture includes serial, frames and an evidence ZIP. The six Arduino examples report board ID 31. The factory image reports the expected Ethernet initialization failure and its swipe changes Startup to Function. The [native evidence summary](../../../docs/evidence/2026-12-04-corep4x/device-service.json) records the observed markers.

See the [Pages guide](../../../docs/pages-deployment.md#core-p4x) for the isolated browser run.
