# Tab5 USB host MSC through Device Service

Build the fork's `tools/tab5-msc-probe/msc_sector` sketch at the runtime
commit in [the asset lock](../../../scripts/esp32sim-runtime.lock.json).
The verified Arduino board package is M5Stack `3.3.10-a`, FQBN
`m5stack:esp32:m5stack_tab5`.

```sh
arduino-cli compile --jobs 4 -b m5stack:esp32:m5stack_tab5 \
  --build-path "$PROBE_BUILD" "$RUNTIME_SOURCE/tools/tab5-msc-probe/msc_sector"
```

Use an isolated loopback service, state directory and token file. Stage the
pinned native runtime with `scripts/bootstrap-esp32sim-runtime.py --with-tab5`
or with matching local Tab5 co-processor assets. Set `M5_ESP32SIM_RUNTIME_DIR`
to that runtime. For this regression, add the runtime's `usb_otg` debug
selector to collect controller traces. All USB actions still use the normal
Device Service HTTP and private runtime control paths.

```sh
PYTHONPATH=platform/tools python3 - "$PORT" --state-dir "$STATE_DIR" \
  --api-token-file "$TOKEN_FILE" <<'PY'
import device_service_esp32sim as esp32sim
import serve

spawn = esp32sim.spawn_command

def trace_usb(installation, board, *args, **kwargs):
    command = spawn(installation, board, *args, **kwargs)
    return command + ["--debug", "usb_otg"] if board.is_tab5 else command

esp32sim.spawn_command = trace_usb
serve.main()
PY
```

In the isolated service, run the directional Bulk-Only Transport test.

```sh
python3 tests/firmware/tab5_usb_msc/run_service.py \
  --url "$DEVICE_SERVICE" --token-file "$TOKEN_FILE" \
  --firmware "$PROBE_BUILD/msc_sector.ino.merged.bin" --out "$EVIDENCE_DIR" --write-protect
```

The runner uploads a deterministic eight-sector image, checks the session
artifact binding, waits for the guest USB host stack, and attaches the stick.
It compares all 512 guest bytes of LBA 4 with the source image. With
`--write-protect` it also requires WRITE(10) to return CSW status 1 with
512 bytes of residue, REQUEST SENSE to return 07/27/00, and the same guest to
read the unchanged sector afterwards. It then detaches the stick and requires
the ESP-IDF device-gone event. The session ZIP contains
the CBW, data and CSW transfer lengths from DWC2 and the guest's serial
markers. The runner downloads the ZIP before stopping with `purge=0` and
checks that the worker lease and Flash are released.

This case exercises the read-only Tab5 USB host path in a virtual device.
It establishes the probe's block read and unplug behavior. Physical USB,
USB device mode and arbitrary mass-storage applications need their own tests.
