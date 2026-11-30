# Migrating Device Service sessions to esp32sim

Core2, CoreS3, Cardputer, Cardputer-ADV, Dial, StickC Plus SE, Atom Lite, Atom
Matrix, Atom Matrix v1.1, AtomU, Atom Echo, AtomS3, AtomS3R, NanoC6, Nesso N1,
PaperDIY, PaperMono, PaperS3, StamPLC, StickC, StickC Plus and StickC Plus2 select `esp32sim` when you omit
`runtime` from an ordinary lease.
Use `"runtime":"qemu"` to select the frozen native QEMU path. Tab5 also
accepts `"runtime":"esp32sim"`. Its qualified firmware and panel pairs select
it automatically when the runtime assets are ready and the request uses the
basic session path. Other Tab5 sessions default to esp-emu. Explicit `qemu`
and `esp-emu` both select that fallback and return `runtime: "qemu"`.
The new S3, classic ESP32 and C6 models can select `runtime="esp32sim"`.
Default changes for paired backends require two stock, docs and regression
runs with the same firmware and variant. M5Stick and StickT2 default to esp32sim.
Their existing QEMU firmware/kernel modes run outside Device Service.
CardputerZero uses a separate Linux backend.

## Legacy request fields

For devices with a QEMU path, these fields route a lease to QEMU when the
request omits both `runtime` and `runtime_variant`. Each depends on support
specific to that backend.

| Field | Capability |
| --- | --- |
| `runtime_env` | Session-specific QEMU environment overrides. |
| `device_identity` | Persistent eFuse identity provisioning. |
| `units` | Legacy attached Unit fixtures. |
| `nvs` | Injection into a named NVS partition before boot. |
| `storage.filesystem` | Session-local filesystem partition injection before boot. |
| `program_mode=uiflow-live` | Uses QEMU on devices without the native UART REPL transport. |

A runtime advertising `board-device-state` can read the legacy board
state schema from the live guest, retain it at stop and apply the modeled
writable fixtures through `POST /sessions/{id}/qom`.
The [validation ledger](validation-ledger.md) records the same-image
checks that govern an ordinary default change.
When a request explicitly names `nanoc6-hci-ble` or `nesso-unified`
and omits its runtime and variant, it uses the existing QEMU diagnostic
backend for that profile. The diagnostic firmware carries a UART HCI
transport.

## Per-device qualification

