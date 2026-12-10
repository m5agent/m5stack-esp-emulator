# CoreS3 stock UIFlow2 startup menu and USB REPL

This is a native Device Service regression for the CoreS3 catalog image
[v2.5.5](../../../devices/esp32-s3/cores3/firmware.json), SHA-256
`60441fe0dc16ab08865ad3cb4f83bd246a6efae61536103bd915109786bd3833`.
The [firmware archive](https://github.com/m5agent/m5stack-firmware-archive)
contains a separate v2.5.3 USB CDC replay. Use the v2.5.5 BIN from the URL in the
catalog for this case. The runner verifies the original upload and the Flash
image padded with erased bytes. It leaves the stock boot menu and filesystem in
place, and disables networking for the run.

With the pinned native runtime installed, launch an isolated Device Service on
an owned loopback port. Keep the service and guest run under the shared host
lock when required by the workspace. Run the device case with the following command.

```sh
python3 tests/firmware/cores3_stock_repl/run_service.py \
  --service "$DEVICE_SERVICE" --token-file "$DEVICE_SERVICE_TOKEN_FILE" \
  --image "$CORES3_STOCK_BIN" --out "$EVIDENCE_DIR"
```

The runner opens the emulated USB OTG CDC-ACM port, confirms that no prompt is
present while the launcher runs, and takes a frame. `qom_steps` records two
panel taps and observes the native FT5x06 I2C report counter after each tap:
`APP. RUN` at `(161,52)` and `RUN (ONCE)` at `(95,192)`. The second tap invokes
the stock menu action. The runner starts bulk IN polling immediately after
the second tap and requires `>>> ` before sending any command,
then requires a standalone `CORE_S3_MENU_REPL 42` output line and another prompt.
It also verifies a byte-exact 4 KiB response across serial polls and a multi-line
REPL paste that prints `CDC_PASTE 42`.
Closing the cable must reject a subsequent transfer. The runner exports the
same-session ZIP before stopping with `purge=0` and verifies retained serial
and release of the Flash and worker lease.

This exercises native framebuffer, touch and USB OTG control/bulk transfers for
one board and image. Hardware and browser-WASM guest tests are NOT RUN.
