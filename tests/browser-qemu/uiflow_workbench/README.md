# Browser UIFlow programming startup

These files start the actual board-specific official UIFlow2 firmware in a
programming state. `M5.begin()` initializes its original board implementation;
the application then returns to the real MicroPython REPL. There is no fixed
display or button test application and no host-side Python execution.

This is **official UIFlow2 runtime plus a programming startup script**, not an
unmodified factory menu. All firmware bytes outside the existing LittleFS VFS
are preserved. CoreS3 imports the explicit single-schedule LVGL compatibility
module from the existing wall-clock fixture, then binds it to the original
M5UI port. Other workbench boards use the common startup. Original input,
rendering and touch drivers still run in the guest. Native-UART builds keep
their original console; USB-console
builds use the same UART0/dupterm setup as the existing browser fixtures.

`compose.mjs` builds the exact images with the source-built browser LittleFS
WASM. It writes only packaging identities and source text to
`platform/web/uiflow-workbench-profiles.json`. Firmware stays in ignored storage.
Run from the repository root:

```sh
node tests/browser-qemu/uiflow_workbench/compose.mjs \
  --runtime <browser-littlefs-directory> \
  --firmware-cache <ignored-official-base-directory> \
  --out-dir .work/uiflow-workbench-images --write-registry
```

The cache stores official downloads as `<sha256>.bin`. `--download` explicitly
permits fetching missing hash-pinned official CDN bases. `--devices` accepts a
comma-separated subset for diagnosis; a partial run does not write the full
registry. `--check` checks registry/source/profile consistency without a local
firmware cache. Composition is **not guest execution**. Every board still needs
its own browser startup, source execution, inputs/outputs and Worker cleanup
validation before a functional claim.

The actual public editor and UART path have a separate opt-in guest test:

```sh
M5_PUBLIC_SITE="$PWD/.work/public-site" \
M5_WASM_CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
M5_QEMU_DEVICE=cores3 \
node platform/tests/test_public_uiflow_guest.mjs
```

It uses a random-port static server and the exported Service Worker, requires
hardware ANGLE rendering, and rejects Device Service requests. The cases use
the actual editor first to run its untouched default source twice, checking
the original source, `Hello, UIFlow!`, empty stderr and the same guest console.
They then cover UTF-8, multiline and larger raw-paste transfers, syntax
and runtime exceptions, file import, infinite-loop interruption and subsequent
execution in the same VM. Color display boards retain the real guest red-frame
check. PaperColor uses its Spectra6 palette: RGB888 `0xBF0000` becomes RGB565
`0xB800`, with all 400x600 pixels matching exactly and both display and native
source sequences newer than the pre-draw observation. The
[PaperColor oracle](../../../platform/tests/public_qemu_papercolor_frame_oracle.mjs)
rejects LCD red, a single wrong pixel and stale frames; the
[dated evidence](../../../docs/evidence/2026-11-04-papercolor-frame-oracle/README.md)
preserves the earlier LCD-assumption failure. PaperMono uses the original `M5.Display` API at rotation 0, verifies its
480x800 EPD identity, and draws a black left half and white right half inside
`startWrite()` / `endWrite()` so the real driver flushes. Every observed RGB565
pixel must match that pattern; reports retain actual color counts, dimensions,
frame sequence and SHA. Host syntax/planning checks do not establish that the
new PaperMono guest path passes.
The full run also pauses/resumes an active program and performs a hardware
reset: the old UART console owner must be cancelled before code can execute in
the newly booted console epoch. This reset keeps the browser session identity;
it does not claim Python state survives a hardware reset.
`M5_UIFLOW_SMOKE_ONLY=1` limits the run to startup, two untouched default-source
runs, UTF-8 printing and the multiline sum;
the report preserves that narrower scope. Both modes require normal guest exit
and independent CDP Worker disappearance before closing the browser context.