The `board-device-state` candidate projects the registered components on 19
boards, including the eight board components alongside StackChan's servo
state. Each board returned all registered fields in two running native
sessions. The new C6 Wi-Fi paths passed two guest association and DHCP trials
per profile and board. The ordinary defaults continue to follow the release
qualification in the [validation ledger](validation-ledger.md#2026-11-27板载状态兼容候选).

| Request | Remaining qualification or runtime requirement |
| --- | --- |
| Board-state fixtures | Legacy QOM writes reach the modeled peripherals. The paired StopWatch PM1 and StackChan body-touch paths pass. The full StackChan fixture still has magnetometer and power telemetry differences. |
| PaperDIY | Both native display and the original UIFlow2 button fixture passed twice. The saved SD-write review is partial on both runtimes. Explicit QEMU remains available. |
| PaperMono | The original board and SDMMC fixture pass on both backends. The recovered FAT seed reaches 23,248 bytes read in the rebuilt documentation probe. The same firmware reads zero bytes with no card. |
| PaperS3 and StamPLC | PaperS3 passed the matched display and touch fixture, watcher replay and saved display review. StamPLC passed the cycle-zero LM75 injection through its original UIFlow2 I²C fixture and the display watcher and reviewer. |
| AtomS3R and StickC | AtomS3R uses the BMM150's data registers and trim. The legacy fixture's raw-code convention has its own expectation. StickC and StickC Plus passed matched writes to the MPU6886 and guest vector readback. |
| UART REPL | AtomS3 and StickC Plus2 support `program_mode="uiflow-live"` on both the QEMU and esp32sim UART0 routes. Both retained guest state between two preview calls. |
| NanoC6 and Nesso N1 | The shared firmware oracle, paired cases and watcher requests passed. NanoC6 reports a serial-only display response and its saved reviewer job is partial on both runtimes. Nesso N1's display review passed. The UART HCI profiles `nanoc6-hci-ble` and `nesso-unified` select their QEMU diagnostic backends. |

### Remaining ordinary QEMU defaults

The native bootstrap pins the StackChan servo milestone
`7993285e7b82884b1d3f1bc75da2ff2962bc743f`. Headless qualification uses serial,
GPIO, LEDs, RMT and audio through the typed API as applicable to the board.
Watcher endpoints include serial, events, device state, QOM and Flash snapshots
and diffs, and the evidence ZIP.

| Device | Remaining qualification or runtime requirement |
| --- | --- |
| Atom EchoS3R | The native GPIO41 button fixture returned the guest press and release markers in both trials. Saved reviewer admission stops at `E_NO_SIM_PROFILE` before a runtime lease. |
| AtomS3 Lite | The button fixture exposes GPIO41 state. Its paired `Pressed` and `Released` serial assertions are still open, and saved reviewer admission returns `E_NO_SIM_PROFILE`. |
| AtomS3U | Both runtimes returned the same channel 0 RMT and GPIO41 button observations in two RGB fixture trials. Saved reviewer admission still returns `E_NO_SIM_PROFILE`. |
| AtomS3R-CAM | The legacy and native camera paths have paired capture results. The saved reviewer has no device profile (`E_NO_SIM_PROFILE`) for the CAM source. |
| AtomS3R-M12 | The legacy and native camera paths have paired capture results. The M12 saved reviewer has no device profile (`E_NO_SIM_PROFILE`). |
| Basic v2.7 | Boost and charger-voltage writes passed guest I²C readback. With no battery present, `BASIC27_IP5306_READ0` returned `0x08` on QEMU and `0x00` on esp32sim in both trials. |
| PaperColor | An explicit esp32sim lease with `network.profile="uiflow2-papercolor-unified"` returns HTTP 409 `not_supported_on_runtime`. |
| StackChan | The servo parser completes the eight-pose motion fixture. The full `stackchan-peripherals` case still has the guest magnetometer vector and AXP2101/INA226 power assertions to clear. |
| StickS3 | Paired speaker capture has passed. The managed fixture `sticks3-open-softap-provisioning` requires `runtime="qemu-wifi"`. |
| StopWatch | Stock v2.5.3 and v2.5.5 reproduce the home, settings and brightness transition. The pinned esp32sim runtime rejects `network.profile="review-sta"` with HTTP 409 `not_supported_on_runtime`. |
| Tab5 | Qualified firmware and panel pairs still select esp32sim. UserDemo Music Test frame review verified on both runtimes, and both stereo playback reviews returned `SIM_PARTIAL`. The UserDemo four-channel 48 kHz microphone fixture is accepted by esp-emu and returns HTTP 400 `invalid_audio_fixture` on esp32sim. |

Select `runtime_variant` using the values in `runtimes.esp32sim.variants`.
AtomS3 and AtomS3R offer `st7735s` and `gc9107`. Core2 selects the modeled PMIC
that M5Unified detects on the bus, `axp2101` by default or `axp192` for that
hardware revision. Tab5 accepts `gt911-ili9881c` and `st7123` and retains the
operator panel selection when omitted. Basic v2.7 accepts `flash-4mb` for a
matching merged artifact or reference. A bootloader or partition layout
requiring more Flash cannot use that variant. NanoC6 offers `enviii` for the
fixed ENV III fixture.

```json
{"device_id":"tab5","firmware_id":"<stored firmware ID>","runtime":"esp32sim"}
```

Check `GET /api/v1/devices/{device_id}` before allocating a session.
`runtimes` shows per-backend readiness. Tab5's
`runtimes.esp32sim.default_firmware_sha256s` lists normalized Flash digests
for the operator's panel configuration. The bootstrap provisions the
native executable, pinned ROMs, service control patch and optional Tab5 ESP-Hosted 2.0.13 C6
images. Follow the [deployment guide](deployment.md#部署-esp32sim-设备服务).

| API or behavior | esp32sim contract |
| --- | --- |
| Upload and compose | Use the existing artifact, merged/segmented firmware and reference routes. Creation checks bootloader and app chip IDs, partition bounds and declared PSRAM against the board. The runtime prepares an isolated Flash copy and applies supported preboot fixtures. |
| Runtime selection | The device and session return the selected runtime. `runtime_identity` binds the backend commit, executable SHA, ROM SHA, board and memory. Tab5 adds the P4 ROM revision and C6 ROM/image hashes. Absent or altered pinned assets return `503 backend_not_ready` on an explicit request. |
| Serial and readiness | Read the `console` channel by byte offset. A retained `usb-serial-jtag` channel appears when the guest emits USB data. A live program session reserves UART0 for the guest REPL. Use a serial marker or frame assertion for guest readiness. |
| Screenshots | `GET /sessions/{id}/frame.png?max_age_ms=0` reads a fresh panel frame at a guest scheduler boundary. Tab5 exposes 720 × 1280 raw panel coordinates. A running guest awaiting its first frame returns `404 frame_unavailable`. Use the default `orient=panel` to keep the panel coordinates. |
| Touch and keyboard | Use `touch` with panel-native `x/y` on boards that model touch. Actions include `tap`, `hold`, `down` and `up`. Both Cardputer models accept physical matrix keys with `kind="keyboard"` and G0 with `kind="button", control="boot"`. GPIO buttons use their board control identifier. Nesso N1 expander buttons A and B accept timed presses and explicit `down` and `up` edges. Compose key chords and touch paths with explicit edges. |
| Rotary input | Dial accepts `{"kind":"encoder","delta":3,"edge_period_ms":35}`. It schedules quadrature on board GPIO in guest time and rejects overlapping motion. StickT2 accepts a signed detent delta for its I2C encoder with no custom edge period. |
| Sensors and tag fixtures | Dial `rfid` takes an eight-digit hexadecimal `uid`. StackChan and PaperMono `nfc-tag` take an eight- or fourteen-digit `uid`. Send null to remove the tag. StickS3 `ir-nec` takes integer `address` and `command`. StackChan supports the same fixture with `stackchan-ir-rx`. PaperColor `sht40` and NanoC6's `enviii` take `temperature_c/humidity_pct`. StackChan `head-touch` takes `pad` 0–2 and `strength` 0–3. |
| Power and PLC | StickS3/StopWatch `battery` use `mv/charging` and `pm1-gpio` uses `channel/high`. PaperColor/PaperMono add optional `vbus_mv`. Basic v2.7 uses `bars/charging/full`. Core2 AXP2101 uses `mv/percent/charging` and AXP192 uses `mv/ma`. Nesso N1 uses `mv/ma/percent/vbus`. M5Stick, StickC, StickC Plus and StickC Plus SE accept battery `mv`. StamPLC `plc-input` uses `channel/high` and `plc-temperature` uses `temperature_c`. |
| Controller and peripheral injection | Use `kind="imu"` with `accel` in g and `gyro` in degrees/s, plus optional CoreS3 `mag` in µT. Use CoreS3 `battery` with `mv/percent/charging/vbus` and `als` with `ch0/ch1/proximity`. Tab5 `battery` uses `mv/ma/charging`. `adc` uses `gpio/volts` on S3. These are whole controller samples. |
| Tab5 USB and multi-touch | Send `{"kind":"usb-hid","action":"attach","device":"gamepad"}`, then `action="report"` with a 3-byte gamepad or 8-byte keyboard report. Send a neutral report to release and `action="detach"` to disconnect. For multi-touch use `kind="touch-contact"`, `contact_id` 0–4, panel `x/y`, and `action="down"` or `"up"`. |
| QOM and raw state | When `service_features` contains `state-snapshot`, use QOM read, list, snapshot and diff with modeled paths below `/machine/board` and `/machine/soc`. Existing QEMU property names have device-specific mappings. StamPLC retains its LM75 write and StackChan retains its yaw and pitch reads. Model-aware drag uses `touch-drag`. Double-click and Unit attachments use their advertised runtime. |
| Media | Attach a session-local SD image before boot. Modeled SPI slots include CoreS3, StackChan, both Cardputers, Basic v2.7, Core2, PaperDIY, PaperS3, PaperColor and StamPLC. Tab5 uses SDMMC. Stop with `purge=0` to export the card. `sd-media` enables eject/reinsert and write stamps. `spi-sd-read-stats` enables the Cardputer and Cardputer-ADV controller counters. Check `flash-snapshot` for live Flash export and final retained readback. |
| Audio and camera | Provision a mono 16 kHz PCM16 microphone WAV at creation. `speaker_capture=true` retains bounded PCM with a sample-rate receipt. The exact Tab5 UserDemo uses stereo with `tab5-stereo-capture` and the recording cursor. The four-channel Tab5 microphone fixture and ADV live audio staging use their legacy routes. CoreS3, StackChan, AtomS3R-CAM and AtomS3R-M12 accept a camera artifact before boot. Use P6 PPM or BMP for CoreS3/StackChan and a supported board-matched JPEG or uncompressed image for the AtomS3R cameras. |
| Network | Omit `network` for offline mode. `profile="esp32sim-sta"` supports a virtual AP with explicit `policy.isolation="trusted-host"` and native NAT for trusted firmware. When the runtime reports `net-restricted`, use `mode="restricted"` to keep traffic in the emulator's virtual network. NanoC6 and Nesso N1 also accept `esp32sim-softap` in restricted mode, with a virtual station that joins the guest AP. Namespaces, device identity provisioning, BLE and the legacy review network profiles require their advertised runtime. |
| Programming and reset | CoreS3 and Core2 support `uiflow-live` over UART0. Managed Preview, ADV live programming and official UIFlow2 cloud startup continue to use their existing QEMU lanes. Reset is a guest hardware-reset request for ordinary esp32sim sessions. |
| Dial encoder | `dial-encoder-state` exposes target and delivered detents and actual GPIO transitions. Submit a new rotation once the prior one finishes. |
| Evidence and stop | Request the ZIP before stopping. It contains the requested serial, frames, logs, input timeline and `runtime/identity.json`. Include `audio` and `network` for available captures. Add `qom`, `flash` or `telemetry` when their runtime features are available. Stop retains session history with `purge=0` and releases the lease. A modeled guest power-off ends the lease with `stop_reason="guest_poweroff"` and retains the final panel frame. Service restart restores history. |

An input receipt confirms the controller command was accepted. Check the guest
screen or protocol for application completion. Invalid input syntax returns
`400 invalid_input`, a rejected controller command returns
`409 runtime_input_rejected`, and a closed control stream returns
`503 runtime_control_unavailable`.

The browser workbench has its own WASM defaults. Cardputer K132, StickS3,
Core2, StackChan, StamPLC and both Atom Matrix models select esp32sim in the mixed export.
Use `engine=qemu-wasm` on an admitted board for the frozen alternative and
browser MicroPython programming. The Tab5 browser profile uses GT911/ILI9881C,
a boot-header-selected P4 ROM and the hash-checked C6 firmware ZIP.
See [Pages deployment](pages-deployment.md) and the [HTTP API](device-service-api.md#native-esp32sim-sessions).

Use [paired radio leases](device-service-api.md#paired-esp32sim-radios) for
Cardputer-ADV CAP LoRa/CC1101, PaperMono or Nesso LoRa, and NanoC6 Thread or
Zigbee. The service allocates two leases and returns a joint evidence ZIP.
The pinned LoRa and CC1101 models synchronize over loopback TCP in guest time.
The NanoC6 link advances two Cooja controller models and forwards frames on
the matching virtual channel.
See the [radio synchronization evidence](https://github.com/m5agent/agent-work-logs/tree/c2f333ff576220a0a22c8460297f772c00037be4/records/esp32sim/2026-11-27-radio-peer-synchronization)
and the [pinned Arduino docs defects](arduino-docs-defects-2026-11-27.md).
