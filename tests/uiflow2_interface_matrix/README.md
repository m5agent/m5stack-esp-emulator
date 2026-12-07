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
  --source-root /path/to/uiflow_micropython \
  --firmware /path/to/cores3.bin --token-file /path/to/control.token \
  --out /path/to/ignored-output/cores3
```

`--source-root` is required: it supplies the binding/kwargs table and the
`docs:` examples. Pass `--no-source-root` only for a deliberately reduced plan;
the runner prints a loud warning and the reduced plan is not comparable to a
source-rooted run.

`--module` narrows the plan to selected modules; `--exclude-module` keeps a
module in the plan but skips its execution, which is useful when a module needs
a fixture that the lane cannot provide yet.

The output includes the generated plan, per-case results, per-callable
coverage, and candidate rows with guest reproduction source. An invocation
marker counts as an attempt even if the guest resets. Resolution failures,
external stimuli, excluded lifecycle operations and unrun variants remain
visible separately. The host watches guest progress, recovers stalled
batches with a fresh session, and retains session evidence before stopping.
Candidate categories require independent triage and functional oracles.
Use `--skip-reason` to record a known device-wide blocker and
`--full-shared` to expand shared modules on a board other than CoreS3.

### Image probe

The inventory is a source-level inventory. Before the first batch the sweep
resolves each planned path on the guest with the same `resolve()` function the
run uses (`lv` maps to `lvgl`, and a dotted path falls back to importing the
submodule). `dir(module)` plus the package `_attrs` tables are only a fast
path; a name they do not list is resolved directly before it can be dropped.
Only an `ImportError`/`AttributeError` absence is recorded as
`not in this image`; a module or name whose import raises another exception is
left unfiltered and its error recorded, and an import that crashes the guest
is isolated and also left unfiltered. The surface is stored in
`<out>/image.json`, keyed by the firmware artifact digest and the probe
identity. `--no-image-probe` restores the unfiltered plan (and removes a stale
`image-skips.json`). A `--module` run writes a partial image that a later full
run does not reuse; `--exclude-module` removes a module from the probe scope
and keeps its rows in the plan even when a cached image marks the module
absent.

## Resume identity

`input.json` records the firmware/device/runtime, a hash of this runner, a hash
of the board fixture configuration (pins included) and a hash of the probe.
A checkpoint written under a different identity, or one with no manifest at
all, is archived as `checkpoint-replaced-*.json` and the run starts fresh. The
live `checkpoint.json` is moved out of the way before the new manifest is
written, so a run that stops before its first checkpoint write cannot leave old
rows accepted under the new identity. A checkpoint entry whose case is no
longer in the filtered plan is written to `unplanned-checkpoint.json`, counted
in `coverage.csv`, and its evidence ZIP is retained. Reproducer rows
include the `FIXTURES` setup so a fixture-based case replays as it ran.

### Bus and receiver fixtures

`board_fixtures()` reads the board's registered Grove pins from
`platform/units/host-ports.json` and builds the guest fixtures used for
constructor arguments:

| Fixture | Guest object |
| --- | --- |
| `sweep_i2c` | `machine.I2C` (or `SoftI2C`) on the board's Port A SCL/SDA |
| `sweep_uart` | `machine.UART` on the same pins |
| `sweep_chain` | `chain.ChainBus` over that UART |
| `sweep_pin` | `machine.Pin` on a registered board GPIO |

A parameter whose type is `I2C`, `UART`, `SPI`, `ChainBus`, `CAN`, `Pin` or
`PAHUBUnit`, or whose name is `i2c`, `uart`, `spi`, `bus`, `port` or a pin
name, receives the fixture instead of `None`. Classes without an explicit
constructor inherit the constructor recorded for their `bases:` note, so the
receiver can be built. Boards missing from `host-ports.json` use a short
documented fallback table; an unregistered board gets no bus fixture rather
than invented pin numbers. An SPI fixture is only built for a board whose
fixture table declares the pins.

Drivers that need an attached peer are planned against the native Port A Unit
models. `unit-plan.json` records the exact Unit set for every session, the
catalog id mapped to each driver class, and every blocked driver with its case
count and reason. Units whose addresses collide are placed in separate
sessions; units with distinct addresses share one session (up to the service's
16-attachment limit). The Unit constructor receives the same Port A
`sweep_i2c` fixture the session attaches the model on, and its address argument
is the catalog's default address. A driver that still raises with its model
attached remains a real candidate. A driver with no admitted model stays
`needs peripheral model`; it is not executed and its reason names the missing
peer.

### Chain responder

`chain` cases run only on a board whose peripheral catalog names a modeled
`chain-uart` responder (currently Chain Captain, UART TX GPIO18 / RX GPIO17).
Those cases execute one at a time with a 30 s per-call deadline, which covers
the protocol's 3 s × 3 enumeration retries. Every other board records
`needs peripheral model: Chain responder` instead of spending minutes on
timeouts. No Python-side Chain responder is created.

### Image probe exclusions

The probe records an absent class when the image has no such attribute. The
sweep builds `M5.Canvas` itself with `M5.Lcd.newCanvas`, so that receiver is
kept even when the probe reports `M5.Canvas` absent; a genuinely absent `M5`
class is still filtered.

### Device Service resilience

The sweep prints the complete response body for a 409 or 429 from session or
program creation. A missing base is a 404 `unknown_firmware` (or a 409 for a
base that exists but fails its manifest/content check); the sweep re-imports
the same firmware bytes and retries. A revision-quota response calls
`POST /program-revisions/gc` and retries the batch. If the janitor removes a
session while the sweep is polling it, the 404 is treated as a lost transport:
the batch is retried in a fresh session at the same route.

### Shared agent service

`--url` defaults to `127.0.0.1:19780`. The shared agent service on `19743`,
and the user's `8787`/`8830`/`18787`/`18853` services, stay refused unless a
run explicitly passes `--allow-agent-service`. Prefer an agent-owned port,
state directory and token, and raise `--max-program-revisions` above the
default 256 for a multi-board run.