Set `M5_UIFLOW_GUEST_RESET=software` or `M5_UIFLOW_GUEST_RESET=watchdog`
to check a CoreS3 reset initiated by the guest. The software case submits
`machine.reset()` through the actual editor. The watchdog case starts a
UIFlow2 `hardware.WDT` and waits for the task watchdog to expire. Each case
requires cancellation of the old editor program, a fresh READY on the same
browser guest, successful execution in the new console epoch, and normal
Worker cleanup. These checks can accompany the full or smoke editor case.

Button behavior is tested separately by
`platform/tests/test_public_qemu_buttons_guest.mjs`, using the original UIFlow
Button API and actual public-model inputs. The programming tests do not grant
all-device button or firmware-compatibility acceptance.

The publication gate runs the exported public registry in full by default:

```sh
M5_PUBLIC_SITE="$PWD/.work/public-site" \
M5_WASM_CHROME="/path/to/chrome" M5_WASM_GPU=hardware \
M5_QEMU_GATE_REQUIRE_ALL=1 M5_QEMU_GATE_WORKERS=1 \
node platform/tests/test_public_qemu_admitted_boards.mjs
```

For each board in the public QEMU-WASM registry it runs the full editor first and the keyboard/pointer
button observer next. Atom Matrix, StickC Plus, Cardputer-ADV G0 and CoreS3
come first; the other boards follow the exported registry. It then runs the
independent fixed examples. Cardputer-ADV also runs the separate original-IRQ
[56-key keyboard case](README.cardputer-keyboard.md), and StackChan runs the
[three body-touch regions](../stackchan_body_touch/README.md) after its PMIC
button case. The export determines how many editor, button, keyboard,
body-touch and fixed cases run. A new QEMU-WASM board requires its own
workbench identity, compiled runtime and button case. Candidate boards cannot
inherit admission.

For the esp32sim defaults PaperDIY and PaperS3, the required composed-guest
receipts cover editor Run/Interrupt, panel refresh and guest input. PaperS3
also reads back and advances its I2C RTC. Pass the same export's report from
`platform/tests/test_public_esp32sim_paper_guest.mjs` as
`M5_ESP32SIM_PAPER_EVIDENCE`. The original QEMU-WASM cases still run and record
diagnostic results. PaperMono and PaperColor continue to use required
QEMU-WASM cases while their esp32sim PM1 power key is being qualified.

Outputs live in separate `uiflow-editor/<device>`, `uiflow-buttons/<device>` and
`fixed/<device>[-example]` directories below a new ignored output root; the two
additional input lanes use `cardputer-keyboard/cardputer-adv` and
`stackchan-body-touch/stackchan`. The gate report records each child status and
report/source SHA. The default
is one functional guest. `M5_QEMU_GATE_WORKERS` accepts exactly `1` or `2`;
unset means `1`, and CI requires `1` and sets it explicitly. An adequately
provisioned local host may opt into `2`: each child retains its independent
Chrome/VM, ephemeral HTTP port and output directory. The scheduler groups by
device, keeps editor then buttons then any extra case serial within that group,
and waits for every UIFlow group before starting any fixed example. At most two
children run at once. This is functional acceptance; concurrent ready times are
not performance samples.

The gate keeps dispatching independent cases after a failure and drains each
child through report and cleanup. The first blocking failure remains explicit.
Each child mounts the site at the prefix recorded in the export manifest.
The export's default engine defines the blocking cases. QEMU-WASM cases for
esp32sim-default boards run as diagnostics. Pass the same export's esp32sim
cross-origin and board receipts in `M5_ESP32SIM_ACCEPTANCE_EVIDENCE` and
`M5_ESP32SIM_BOARD_EVIDENCE`; the gate checks the manifest, runtime, fixture
identity, runner source and Worker cleanup. Every blocking case must pass and
all diagnostic cases must report an outcome for publication eligibility.
Node/stdio `close` only fences the child process. Normal QMP/CDP cleanup still
requires that runner's source-bound report; a fatal exit or missing report
cannot be described as normal Chrome or guest shutdown.

