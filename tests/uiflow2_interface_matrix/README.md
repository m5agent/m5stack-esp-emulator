# UIFlow2 interface matrix

Use an isolated, loopback Device Service with explicitly provisioned runtime
assets and a private control token. Use one verified official merged image
for the exact board. Keep firmware and output under ignored storage.

```sh
python3 tests/uiflow2_interface_matrix/run.py \
  --token-file .work/uiflow-latest/control.token \
  --device core2 --runtime esp32sim --firmware .work/uiflow-latest/core2.bin \
  --probe tests/uiflow2_interface_matrix/display.py \
  --out .work/uiflow-latest/core2-display
```

Omit `--probe` for stock-frame and serial capture. Review the frame for an
actual UIFlow2 startup screen. A successful command alone is insufficient.
For `button_a.py`, pass `--input` with the device's documented Button A
input payload. The script waits for a guest marker before injection and
requires a guest-observed edge. Review the actual frame for the display
probe and compare controller state where the backend exposes it.

The UART program transport depends on a compatible console in the exact
image. A stock image with a USB-only REPL can still boot and draw. Its UART
probe status is untested when no compatible route is available. The
uiflow-code-test skill uses a physical UART workflow, while the
uiflow2-simulator skill uses managed Preview and its own bootstrapping rules.

The harness exports the evidence ZIP before stopping and retains service
history. Each output directory is unique to one session. The initial
display and Button A probes reference the UIFlow2 coder bundled Markdown.

The IMU, RTC, power and speaker probes provide initial API checks. For IMU
and power, compare readings against the configured model or injected values.
The RTC probe exercises calendar progression, not a discrete RTC chip or
retention. The speaker probe requires separate non-silent PCM evidence to
establish audio output. A probe marker alone reports its guest assertion.

| Module | Fixture and assertion |
| --- | --- |
| display, widgets_label, m5ui_label | Inspect captured pixels for the expected color or label |
| button_a, touch | Use a matching board input payload and inspect the guest edge or coordinates |
| speaker, microphone | Capture modeled audio and provide a non-silent source for recording |
| imu, power | Compare reported samples with the configured model |
| rtc | Check guest calendar progression |
| rgb, ir, pwm | Compare controller output with the programmed color, NEC frame or waveform |
| sd | Attach an SD fixture and compare sector zero |
| wlan_sta, wlan_ap, ble | Provide isolated radio fixtures and compare peer or controller observations |
| nvs, timer | Check committed key readback and one-shot callback execution |
| port_a_env | Attach ENV III with an initial temperature and assert the real sensor read |

Provide probe-specific settings as a JSON object using `--probe-config`.
Pins, bus number, slot and fixture values must match the exact board
and session. Pass the service's Unit attachment array using `--assembly`.
The harness currently accepts one board-input action per probe. Radio,
audio, SD and output-oracle setup and interpretation remain manual.

## Inventory-driven sweep

Use `sweep.py` with a campaign API inventory directory containing
`boards/<device>.csv` and `parameter-matrix.md`. Start with `--plan-only` or
use `--limit` for a bounded pilot. Reuse the same output directory to resume
the stored case IDs against the same device, firmware digest and runtime.

```sh
python3 tests/uiflow2_interface_matrix/sweep.py \
  --inventory /path/to/api-inventory --device cores3 \
  --firmware /path/to/cores3.bin --token-file /path/to/control.token \
  --out /path/to/ignored-output/cores3
```

The output includes the generated plan, per-case results, per-callable
coverage, and candidate rows with guest reproduction source. An invocation
marker counts as an attempt even if the guest resets. Resolution failures,
external stimuli, excluded lifecycle operations and unrun variants remain
visible separately. The host watches guest progress, recovers stalled
batches with a fresh session, and retains session evidence before stopping.
Candidate categories require independent triage and functional oracles.
Use `--skip-reason` to record a known device-wide blocker and
`--full-shared` to expand shared modules on a board other than CoreS3.