The gate clears inherited smoke-only, remote URL, upload,
clock-override and frame-diagnostic options, pins button pulses to 250 ms, and
uses the same explicit Chrome executable for every runner. It
requires the exact default workbench Flash, WASM and export identity for the
four UIFlow lanes, and binds every child report to its actual control-script
path/SHA. The full keyboard child explicitly receives
`M5_CARDPUTER_KEYBOARD_IRQ=1`; the gate clears that opt-in for other lanes.
Raw child reports and screenshots remain separate. Cleanup scope follows each
actual runner: the full keyboard case observes normal exit and all Workers
before context closure; it does not claim a nested-worker fence while an
iframe is held.

For diagnosis, `M5_QEMU_GATE_PHASE` accepts only `all` (default), `uiflow`,
`editor`, `buttons` or `fixed`; `M5_QEMU_GATE_DEVICES` accepts an explicit
comma-separated public-device subset. Such a reduced run reports
`DIAGNOSTIC_PASS` with `publication_eligible=false`, never full publication PASS.
The workflow sets `M5_QEMU_GATE_REQUIRE_ALL=1`, which rejects reduced selections
before starting a guest. Its 240-minute ceiling includes source build/setup and
the single-worker matrix, including at least 79 boots for the current full plan;
it is not a measured startup guarantee. Actual guest execution is still required.

Source transfer preserves ordinary tabs/newlines/CR/form-feed and backslash
escapes, but rejects literal serial control characters before taking ownership
of UART. Use Python string escapes when such a value is needed. Raw REPL uses
EOT bytes to terminate stdout/stderr; arbitrary binary stdout containing EOT
is not a transparent binary transport and can terminate a stream early. The
editor is a text console, not a binary-file transfer interface.

## CoreS3 Dual Kmeter example

`cores3_dual_kmeter_example.py` is the unmodified full-preview Python generated
by UIFlow2 V2.5.5 from the
[official CoreS3 Dual Kmeter Blockly project](https://github.com/m5stack/uiflow-micropython/blob/73696ca95594646f09a39e4f525b20cf5cc550e5/examples/module/dualkmeter/dualkmeter_cores3.m5f2).
The 2,294-byte project SHA-256 is
`f228aa58eebcb6879a7f1d0c4f527b615cf9f6552fb7286c184c36e9261a39ee`.
The 774-byte Python SHA-256 is
`6765c65ac5e3a6219d762fe2cbc4639301714719646a79b115cc794e2b44fb37`.

Select **CoreS3 Dual Kmeter · UIFlow2 v2.5.3** in the browser workbench and
start. Load the official example into the editor, run it, then set the
temperature to −12.34 and 87.65 °C with the numeric input. The default
temperature is 23.50 °C. The existing editor Interrupt and Stop controls
end the guest run.

The exact composed v2.5.3 Flash SHA-256 is
`b9fe8334023c1b1f95e7c51b3a63724e621a6789812083848ed3ea7eaa332d49`.
Use an export with the 0050 source layer and check the runtime's typed I²C
readback counters and the guest's actual pixels. The board model attaches
one M127 peer to I²C1 on selection. The ordinary CoreS3 workbench starts the
same composed Flash without that peer.

On the incremental 0049 preview, the original Python produced the guest
text 23.5, −12.34 and 87.65 while I²C transaction counts advanced from 204
to 450 to 688. Editor Interrupt succeeded and the normal Stop closed the
iframe and all six Workers. Preview WASM SHA-256
`a6b7eacd1e5c7400e490d3a506be82b24713d84e956544b5d0b05ece89b505d1`.
Raw report SHA-256
`6a0acd9c6fb27d8024df4be56a60a24e0a7b840041922e8624d09e34e1c6e14e`.
This is virtual-device evidence for the readiness/Celsius path on that
preview. The source-locked 0050 export has a separate browser gate.
