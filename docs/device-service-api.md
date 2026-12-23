# Device Service API v1

Last reviewed: `2026-12-11`.

Device Service uses runtime contract `1.107.0`.

The service creates an on-demand virtual M5Stack device, initializes its isolated
virtual Flash with an exact firmware artifact once at session creation, and
exposes serial, frame, input and QOM operations through HTTP. Subsequent UIFlow2
live Run requests execute programs in that running device; they do not repeat
firmware initialization.

UIFlow2 live programming can use `program_mode="uiflow-live"` at session
creation on admitted esp32sim reference devices, including AtomS3 and StickC Plus2. Native UIFlow2 profiles use the board’s emulated UART0
or USB Serial/JTAG controller. The service initializes the guest REPL route once, then `POST /sessions/{id}/program` interrupts and executes each new complete
Python source checkpoint or complete file package inside that same guest, without reflashing
or resetting the VM. `GET /sessions/{id}/program` returns execution and immutable
source revision identities. Source is limited to 64 KiB UTF-8; submissions require
`expected_execution_id` (null initially). Cleanup is interrupt-only: native module,
timer, callback and thread state is not guaranteed to reset. See the
[Unit Agent API](unit-agent-api.md) for initialization and exact boundaries;
The Preview/Run coordinator below has bounded API and Web acceptance; SSE and
the AIFlow consumer remain future work. QEMU readers can explicitly
share demand-driven frame samples with `max_age_ms` and conditional GET; this
does not create a background stream or an AIFlow consumer integration.
The mode rejects direct firmware_id/source-pin parameters and incompatible
runtime/readiness settings. Existing caller-prepared firmware sessions can
still opt into `program_transport="uart-repl"` explicitly; this lower-level
option leaves the guest UART route to the caller. The Live sessions page offers
an explicit programming checkbox and a per-session editor with execution
identity checks. A late response never replaces the local source draft.


### Native esp32sim sessions

`POST /sessions` and `POST /previews` use esp32sim. Omit `runtime` or
set it to `"esp32sim"`. Explicit `qemu*`, `esp-emu` and `network` return
`409 retired_runtime` with `error.field="runtime"` before allocation. Unknown
runtime names return `400 unsupported_runtime`. A device without an esp32sim
model returns `409 unsupported_device`, and missing pinned assets for a
supported request return `503 backend_not_ready`.

Device detail and review capabilities expose esp32sim readiness and native
profiles only. `M5_SERVICE_LEGACY_REVIEW_CATALOG` has no effect on those
responses. Retained sessions and older server versions can contain the retired
runtime names. Legacy examples in this document describe those older versions.

| Request field | Current admission |
| --- | --- |
| `uiflow_startup` | [Pinned stock UIFlow2 cloud startup](#official-uiflow2-cloud-startup) |
| `network.profile` | Native station, supported SoftAP, `review-sta` and the [board-scoped fixtures](#native-sticks3-provisioning-and-papercolor-unified-profiles). Legacy selectors return a field-specific 409, including `nanoc6-hci-ble` and `nesso-unified`. |
| `ble` | Native link-layer sessions with the pinned BLE feature on NanoC6, CoreS3, StickS3 and StopWatch. Tab5 uses a pinned C6 sidecar. |
| `wifi_monitor_fixture` | 409. The independent `monitor-probe` QOM input applies to the pinned StickS3 image in an offline session. |
| `runtime_env` or `device_identity` | 409 for overrides or explicit identity selectors. |
| `nvs` | 409 for custom images except the exact saved StopWatch fixture on its pinned `review-sta` firmware. The service can generate its own UIFlow2 and review station overlays. |
| `storage.filesystem` | Requires isolated Flash and the pinned `flash-snapshot` feature on admitted devices. Tab5 returns 409. |

Tab5's `auto` board selects GT911/ILI9881C (0x14) or ST7123 (0x55) from the
first supported touch address the guest probes. A generic address scan can
select either controller according to probe order. Set `runtime_variant` to
`"gt911-ili9881c"` or `"st7123"` for a known revision. ST7121 is outside this
automatic selection. Tab5 returns a field-specific 409 for `audio_capture` and
`uiflow_startup`. See the [native installation](deployment.md#部署-esp32sim-设备服务).
`M5_ESP32SIM_RUNTIME_DIR` and `ESP32SIM_ROM_DIR` configure the runtime and ROM
directories. The default runtime directory is `.work/esp32sim-runtime`.

The loader checks boot and app chip IDs, Flash bounds, partitions and
declared PSRAM requirements. CoreS3 has 16 MiB Flash and 8 MiB PSRAM.
Cardputer-ADV has 8 MiB Flash and no PSRAM. Tab5 has 16 MiB Flash and
32 MiB PSRAM. SD media uses
a writable, session-local SPI or Tab5 SDMMC copy of `storage.sd_image_artifact_id`.
Stop the session before requesting storage export.

The device's `runtimes.esp32sim.service_features` and the session's
`runtime_identity.service_features` describe the controls present in the
pinned executable. With `flash-snapshot`, live Flash digest, binary readback,
snapshot and diff use Flash bytes exported at a guest scheduler boundary.
Stopping with `purge=0&retain_flash=1` requests a final export and checks it
against the modeled Flash size before retaining it. Check `flash_retained`
in the stop receipt. Export errors appear under `flash.retention_error`.

Include `"ble": {}` on native NanoC6 with `c6-ble-link-layer`, CoreS3, StickS3 or
StopWatch with `s3-ble-link-layer`, or Tab5 with `tab5-hosted-ble`. On Tab5, the
option selects the official M5Burner ESP-Hosted 2.12.6 image with BLE modem
sleep enabled and guest HCI over SDIO.
The service selects from the request, independently of any C6 image bundled
with the uploaded P4 firmware.
For 98TAB5 1.3.0, use `"ble": {"sidecar_version": "1.4.1"}`. The official
1.4.1 image starts the controller on the C6 before the P4's initial HCI Reset.
The 2.12.6 image starts it on request from the P4. Provision the
[pinned 2.12.6 image](deployment.md) to enable that option.
`sidecar_version` is Tab5-only. `GET /devices/{device_id}/capabilities` reports
default admission in `fixtures.ble.admission` and each Tab5 image in
`fixtures.ble.sidecar_versions`. Both the session's `runtime_identity.coprocessor`
and the evidence ZIP's `runtime/identity.json` report the selected version,
image SHA-256, and BLE image origin. Official 2.12.6 reports
`image_origin: m5stack-official` and `ble_modem_sleep: true`. For Tab5 the `hosted-hci` property at
`/machine/soc/ble` includes HCI Reset and LE Scan Enable statuses observed
on SDIO.
Set `"ble": {"active_scan": true}` to make the virtual central request scan
responses. BLE is off when the field is omitted. The isolated virtual peer
exchanges link-layer frames with the modeled radio.

Send `{"kind":"ble","action":"connect"}` to the session input endpoint.
On CoreS3, StickS3 and StopWatch, send `{"kind":"ble","action":"subscribe-hid"}` after
connection to find the HID service and subscribe to its input report. The BLE
events property reports the subscription and received notification bytes.
The optional `read-uuid` action takes `service` and `characteristic` 128-bit
UUIDs. With a C6 controller, `{"kind":"ble","action":"encrypt-test-bond"}` starts
Link Layer encryption with the public NanoC6 fixture bond after connection. Wait for
`[ble-encryption] started` before submitting `read-uuid` for an encrypted read.
Setting `"mismatch": true` selects a different LTK for a MIC-failure check.
`disconnect` sends a Link Layer termination command. `central-stop`
suspends peer transmission to exercise guest supervision timeout. Read the
recent air observations with
`GET /sessions/{session_id}/qom?path=/machine/soc/ble&property=events`.
The same node reports `dropped`, the cumulative count of older events omitted
from the ring. Input acknowledgement confirms command submission. Check the
air observations and the same guest's serial output for protocol completion.

With `state-snapshot`, the QOM read, list, snapshot and diff endpoints expose
the modeled state under `/machine/board` and `/machine/soc`. Each snapshot
uses one scheduler sample. The property names and subtrees reflect the
runtime's device model. The writable GPIO property is `input_drive`. Supply
a boolean to drive the pin or null to release it. `include=telemetry` adds
`runtime/controller-report.json` when the runtime reports `controller-report`.
With `camera-sequence`, AtomS3R-CAM and AtomS3R-M12 expose the boolean
`auto-increment` property at `/machine/m5-lcd-cam` and `/machine/board/camera`.
`grove-tmp105` supplies the legacy Grove test fixture on Atom Echo and Basic v2.7.
Core2 A/B/C button inputs drive the FT6336 strip below the visible panel.
With `touch-drag`, `kind=drag` schedules a contact, six moves and a release
on the guest clock. The acceptance receipt confirms queuing. Observe the
guest frame or controller to verify delivery.
With `dial-encoder-state`, Dial exposes queued detents, delivered detents and
GPIO edges in `GET /device-state`. Encoder inputs return the queued-controller
receipt and keep the dispatched command in the `command` field.
With `i2c-unit`, `runtime: esp32sim` accepts distinct-address I2C Units
on the board's Grove I2C route. Unit runtime profiles list native admission.
For Cardputer-ADV, pass `port_id: custom` for its PORT.CUSTOM Grove connector
(SDA G2, SCL G1). The EXT G8/G9 header shares the onboard devices' bus, so
`port_id: ext` returns `409 units_not_supported`. The validated Cardputer-ADV
cases cover Joystick2 (0x63), ENV III (0x44 and 0x70), ToF4M (0x29) and
CardKB v1.1 (0x5f) on PORT.CUSTOM. See the
[Cardputer-ADV Unit replay](../tests/units/cardputer_adv/README.md).
Runtimes with only `port-a-unit` accept a single fixture on Core2 or CoreS3.
With `i2c-pahub`, attach PaHub to `port-a` and set each child's `parent_id`
to the hub instance and `port_id` to `channel-0` through `channel-5`.
The same downstream address may appear on separate channels. An address
collision on one bus returns HTTP 409. Supply
fixture inputs in `initial` at creation. This lane exposes register readback
to the guest. Unsupported Unit kinds, Dual Kmeter variant attachments, and live fixture
input return HTTP 409. The Unit inventory reports attachment admission for
the current esp32sim session path.

With `sd-media`, set the boolean `sd-card-present` property at
`/machine/board/sd` to eject or reinsert prepared session media. Read the
`present` property at that path to observe the controller state. PaperDIY
also accepts the existing `/machine/et047tc1` property. The write-stamp
path returns a new attachment identity after a presence command.
`sd-initially-ejected` enables PaperDIY preboot ejection through
`storage.sd_initially_ejected`. The `spi-sd-read-stats` feature enables
the Cardputer and Cardputer-ADV SPI read-counter endpoint.

`GET /sessions/{id}/frame.png?max_age_ms=0` samples the panel at a guest
scheduler boundary. Input is sent to the same guest and acknowledged when
accepted. Timed releases happen in guest time. The input kinds are:

| Board | Inputs |
| --- | --- |
| CoreS3 | `touch` with panel coordinates and `tap`, `hold`, `down`, or `up`; `button` with `control="power"`; `battery` with integer `mv`, integer `percent`, boolean `charging` and optional boolean `vbus`; `als` with integer `ch0`, `ch1`, `proximity` |
| Cardputer and Cardputer-ADV | `button` with `control="boot"` or `"g0"`; `keyboard` with a physical key name including `fn`, `del`, `enter`, `space`; `chord` with two to four physical key names |
| Nesso N1 | `button` with `control="a"` or `"b"`; actions include `tap`, `click`, `hold`, `down`, and `up` |
| Tab5 | `touch` in raw 720 × 1280 panel space, `touch-contact` down/up with `contact_id` 0–4, `usb-hid` attach/report/detach, `usb-msc` attach/detach, and `battery` with integer `mv`, signed integer `ma` and boolean `charging` |
| Modeled IMU | `imu` with three-axis `accel` in g and `gyro` in degrees/s; optional `mag` in µT on CoreS3 and StackChan |
| Dial / StickT2 | `encoder` with signed `delta`; Dial optionally accepts `edge_period_ms` |
| Other board fixtures | See the [typed input table](esp32sim-migration.md) for tags, IR, sensors, power and PLC. |

Use `action="hold"` and `seconds` for timed button or keyboard holds. CoreS3 and Tab5
accept a P6 PPM or BMP camera fixture through `camera_image_artifact_id`.
On Tab5, the model uses the picture as the SC2356 sensor input. Guest firmware
releases CAM_RST over the internal I²C expander, starts the sensor through SCCB,
and arms P4 CSI and DW-GDMA. Tab5 supports Bayer RAW8 in ISP bypass and
ISP-processed RGB565 with frame-derived statistics. With sharpening bypassed,
AF uses post-gamma luma in windows up to 1024×1024. The stock M5TabOS Camera
uses the RGB565 path for live preview.
[Tab5 CSI validation](validation-ledger.md#2026-12-11-tab5-sc2356-csi) ·
[Tab5 ISP and stock Camera](validation-ledger.md#2026-12-11-tab5-isp-与-m5tabos-camera).

Each board accepts a 16 kHz mono signed 16-bit
`microphone_wav_artifact_id` at creation. When the pinned runtime advertises
`tab5-tdm-microphone`, Tab5 also accepts a 48 kHz, four-channel signed 16-bit
PCM WAV of up to 10 seconds. The channels follow the ES7210 TDM wire-slot order
and reach the guest through I2S RX DMA. `speaker_capture=true` retains
bounded s16le output through `GET /sessions/{id}/audio.pcm`. Admitted Tab5
firmware records stereo output from its configured I2S controller. Use `format=metrics` to read the captured
sample rate and signal metrics. The Tab5 Arduino examples exercise I2S0 and
UserDemo V0.4 exercises I2S1.
[Tab5 audio validation](validation-ledger.md#2026-12-11-tab5-原生音频sdmmc-与默认路由).

#### Tab5 board-state injection

On an esp32sim Tab5 session with `expanded-board-state`, send
`POST /sessions/{id}/qom` with `path`, `property` and a numeric `value`.
Writes require `input.write`.

| QOM path | Writable properties |
| --- | --- |
| `/machine/board/ina226` | `bus-voltage-mv` (integer mV), `current-ma` (signed integer mA) |
| `/machine/board/rtc` | `unix-time` (integer Unix seconds, external RX8130) |
| `/machine/board/imu` | `accel-x`, `accel-y`, `accel-z` in g and `gyro-x`, `gyro-y`, `gyro-z` in degrees/s |

Send one property per request. For example, a request body of
`{"path":"/machine/board/ina226","property":"bus-voltage-mv","value":7800}`
sets 7800 mV. `GET /sessions/{id}/device-state` exposes `ina226`, `rx8130`,
`bmi270` and both PI4IOE instances. Observe guest driver output after the
injection to confirm that the new value reached the guest.

`/machine/board/pi4ioe-43` and `/machine/board/pi4ioe-44` report direction,
output latch, high-impedance and input state. The guest writes output
registers over I²C. To drive the active-low IP2326 CHG_STAT input on 0x44 P6,
post a `battery` input with `mv`, `ma` and boolean `charging`. This also
updates the INA226 stimulus. The model implements digital charge status.
[Tab5 I²C validation](validation-ledger.md#2026-12-11-tab5-动态-i2c).

#### Native default Wi-Fi

When `GET /devices` advertises `native_network.default_station`, an esp32sim
session with omitted `network` starts an open virtual AP named `esp32sim`.
This covers the modeled ESP32, S3 and C6 radios, CoreMatrix with
`c61-wifi-sta`, and Tab5's ESP-Hosted C6 sidecar.
Set `network: null` to start offline. The Device Service workbench exposes the
same choice as **连接虚拟 Wi-Fi**. An absent capability indicates that this
default is unavailable for the selected runtime.

The AP supplies virtual DHCP, DNS and SNTP through the modeled guest controller.
Restricted mode denies all host egress. A runtime advertising
`net-allowlist-measured-flash` can grant cloud access when `network` is
omitted and the device's whole-image SHA-256 matches the
[official release registry](../platform/tools/uiflow-cloud-egress.json).
The service accepts exact release bytes and deterministic erased Flash
padding. Source composition and live programming verify the official base
hash and compare its executable regions with the prepared image.

The runtime checks the session's actual bootloader and partition-table
sectors and every application slot, including empty OTA slots. The OTA
selection sector is boot state rather than executable Flash: it only chooses
among those measured slots, so a bootloader's first-boot selection write (a
factory-less ESP-Hosted C6 with erased otadata does one on every fresh image)
does not withdraw the grant. An overlapping Flash program or erase in an
executable region immediately revokes the lease's grant and resets its TCP
flows. Future DNS and connections use the local-only network. On reset the
runtime re-measures the bound regions.
Revocation is final for a lease, even if the same bytes are written back.
Every chip that binds the watch reports each physical array write to it: the
SPI flash controller's program and erase commands, the launcher's image and
Flash writes, and a loader write through a mapped cache window. Writes
confined to the filesystem, including saving UIFlow2 programs, leave
the grant in place. Tab5 also measures the ESP-Hosted C6 executable regions
and uses the same revocation decision for both chips. Radio calibration data
and NVS remain writable.

Session snapshots, `GET /sessions/{id}/network` and the evidence ZIP
manifest's `session` object expose `cloud_egress`. `pending` covers launch
and DNS pinning.
`granted` requires a usable address/port and runtime confirmation.
`dns_resolver_indices` records the successful HTTPS resolver's 1-based position
for each pinned hostname. It appears only for successful HTTPS lookups and
contains no resolver URLs.
`revoked` reports `executable_flash_modified`. A `denied` decision
reports `unrecognized_image`, `runtime_unsupported`,
`no_cloud_endpoints`, or `dns_unavailable`. Explicit networking choices
report `disabled`. The operator opt-out reports `disabled` with
`operator_disabled`. `CONFIGURED` confirms AP configuration. Verify
connectivity using same-guest DHCP, DNS and socket evidence.

The [checked-in endpoints](../platform/tools/uiflow-cloud-egress.json) allow
`uiflow2.m5stack.com:1883/TCP` for MQTT pairing and program
commands. Images with the compiled `ws://uiflow2.m5stack.com/ws/realtime`
URI also receive `:80/TCP` for WebREPL. [UIFlow2 v2.5.5 WebREPL source](https://github.com/m5stack/uiflow-micropython/blob/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/m5stack/components/webrepl/webrepl.c#L27).
The MQTT download host
`m5stack-cloud-project.oss-cn-shenzhen.aliyuncs.com:443/TCP` requires
[explicit session consent](#uiflow-push-download).
SNI verifies the name in the initial TLS handshake. Alibaba documents
bucket routing by HTTP Host, which remains encrypted on the guest TLS stream.
An independent review observed OSS select a different bucket on the same
TLS connection. [Alibaba OSS routing documentation](https://www.alibabacloud.com/help/en/oss/user-guide/cdn-acceleration).
For a configured TLS SNI rule, the runtime checks the guest DNS answer
and exact ClientHello name within five seconds and 5840 bytes before
opening the upstream socket. It then forwards the original bytes.

The trusted launcher resolves base grants at launch and the download host on
explicit enable. It supplies only public routed IPv4 pins with protocol, port
and any TLS SNI requirement.
For each name, the launcher tries resolvers in order and divides the remaining
five-second budget among the remaining resolvers. The budget
covers resolver hostname lookup, connect, TLS, response, and address checks.
The first complete, usable answer wins. An unreachable resolver or an unusable
answer moves the lookup to the next resolver. An HTTPS response supplies
addresses only from the terminal owner of the queried name's unambiguous CNAME
chain. The runtime retains the session's DNS results,
including failures. A configured name with no usable answer gets NXDOMAIN and
no socket grant when its DNS entry fits within the runtime budget. The
launcher budgets resolved tuples and unresolved names together within
32 entries. Direct rules are allocated before TLS SNI rules. Entries
reduced or omitted for capacity appear in `policy.grant_omissions` with
`grant_budget_truncated` or `grant_budget_exhausted`. Other names still
receive simulated DNS. SNTP stays local. The runtime opens no inbound
listeners, reserves two of eight TCP flow slots for direct grants, and
denies other public destinations, unlisted ports,
guest access to external resolvers, IPv6, host loopback, LAN and metadata ranges.

Official UIFlow2 images can run user Python, which can use the same grants.
The vendor can send data on those guest-initiated connections. The stock
policy denies `uiflow2.m5stack.com` TCP 443 and 8883 and grants no EZData
endpoints. Host routing and the configured resolvers are trusted. The TLS SNI
rule checks the name presented in the initial handshake. HTTP authority and
requests inside the encrypted stream are beyond its visibility. The mode
uses a session MAC and suppresses automatic payload capture. Operators can set
`M5_ESP32SIM_UIFLOW_CLOUD=0` to keep the default AP restricted. By default, the
launcher sends only configured vendor names to the HTTPS JSON resolvers. In the
checked-in policy the order is `https://dns.google/resolve`,
`https://cloudflare-dns.com/dns-query`, then `https://dns.alidns.com/resolve`.
Requests use `Accept: application/dns-json`. Operators can set
`M5_ESP32SIM_UIFLOW_DNS_HTTPS` to a comma-separated list of HTTPS URLs or to
a single URL. Surrounding whitespace and empty entries in the list are ignored.
Set the variable to an empty string to use the host resolver. Operators can
also point `M5_ESP32SIM_UIFLOW_CLOUD_POLICY` at another copy of the registry:
that file alone decides which images are official, so a deployment that
overrides it must carry the release digests it trusts. That registry accepts
an ordered `resolver_https` array or a legacy single URL. Linux uses `ip` from
iproute2 to check that resolved addresses are reachable through a gateway.

Restricted and allowlisted native STA sessions with the `tcp-egress-audit`
runtime feature expose `tcp_egress` events through `GET /sessions/{id}/events`.
Each sample includes the host receipt time, the radio's guest-relative
`guest_us` at the policy decision, the destination IPv4 address and port,
and a decision and reason. An allowed decision records policy admission
before a host connection or response. TLS hostname admission is decided
after the ClientHello with `reason: allowlisted_sni` and `sni: matched`;
failed checks record an `sni_*` reason. TCP SYNs refused to preserve
direct-grant slots report `sni_capacity`. `dns_names` lists up to four
recent A-record associations. Several names can share one address, including
the simulated DNS address used for unlisted names. An IP literal can have
no associated name. Tuple checks can record SYN retransmissions as separate
observations. The TLS hostname check records one outcome for a pending flow
when it admits or refuses the handshake.

The first 32 allowed and first 32 denied decisions retain detail per session.
`tcp_egress_summary` gives cumulative observed and omitted counts per decision.
Updates after the sample budget are coalesced to at most one per second.
When the pinned runtime supports `tcp-egress-flush`, an authorized evidence
export and normal stop request an ordered flush before taking their snapshots.
The service waits up to one second for the runtime's reply. If the read fails,
evidence generation returns the control error. Stop continues teardown and
retains a `tcp_egress_flush_failed` reason if the runtime never acknowledges,
including if the control socket already closed. The final summary then carries
`complete: false` and the reason. Any retained counts are the last available
observation. If no counts reached the service, the summary omits them.
Events require `serial.read` and appear in the session evidence manifest.
Request `include=manifest,network` to also get `network/tcp-egress.json`.

These records contain connection metadata only. They contain no URL paths,
headers, packet bodies or payload capture.

To extend `official_images`, start from the board's official M5Burner
release, the pinned [firmware archive metadata](https://github.com/m5agent/m5stack-firmware-archive/tree/9803a2ebb182082470cf9bc8485822e93bfd5a8e/devices),
or an existing service pin in `CLOUD_REFERENCE_SHA256`. Verify the original
binary SHA-256 against its recorded identity where available. Add the original
digest and the deterministic stored Flash digest under the exact Device Service
device ID, with the source metadata path. Obtain the latter by appending
`0xff` through the declared Flash size. Include both service intake and native
Flash sizes when they differ and can hold the image. Verify the device's stock
and composed paths before enabling a release. Keep firmware bytes outside Git.

For recognized UIFlow2 application bytes with a recognized blank factory
NVS layout, the service adds the virtual SSID and password only to the
session-owned Flash copy. Cached and uploaded firmware bytes stay immutable.
Stock UIFlow2 reads the saved settings using its own boot flow. The service's
generated `boot.py` for source composition and native live programming reads the
same NVS and starts the guest station. Two exact stock v2.5.5 images for
Atom Echo and AtomU use the firmware's network-only boot option because their
normal menu requires a missing M5Things module. Caller-supplied boot code controls its
own startup. Existing configured, encrypted and unrecognized NVS is preserved
and can require guest-side Wi-Fi setup.

For an alternate virtual SSID and optional WPA2 password, send
`network={"profile":"esp32sim-sta","mode":"restricted","ssid":"example","psk":"example-pass"}`.
The same values are used for the AP and eligible UIFlow2 session settings.
If stock UIFlow2 tries a saved SSID that the virtual AP does not advertise,
the guest cannot associate or obtain a DHCP lease. This also applies to
CoreMatrix. Keep the saved settings by configuring a virtual AP with the
matching SSID and password, or start a new session from the unmodified stock
image with blank factory Wi-Fi settings to use the default AP.
Restricted mode accepts no host policy. Explicit NAT still requires
`network={"profile":"esp32sim-sta","policy":{"isolation":"trusted-host"}}`.
Use trusted firmware for that existing opt-in mode. Namespace and legacy
network fixtures require their advertised runtimes.

Core P4X uses the optional A172 module when the session specifies
`runtime_variant="a172"`. The variant requires the separately pinned
[C6 assets](deployment.md#部署-esp32sim-设备服务) and defaults to restricted STA.
Omitting the variant leaves the module absent and rejects Wi-Fi requests.
With the module attached, `network: null` leaves the SDIO device attached
and disables the virtual access point.

TimerCamera defaults to restricted STA. M5Stick and StickT2 start with Wi-Fi
off when the request omits `network`.

NanoC6 and Nesso N1 also accept `network={"profile":"esp32sim-softap",
"mode":"restricted","ssid":"guest-ap","psk":"example-pass"}` on the
same pinned runtimes. The emulator station joins the guest's access point.
The guest provides its own DHCP service and the Device Service retains the
virtual station's Ethernet PCAP.

On TimerCamera, `esp32sim-softap` in restricted mode starts a virtual station
that joins the guest AP and requests one JPEG from `/capture`. Supply the
guest AP SSID and PSK in `network`, and optionally provide a JPEG through
`camera_image_artifact_id`. The network evidence includes DHCP, ARP, HTTP,
and the returned JPEG SHA-256 when capture succeeds.

CoreS3 `program_mode="uiflow-live"` uses the existing UART0 bootstrap and
same-guest source/package routes. The runtime sends and receives bytes through
the guest UART model. Managed Preview and official cloud startup also use
esp32sim. Binary `main.mpy` admission requires a session-local guest loader proof.

An esp32sim CoreS3 session with the `module-llm` capability accepts
`kind="module-llm"` inputs. Use `action="attach"` to connect the virtual
module to UART2 and `action="detach"` to remove it. After the guest sets up
the voice assistant, send `action="utterance"` with `asr` and `llm` strings
for deterministic callback data. The fixture JSON is limited to 512 bytes.
This models the StackFlow serial exchange and uses caller-provided text.

For the CoreS3 MBUS Dual Kmeter model, create a session with
`runtime="esp32sim"` and `runtime_variant="dual-kmeter"`. This attaches
the modeled I²C device at address `0x11`. Send `POST /sessions/{id}/qom`
with path `/machine/board/dual-kmeter`, property `temperature-centi-c` and an
integer from `-20000` to `135000`. The same node reports the fixture and
the modeled transaction and read-byte counters through `qom-snapshot`.

The Cardputer-ADV GPIO44 readback is available on supporting runtimes at
`/machine/board/ir-envelope` through `qom-snapshot`. It retains the latest
192 LEDC envelope transitions with virtual timestamps, carrier frequency and
normalized duty. Up to four completed single-block RMT transmissions include
the virtual timestamps, symbol data and controller settings.

Tab5 live programming selects esp32sim and bootstraps the UART0 REPL with
MicroPython’s `os.dupterm`. The service uses the existing USB Serial/JTAG
REPL on ESP32-C6 and ESP32-C61. ESP32-S3 profiles can also configure UART0
with `os.dupterm`.
The API uses `program_transport="uart-repl"` for both console types.
CoreMatrix verifies live source execution at bootstrap and exposes `main.py`.
Use `base_firmware_id` and `expected_base_sha256` to pin an uploaded UIFlow2
base. The one-time filesystem bootstrap preserves the application partition.
`POST /firmware/{firmware_id}/pin` holds a cache entry for a bounded sweep
across stop/create gaps; `DELETE /firmware/{firmware_id}/pin` releases it. A
pin suppresses cache eviction only and never executes firmware.

Fetch the evidence ZIP before stopping with `purge=0`. It records serial,
fresh framebuffer, the input timeline and `runtime/identity.json`, including
the source commit, binary and ROM SHA-256, and board name. Request `audio` and
`network` in `include` to collect the corresponding captures when enabled.
The service owns one private control socket per guest; closing that socket on
service exit revokes the guest. Restart restores history without reattaching
to an esp32sim process.

When the board model reports a guest power-off, the lease ends in `stopped`
with `stop_reason="guest_poweroff"`. The evidence keeps the terminal panel
frame and serial output.

#### UIFlow push download

`POST /api/v1/sessions/{session_id}/uiflow-push-download` accepts
`{"enabled": true}` or `{"enabled": false}` with the Bearer token used to
create the session and the `input.write` permission. It requires a running
esp32sim session with an active, measured official UIFlow2 cloud grant and
support for the live command. Every new session starts with the download grant
off. The response contains `session_id` and `uiflow_push_download`. The
owner’s session detail and collection GETs include the switch state while the
control is available.

Enabling pins only the registered host within the remaining 32-entry budget.
Broker grants keep their allocated entries. Disabling removes the download host
from pinned DNS and closes its existing TCP connections. Simulated A answers have a
60-second TTL. The owner accepts that OSS can route to other public
regional buckets based on encrypted HTTP Host while this grant is enabled.

Consent survives a guest reboot. The restarted guest must look up the hostname
again before the pinned destination admits TLS. The runtime fences changes by
boot generation and reports the retained state in a timestamped
`uiflow_push_download_reboot` audit event. Writing measured executable Flash
revokes the grant, including after a reboot. Stopping the session ends consent.

A different valid control Bearer receives 404. A session administrator receives
403 on this owner-only operation. Ineligible sessions and exhausted
grant budgets receive 409. If enabling cannot resolve a usable IPv4 address the
API returns 503 and leaves the grant off. Each acknowledged change produces a
timestamped `uiflow_push_download_changed` session event that is also included in
`network/tcp-egress.json` when that audit is requested.
The service rejects request bodies over 512 bytes with 413 and invalid runtime
acknowledgements with 502.

The read-only session field `uiflow_push_download_blocked` appears when an
admitted native session has a retained port 443 policy denial whose most recent
DNS association is the download hostname and consent is off. The field requires
`serial.read` and drives the Workbench's inline hint and enable button.

#### Guest CPU progress

`GET /api/v1/sessions/{id}` returns a fresh `guest_progress` object for
running esp32sim sessions with the `guest-progress` runtime feature and
`serial.read` permission. A live `GET /api/v1/sessions/{id}/device-state`
response can also include it on boards with device-state support. The
runtime ACL groups guest progress with serial diagnostics under `serial.read`.

```json
{
  "guest_progress": {
    "schema_version": 1,
    "source": "runtime",
    "kind": "retired_instructions",
    "value": 123000,
    "cores": [{"id": 0, "retired": 100000}, {"id": 1, "retired": 23000}],
    "virtual_time_ns": 8000000,
    "reset_count": 0,
    "last_reset_reason": null
  },
  "reset_count": 0,
  "reset_reason": null
}
```

`value` sums cumulative per-core instruction retirement since runtime
launch. A held core or a core waiting for an interrupt can stay flat.
Idle skipping, trap entry, trapping instructions, synthetic function hooks
and peripheral work contribute zero. A wait instruction itself retires once. ROM and idle-task instructions
count when they retire, so compare successive samples from the same
running session to establish CPU execution. Application readiness and
forward progress in any particular task require additional evidence.

`virtual_time_ns` is the scheduler clock and can advance while the cores
sleep. `reset_count` counts completed whole-chip reboots after initial
launch. `last_reset_reason` is the chip-specific numeric cause from the SoC
reset model, or null until the first reboot. The top-level reset fields
mirror those in the authoritative `guest_progress` sample. Retired counts continue across guest resets.

The fields are optional and omitted for stopped or persisted state,
restricted observations, older runtimes, and failed runtime samples.
QEMU and other backends currently omit them. See the
[QEMU fallback boundary](qemu-backend-freeze.md#guest-cpu-progress).

#### Board device state

A runtime advertising `board-device-state` returns registered board
components through `GET /sessions/{id}/device-state`. The response uses
the component, path and property names used by QEMU. The values come from
one esp32sim scheduler sample. An unavailable property appears under
`errors`. A stopped lease can return its retained sample with
`source: "persisted"`. StackChan also returns its existing servo observations.

Use `POST /sessions/{id}/qom` with `path`, `property` and `value` to change
a supported fixture. The runtime applies it to the emulated peripheral.
Use the guest's subsequent I²C, GPIO or other bus response to verify that
the firmware consumed the input.

When a request omits `runtime` and `runtime_variant`, NanoC6
`network.profile=nanoc6-hci-ble` selects `qemu-ble`, and Nesso N1
`network.profile=nesso-unified` selects `qemu-unified`. These profiles
use their HCI UART diagnostic firmware and existing admission checks.
An ordinary or restricted STA session on esp32sim uses its own
`esp32sim-sta` profile.

#### Paired esp32sim radios

`POST /api/v1/radio-pairs` creates two esp32sim leases on the same virtual
radio link. Upload and register each board-matched firmware first. The
request order sets the member order in the response and in the evidence ZIP.

```json
{"mode":"papermono-lora","firmware_ids":["<sender firmware ID>","<receiver firmware ID>"],"ttl_seconds":120}
```

The mode selects the board and radio. The device row advertises its modes in
`runtimes.esp32sim.radio_pair_modes`.

| Modes | Board and link |
| --- | --- |
| `cap-lora1262`, `cap-lora868`, `cap-cc1101` | Cardputer-ADV and the selected CAP on the fork's guest-time TCP link |
| `papermono-lora`, `nesso-lora` | PaperMono or Nesso N1 using the built-in SX1262 on the guest-time TCP link |
| `nanoc6-thread`, `nanoc6-zigbee` | Two NanoC6 controllers on the same virtual 802.15.4 channel via Cooja |

The request consumes two normal lease slots on one Device Service worker.
The `202` response contains `pair_id`, `mode`, `session_ids` and `sessions`.
Poll `GET /api/v1/radio-pairs/{pair_id}` and use the normal session input,
serial and framebuffer routes on each member. Application delivery requires
a receiver-side marker or frame assertion.

Download `GET /api/v1/radio-pairs/{pair_id}/evidence` before stopping. The
ZIP contains `pair.json` and the two member evidence ZIPs. Cooja pairs add a
bounded controller timing trace when both leases allow serial reads.
`DELETE /api/v1/radio-pairs/{pair_id}` stops both leases and keeps their history.
The link runs in one service process. After a restart, retained members are
available through the same pair routes.

### Official UIFlow2 cloud startup

Read `GET /devices/{device_id}` first. When the pinned esp32sim runtime, a
recognized stock UIFlow2 reference and the operator's cloud egress setting
admit this mode, the device reports:

```json
{"uiflow_startup":{"modes":["cloud"],"reference_sha256":"<64 lowercase hex characters>","runtime":"esp32sim"}}
```

Use that SHA in the session request.

```json
{
  "device_id": "cores3",
  "uiflow_startup": {"mode": "cloud", "reference_sha256": "<advertised SHA256>"},
  "ttl_seconds": 600,
  "idempotency_key": "caller-stable-cloud-startup-key"
}
```

The service verifies the pinned reference and initializes a session-only NVS
overlay with the stock startup fields, typed `boot_option=1`, and the open
virtual AP `myssid`. Application and filesystem bytes remain those of the
stock BIN. `uiflow_startup.reference_sha256` pins the source bytes and
`firmware_sha256` identifies the image after end padding with `0xff`.
`firmware_provenance` records both digests and sizes. The NVS receipt records
the separately measured effective Flash. Idempotency binds the caller body.

Omit `network` for this mode. The runtime uses the existing
[measured Flash cloud allowlist](#native-default-wi-fi) and its per-session
identity. Explicit host policy, custom AP settings, HTTP fixtures or
`capture_pcap: true` return a 409 naming the offending field. Firmware,
source, program and caller NVS options conflict with stock startup. A missing
or unrecognized reference or disabled cloud mode reports empty `modes` and
rejects the request with 409. A caller SHA mismatch returns
`409 uiflow_startup_reference_mismatch`.

Use `GET /sessions/{id}/network` to observe `cloud_egress`, and the guest's
serial and framebuffer to verify its actual startup. Packet-based
`uiflow_cloud_status` from retained legacy QEMU sessions can report pairing
and WebREPL observations. New esp32sim cloud sessions report that packet
observation as unavailable. Treat a running guest, an egress grant, pairing
and account binding as separate observations. CoreS3 v2.5.5 displayed its
six-digit Access Code while the WebREPL socket was repeatedly closed. Use the
frame to verify the code. ESP-IDF can report `ESP_ERR_ESP_TLS_TCP_CLOSED_FIN`
when the plaintext WebSocket receives TCP FIN. Keep access codes and persistent
identifiers out of public evidence.
[Same-session validation](validation-ledger.md#2026-12-11-cores3-uiflow2-access-code).

### Runtime ACL and execution policy

API 1.51 adds an optional operator-owned runtime ACL. It is loaded only from
`--runtime-acl-file` / `M5_SERVICE_RUNTIME_ACL_FILE`; firmware metadata cannot
grant itself permissions. Without a configured file, the service reports
`NOT_CONFIGURED` and retains the historical local-control compatibility mode.
When a file is configured, undeclared devices and operations fail closed with
HTTP `403 runtime_acl_denied`.

The file is strict UTF-8 JSON, at most 64 KiB, and must be a regular file
rather than a symlink. Unknown fields, operations, entrypoints, paths and
devices are rejected before the listener starts. Device-specific rules
override the optional `"*"` fallback. The supported operations are:

- `serial.read`
- `serial.write`
- `audio.read`
- `audio.inject`
- `input.write`
- `guest.reset`
- `network.softap.probe`
- `network.sta.time.probe`
- `program.read`
- `program.execute`
- `program.interrupt`
- `filesystem.write`
- `flash.read`
- `storage.read`

`program.execute` additionally requires an explicit `main.py`/`main.mpy`
entrypoint allowlist. Package execution requires `filesystem.write`; every
canonical guest path is checked before package publication, with deny rules
evaluated first. Exact paths are allowed directly, while a trailing `/`
grants a directory prefix. The service records denied operations as events and
exposes the semantic policy SHA256 and effective rights in every Session
snapshot and capacity response.

`SIGHUP` reuses the existing bounded request drain to reload the ACL together
with token/TLS configuration. The new policy and known-device references are
fully validated before publication; a malformed or unavailable file leaves the
previous policy active and logs a reload failure.

Example:

```json
{
  "schema_version": 1,
  "devices": {
    "*": {
      "allow": ["serial.read", "program.read"]
    },
    "sticks3": {
      "allow": [
        "serial.read",
        "input.write",
        "program.read",
        "program.execute",
        "filesystem.write",
        "flash.read"
      ],
      "execution_entrypoints": ["main.py"],
      "filesystem_write_allow": ["main.py", "lib/"],
      "filesystem_write_deny": ["lib/private/"]
    }
  }
}
```

This is a management-plane runtime policy for guest-facing operations owned by
the service. It does not sandbox arbitrary native firmware once that firmware
is running, and it does not turn QEMU into an untrusted-code VM. Firmware-
authored file ACLs remain a separate guest/system property.

### Verified main.mpy entrypoints

API 1.46 adds conditional binary execution to the same-guest path. Session
`program_mode=uiflow-live` and Preview creation accept an optional
`base_firmware_id` + `expected_base_sha256` pair. The base must pass the existing
manifest, actual-byte, partition, security/capability and PSRAM checks; the SHA
pins normalized stored Flash bytes. Ordinary sessions still omit firmware_id
and uiflow_source_sha256 in this mode. Default creation uses the cached reference.

An uploaded explicit base is still a bounded cache object. When no live session
references it, storage-pressure eviction may remove it after the cache use
grace. A successful UIFlow composition with the pair refreshes the base's
cache-use time, so a normal close/open reuses it; after a longer gap or an
eviction a client must re-import the same bytes and retry. A missing base is a
404 `unknown_firmware`; a base that exists but fails its manifest or content
check is a 409 naming that error. Cache pins are exempt from the
`max_cache_bytes` eviction cap, so pin only the bases an operator needs.

After the service's inert UART bootstrap, while the Session is still booting,
a fixed official-compiler bytecode canary executes through the actual importer.
It proves if-main, real file, main/__main__/import module identity and restoration
of the REPL owner/cache/cwd/path. The probe uses no M5 or Unit APIs, consumes no
Program execution/package quota, and removes its exact fixture. Unexpected
protocol/FS failure or unconfirmed restoration fails startup. Cleanly unsupported
semantics leave main.py available. Manually prepared UART sessions are not
interrupted for automatic probing.

`GET /sessions/{id}` and `/program` return `program_capabilities`, with status
verified/unsupported/unknown, mpy_entrypoint, fixed canary provenance and identity
(session/device/firmware/runtime/PID/process start token/worker generation).
Only current verified proof grants main.mpy. Reset, restore/reattach and owner
restoration failure revoke or discard the old proof. Historical evidence stays
in program-capabilities.json/events/ZIP; it does not re-enable live execution.
Preview exposes independent runtime_capabilities and derives capabilities.main_mpy
from its actual Session. Immutable create configuration never grants capability.
Preparing/unknown submissions return 409 before Run allocation or cancellation.

A complete binary package uses the same storage/deployment transaction, actual
guest hashes and managed dependency cleanup. The importer runs
`__import__('main', None, None, False, 0)` without rewriting caller bytecode.
Binary LOAD means **import request dispatched**, not application body entry;
state running therefore leaves application_started/application_ready null.
Finite return proves completion. DONE/ERROR are emitted only after owner/cache/
cwd/path restoration; RESTORE_ERROR leaves ownership unknown and revokes the
capability. Application output, QOM and frame are separate functional evidence.
After a confirmed raw prompt, LOAD without DONE/ERROR also leaves ownership
unconfirmed and revokes MPY admission; a prompt alone proves interruption only.
Ctrl-C still has the interrupt-only native/IRQ/thread boundary.

The managed Web consumer loads main.mpy as a read-only original checkpoint and
runs the same revision. “New main.py” forks a separate source draft, removes the
root main.mpy and preserves dependencies/resources; it neither writes nor runs
until the user submits. Old checkpoints remain immutable. Current virtual-device
acceptance is recorded separately; this API description alone grants no PASS.

### Same-guest complete files

`POST /sessions/{id}/program` accepts either the existing `source` string or a
`files` object. `files` is a complete snapshot, with `main.py` or a session-admitted `main.mpy` as its script
entrypoint; each path maps to `{encoding: "utf8"|"base64", data: string}`. Both
forms use `expected_execution_id`, the same console owner and the same guest.
`GET /devices` advertises `program_source_kinds` for admitted devices.
Its `program_features` also declares admitted runtimes, `main.py` entrypoint,
bytecode-only `.mpy` dependencies and unsupported native emitters. These
are cached-reference defaults; current `Session.program_capabilities` can
add a verified binary entrypoint. Source uses
`fresh-exec-globals` namespace and interrupt-only cleanup. Unadmitted devices
return an empty object. `__name__` starts as `__main__` for script execution;
the application dictionary does not replace the REPL module in
`sys.modules['__main__']`. Ordinary `.mpy` import is not a script entrypoint:
the current firmware preserves its module name, so an if-main guard will not run.

Package limits are 1 MiB decoded content, 64 files and 256 KiB per file. Paths
are canonical relative UTF-8 POSIX paths, at most 192 bytes/eight components;
absolute paths, traversal, backslashes, aliases/casefold collisions, file/parent
collisions and any `boot.py` are rejected. `/program` and `POST /program-revisions` admit 2 MiB JSON
bodies for base64 overhead; other endpoints retain their existing limits.
The legacy source limit/default timeout remain 64 KiB/10 seconds. Package
timeout defaults to 120 seconds and covers both deployment and start
acknowledgement, not application lifetime.

Public checkpoints use `POST /program-revisions`, with exactly the required
`source_kind="uiflow2-package"`, an explicit root `entrypoint`, and complete `files`.
Storage accepts `main.py` or `main.mpy`; the chosen file must exist. Binary
entrypoint storage preserves the original bytes and rejects a root `main.py`
or `main/` directory that would shadow `main.mpy`. Storage does not install a
loader. Unsupported, booting or unknown sessions retain
`mpy_entrypoint=false` / `main_mpy=false`, and reject that entrypoint
with 409 `program_mpy_entrypoint_unsupported` before allocating an execution,
admitting a Run or cancelling the previous program. Unsupported inline Run
requests also fail before consuming a package slot. Existing Python package
identities and stored records remain compatible.
The response is `{revision, limits}`; duplicate content returns 201 with the
same ID and original `created_at`. `GET /program-revisions/{revision_id}`
returns verified metadata and limits. Stored does not mean compiled or run.
`GET /program-revisions/{revision_id}/files` adds the complete immutable `files`
mapping alongside the same `revision` and `limits`. Every file uses canonical
base64, including binary resources and MPY dependencies. It verifies all stored
paths, sizes, hashes and the content ID before returning, without creating an
execution or interrupting a guest. Existing metadata-only GET remains unchanged.
Clients editing `main.py` must preserve the remaining files and submit a complete
new snapshot; a missing file means deletion. The response remains bounded by the
decoded package limits and the 2 MiB JSON envelope.
Old `uiflow2-python` store IDs are not accepted as complete package references.

`POST /program-revisions/gc` releases immutable source revisions created by
`/sessions/{id}/program` source submissions. A revision named by any retained
program record is kept, including stopped history retained up to the history
TTL, so evidence export remains complete. Live session states are
`provisioning`, `flashing`, `booting`, `running` and `stopping`; those states do
not add ownership beyond the retained record rule. Revisions newer than 60
seconds are also kept to avoid racing an in-flight create. Complete package
checkpoints use the independent package store and are not removed. A non-empty
request body returns 400 `invalid_program_revision_gc`. The sweep calls this
endpoint when the source store reports `program_revision_quota_exceeded`.

A third `/sessions/{id}/program` request form accepts only `revision_id`,
`expected_execution_id` and optional `timeout_seconds` (1–120, default 120).
It verifies and uses the existing package without recreating the revision.
Do not include `source`, `files`, `entrypoint` or `source_kind` in this form.
Stale expected execution returns 409 before interrupt; unknown package returns
404 and corrupt stored bytes fail closed. Structural MPY checks on public
save/reference reject known invalid/native containers before execution
allocation. Guest version/small-int compatibility still needs the actual
transfer and can fail after the old program has been interrupted.

`limits.max_revisions` is the independent package store capacity, normally 256;
configure it with `--max-program-packages` or `M5_SERVICE_MAX_PROGRAM_PACKAGES`
(integer 1–4096). It is separate from the source-revision capacity. Lowering a
configured limit does not delete existing packages: reads and identical saves
still work, while new saves above the limit return `429 program_package_quota_exceeded`.
This count setting is not automatic garbage collection or reference reclamation;
`gc_enabled=false` explicitly retains the current lifecycle gap. It does not
inherit a larger configured Python-source capacity. No Preview/Run resource,
latest-wins queue, per-Run cancellation or tenant ownership is established by
these checkpoint routes. Existing service authorization remains in effect.

### Stable Preview and asynchronous Runs

The Live sessions consumer has separate CoreS3 PIR/Relay Web acceptance under
UNIT-HOST-34: [exact scope and evidence](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-preview-web-consumer/README.md).
Enable live programming and the optional persistent-preview checkbox with a
control Token. It loads complete checkpoints, preserves MPY/resources while
editing main.py, coordinates Run/cancel/renew/close and uses Run-bound frames.
Reset remains disabled. Creation retries keep their original idempotency key
and body, including recovery after reload. An external package update requires
explicit load/merge; polling never overwrites local drafts. Other targets and
the AIFlow consumer do not inherit this Web result.

Validation on `2026-10-27`: frozen host regression and independent contract review
passed. CoreS3 PIR/Relay have bounded same-VM/pending replacement/active-cancel
evidence in the [acceptance record](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-preview-run-control/README.md).
A separate CoreS3 PIR sample verifies cancellation after confirmed per-file
writing progress and before package publication/START, followed by same-VM
recovery. Other targets, individual byte/chunk boundaries and restart recovery
do not inherit those results.
The existing synchronous `/sessions/{id}/program` remains available for unmanaged
sessions. Preview uses a visible managed UIFlow QEMU session on CoreS3, AtomS3R,
StickS3, StopWatch or Cardputer-ADV, initialized once. Subsequent Runs reference complete public
checkpoints and use the same UART REPL/VM rather than reflashing firmware.

When a current or rotation control token is configured, every Preview route
requires a verified Bearer token, including requests from the local machine.
Without configured tokens, Preview is available only when the listener and peer
are both loopback and the request has one strict loopback Host matching the
listener port. Browser requests must be same-origin: Origin, when present, must
match the actual HTTP(S) scheme and Host; cross-site, same-site, null or duplicate
context is rejected. A safe direct browser navigation or a local CLI without
Origin/Fetch Metadata is allowed under the same socket and Host constraints.
Wildcard/LAN listeners and other ineligible tokenless contexts retain
`503 preview_auth_unavailable`. Forwarded headers and DNS names other than exact
localhost are not used to establish locality. These checks apply to Preview;
they do not add a global policy to the legacy local-control APIs.

The browser distinctions follow the [Fetch Origin algorithm](https://fetch.spec.whatwg.org/#append-a-request-origin-header)
and [Fetch Metadata request context](https://w3c.github.io/webappsec-fetch-metadata/#sec-fetch-site-header).
Both accepted local requests and verified active/rotation tokens share the
Preview ledger principal `local-control`. A body cannot declare owner and the
Preview/Run ledger itself has no tenant isolation. The managed session allocated
for a Preview is separate: it records the control Bearer that created the
Preview as its session owner (tokenless local control creates an ownerless
session). Ordinary `/sessions` reads, lists, evidence and lifecycle checks apply
the same ownership rules to it as to any other session: the creating Bearer and
the session administrator can access it, while an unrelated valid control Bearer
gets `404 unknown_session` and does not see it in `GET /sessions`.
`POST /previews` accepts `device_id`, optional `runtime` (`esp32sim`),
`units` and `ttl_seconds`
(30–3600, default 300). An esp32sim Preview accepts `network: null` to opt out
of default Wi-Fi. It requires one `Idempotency-Key` header
(1–128 printable ASCII characters without whitespace) and returns 202 plus
Location. Poll GET until `state=ready`. Assembly and reference SHA are frozen
before allocation; a managed binding is persisted before session publication.

Save the complete package with `/program-revisions`, then submit:

```json
{"revision_id":"<64 lowercase hex>","expected_owner_epoch":"<issued epoch>",
 "expected_generation":0,"client_generation":"editor-1","timeout_seconds":120}
```

`POST /previews/{preview_id}/runs` requires its own scoped Idempotency-Key and
returns 202 plus Location. `expected_generation` is the current Preview
generation; admission increments it atomically with reserved Run/execution IDs,
desired intent, original receipt and package pin. Same key/request replays the
original receipt even after cancellation or close; it does not replay UART.
Different content under the same key returns 409. GET the current Preview/Run
to learn current state. Host package/bytecode errors precede old-Run cancellation.

One worker owns the UART. A newer intent supersedes untouched queued work;
started/transmitting work receives monotonic cancellation intent. Transmission
may already have caused a transient START. A late result cannot regain active
ownership. Poll Run state; START means script execution began, while
`application_ready` remains `unknown`. `timeout_seconds` covers package transfer
and start acknowledgement, not program lifetime.

`POST /previews/{id}/runs/{run_id}/cancel` accepts exactly
`{"expected_owner_epoch":"<issued epoch>"}` and returns 202. For touched work,
`cancelling` becomes `cancelled` only after a fresh actual raw prompt is
confirmed (`interrupt_ack=confirmed`). Queued untouched work uses
`interrupt_ack=not-required`. Missing prompt remains unconfirmed and blocks
replacement; explicit cancel retry may attempt synchronization again. Unknown
execution/allocation after restart is observed, never blindly replayed.
This is interrupt-only cleanup, without full native/IRQ/timer/thread reset.

`POST /previews/{id}/input` requires expected_owner_epoch, expected_run_id and
exactly one `input` (existing host payload) or `unit_input` (`id`, `values`).
Deterministic validation precedes held intent. An in-flight permit remains held
through backend application; a switch closes admission, drains permits and
releases momentary controls before new UART work. A switch during application
can return 409 with `effect_possible=true`; it does not imply no physical effect.
Preview host input hold/settle durations are capped at five seconds each so
lease cleanup cannot be held indefinitely by a queued input.

`GET /previews/{id}/runs/{run_id}/frame.png?max_age_ms=0..1000` checks Run,
execution and revision on both sides of capture. It returns 409 for a switch
during capture, or 410 when historical work has no matching retained sample.
X-Preview-ID, X-Run-ID and existing frame identity/hash headers identify the
sample. ETag includes Preview/Run/revision/PNG hash; 304 still passes the current
Run fence. Frame and Unit/serial state are separate samples, not atomic state.

`POST /previews/{id}/renew` accepts expected_owner_epoch and ttl_seconds. It
aligns the managed session lease, including renewal during allocation. Expired
or closing Preview rejects new Runs, input and renewal. `POST .../close`
accepts only expected_owner_epoch and returns 202. The worker drains inputs,
attempts release, records a before-close evidence ZIP receipt, then stops with
purge=0 and releases mutable Flash. Release/evidence failure remains explicit
and does not prevent teardown. Poll until closed; logs and last frame remain
in session history. Direct legacy session mutation routes return
`409 session_managed_by_preview` for a managed guest.

The SQLite ledger uses short transactions, WAL and FULL synchronization.
Retained terminal records count toward fixed limits of 128 Previews and 256
Runs per Preview. Preview/package GC is disabled. Ledger reference/package pins,
managed history and allocation barriers protect cache/history roots, including
bulk/manual/TTL/pressure deletion. Unresolved allocation or corrupt retention
metadata fails closed. This does not implement SSE, background sampling, an
AIFlow editor target, save-to-boot or hotplug. The Live sessions UI
uses Preview-aware mutation controls and Run-bound frames within the bounded
UNIT-HOST-34 acceptance above; other Unit/host combinations need their own evidence.
Manual artifact deletion also protects recorded legacy session source artifacts
with 409 instead of deleting an evidence dependency.

The service owns immutable package bytes separately from uploaded artifacts.
Files go through the actual UART raw REPL into a unique guest staging directory
under `/flash/.m5-live-packages`. Guest reads verify each file SHA256/size and
the complete derived directory set before publishing the directory. Reusing an
existing revision rechecks the mutable guest copy; changed bytes or an added
empty namespace directory fail integrity validation. Failed staging directories
remain for diagnosis. The guest admits at most 64 package/staging directories
and checks free space; neither exhaustion nor failure silently recreates it.
The space preflight is an estimate and does not reserve directory metadata.
A later ENOSPC aborts deployment and retains staging without activating it.

Activation switches working directory/import path and clears only modules
originating in the managed tree, including namespace-package `__path__`, their
descendants and parent attributes. Missing files do not stay on the old import
path. System/native modules, IRQ, timers and other threads remain outside this
cleanup guarantee. The application reads and compiles guest `main.py` before
its START marker; publishing/activating files alone is not application START
or readiness. This is an immutable host snapshot, not an immutable guest disk
or an atomic view against arbitrary concurrent guest callbacks.

`.mpy` dependencies use the real guest importer. A bounded parser checks the
pinned MicroPython v6 container, instructions and all nested raw-code kinds;
native emitters are rejected even with a forged bytecode header. Actual guest
`sys.implementation._mpy` and the admitted ESP32 A/MPZ small-int configuration
are checked separately. This is not VM stack/type verification or a sandbox.
`main.mpy` requires the verified loader contract above. Save-as-boot-program
is not implemented. Package
execution records include source kind, file totals, deployment phases, guest
capabilities and hash inventory; evidence ZIPs retain canonical package source,
metadata and original file bytes. Current validation scope is recorded in the
[validation ledger](validation-ledger.md); the API alone does not establish
every package, device or physical-hardware result.

Current scope:

- external Unit protocol inventory and confirmed host-port wiring are available
  through `/units`; attachment execution is enabled per model/controller, not
  inferred from a visual model or a documented chip;

- devices: query `/devices` for pinned esp32sim support and installed
  readiness, including the Tab5 board and its C6 companion;
- networking: inspect the device's native Wi-Fi and BLE capabilities before
  choosing a profile. Same-guest serial, frame and transport evidence depend
  on the admitted firmware, board and model;
- sessions: active leases are process-local and reserved in a persistent
  worker registry. Stopped and failed metadata, events and last-known
  evidence are restored from session directories after restart;
- evidence: serial, input, frame and data-plane observations are tied to
  one session. Versioned firmware manifests can add capability and security
  preflight;
- storage: stopped/failed history is bounded by age, count and bytes; session
  Flash files are released after stop unless explicitly retained, and
  unreferenced artifact/firmware/prepared-flash caches and abandoned upload
  staging are garbage-collected.

The architecture and future pooling direction are documented in
[`simulator-service-architecture.md`](simulator-service-architecture.md).
The machine-readable contract is
[`device-service.openapi.yaml`](device-service.openapi.yaml) and is also
served at `/api/v1/openapi.yaml`.

## External Units

`GET /units?device_id=cores3` returns the fixed Unit protocol inventory, runtime
implementation status and confirmed host wiring. `implemented` means the C
controller model is available for validation; it does not imply a guest or Web
functional PASS. `runtime.hosts` lists QEMU admission and `runtime.esp32sim_hosts` lists native admission; a host does not inherit
another host's validation. `runtime.guest_validation` binds a recorded device,
firmware, runtime and Web report; additional hosts have separate
`runtime.host_validation` records. Unsupported combinations fail with
`409 runtime_model_gap`.

When `device_id` is supplied, each Unit also returns `host_admission` for
standalone placement with default inputs. The `runtime` field is `esp32sim` for
a native-supported combination and `qemu` for other combinations. It reports `admitted`, admitted
`port_ids`, and each port's structured rejection reason. This avoids treating
an inventory entry as an attachable Unit. Requested initial values and HUB
topologies still undergo full validation at session creation. Cardputer-ADV
programming admission does not grant it another board's Unit support.

Scroll records bounded same-guest program evidence under
`runtime.program_validation[device_id]`, with the explicit
`same-guest-scroll-protocol-v1` contract. Only its CoreS3 record links a real
Web validation; this is distinct from the existing complete host/Web contract.
`model_completeness=partial` and the declared protocol gaps still apply.

`runtime-profiles.json` owns current runtime status. The compatibility aliases
`model_status` and `blocker` follow that profile (or its session-frozen copy).
`research_snapshot` preserves the original protocol-research status and notes;
it is not current capability or admission evidence.

`POST /sessions` accepts optional `units` with stable `id`, `unit_id`,
`port_id` and `initial` fields. Pins and QOM paths are selected by the service.
For a passive HUB, children additionally supply `parent_id` and select one of
`grove-1`, `grove-2`, `grove-3` as `port_id`. Children inherit the real upstream
pins; a HUB has no I2C address or switching register. Cycles, occupied slots,
duplicate I2C addresses and unmodeled parallel GPIO drive contention fail
closed. Multiple parallel leaves currently require I2C. This is a functional
bus model; aggregate current, voltage and physical electrical limits are not
validated.

`GET /sessions/{id}/units` queries the live QOM model and returns `properties`,
per-property `errors`, `definitions` and `contract_hashes`. The definitions and
QOM mapping are frozen when the session is created. Editing the catalog cannot
change the input meaning of an active session or its retained history.
Stopped sessions return their last snapshot with `source=persisted`.
`contract_status=frozen` identifies a recorded contract. Legacy history without
one is `unrecorded`; a malformed contract is `invalid`. Such history retains its
old values, has no reconstructed definitions or current-catalog hashes, and
rejects Unit writes with `409 unit_contract_unavailable`.

`POST /sessions/{id}/unit-input` accepts exactly `{id, values}`. Values are
validated against the session's input schema before QOM writes; unknown fields,
outputs, invalid array lengths, malformed hex and nonfinite values are rejected.
Fields marked `creation_only` by either the frozen catalog or runtime mapping
are accepted in attachment `initial` and rejected on every live write with
`409 unit_input_creation_only`, before any QMP write or input event. This also
applies to Preview Unit input. FlashLight's `flash-mode` is such a fixture:
`true` selects Flash and `false` selects Torch. It is frozen by the controller
after all creation values, including when initial is omitted; use a new session
to select another mode. Web creation exposes this selection and the running
panel displays it as read-only. No exterior S1 detent orientation is inferred.
Scroll's frozen profile declares `max_live_input_fields=1`: submit `pressed`
and `source-count` separately. Mixed updates return 400 before any QOM write;
creation-time `initial` may contain both fields. This is not a general QMP
transaction or rollback guarantee for other multi-field Unit inputs.
Successful injection establishes model acceptance; guest serial/bus observations
are still required to prove firmware consumption. The evidence ZIP includes
`units/runtime.json`, `units/state.json` and `units/contract.json` alongside
serial and framebuffer evidence. Request it before stop and retain history with
`purge=0`.
A copyable source-to-session workflow, including a Button input and a passive
HUB with multiple I2C Units, is in [External Agent Unit API](unit-agent-api.md).
Attachments are configured before the guest starts; changing the topology
requires a new session. The guest must initialize the corresponding drivers.

Controller-side rejection, such as a full UART FIFO, returns
`409 unit_input_rejected` while preserving the healthy QMP connection. A broken
transport remains `503`; a command timeout remains `504`.

## Start the service

```bash
python3 platform/tools/serve.py 8787 \
  --state-dir platform/.cache/service \
  --max-sessions 12 \
  --max-per-device 8 \
  --session-ttl 1800
```

For HTTPS or mTLS:

```bash
python3 platform/tools/serve.py 8787 \
  --bind 0.0.0.0 \
  --api-token-file /secure/service.token \
  --tls-cert /secure/server.crt \
  --tls-key /secure/server.key \
  --tls-client-ca /secure/worker-ca.crt \
  --security-reload-drain-timeout 30
```

The defaults can also be overridden without changing the command line:

```bash
M5_SERVICE_MAX_SESSIONS=12 \
M5_SERVICE_MAX_PER_DEVICE=8 \
./start.sh
```

Storage retention defaults can be changed with:

| Variable | Default | Meaning |
| --- | ---: | --- |
| `M5_SERVICE_HISTORY_TTL` | 604800 | seconds before stopped/failed history is pruned; `0` disables age pruning |
| `M5_SERVICE_MAX_HISTORY_SESSIONS` | 100 | maximum retained stopped/failed sessions; `0` disables the count limit |
| `M5_SERVICE_MAX_HISTORY_BYTES` | 2147483648 | maximum retained history bytes; `0` disables the byte limit |
| `M5_SERVICE_MAX_CACHE_BYTES` | 4294967296 | target maximum for artifact/firmware/flash-cache data |
| `M5_SERVICE_CACHE_GRACE` | 86400 | seconds before an unreferenced cache entry becomes eligible for GC |
| `M5_SERVICE_MIN_FREE_BYTES` | 2147483648 | free-space reserve required before writes or new leases |
| `M5_SERVICE_RETAIN_SESSION_FLASH` | false | retain every stopped session's full mutable Flash |
| `M5_SERVICE_STORAGE_PRUNE_INTERVAL` | 30 | janitor storage-prune interval in seconds |
| `M5_SERVICE_MAX_PROGRAM_REVISIONS` | 256 | immutable source revision count limit; integer `1`–`4096`, also `--max-program-revisions`; `0` is invalid |
| `M5_SERVICE_MAX_PROGRAM_PACKAGES` | 256 | independent immutable program package count limit; integer `1`–`4096`, also `--max-program-packages`; preserves existing packages when lowered |
| `M5_SERVICE_RUNTIME_ACL_FILE` | unset | operator-owned runtime ACL JSON, also `--runtime-acl-file`; configured policies fail closed and invalid files stop startup |

Source revisions are retained independently of session history and cache GC.
They are never automatically reclaimed: a fresh revision returns HTTP `429`
with `program_revision_quota_exceeded` at the configured count, while existing
revisions remain readable and duplicate submissions reuse their original record.
Raising this bounded limit preserves stored source and history; automatic
revision reclamation remains an open lifecycle gap. The separate program-package
store keeps its existing limit and retention behavior.

Local worker identity and heartbeat can be controlled with:

| Variable | Default | Meaning |
| --- | ---: | --- |
| `M5_WORKER_ID` | generated | stable worker identity persisted across process generations |
| `M5_WORKER_STATE_PATH` | `<state-dir>/worker.json` | worker lifecycle and lease record |
| `M5_WORKER_HEARTBEAT_INTERVAL` | 5 | heartbeat write interval in seconds |
| `M5_WORKER_STALE_AFTER` | 15 | age at which a heartbeat is marked stale |
| `M5_JOB_LEASE_SECONDS` | 60 | remote job lease renewal/expiry interval; clamped to 5–3600 seconds |
| `M5_SERVICE_API_TOKEN_FILE` | unset | file-backed service/worker token; mutually exclusive with the in-memory token option |
| `M5_SERVICE_API_TOKEN_PREVIOUS_FILE` | unset | optional token accepted only during a bounded overlap; remove it and send `SIGHUP` to finalize |
| `M5_SECURITY_RELOAD_DRAIN_TIMEOUT` | 30 | seconds to wait for active requests before a `SIGHUP` reload is canceled |
| `M5_SERVICE_TLS_CERT` | unset | server certificate chain; requires `M5_SERVICE_TLS_KEY` |
| `M5_SERVICE_TLS_KEY` | unset | server private key; requires `M5_SERVICE_TLS_CERT` |
| `M5_SERVICE_TLS_CLIENT_CA` | unset | client CA; when set, HTTPS requires a trusted client certificate |
| `M5_SERVICE_TLS_CLIENT_CA_PREVIOUS` | unset | optional previous client CA trusted only during overlap; remove it and send `SIGHUP` to finalize |
| `M5_WORKER_TLS_CA` | system trust | custom CA bundle used by `worker_agent.py` |
| `M5_WORKER_TLS_CLIENT_CERT` | unset | worker client certificate; requires `M5_WORKER_TLS_CLIENT_KEY` |
| `M5_WORKER_TLS_CLIENT_KEY` | unset | worker client private key; requires `M5_WORKER_TLS_CLIENT_CERT` |

Only one live Device Service may own a service state directory. It holds
`.device-service.lock` from startup through shutdown, independent of
`--worker-state`. A second process exits with `device_service_state_locked`.
The worker registry also retains its own lock for the selected worker state file.
The worker state file and its derived lock must use paths distinct from the
service lock and other reserved service state paths.

The janitor never deletes provisioning, flashing, booting or running sessions.
Manual inspection and pruning are available through:

```bash
curl -sS http://127.0.0.1:8787/api/v1/storage
curl -sS -X POST \
  'http://127.0.0.1:8787/api/v1/storage/prune?include_cache=1'
```

`POST /storage/prune` applies the same retention pass as the background janitor.
Use `include_cache=0` to prune only session history.

### Local worker lifecycle

`GET /worker` returns the stable worker ID, process instance ID, generation,
heartbeat, stale state, active lease IDs, abandoned leases and bounded recent
results. `POST /worker/drain` stops new lease admission while allowing active
sessions to finish; the state becomes `drained` when the last active lease is
released. `POST /worker/resume` restores admission.

Before routing to a restarted Worker, verify its `worker_id`, `generation`,
`stale`, `accepting_leases`, and `active_lease_count` in `GET /worker`. For a
planned restart on the same state volume, check that the Worker ID is stable
and the generation advanced. A successful drain confirms admission control
and zero leases once the state is `drained`. Confirm process exit separately.
During a planned drain, keep the current authenticated session endpoints
reachable so existing jobs can finish device operations, collect evidence, and
stop their sessions. Withdraw the transport after the worker releases its leases.
[Planned drain with an active review](validation-ledger.md#2026-11-19-launchagent-下的-linux-审核排空).
The isolated Linux review pilot returned HTTP `503` from its host bridge
while no Worker was ready. For an interrupted session create, use the
reconciliation protocol below before issuing another create.
[Planned restart and evidence readback](validation-ledger.md#2026-11-19-linux-受监督审核-worker-重启).

Each session records the worker ID and generation that owned it. When a new
service generation finds active leases in the previous `worker.json`, those
leases are recorded under `abandoned_leases`. A QEMU session can be re-adopted
only when its persisted PID start time still matches, its command line owns the
session-specific QMP socket, QMP responds, and `query-status` reports
`running` or guest `suspended`. Paused and shutdown states are rejected.
The new service generation then reserves a fresh local lease and sets
`reattached_process=true`. Re-adopting a suspended guest preserves its
sleep state, and subsequent QMP control checks the process identity again.
`recovery_scope=qemu-control-plane` means only
QEMU/QMP was restored. For trusted-host unified sessions,
`recovery_scope=qemu-control-plane+companions` additionally means the HTTP
fixture was recreated on its profile port with durable request history and a
surviving BLE peer was adopted only after PID, exact start-time and complete
command-SHA256 checks. Companion ownership failure rejects the re-attach.
Unverified, expired or incompatible sessions become interrupted `failed`
history. Stopped/failed sessions and their last-known evidence remain readable.

A trusted Linux VM controller can start Device Service with
`--namespace-cold-recovery-receipt /absolute/path/to/receipt.json` after it
confirms the previous VM stopped, revokes any surviving lease-specific host
resources, and attaches the same worker state volume exclusively to the
successor VM. Supply the receipt through a controller-managed, read-only path
outside the worker state directory. The startup option accepts a protected
regular file up to 64 KiB.

The receipt has these fields:

- `schema_version` is `1`.
- `worker_id` matches the durable worker identity.
- `previous_boot_id` and `successor_boot_id` are different Linux boot UUIDs.
- `launches` lists up to 128 distinct pairs of `session_id` and `launch_id`.
  Each entry includes `gateway_receipt_sha256`, the SHA-256 of its saved
  version-3 gateway journal after parsing JSON and encoding it with
  `json.dumps(journal, sort_keys=True, separators=(",", ":")).encode()`.

The service validates each listed committed handoff separately. A match
records `namespace_gateway_cold_recovered` and an independent local recovery
record, keeps the original journals and captures, and finishes the interrupted
session through the normal lease and Flash policy. A pending or unmatched
handoff keeps its cleanup fence. Ordinary same-kernel recovery still checks
the original supervisor and kernel resource ownership.

The native StickS3 QEMU runtime with RTC layer `0229` keeps the service
session active during guest light sleep. A guest-armed RTC timer, a configured
digital GPIO level, or both can complete that sleep. The default RC slow clock
uses the same nominal rate as the S3 Timer Group calibration. Management pause
freezes the sleep deadline, and reset discards a pending alarm. The firmware can
read the RTC wake cause and elapsed slow-clock ticks through its usual APIs.
For a guest-suspended QEMU session, `POST /sessions/{session_id}/reset`
confirms the host reset and resumes the new boot from QEMU `prelaunch`.
If the reset cannot be confirmed within the QMP timeout, the service reports
`504 qmp_timeout`.
[Native StickS3 light-sleep validation](../tests/firmware/sticks3_rtc_sleep/README.md)

Native RTC layer `0230` supports StickS3 timer-only deep sleep. The same service
session and flash continue across a guest timer wake; the firmware starts again
with the deep-sleep reset reason and RTC timer wake cause. Guest RTC state
survives that digital reset. An explicit API reset after wake clears the RTC
alarm and its calibration scratch registers and reports a new power-on boot.
The evidence ZIP includes serial markers for the guest resets and wake causes.
[Native StickS3 deep-sleep validation](../tests/firmware/sticks3_rtc_deep_sleep/README.md)

Native layer `0231` shares the calibrated Timer Group `RC_FAST_D256` rate with
RTC counting and timer compares. StickS3 timer light sleep is qualified with
the default `RC_SLOW` and the divided internal RC clock using the same ESP-IDF
probe source. The wake interval is checked independently with QMP event time.
External `XTAL32K` calibration and physical oscillator trim are outside this
qualification. [Native StickS3 slow-clock validation](../tests/firmware/sticks3_rtc_slowclk/README.md)

`POST /sessions` accepts an optional non-secret `owner` label of at most 128
printable characters. The label is stored with the worker lease and does not
grant access or identity.

It also accepts a caller-stable `idempotency_key` of 1–128 printable
characters. The service persists only SHA256(key), the canonical request hash
and the resulting session ID under `session-idempotency.json`. An identical
retry returns the original session with `idempotent_replay=true`; reusing the
key for different request content returns HTTP `409`
`session_idempotency_conflict`. The mapping survives service restart. Raw keys
and request bodies are not written to the mapping file.

#### Recover an interrupted Reviewer session create

A worker advertising `session_create_recovery: review-v1` at `GET /worker`
accepts the `review-v1:<unix expiry>:<32 lowercase hex nonce>` form in the
existing `POST /sessions` `idempotency_key` field. The expiry must be at most
600 seconds ahead. Both admission and replay reject expired keys with HTTP 410.

Before create, keep the intended key and canonical request hash in the caller's
private attempt journal. Canonicalization removes `idempotency_key`, sorts all
JSON object keys, uses compact separators (`","` and `":"`) and encodes
unescaped Unicode as UTF-8. SHA-256 the resulting bytes. After interruption,
`POST /sessions/reconcile-create` with `key_sha256`, `request_sha256`,
`expires_at` and `nonce` resolves the exact recorded attempt. The nonce verifies
that the expiry belongs to the key digest. The Device Service journal stores
digests and bindings without the raw key, nonce or request body.

The response contains `worker_id`, `state`, and `session_id`. `bound` supplies
the original session ID, which the caller can verify and stop through the
ordinary lifecycle. `not_created` seals an attempt that had not allocated. Both
results seal subsequent creates and replay with the same key. Reconciliation
neither starts nor stops a session. A mismatched identity or request hash
returns HTTP 409. An owned binding remains available after key expiry while
the session record is retained. A binding whose session record has been purged
returns HTTP 409 `session_create_binding_unavailable`. An expired key with no
retained binding returns HTTP 410 because there is no evidence that it *never*
allocated. The worker still advertises `review-v1` when its journal
is unavailable. Protected create and reconcile return HTTP 503 in that case.
Ordinary create keys remain available when the Reviewer journal is unavailable.

The route requires configured Bearer control authentication. A bound attempt
requires the original session owner's credential to resolve and seal it. A
different control credential receives HTTP 409
`session_create_binding_unavailable` without a session ID or a seal.

Keep the same backend origin and worker identity in each pending attempt.
Keep that connection available for recovery when disabling admission for new
Linux snapshot reviews. In the [lost create reply validation](validation-ledger.md#2026-11-19-托管-linux-创建回复丢失恢复),
Reviewer 0.30.0 restarted with admission disabled and the Linux worker still
running. It reconciled the original Core2 session, called the ordinary stop
endpoint and released writable Flash. The review remained interrupted and no
new session was created.

After an [abrupt VZ runner exit](validation-ledger.md#2026-11-19-linux-运行器意外退出与审核保护),
Reviewer's `GET /api/ready/linux-snapshot` returned HTTP 503 `worker_unavailable`.
It kept the original attempt and returned HTTP 409 from
`POST /api/reviews/{job_id}/retry` while recovery was pending. The controller
refused ordinary startup on the quarantined volume even after the host lock
was released. The on-disk lease and writable Flash remained. Host power loss
and resource release from this state require separate validation with trusted
cold recovery evidence.

The [macOS-hosted Linux review worker](macos-linux-review-worker.md) runbook
covers sealed installation, authenticated readiness, normal drain and restart.
Reviewer 0.31 can create a separate local dry-run from a saved BIN and
description through `POST /api/reviews/{job_id}/snapshots`. The new job owns
its session and evidence while the source review stays readable. The
[independent snapshot validation](validation-ledger.md#2026-11-19-reviewer-独立保存快照复审)
exercised the original Core2 firmware, duplicate requests and restart.
[Resident Core2 validation](validation-ledger.md#2026-11-19-常驻-linux-的-core2-独立复审)
also verified the dedicated Linux worker and all four directions through the
normal `/snapshots` entry point while preserving the original review evidence.
[Resident CardputerDict ADV validation](validation-ledger.md#2026-11-19-常驻-linux-的-cardputerdict-adv-独立复审)
exercised the same entry point with the `cardputer_adv_pronunciation` profile.
After stop, `GET /api/v1/sessions/{id}/storage/sd` returned the approved SD
seed association and the new FAT32 cache entry. `GET /api/v1/sessions/{id}/audio.pcm`
returned the same PCM bytes as the session evidence ZIP. Check the Reviewer's
`/api/ready/linux-snapshot` for the configured profile before creating the dry-run.

Reviewer 0.31.1 records a Device Service `507 storage_exhausted` during firmware
upload, composition, or session admission as `service_error / SIM_PARTIAL`
with `E_SIM_STORAGE_EXHAUSTED`. The review API and `emulator-failure.json`
include the failing phase and available, required, and reserved bytes when the
worker supplies valid counts. The firmware remains unevaluated. Once capacity
recovers, retry the same saved review so the previous attempt remains available.

This section describes local worker lifecycle control. The separate durable
job queue below provides remote enqueue/claim/lease supervision, but it does
not execute jobs, transfer an evidence bundle or place work across a production
multi-host scheduler. Local QEMU/QMP control-plane re-attach and trusted-host
unified HTTP/BLE companion continuity are implemented. The isolated Linux
pilot has verified receipt-based cold cleanup of a namespace-managed lease.
Live namespace-managed, Tab5 and cross-host companion re-attachment plus a
continuous external evidence stream remain `NOT RUN`.
[Cold recovery validation](validation-ledger.md#可信停机回执与同原版重试).

#### Recover a workbench session after reload

`GET /devices` advertises `workbench_create_recovery: workbench-v2` and
`workbench_instance_id`. The ID is stable across addresses and restarts that
use the same service state. Each independent state directory has its own ID.
Submit that ID to `POST /sessions/prepare-create`. The service returns an
opaque idempotency key and a server-issued expiry without allocating a session.
Persist the key, instance ID and original service URL before dispatching
`POST /sessions`. The session response includes `workbench_lease_deadline_ms`
and `workbench_lease_remaining_ms`. Renewal can shorten the lease within
the service-issued deadline. On a tokenless service the random key is the
per-attempt recovery capability. Keep it private.

`POST /sessions/reconcile-create` accepts the key, its original instance ID
and optional `terminal_only`. The original owner can resolve and seal the
attempt under the allocation lock. A `bound` receipt identifies the session
to verify and stop with the ordinary lifecycle. A `not_created` receipt
confirms that the service has fenced a late create. `released` confirms that
a bound lease has ended, including after session history has been reclaimed.
The current control bearer can query a key issued to an earlier bearer.
If the binding may still allocate or run, the service returns `pending`
without session details. A `terminal_only` request can observe terminal
receipts without obtaining session details or cancelling a possible create.
The service also accepts legacy `workbench-v1` keys. On upgrade, a retained
Workbench journal keeps its original binding. A control caller can recover a
session ID or replay a session snapshot only if the persisted session owner
matches. For a pre-ownership session on an authenticated service, reconciliation
returns `pending` while the lease is active or cannot be confirmed released,
then `released` once release is confirmed. Both receipts have a null session
ID. A create replay against that binding returns
`409 session_create_binding_unavailable`. Administrators can inspect and stop
these sessions through ordinary session routes.

The workbench retains the record until the original instance confirms release
or non-allocation. A connected alias can reconcile the record when the catalog
and recovery receipt both match its instance ID. The workbench blocks native
creates addressed to that instance while recovery is unresolved. A browser lock
protects the owning tab and transfers recovery after close or reload. Compatible firmware can run
locally during recovery, with a notice that the original native session may
still be running.

### Remote worker directory MVP

The service persists remote-worker enrollment under
`<state-dir>/workers.json`. This directory records stable worker identity,
instance/generation, heartbeat, drain/stop state, endpoint, bounded
capabilities, active lease IDs and up to 32 recent result records. It does not
launch a worker, assign a session, transfer evidence files or recover a live
QEMU process.

```bash
curl -sS -X POST http://127.0.0.1:8787/api/v1/workers \
  -H 'Content-Type: application/json' \
  -d '{
    "worker_id": "linux-east-1",
    "instance_id": "boot-20261024-a",
    "generation": 1,
    "stale_after_seconds": 30,
    "endpoint": "https://worker.example:8787",
    "capabilities": {"qemu": true, "network_namespace": true},
    "active_lease_ids": []
  }'

curl -sS http://127.0.0.1:8787/api/v1/workers
```

Registration is idempotent only for the same `worker_id`, `instance_id` and
`generation` while that instance is live. A live worker cannot be replaced by
another instance. A stale or stopped worker must be replaced with a strictly
higher `generation`; a stopped identity cannot heartbeat back into service.
Endpoint URLs must use HTTP(S), contain no credentials, query or fragment, and
the serialized capability object is limited to 16 KiB. The directory is
bounded to 128 workers, 128 active lease IDs per worker and 32 recent results
per worker.

Heartbeats update `ready`, `draining` or `drained`, active lease IDs and
capabilities. `drain` becomes `drained` only when the reported active lease
list is empty. `stop` is terminal for the current generation. A result record
contains only `lease_id`, result `state`, optional `evidence_sha256` and
`completed_at`; it is an index to external evidence, not the evidence bundle.

### Durable remote job queue

`<state-dir>/jobs.json` persists jobs, idempotency keys, capability
requirements, worker leases, retry counts and terminal results. The queue is
pull-based: a ready registered worker claims the oldest compatible job, then
heartbeats and reports a result. A request is limited to 64 KiB; the queue is
bounded to 1024 jobs and 10 attempts per job.

```bash
curl -sS -X POST http://127.0.0.1:8787/api/v1/jobs \
  -H 'Content-Type: application/json' \
  -d '{
    "label": "sticks3-network-review",
    "request": {
      "device_id": "sticks3",
      "runtime": "esp32sim",
      "firmware_id": "<admitted StickS3 firmware ID>",
      "network": {"profile": "sticks3-open-softap-provisioning"}
    },
    "max_attempts": 3,
    "idempotency_key": "review-20261024-sticks3-a"
  }'

curl -sS -X POST http://127.0.0.1:8787/api/v1/jobs/claim \
  -H 'Content-Type: application/json' \
  -d '{
    "worker_id": "linux-east-1",
    "instance_id": "boot-20261024-a",
    "generation": 1,
    "claim_idempotency_key": "claim-boot-20261024-a-000001"
  }'
```

`claim_idempotency_key` is optional but required for safe response-loss
recovery. The queue persists only a SHA256 derived from worker identity and
this key, plus the request hash, job ID and lease ID. An identical retry
returns the same job/lease with `claim_idempotent_replay=true` while that lease
is current. Reusing the key for another `job_id` returns
`409 claim_idempotency_conflict`; replay after lease expiry or ownership
change returns `409 claim_idempotency_stale`. Empty no-job polls are not
persisted.

### Lease-bound remote evidence

`POST /evidence` accepts one `application/zip` body from an authenticated
worker. `X-M5-Job-Id`, `X-M5-Lease-Id` and `X-M5-Evidence-SHA256` bind the ZIP
to the exact job lease and body digest. The service validates the live
worker/instance/generation lease before writing content-addressed bytes and an
immutable metadata record under `<state-dir>/evidence`.

The same bytes for the same lease are an idempotent replay and return the
original evidence ID. Different bytes for the same lease fail closed with
`409 evidence_conflict`. `GET /evidence/{id}` returns metadata,
`GET /evidence/{id}/content` returns the ZIP and `DELETE /evidence/{id}`
removes the record plus unreferenced content. Evidence has its own bounded
capacity and default 90-day retention, included in `/storage` and
`/storage/prune`.

WorkerAgent uploads collected evidence before reporting a result. The result
then carries both `evidence_id` and `evidence_sha256`; the service accepts that
pair only when it matches the same live job, lease and worker generation.
Legacy callers that report only a historical hash remain accepted, but do not
gain the new central-evidence guarantee.

The claim response includes a `lease_id` and lease expiry. The worker must
heartbeat with the same identity and lease before expiry, then submit
`PASS`, `PARTIAL`, `FAIL` or `REVIEW` to `/jobs/{id}/result`.
`FAIL` is terminal for that attempt and marks the job failed; lease expiry,
worker staleness, worker stop, a missing worker or a generation replacement
requeues the job while attempts remain, otherwise marks it failed. Operator
cancel is terminal. These transitions are persisted across service restart.
The terminal job result stores the originating `lease_id` and worker identity,
so evidence can be tied back to the exact claim after the lease itself is
closed.

Lease ownership also fences stale side effects. After expiry, staleness,
worker stop, generation replacement or operator recovery causes a job to be
requeued, the next claim receives a new `lease_id`. Heartbeat or result
requests using the previous lease return `409 job_lease_mismatch` and cannot
overwrite the new claim. `WorkerAgent` treats a non-transient ownership error,
or exhausted transient recovery for job heartbeat, as a local fence: it
interrupts session readiness/evidence waits, stops its worker-local runtime
session, writes a local `FAIL` result with `lease_fenced=true`, and does not
report the stale result to the central queue. This fences the queue result and
the worker-owned process it can still reach. It does not prove remote process
termination on a physically disconnected host; cross-host external side-effect
fencing remains open in `NET-04`.

After registration, `WorkerAgent` retries transient claim, heartbeat and
result control-plane failures and HTTP 429/5xx for up to
`--control-reconnect-timeout` (default 30 seconds). Each logical claim gets a
new client-side `claim_idempotency_key`; all retries of that claim reuse it, so
a lost response returns the original lease rather than a second job. If the
central service restarts, the agent idempotently re-registers its unchanged
identity/generation and keeps the worker-local runtime session/evidence path
unchanged. A stale claim replay fails closed and is never converted into a new
unrelated lease. This does not restart the worker-local runtime.

After a concrete runtime `session_id` exists, `WorkerAgent` also retries
transient runtime status/evidence/stop requests for
`--runtime-reconnect-timeout`. A runtime Device Service can restart on the same
port/state directory and re-attach the surviving QEMU only after PID
start-time, session QMP ownership and `query-status=running` all agree.
WorkerAgent derives a stable session-create `idempotency_key` from job and
lease. Session creation can therefore be retried safely; identical retries
return the same session and different request content returns 409.
The request is intended for non-secret job parameters; credentials, tokens
and firmware payloads must remain in their dedicated stores.

This queue is not a worker executor and does not make a lost QEMU process
truthful. The separate `platform/tools/worker_agent.py` executor registers a
persistent generation, claims one or more jobs, creates the requested session,
waits for `running` while heartbeating both worker and job, downloads the
evidence ZIP, stops with `purge=0`, and reports SHA256 plus terminal state.
`--runtime-service-url` now separates the central claim/heartbeat/result API
from the Device Service that creates and owns the QEMU session. If omitted,
both planes use one URL for compatibility. The split has unit coverage and a
real Linux worker-local StickS3 QEMU fixture with the peer services in two
veth-connected network namespaces: the worker namespace owns the runtime
Device Service, real QEMU session, artifact/firmware preparation,
serial/frame/QOM evidence and cleanup, while the central service handles
registration, claim, heartbeat and terminal result. Source/normalized firmware
and QEMU SHA256 are bound, the token is absent from retained logs, and QEMU
plus both namespaces are reaped. This is still one host with separate network
namespaces; the real cross-host QEMU executor, automatic discovery and
cross-host re-attach remain `NOT RUN`. A separate real-process
loopback run verifies HTTPS/mTLS: TLS 1.2 is the configured minimum, TLS 1.3
was negotiated, the server certificate was verified, clients without a
certificate were rejected, trusted clients passed, Bearer/HMAC remained
required, unsigned claim returned `401`, and `worker_agent.py` completed
signed registration/heartbeat/claim/stop over mTLS. The same fixture also
uploads and composes a complete StickS3 flash over mTLS, runs a durable job
through a real QEMU session, downloads evidence, verifies SHA256 and reports
terminal `completed/PASS`. A second job uses the unified StickS3 image and
requires its board/WiFi/BLE markers, network evidence, pcap and PNG frame in
the same evidence ZIP. A third real-process run atomically rotates the server
certificate, client CA, worker client identity and master token through
`SIGHUP`; the service drains an active old-token request before committing
the new configuration, the retired TLS identity and token then return `401`,
the new credentials complete a signed QEMU job, and evidence SHA256 matches.
A fourth run stages `--api-token-previous-file` and
`--tls-client-ca-previous`: both old/new client CAs and tokens are accepted
during the overlap window. The worker moves to the new identity, the previous
files are removed, and a final `SIGHUP` rejects the retired CA/token before
the real QEMU job. A fifth run starts two workers from immutable credential
generations. They first load an `A+B` server-trust bridge, continue through
the service A-to-B overlap, then atomically replace one generation pointer;
each worker reloads on its next request and writes a secret-free receipt
without receiving `SIGHUP`. A separate Linux fixture covers both the no-QEMU
control-plane compatibility path and a worker-local real StickS3 QEMU
execution path. A worker can discover the control URL from an active-token
IPv4 multicast beacon within one multicast domain. A worker outside that
domain can instead verify the same signed beacon fetched from a routable
unicast discovery seed. Two routed/masqueraded subnets, wrong/old-token
rejection, rotation and cleanup pass 3/3. Cross-host QEMU jobs, arbitrary NAT
traversal without a reachable seed, cross-host re-attach and
namespace-managed/Tab5/cross-host companion recovery remain open.

Control-plane reconnect is also time-bounded at the request level: the
remaining reconnect budget caps each registration/heartbeat socket timeout.
A worker-to-control blackhole therefore fences ownership, deletes its
reachable runtime session, reaps a process side effect and suppresses the
stale result instead of waiting for a full default HTTP timeout. The central
job lease then expires and is requeued after `M5_JOB_LEASE_SECONDS`; a new
worker attempt can complete the job after connectivity returns. The committed
Linux fixtures cover both an authenticated OS-process runtime and a real
worker-local Device Service plus StickS3 QEMU process. The QEMU lane proves
the old QEMU PID is reaped and attempt 2 boots a new instance; guest/device
controller effects and externally owned network side effects remain separate
boundaries.

`worker_agent.py --advertise-endpoint` stores an externally reachable HTTP(S)
worker endpoint in the registration record. The worker directory rejects
credential-bearing, query-bearing or fragment-bearing URLs. Advertising an
endpoint is static registration, not automatic discovery or connectivity proof.

When a service API token is configured, worker-only mutation endpoints
(`/evidence`, `/jobs/claim`, job heartbeat/result and worker
heartbeat/drain/stop/results)
also require an HMAC signature derived from:

```text
HMAC-SHA256(master-token, worker-id:instance-id:generation)
```

The request binds method, path, UTC timestamp, one-time nonce and body SHA256.
The signature window is 90 seconds, nonces are replay-cached, and the signed
identity must match both the path worker ID and JSON body. Missing/invalid
signatures return `401`; replay and identity mismatch return `409`.

### Capacity sizing

The default of `12` global sessions and `8` sessions per model is a
workstation profile, not a protocol limit. It was measured on the current
Apple M4 host with 10 CPU cores and 32 GB RAM:

Twelve concurrent StickS3 sessions used about 227% of one CPU core in total
(about 2.27 of the host's 10 cores), 1.46 GiB aggregate RSS and 1.12 GiB
physical footprint. All 12 reached a non-black frame; 12 concurrent frame
captures completed in 18-39 ms.

- eight running StickS3 QEMU sessions used about 1.68 CPU cores and 983 MiB
  aggregate RSS;
- twelve running StickS3 QEMU sessions used about 2.27 CPU cores, 1.46 GiB
  aggregate RSS and 1.12 GiB physical footprint;
- all twelve sessions reached a non-black frame;
- twelve concurrent frame captures completed in 18-39 ms wall time;
- `/capacity` remained below 1 ms and the next request returned `429`.

Per-device resource use varies with firmware activity and device backend. Use
the environment variables or CLI flags to tune the limits for the host and
workload. Capacity exhaustion for immediate `/sessions` creation still returns
`429` with `Retry-After`. Remote batch jobs can wait in the durable queue, but
the current service does not auto-launch a worker or reserve capacity when a
job is enqueued.

For LAN access with a shared token:

```bash
export M5_SERVICE_API_TOKEN='<private-token>'
python3 platform/tools/serve.py 8787 --bind 0.0.0.0
```

With control authentication configured, protected endpoints require:

```http
Authorization: Bearer <private-token>
```

Send one `Authorization` header per request. The v1 API rejects repeated
headers with `400 ambiguous_authorization` before selecting a credential role.
The legacy catalog endpoints `/api/devices`, `/api/peripherals` and
`/api/peripheral-interfaces` use the same token when one is configured.

The service is intended for a trusted workstation or an isolated worker. Do not
expose it directly to the public internet.

### Session ownership and administration

The control Bearer used at creation owns the session and its retained history.
Clients sharing the same Bearer share ownership. The request body's `owner`
field is a worker label. The service saves only a digest of the credential in
private session state and keeps ownership across restart and supported
reattachment.

- `GET /sessions` lists only sessions owned by that credential, including its
  retained history. `DELETE /sessions` clears only its stopped or failed history.
- Every session ID route, including reads, evidence, actions, stop and purge,
  checks ownership before inspecting session state or request inputs. A valid
  control Bearer gets the same `404 unknown_session` as for a missing ID.
  Missing, invalid or retired Bearers get `401`.
- Radio-pair creation assigns the same owner to both members. Pair state,
  evidence and stop require access to both members. An inaccessible pair
  returns `404 unknown_radio_pair`.
- During rotation overlap, each valid Bearer retains access to its own
  sessions. Retiring a credential ends that access without transferring
  ownership or stopping the lease. Keep an administrator credential available
  to handle these leases before their TTL expires.
- Ordinary and Reviewer create retries cannot replay a bound session for a
  different owner. Workbench recovery retains its terminal-status contract.
  An unrelated valid control Bearer can receive `pending` or `released` with a
  null session ID.

Configure a distinct administrator Bearer with `--session-admin-token-file`
or `M5_SERVICE_SESSION_ADMIN_TOKEN_FILE`. This requires a configured control
token. Load or rotate the administrator token with the same startup and
`SIGHUP` rules as control tokens. The administrator token must differ from
both current and previous control tokens.

On ordinary session and radio-pair read and lifecycle routes, the administrator
can inspect or stop sessions across owners and clear stopped history, including
orphaned directories eligible for cleanup. The administrator token also enables
service-wide observatory reads, storage inspection and pruning, and local worker
status, drain and resume. Regular control credentials receive `403` for these
service-wide operations, except that worker status still provides readiness and
aggregate counts. Health and capacity expose aggregate lease counts. Worker status and
`503 worker_not_accepting` admission errors use the same projection for
control callers. Lease IDs, owner labels, abandoned leases and recent results
require administrator access.

Session creation, create recovery, Preview operations and remote worker
authentication continue to use their control credentials. Runtime permissions,
Preview management handles and retention protections still apply to
administrator requests. The owner-only UIFlow push-download consent action
requires the creating Bearer.

Before upgrading an authenticated deployment, configure the separate
administrator token file if you use the observatory, local worker drain/resume
or cross-owner history and cleanup. These operations require that credential
after upgrade. On `/observatory`, enter it in the credential prompt. The page
stores it for the current browser tab and uses it for observatory and ordinary
session reads. Preview-specific observations still use the workbench control
credential from the same tab. See the [local observatory guide](local-observatory.md).

On an authenticated service, history created before ownership was recorded,
tokenless history and legacy Preview-managed sessions whose creating credential
was not recorded are available through the administrator on ordinary session
routes. A Preview created with a control Bearer binds its managed session to that
creating Bearer. The Workbench uses `/previews` for allocation and lifecycle and
ordinary `/sessions/{id}` routes for session, Unit, program, serial,
device-state and evidence reads; those requests succeed for the creating Bearer
and the administrator, while unrelated valid control tokens receive
`404 unknown_session` and do not see the session in listings. A service started
without control authentication continues to share ownerless sessions across
callers. Sessions that carry a credential binding remain hidden in that mode.

### HTTPS and mTLS

`--tls-cert` and `--tls-key` enable a TLS 1.2+ HTTPS listener. When
`--tls-client-ca` is provided, every new connection must present a client
certificate signed by that CA.

The service can read its master token from `--api-token-file` or
`M5_SERVICE_API_TOKEN_FILE`. The token file must be UTF-8, contain 1–4096
bytes, and have no NUL; trailing CR/LF is ignored. The CLI token and token-file
options are mutually exclusive.

Send `SIGHUP` after atomically replacing the token and TLS files. The service
validates all configured files before committing the new token and TLS
context. The new TLS context applies to subsequent handshakes; an established
socket retains its negotiated TLS session. Before committing the reload, the
service stops admitting handlers, waits for already-active requests to finish,
and then activates the new token for subsequent protected requests. New
connections wait in the listener/backlog during this bounded drain. The
default timeout is 30 seconds and can be changed with
`--security-reload-drain-timeout` or
`M5_SECURITY_RELOAD_DRAIN_TIMEOUT`. On timeout the reload is canceled and the
old configuration stays active. Invalid reload input also leaves the previous
configuration active.

This closes active-request draining. For a bounded overlap, add
`--api-token-previous-file` and/or `--tls-client-ca-previous`:

```bash
python3 platform/tools/serve.py 8787 \
  --api-token-file /secure/service.token \
  --api-token-previous-file /secure/previous-token \
  --tls-cert /secure/server.crt \
  --tls-key /secure/server.key \
  --tls-client-ca /secure/worker-ca.crt \
  --tls-client-ca-previous /secure/previous-worker-ca.crt
```

The bearer/API check accepts either token and worker HMAC verification tries
both tokens. The TLS listener trusts both client CAs. A missing previous file
disables that side of the overlap. To finalize, remove both previous files,
then send another `SIGHUP`. The final service state trusts only the active
CA/token.

For automated worker migration, keep complete credential sets in immutable
generation directories and publish one pointer by atomic rename:

```json
{
  "schema_version": 1,
  "generation": "B",
  "token_file": "generations/b/token",
  "ca_file": "generations/b/ca.crt",
  "client_cert": "generations/b/client.crt",
  "client_key": "generations/b/client.key"
}
```

Relative paths resolve from the pointer file. Workers using
`--credential-generation-file` compare the pointer before every API request;
an atomic pointer replacement commits the complete credential set, while a
failed load keeps the previous set active. Workers should first move to an
`A+B` server-trust generation, then the service can switch its active server
certificate and client CA with A retained as previous. After service overlap
is active, publish the B worker generation. `--credential-receipt-dir` writes
one `0600` secret-free receipt per worker containing identity, generation,
timestamp and a file-generation fingerprint.

The retained same-host fixture moves two workers through A, A+B and B, verifies
both receipts and new-identity heartbeats, then removes the server previous
files and verifies old credentials fail. Worker `SIGHUP` is not required in
this path. Automatic discovery of worker hosts, cross-host migration,
secret-manager distribution and final cutover orchestration remain `NOT RUN`.

The worker uses verified TLS by default for `https://` URLs. `--ca-file`
selects a private CA bundle, while `--client-cert` + `--client-key` enable an
mTLS client identity. The worker can load the token from `--token-file` or
`M5_SERVICE_API_TOKEN_FILE`; `--token` and `--token-file` are mutually
exclusive. Direct file options still use `SIGHUP` for reload. For automatic
fleet migration, use `--credential-generation-file` and
`--credential-receipt-dir`:

```bash
python3 platform/tools/worker_agent.py \
  --service-url https://device-service.example \
  --credential-generation-file /secure/worker-generation.json \
  --credential-receipt-dir /secure/worker-receipts
```

There is no hostname-verification bypass. TLS options are rejected for
plaintext `http://` URLs. The transport is defense in depth, not a replacement
for worker HMAC.

## Base URL

```text
http://127.0.0.1:8787/api/v1       # local default
https://device-service.example/api/v1  # TLS/mTLS deployment
```

Every JSON response includes `X-Request-ID`. Errors use:

```json
{
  "error": {
    "code": "device_capacity_exhausted",
    "message": "maximum active sessions for sticks3 is 2"
  }
}
```

## Objects

### Device

`GET /api/v1/devices` returns all registered devices. `supported=false` rows
are visible but cannot be leased.

Important fields:

- `device_id`
- `supported`
- `creatable`
- `reference_available`
- `backend_ready`
- `missing_runtime_files`: repo-relative backend paths that prevent a session;
  empty when `backend_ready=true`.
- `flash_size`
- `display`
- `features.flash/serial/screenshot/input/qom`
- `network_status` separates simulator capability from test evidence:
  `validated`, `unverified`, `board-init-blocked`, or `not-supported`.
- `features.network` is `true` for a `validated` device-level path or when
  the ready backend admits the portable `review-sta` profile (see
  [Portable review-sta](#portable-review-sta-network-review)).
  `network_profiles` still lists scenarios that can be used for diagnostics on
  an `unverified` or `board-init-blocked` chip; a profile being listed is not a
  PASS claim. `network_status` keeps its catalog meaning and is not raised by
  review-sta admission. The generic `features.network` flag remains false for
  Tab5, which reports `network_review.network=unsupported`. For Core2, the
  explicit `qemu-wifi`, `qemu-unified` and `core2-native-hci` profiles remain
  separate network paths. Check `native_network.default_station` for default
  restricted STA in esp32sim, including Tab5's ESP-Hosted path.
- `network_review.network` is `supported` or `unsupported` with an optional
  `reason` (`backend_unavailable`, `no_review_sta_model`). When supported,
  `native_network.review_sta` carries the same profile description as
  `GET /devices/{device_id}/network-capabilities`.
- `network_console` reports the generic-firmware console default declared by
  the device matrix, such as `usb-jtag` for C6 UIFlow2.
Historical QEMU catalog receipts stored the following native network details.

- Ready QEMU backends for `cardputer` and `cardputer-adv` advertised
  `native_network.sta` with `runtime=qemu-wifi`, `profile=generic-observe`
  and `operation_assertions=false`. This advertises the board's station path.
  Check worker and network-isolation admission when creating the lease.
- The exact native `paperdiy` / `m5paperdiy` / `qemu-esp32s3` combination
  advertises the same minimal STA fields after controlled association/DHCP
  qualification. It grants no HTTP POST, TCP, SoftAP or time-fixture capability.
  Application-level network assertions, including original CrossPoint firmware,
  still require their own same-session evidence; see the
  [board qualification](evidence/2026-11-23-paperdiy-native-sta/summary.json).
- The exact native `stopwatch` / `m5stopwatch` / `qemu-esp32s3` combination
  advertises those minimal STA fields after the original Demo Plus application
  connected with an explicit session-isolated NVS credential fixture. Its
  factory-NVS path is separately qualified by the exact StopWatch JSON portal
  fixture below. Its capability appears only when the backend also exposes
  `open-softap-peer` and `open-softap-stopwatch-provisioning`. Generic HTTP POST,
  TCP and time peers are not granted by this STA advert. See the
  [preconfigured controls](evidence/2026-11-23-stopwatch-native-sta/summary.json) and
  [original cold provisioning evidence](evidence/2026-11-23-stopwatch-factory-provisioning/summary.json).
- Ready native Cardputer, Cardputer ADV and StickS3 backends with the
  `open-softap-peer` QOM property advertise `native_network.open_softap_fixture`.
  It identifies the exact board profile, `runtime=qemu-wifi`,
  `scope=fixed-softap-http` and `host_ip_backends=0`. The same capability is
  available from `/devices/{device_id}/capabilities`. Session creation
  checks the backend and configured runtime ACL independently.
- The retired Tab5 esp-emu mailbox profile reported `features.qom=false`.
  Current Tab5 sessions expose [esp32sim board state](#tab5-board-state-injection)
  and use the selected GT911 or ST7123 I²C controller for touch.

`backend_ready=false` is a deployment state, not evidence that the device model
is broken. A fresh source clone has no ignored `.work/` runtime assets; see
[Deployment and runtime assets](deployment.md).

### Artifact

An artifact is an immutable content-addressed byte blob. Upload the bootloader,
partition table, application or a complete merged image separately.
The per-artifact limit is 96 MiB so a matching UIFlow2 ELF with debug/symbol
data can accompany BLE tests; stripped ELFs are not interchangeable when the
emulator needs the full symbol data for HCI interception.

```http
POST /api/v1/artifacts
Content-Type: application/octet-stream
X-Artifact-Name: firmware.bin
```

Response:

```json
{
  "artifact_id": "<sha256>",
  "sha256": "<sha256>",
  "size": 123456,
  "name": "firmware.bin",
  "content_type": "application/octet-stream",
  "created_at": "..."
}
```

Large WebBurner/browser uploads can use a resumable chunk path so the complete
artifact is not buffered as one request:

```http
POST /api/v1/artifact-uploads
Content-Type: application/json
```

```json
{
  "expected_size": 8388608,
  "expected_sha256": "<final-sha256>",
  "name": "web-burner.bin",
  "content_type": "application/octet-stream"
}
```

Then append contiguous raw chunks, at most 8 MiB each:

```http
POST /api/v1/artifact-uploads/<upload-id>/chunks
Content-Type: application/octet-stream
X-Chunk-Offset: 0
X-Chunk-SHA256: <chunk-sha256>
```

The response includes `received_bytes` and `next_offset`. Upload state remains
available through `GET /api/v1/artifact-uploads/<upload-id>` so a client can
resume after a dropped connection:

```http
POST /api/v1/artifact-uploads/<upload-id>/complete
```

Completion verifies the full size and SHA256, atomically publishes the normal
content-addressed artifact, and returns the same metadata shape as direct
upload. `DELETE /api/v1/artifact-uploads/<upload-id>` aborts an incomplete
upload. Chunks must be contiguous and non-overlapping; a wrong offset or chunk
hash fails with `409` and leaves the accepted prefix intact.

An append is committed only after the staging write and atomic metadata replace
both succeed. A write, `fsync` or metadata failure truncates the staging file
back to the last acknowledged offset and returns `500 upload_write_failed`;
clients can query the upload and retry from `next_offset`. Upload metadata
contains no artifact body. The cache janitor removes interrupted staging data
and expired completed upload records after `M5_SERVICE_CACHE_GRACE`, while a
completed artifact follows normal content-addressed artifact retention.

### Import a browser-uploaded firmware package

The WebBurner page uploads the package artifact and then asks the service to
run the same FirmwareManifest importer used by the CLI:

```http
POST /api/v1/firmware/import
Content-Type: application/json
```

```json
{
  "device_id": "sticks3",
  "artifact_id": "<uploaded-package-sha256>"
}
```

The uploaded artifact name selects the importer path:

- `.bin`: merged flash;
- `.zip`, `.m5burner` or `.webburner`: WebBurner/M5Burner/ESP-IDF package.

The endpoint performs archive-safe extraction, segment composition, padding,
static/security review, filesystem inventory and target capability checks. It
always publishes a normalized merged-flash artifact to the firmware store and
preserves the original source format and normalized segment hashes in the
manifest. `409 unsupported_firmware_capability` includes structured
`issues[]`; an invalid package returns `400 invalid_firmware_package`.
An unknown required capability also fails closed through this response because
the service cannot verify that the target profile supports it. Unknown optional
capabilities remain warnings. The manifest identity is content-stable across
different output/package filenames; `artifact.file` is not part of
`manifest_id`.

Security preflight also inspects every supplied evidence layer. A caller cannot
hide secure boot or Flash Encryption by setting only the aggregate security
fields to `unknown`: enabled sdkconfig, a signed/invalid Secure Boot v2 image
claim, or a package-provided eFuse claim is rejected when the target runtime
does not model that chain. These checks remain compatibility decisions; they
do not authenticate the package summary or perform a live eFuse read.

The browser page is `/platform/web/firmware.html`. It streams the complete
SHA256 calculation and 4 MiB chunks, retries transient failures, exposes
progress/cancel, and restores the upload checkpoint from browser storage.
After a refresh, an incomplete upload requires reselecting the same file for
content verification; a completed artifact can continue directly to manifest
import without uploading again.

### Firmware

A firmware manifest composes one or more artifacts into a flash-sized image
for a specific device. The resulting file is padded with `0xff`.

Complete merged image:

```json
{
  "device_id": "sticks3",
  "kind": "merged",
  "artifact_id": "<sha256>"
}
```

Segmented image:

```json
{
  "device_id": "sticks3",
  "kind": "segmented",
  "segments": [
    {"offset": "0x0", "artifact_id": "<bootloader-sha256>"},
    {"offset": "0x8000", "artifact_id": "<partition-sha256>"},
    {"offset": "0x10000", "artifact_id": "<app-sha256>"},
    {"offset": "0x210000", "artifact_id": "<filesystem-sha256>"}
  ]
}
```

Offsets may be integers or `0x` strings. Segments cannot overlap or exceed the
target device flash size.

Versioned manifest:

```json
{
  "device_id": "sticks3",
  "kind": "manifest",
  "manifest": {
    "schema_version": 1,
    "kind": "m5stack-firmware-manifest",
    "artifact": {
      "kind": "merged-flash",
      "file": "firmware-flash.bin",
      "artifact_id": "<normalized-image-sha256>",
      "size": 8388608,
      "sha256": "<normalized-image-sha256>"
    },
    "target": {"soc": "esp32s3", "flash_size": 8388608},
    "security": {
      "secure_boot": "unknown",
      "flash_encryption": "unknown",
      "efuse": "not-included"
    },
    "provenance": {
      "importer": "m5stack-firmware-manifest/1",
      "source_format": "merged-bin"
    },
    "validation": {"status": "PASS", "errors": [], "warnings": []}
  }
}
```

Use the manifest importer to normalize an M5Burner `.bin`/sidecar, a
WebBurner `manifest.json` part list, a `.zip`, or an ESP-IDF
`flasher_args.json` package:

```bash
python3 platform/tools/firmware_manifest.py /path/to/package \
  --out-dir /tmp/m5-firmware-manifest --print summary
```

The schema is
[`platform/tools/firmware_manifest.schema.json`](../platform/tools/firmware_manifest.schema.json).
The importer pads sparse images to the complete virtual flash, prohibits
archive path traversal, records hashes/provenance and keeps unknown security
state as `unknown` rather than claiming it disabled. When a target device is
known, required capabilities, chip, flash and PSRAM are checked. The service
returns HTTP `409 unsupported_firmware_capability` with `issues[]`; a model gap
must not be reported as a firmware crash.

When the image contains a valid ESP partition table, composition rejects
a partition end or a matching bootloader's declared capacity beyond the
selected device's SPI Flash with HTTP `409 firmware_flash_contract_mismatch`.
The error contains `device_flash_size`, `required_flash_size`,
`bootloader_flash_size`, and `partition_end` in bytes. A sparse BIN may
fit by file length while requiring a larger Flash. An uploaded firmware
record is rechecked before allocating a session so older saved records
cannot hit the same boot failure after an upgrade.

Composition also checks that the bootloader image header declares enough SPI
flash capacity for the partition table. If the highest partition end exceeds
that declared capacity, the request returns `409
bootloader_flash_size_too_small` before a session is allocated. For example,
padding a 4 MiB build to an 8 MiB device is not sufficient when its bootloader
was compiled for 4 MiB and its partition table requires the full 8 MiB.

Static analysis checks the bootloader location for the image's chip. A classic
ESP32 ROM loads the bootloader at `0x1000`, ESP32-P4 at `0x2000`, and ESP32-S3,
C3, C6, H2 and C61 at `0x0`. A misplaced bootloader makes analysis return
`valid: false` with a `bootloader_offset_mismatch` error specifying both
offsets. Composition rejects such a merged layout with HTTP `422
bootloader_offset_mismatch`. Package import returns HTTP `400
invalid_firmware_package` with the offset diagnostic. Session creation also
checks a previously stored firmware image before allocating a session.

`POST /api/v1/firmware/import` accepts up to 64 canonicalized
`required_capabilities` and 64 `optional_capabilities`. Aliases such as
`screen` become `display`; malformed, non-string, empty or overlong entries
return HTTP `400 invalid_capability_requirements`. WebBurner exposes the same
two comma/space-separated fields before upload, so a package declaring
`camera` for a device without a camera is rejected before session creation
instead of producing an empty capabilities object.

When the package includes `sdkconfig`, the manifest also reports
`capabilities.detected` for high-confidence WiFi/Bluetooth/PSRAM build flags.
Detected values are review warnings when the target profile lacks a capability;
only `required_capabilities` rejects the import. This avoids treating a build
flag as proof that an application code path actually uses the peripheral.
When sdkconfig is absent, the normalized image is scanned with an allowlisted
token set and emits separate `capabilities.observed` entries with
`source=image-signature` and `confidence=low`. Observed-but-undeclared,
required-but-not-observed and observed-but-unsupported values are warnings;
they never weaken a required capability mismatch. The scan records
`SCANNED`/`TRUNCATED`, total/scanned bytes and cannot prove runtime use.

QEMU memory is rechecked at session creation against the selected profile.
For example, a manifest requiring more PSRAM than the effective runtime memory
receives `issues[].code=runtime_psram_mismatch`, even if the physical board
inventory declares more PSRAM. This preflight prevents a known memory-model
mismatch from being misreported later as a firmware crash.

```http
POST /api/v1/firmware
Content-Type: application/json
```

The response includes `firmware_id`, `sha256`, `device_id`, `flash_size`,
`kind`, `source` and `header_magic`.

`artifact_sha256` identifies the uploaded source artifact. `firmware_id` and
`firmware.sha256` identify the composed, flash-sized image after padding and
segment composition. A merged image registered for multiple compatible boards
may have a distinct board-bound `firmware_id` per device. Compare bytes with
`sha256` and create a session with the returned `firmware_id`.

### UIFlow2 Python source

`POST /api/v1/firmware` also accepts `kind=uiflow`:

```json
{
  "kind": "uiflow",
  "device_id": "cores3",
  "files": {
    "main.py": "import M5\nM5.begin()\n",
    "pkg/__init__.py": "",
    "pkg/example.py": "VALUE = 1\n"
  }
}
```

The convenience endpoint `POST /api/v1/firmware/uiflow` accepts the same object
**without `kind`**. Supplying `kind` there, or unknown source-request fields on
either endpoint, returns `400 invalid_uiflow_request`. Optional
`expected_base_sha256` pins the base image to a lowercase SHA256;
a mismatch returns `409 uiflow_base_hash_mismatch`.

Source intake currently admits `cores3`, `atoms3r`, `sticks3`, `stopwatch`,
`cardputer-adv` and `core2`. By default it uses each device's known, locally
cached UIFlow2 reference.
An enabled device outside that set returns `409 unsupported_uiflow_device`;
a missing default cached reference returns `409 reference_firmware_missing`.

To compose against another compatible UIFlow2 build, first upload and import it
through the normal FirmwareManifest intake, then supply `base_firmware_id` and
**required** `expected_base_sha256` to either source endpoint. The pin covers
the flash-sized **normalized stored image**, including erased padding; obtain
it from the imported firmware record's `sha256`, not the original artifact hash.
Missing the explicit-base pin returns `400 uiflow_base_binding_required`.
The service rereads bounded regular storage files without following symlinks,
binds their actual bytes to the record and manifest/artifact identity, and
rechecks the target, capability/security requirements, partition layout,
boot/application images and UIFlow2 compatibility fingerprint. A signed image,
flagged/encrypted partition or incompatible LittleFS layout is rejected.
The static UIFlow2 fingerprint is neither authentication nor runtime validation.
The resulting source metadata includes `base_firmware_id` and `base_provenance`;
the firmware record retains `base_manifest`, and sessions still enforce its
PSRAM, capability and security requirements. Default-reference metadata and
existing source IDs keep their previous behavior.
If composition would replace the imported base under the same content ID, or
an existing content ID has a different explicit-base source/manifest context,
the service returns `409 uiflow_source_context_conflict` and preserves the
existing record. The same explicit request can be retried; a default-reference,
merged or other manifest request cannot overwrite that explicit source context
and erase its constraints. Default-to-default composition keeps its previous
behavior. Content equality alone does not make different provenance contexts
interchangeable.

This endpoint composes a starting filesystem once. For AIFlow live programming,
start that firmware in a UART REPL session, then submit programs repeatedly to
the same ordinary UART session. Subsequent Run calls do not reflash or recreate
the virtual device. Preview accepts the same optional base_firmware_id and
expected_base_sha256 pair; it pins the normalized bytes before allocation.
Executable `.mpy` entrypoints remain separately capability-gated;
selecting another base does not itself enable them. This is not a generic
MicroPython, signed/encrypted image or arbitrary base importer. Existing merged,
segmented and FirmwareManifest paths keep their own preflight.

`files` is a path-to-source-string object with a root `main.py`. Nested Python
packages are supported. Paths must be canonical relative UTF-8 POSIX `.py`
paths: no absolute paths, traversal, empty components, backslashes, control
characters or case/Unicode-normalization collisions. There are at most 128
caller files, 256 KiB UTF-8 bytes per file and 1 MiB UTF-8 bytes total; these
are byte limits, not JSON character limits. Independently, the existing HTTP
JSON-body limit is 1 MiB (1,048,576 bytes) for both source endpoints. The
serialized body includes field names, paths, JSON punctuation/whitespace and
escaping; it can exceed the HTTP limit even when decoded caller-source bytes
fit the helper's 1 MiB limit. Both limits apply; an HTTP body over the limit
returns `413 body_too_large` before composition. Source strings cannot contain NUL.
The current path limits are 512 UTF-8 bytes, 32 components and 255 UTF-8 bytes
per component. Existing VFS file/directory collisions fail closed.

The service mounts the real reference LittleFS `vfs` partition without
formatting, overlays submitted paths, then remounts it to verify persisted
bytes and preserved files. It preserves image bytes outside that partition
and pads the final image to the device's flash size. It never executes caller
Python on the host. An omitted `boot.py` produces
`_uiflow_run_main = True\n` with `origin=generated`; a caller-supplied `boot.py`
is retained unchanged and must arrange its own entrypoint execution.
`main.py` source validity, imports and behavior are checked by running the
resulting firmware in a Device Service session, not by a successful compose.

The response is the normal Firmware object with `kind=uiflow` and:

```json
{
  "source": {
    "kind": "uiflow",
    "artifact_id": "<canonical-caller-files-json-sha256>",
    "metadata": {
      "schema_version": 1,
      "kind": "uiflow2-source-composition",
      "status": "COMPOSED_NOT_EXECUTED",
      "entrypoint": "main.py",
      "base_sha256": "<cached-reference-sha256>",
      "source_sha256": "<canonical-caller-files-json-sha256>",
      "effective_source_sha256": "<caller-plus-generated-files-json-sha256>",
      "firmware_sha256": "<derived-full-image-sha256>",
      "source_hash_format": "canonical-json-utf8-path-to-source/v1",
      "files": [
        {"path": "main.py", "size": 21, "sha256": "<file-sha256>", "origin": "caller"},
        {"path": "boot.py", "size": 24, "sha256": "<file-sha256>", "origin": "generated"}
      ]
    }
  }
}
```

This abbreviated metadata example illustrates the shape; sizes and hashes must
be taken from the real response. Canonical source JSON uses UTF-8,
`ensure_ascii=False`, sorted keys and separators `(',', ':')`. Its artifact
contains exactly the caller's `files` object, including code; a generated
`boot.py` appears in the effective hash and file metadata, not in that artifact.
`GET /artifacts/{artifact_id}` returns artifact metadata only.

The complete composition metadata also records `base_size`, `flash_size`,
`firmware_family_precondition`, `caller_file_count`, `caller_source_bytes`,
`generated_files`, the actual partition layout and LittleFS hashes/versions in
`vfs`, preservation/readback flags in `preservation`, and builder, Python,
LittleFS versions and filesystem config in `toolchain`. Its status remains
`COMPOSED_NOT_EXECUTED` even after a separate runtime test; runtime evidence
belongs to the session and validation report.

When creating a session for `kind=uiflow`, also supply
`uiflow_source_sha256=source.metadata.source_sha256` from the compose response.
The image ID alone cannot distinguish different caller-source declarations
that produce identical image bytes. A missing source pin returns
`400 uiflow_source_binding_required`; a mismatched pin, or a pin supplied for
non-UIFlow firmware, returns `409 uiflow_source_binding_mismatch` before launch.
An overwrite/race can therefore require re-composition and a fresh source pin;
it must not silently select another source's provenance.

For sessions created from this firmware, `firmware_provenance` contains the
same `source` object and survives history restoration. The evidence ZIP adds
`firmware/uiflow-source.json` with that hash-only provenance, not source code.
`artifact_sha256` and `source_artifacts[0]` identify the caller-source JSON;
`firmware_id`, `firmware_sha256` and `source.metadata.firmware_sha256` identify
the derived complete image. Record both identities; do not compare them as if
they were the same artifact. The mutable session Flash has its own lifecycle
and hashes.

Common source failures:

| HTTP | Code | Meaning |
| --- | --- | --- |
| 400 | `invalid_uiflow_request` | Unknown request fields, or `kind` on the convenience endpoint |
| 400 | `invalid_uiflow_source` / `invalid_uiflow_source_path` | Missing `main.py`, invalid source values or unsafe paths |
| 409 | `uiflow_source_path_conflict` | Caller or existing VFS path collision |
| 409 | `unsupported_uiflow_device` / `reference_firmware_missing` | Target or cached base is unavailable for source intake |
| 409 | `uiflow_base_hash_mismatch` | Optional expected base hash does not match |
| 409 | `unsupported_uiflow_vfs` / `uiflow_vfs_unmountable` | Unsupported layout or unmountable existing LittleFS; no format fallback |
| 413 | `body_too_large` | Entire serialized HTTP JSON body exceeds 1 MiB, including escaping and keys |
| 413 | `uiflow_source_too_large` / `uiflow_vfs_full` | Source limits or available filesystem capacity exceeded |
| 503 | `uiflow_source_dependency_unavailable` / `reference_firmware_unreadable` | Required LittleFS dependency or cached base cannot be read |

Composition alone proves filesystem packaging and readback. It does not prove
that a driver imported, a Unit transaction occurred, an application displayed,
or physical hardware worked. The workflow's current execution evidence and
remaining gates are recorded in [the Agent guide](unit-agent-api.md) and the
project authority pages.

### Session

A session is one exclusive emulator lease. It has one device profile, one
immutable source firmware, one private Flash copy, one esp32sim process and
one serial log set.

Retained legacy QEMU sessions can carry the identity receipts described below.
Current esp32sim catalogs expose empty identity selectors and reject
`device_identity` on creation. Older APIs exposed a persistent identity map: `{"schema_version":1,"selectors":["key","mac"],"runtimes":["qemu","qemu-wifi","qemu-ble","qemu-unified"],"cloud_default":"persistent-key"}`.
Unsupported boards advertise empty selector/runtime lists and a null default.
This describes identity support, not general runtime readiness. Older services
may advertise cloud startup while ignoring identity selectors; clients must not
infer identity support from that capability or a version string.

The public workbench shows the optional MAC and persistent-default description
only after this capability is confirmed for the selected board and cloud runtime.
It sends the default persistent key explicitly when that field is blank. Without
identity support, ordinary cloud startup remains available with no persistence
promise. The client rejects an unnegotiated explicit identity before creating a
session. After creation, its controller validates the receipt's source plus the
normalized MAC or exact persistent key and a valid resolved MAC. Missing or
mismatched identities fail startup: the valid owned session is exported/stopped,
and a failed stop retains ownership for retry. An ambiguous create still replays
the same request and idempotency key; cleanup never allocates a replacement.
These admission receipts do not prove guest or cloud acceptance.

`device_identity` optionally selects the virtual board identity independently of
its session and firmware. Use `{"key":"bench-cores3"}` for a named persistent
identity, or `{"mac":"<explicit unicast MAC>"}` for an explicitly supplied
session identity. These fields are mutually exclusive; no other fields are
accepted. Keys contain 1–64 ASCII letters, digits, dots, underscores or hyphens
and start with a letter or digit. MAC input accepts 12 hexadecimal digits or six
colon-separated octets, normalizes to lowercase colon notation, and rejects
zero, broadcast and multicast addresses. No real-device address is a default.

The service stores named identities privately in its state directory with mode
`0600`, using atomic replacement. Their generated locally administered unicast
MAC remains stable across sessions, reflashes and service restarts. A key is
bound to one board profile. The stock `uiflow_startup.mode=cloud` path defaults
to `uiflow-cloud-<device_id>` when `device_identity` is omitted; other sessions
retain the existing session-scoped synthetic identity. Supply another key for a
second independent cloud device. Explicit MAC requests are not imported into the
persistent map. Existing session idempotency returns the original session
before checking identity occupancy; its original request still must match.

Only native runtimes with a supported attached ESP32, ESP32-S3 or ESP32-C6 eFuse
drive accept this option. Diagnostic network and monitor fixtures reject it.
The resolved MAC is frozen at admission and supplied to both the actual eFuse
backing bytes and the NIC. The original BIN and uploaded NVS are unchanged.
Same-MAC aliases cannot run concurrently in this service: active, stopping or
unfinished cleanup returns `409 device_identity_in_use`, without silently
rotating the identity. Profile mismatch returns `409 device_identity_device_mismatch`;
unsupported runtime returns `409 unsupported_device_identity`; malformed
requests return `400 invalid_device_identity`. These rejections occur before a
session/worker lease is allocated. Invalid or unavailable persistent storage
returns `503 device_identity_store_invalid` or `device_identity_store_unavailable`.

Identity exclusion covers sessions owned by this service state directory. It
cannot detect another independent service or physical device using the same
explicit MAC. Identity persistence does not register a device with a cloud
service or establish its binding, pairing or WebSocket acceptance. Retained
session metadata and raw network evidence contain the resolved identity; redact
these identifiers before publication.

`efuse_identity` reports fixture preparation independently of guest readiness.
`provisioned` includes the actual encoded `mac`, attached eFuse `driver`, and
`source` (`session-fixture`, `persistent-fixture` or `explicit-mac`). Named
identities also include their `key`. Classic ESP32 includes the factory MAC CRC.
Unsupported drives return `unprovisioned` with a reason; before preparation the
status is `unknown`. History without an identity record remains `unknown`
(`not_recorded`). The separate `device_identity` in session/history records the
resolved requested identity even before preparation. Neither field proves the
guest read the MAC, cloud registration, application readiness or hardware identity.

#### Retired QEMU and esp-emu runtime profiles

The following controls describe reproduction on older Device Service versions
and interpretation of retained session receipts. Current creation uses the
[native session contract](#native-esp32sim-sessions).

| Runtime | Intended use | Whole-device evidence |
| --- | --- | --- |
| `qemu-unified` | Canonical board + radio profile ending in `-unified` | Yes, when the profile passes |
| `qemu-wifi` | Board + WiFi firmware without external BLE | Board and WiFi only |
| `qemu-ble` | Legacy alias for unified profiles and radio-specific diagnostics | Depends on profile |
| `network` | Separate `esp-emu` network/BLE diagnostic lane | No framebuffer, input, QOM or same-instance board state |

For native AtomS3 C123 firmware, import the original BIN and create an
`atoms3` session with `runtime="qemu"`. A runtime containing patch 0232
supports the three-wire GPIO panel identification before GP-SPI drawing.
The default panel is ST7735S. Set `runtime_env.M5SW_ATOMS3_GC9107` to `"1"`
when targeting the GC9107 revision. Use a fresh `frame.png?max_age_ms=0`
sample to check whether the guest actually drew its application. The
`running` state confirms the runtime started. See the
[AtomS3 original-firmware comparison](validation-ledger.md#2026-11-19-atoms3-原版面板探测).

For a controlled StickS3 Wi-Fi observation, send an explicit fixture when
creating a normal QEMU session.

```json
{
  "device_id": "sticks3",
  "runtime": "qemu",
  "firmware_id": "<stored-stick-s3-firmware-id>",
  "wifi_monitor_fixture": "beacon"
}
```

`beacon` enables the virtual `m5-monitor-lab` AP on channel 1.
`no-beacon` holds the same controller's radio off from boot for the negative
control. The guest starts paused. It resumes only after QMP confirms exactly
one emulated S3 Wi-Fi NIC, zero host network backends and the requested radio
state. Omit `network`, UART program options and Wi-Fi/ESP-NOW runtime overrides
when selecting the fixture. The session and evidence ZIP record the normalized
fixture SHA and `FIXTURE_READY` after the topology check. Firmware observations
come from guest serial and controller traces. This fixture uses no slirp, host
forward, TAP, external ESP-NOW peer or physical radio. See the
[StickS3 regression](../tests/firmware/sticks3_wifi_monitor/README.md) for the
exact verified operations and their limits.

Set `wifi_monitor_fixture` to `raw` to use the native controller's
peerless frame fixture. It suppresses the modeled AP and all forwarding.
When the guest Wi-Fi driver is ready, use the session's
`network.raw_qom_path` with these QOM operations:

- `POST /sessions/{session_id}/qom` with `property="raw-rx-mpdu"` and
  a hex `value` containing 28–2316 bytes of an unprotected three-address
  management, non-QoS data or QoS Data MPDU, including a valid four-byte FCS. The S3
  model reports channel 1 and synthetic RSSI −42 dBm. Malformed hex returns
  400. The controller rejects unsupported frames, wrong FCS and unready DMA
  with 409. The event records input SHA-256 and length.
- `GET /sessions/{session_id}/qom?path=…&property=raw-tx-latest` returns
  `sequence:hex` for the latest complete guest TX DMA buffer, captured before
  controller MAC rewriting. `0:` indicates no capture. A device reset clears
  the capture and sequence.
- `GET /sessions/{session_id}/qom?path=…&property=raw-tx-window` returns
  up to eight `sequence:hex` rows in ascending order, separated by newlines.
  An empty string means no capture. Readers poll and deduplicate by sequence.
  If the first returned sequence is greater than the next expected sequence,
  the intervening captures have already been overwritten. The fixed capacity
  bounds memory and response size independently of traffic and read frequency.

Readout requires `serial.read` and injection requires `input.write`.
Automatic QOM snapshots omit all three raw properties. The ordered window
and QoS RX require native patch 0176. Patch 0175 still supports the latest
frame and original RX types. Its ordered-window query returns 409.

Raw mode requires native patch 0175 or later. The service rejects an
incompatible backend before creating a session. Driver filtering and controller buffer
capacity still apply. PHY, protected RX, unbounded capture and frame capture
from an external interface remain outside this fixture.

`runtime=network` runs S3/C6 firmware through the separate `esp-emu` lane. It
does not expose framebuffer, input, QOM or same-instance board state, so its
result cannot be combined with another session to claim a complete-device
PASS. It also rejects `capture_pcap=true`: `esp-emu` user networking has no
Ethernet capture interface. Use a QEMU radio runtime for pcap evidence.

QEMU radio sessions capture Ethernet traffic by default through QEMU
`filter-dump`. After stop, `GET /sessions/{id}/network` contains
`packet_capture` with flow endpoints, DNS names, DHCP/ARP counts, egress scope
and payload SHA256 values; raw payloads are not copied into the summary.
Evidence ZIPs include `network/capture.pcap` and
`network/pcap-summary.json`.

DHCP summaries include message-type counts, bounded transaction records,
selecting/renewal request counts, renewal ACK correlation, lease/T1/T2 values
when advertised, and the assigned address. This distinguishes initial
`DISCOVER/OFFER/REQUEST/ACK` from a later unicast `REQUEST/ACK` renewal.

`network.policy` provides a fail-closed isolation envelope:

```json
{
  "policy": {
    "isolation": "namespace",
    "egress": "allowlist",
    "dns": "controlled",
    "allowed_hosts": ["allowed.lab.test"],
    "allowed_domains": ["fixture.test"],
    "allowed_endpoints": [
      {
        "protocol": "tcp",
        "address": "10.0.2.2",
        "port": 18443
      }
    ]
  }
}
```

`isolation=namespace` is Linux-only. For `lab-only`, the service creates a
private namespace with no external route and starts controlled HTTP/BLE peers
inside it. For `allowlist`, nftables input/output chains default to `drop`;
only exact IPv4 or IPv6 `protocol + address + port` endpoints,
established/related flows, IPv6 neighbor discovery, and required loopback
control ports are accepted.

`allowed_endpoints` accepts at most 64 IPv4/IPv6 address-or-CIDR endpoints.
IPv4 CIDRs must be `/16` or narrower and IPv6 CIDRs `/48` or narrower. The
parser rejects broad prefixes, unspecified/loopback/link-local/multicast
space, IPv4-mapped IPv6 CIDRs and CIDRs covering the QEMU SLiRP synthetic
networks. Exact loopback and link-local endpoints are also rejected;
callers cannot grant arbitrary host-loopback services. A guest-visible exact
`10.0.2.2` or `fec0::2` endpoint is enforced against the corresponding SLiRP
host-loopback socket; other destinations use a per-session dual-stack veth
and temporary worker-side NAT table. Loopback allowances are derived
internally from controlled DNS, HTTP/TLS fixtures and HCI/GDB control ports.

`egress=allowlist` requires at least one of `allowed_hosts`,
`allowed_domains` or `allowed_endpoints`. Profiles with a controlled HTTP
fixture add their exact HTTP endpoint automatically. Profiles without one
require an explicit endpoint that covers every managed DNS answer; otherwise
the request fails with `allowlist_not_supported`.
`dns=controlled` requires namespace isolation and `egress=allowlist`. The
sandbox creates a private mount namespace, binds a temporary resolver
configuration only into the QEMU process tree, and serves explicitly bound
names or domain suffixes while returning NXDOMAIN for other names.
`allowed_hosts` is an exact Host/DNS allowlist with strict ASCII DNS labels,
lowercase normalization and at most one trailing root dot. It rejects empty
labels, leading/trailing hyphens, ports, userinfo and wildcard syntax.
`dns=controlled` requires at least one allowed endpoint. `allowed_domains` is
a suffix allowlist with DNS-label boundaries: `allowy.test` also matches
`api.allowy.test`, but not `evilallowy.test`; exact records win and the
longest suffix wins. Every suffix must have explicit resolver answers covered
by an allowed endpoint. Exact A/AAAA records and CNAME terminal answers use
the same endpoint check. IPv4-mapped IPv6 DNS records are rejected. A domain
suffix never authorizes arbitrary addresses from an outside resolver. The
Device Service's managed controlled HTTP fixture exposes the IPv4 path.

In managed QEMU Wi-Fi sessions, `network.dns_host_records` can bind up to 32
exact names to one IPv4 or IPv6 address each. Set `policy.dns=controlled`
and list each name in `policy.allowed_hosts`. Every address must already be
covered by `policy.allowed_endpoints` or a session fixture's endpoint. The
optional DNS map describes what the resolver answers. The kernel still
enforces each endpoint's protocol and port. Names that also own a CNAME,
duplicate normalized names, and uncovered addresses are rejected. Other
exact hosts and domain suffixes keep the existing local `10.0.2.2` answer.
They still require a controlled HTTP profile or a suitable `10.0.2.2`
endpoint.

A standalone UIFlow2 test build in a Linux private network namespace has
completed controlled AAAA, allowed IPv6 HTTP, denied-port blocking, pcap,
namespace cleanup and QEMU reap in one guest lifecycle. That closes `NET-06`
for the accepted virtual-device scope; it does not claim that every managed
profile defaults to IPv6 or that stock UIFlow2 enables an IPv6 link-local.

`network.cname_records` is an optional exact-name CNAME map for controlled
DNS. Every alias must be covered by `allowed_hosts` or `allowed_domains`;
every chain is limited to eight links and must terminate at a non-alias exact
host or at a domain suffix with explicit resolver answers. Cycles, aliases
outside the policy, uncontrolled terminals and CNAME owners that also have
exact or domain-suffix address data are rejected with `invalid_network`.
Matching A/AAAA responses include the CNAME chain followed by the terminal
address record, while a CNAME query returns the chain without inventing an
address. The resolver test covers A/AAAA CNAME-chain encoding, CNAME-query
encoding, NXDOMAIN and invalid graphs. The `cname_guest_lifecycle` fixture
also validates the same-guest path: one `qemu-wifi/uiflow2-sticks3-wifi`
lease resolves the controlled alias, follows its terminal A record to
`10.0.2.2`, completes HTTP/1.0 200 on the allowed port, rejects an unlisted
name and rejects an unlisted port. Three independent leases PASS with
identical probe/QEMU/service/sandbox hashes. CNAME resolution never bypasses
endpoint IP/CIDR/port egress rules.

Controlled HTTP evaluates exactly one Host header with an optional numeric
port and an origin-form request target. Userinfo, comma-separated or
multi-colon authorities, invalid/out-of-range ports, duplicate Host headers
and absolute-form request targets are denied. A Linux namespace StickS3 lease
on `2026-10-26` completed controlled DNS allow/NXDOMAIN, strict Host
allow/deny, TLS 200/403, DHCP, pcap and cleanup under the same evidence
bundle.

For namespaced QEMU radio sessions, `GET /sessions/{id}/network` also returns
the sandbox `isolation` state plus bounded `dns_requests` and
`http_fixture_requests` logs. The session evidence ZIP includes
`network/dns-requests.json`, `network/http-fixture.json` and
`network/isolation.json` when those files exist. Namespace sessions receive a
20-second termination grace so the sandbox can finish QEMU reap, fixture
closure and cleanup evidence before Device Service escalates.

The Linux worker must provide root or equivalent `NET_ADMIN`/`SYS_ADMIN`
capabilities, `nftables`, and `iproute2`. External IPv4 endpoints require
`net.ipv4.ip_forward=1`; external IPv6 endpoints additionally require
`net.ipv6.conf.all.forwarding=1`. Preflight failure returns
`egress_policy_unavailable`; readiness/rule installation failure remains
fail-closed. Every temporary namespace, veth pair and NAT table is removed when
the session stops.

Use `runtime=qemu-wifi` with `network.profile=uiflow2-sticks3-wifi` for a
StickS3 application that needs the board framebuffer, input and public
internet without an external BLE controller. This lane starts the QEMU
`misc.esp32s3.wifi` NIC and does not start the HCI/Bumble peer.

Set `network.http_fixture=false` when a `qemu-wifi` or `qemu-unified` guest
owns all HTTP peers itself and does not need the profile's fixed `10.0.2.2`
controlled endpoint. This omits only that listener; the board, WiFi NIC,
serial, framebuffer, QOM and pcap path remain unchanged. The option lets
independent or concurrent radio sessions avoid competing for the
profile-assigned host port.

ESP32-S3 `qemu-wifi/generic-observe` accepts `wifi_auth=open` or
`wifi_auth=wpa2-psk`. WPA2-PSK validates the SSID/password, completes the
RSN four-way exchange, installs PTK/GTK and supplies hardware-decrypted CCMP
RX to the guest. The service derives a locally-administered synthetic MAC from
the session id, writes it into the ESP32-S3 eFuse fixture and passes the same
address to QEMU, so supplicant, DHCP and QEMU NIC no longer disagree about the
station address. Correct credentials have reached DHCP, DNS and TCP/443;
wrong credentials are rejected at M2 MIC and retried without DHCP. WPA3-SAE
returns `unsupported_wifi_security`; WPA2 group-key multicast and RF behavior
remain outside the current claim.

Cardputer and Cardputer ADV can run a fixed open SoftAP fixture using
`runtime=qemu-wifi` and `network={"profile":"cardputer-open-softap-fixture"}`.
It requires a QEMU backend with the `open-softap-peer` property and permission
`network.softap.probe` when a runtime ACL is configured. The only optional
network field is `capture_pcap:true`. The peer joins `fixture-ap-test`, obtains
its lease through the guest DHCP server, resolves the guest by ARP, and reads
the fixed `/proof` response from port 80. The service uses one per-session
UNIX socketpair and creates no IP listener or host networking backend for it.
Cardputer ADV also accepts the same profile on `runtime=esp32sim` when
`runtimes.esp32sim.fixed_softap_profile` advertises it. This backend runs
a virtual station attached to the same guest controller through a session-owned
UNIX socketpair. The restricted relay uses no host IP backend. Stop with
`purge=0` before reading the finalized pcap and peer receipt.
Guest SSID, addressing, path and response belong to the controlled fixture.
Protected APs, caller-selected peers, arbitrary firmware portals and RF are
outside this fixture's scope.

StickS3 uses the same isolated peer via `network.profile=sticks3-open-softap-fixture`.
Build the [button-gated fixture](../tests/network/native_open_softap/README.md)
and wait for its GPIO11 idle marker before sending a semantic BtnA action to
the active session. The fixture starts its guest AP only after reading the
active-low press. BtnB is observed on GPIO12 and leaves provisioning idle.
The peer has a 25-second DHCP discovery budget after session launch or reset.
This profile exercises a fixed provisioning fixture with no cloud credentials
or public target.

For the original StickS3-Claude-Codex-Assistant first-boot setup page, use
`runtime=qemu-wifi` with `network={"profile":"sticks3-open-softap-portal"}`.
This StickS3-only profile adds the `open-softap-sticks3-portal` backend
requirement and uses the same `network.softap.probe` ACL, mandatory capture,
and private UNIX socketpair. It joins the fixed open `StickS3-Setup` SSID
and reads the guest's bounded HTML at `GET /` on port 80. The
`softap_fixture` receipt records DHCP, ARP and request/body digests.
The verified scope ends at the setup page. See the
[original firmware evidence](evidence/2026-11-17-sticks3-portal-page/README.md).

For a cold-boot setup and connection to an isolated infrastructure AP, use
`runtime=qemu-wifi` with `network={"profile":"sticks3-open-softap-provisioning"}`.
This StickS3 profile requires the native `open-softap-sticks3-station`
property and the `network.softap.provision` operation. It keeps one guest
and one private Unix socketpair. After reading the expected portal HTML,
the peer submits the fixed open lab SSID `fixturetest` through the device's
WiFiManager form. The native model changes direction on a guest STA
authentication request addressed to that AP. The profile accepts only
`profile` and optional `capture_pcap:true`, with a generated device identity.
It reports `PASS` only after two captured DHCP DORA exchanges, both portal
HTTP flows, the form response, and a station ARP reply from the assigned
address. See the [original same-session result](evidence/2026-11-17-sticks3-portal-station/README.md).

After a passing provisioning exchange, a guest `POST /sessions/{id}/reset`
preserves the session's virtual Flash. On a native runtime with patch 0219,
the same peer waits for a fresh STA DHCP exchange and an ARP reply in the
new generation. The guest reads its saved settings to associate to the lab
AP. The peer does not submit the form again during this rejoin. The
`softap_fixture` receipt marks `station_reconnect=true` and includes the
current `station_dhcp_xid` and the pcap `capture_start_offset`. A passing
finalized report matches the ID to a complete station DORA after that offset
in the same capture. The guest may reuse a transaction ID after reset. Save a ZIP before each
reset if the previous generation's receipt is needed.

An imported Flash can boot directly in station mode. When generation one sends a
valid DHCP DISCOVER from the session's guest STA identity before answering the
SoftAP DHCP probe, the peer responds to that frame and records
`station_on_start=true`. This path requires the isolated STA DORA and ARP
response in the same new session, without a portal submission. The receipt
reports station connectivity only.

For StopWatch, request `runtime=esp32sim` and
`network={"profile":"stopwatch-open-softap-provisioning"}`. The board's
`runtimes.esp32sim.fixed_softap_profile` advertises support. The historical
`runtime=qemu-wifi` path uses `m5stopwatch` and its
`open-softap-stopwatch-provisioning` property. A configured ACL must grant
`network.softap.provision`. The fixture generates each session's identity and
accepts only `profile` and optional `capture_pcap:true`. It joins the original open `M5StopWatch-` setup SSID
whose suffix is derived from the guest AP address, reads the portal, submits one
fixed open lab credential through JSON `/submit`, reads `/done.html`, and sends
POST `/exit`. The original portal's association-test success is distinct from
DHCP: the original application disconnects after testing, saves the credential,
and starts its station manager after exit. PASS requires AP and STA DORA,
the four portal exchanges, an exit response preceding the final STA DHCP, and
station ARP. A proven same-session reset observes a fresh STA DORA/ARP without
resubmitting the portal. No NVS fixture is applied, and neither endpoint opens a
host IP socket. The original firmware, frames, capture, NVS CRC and reset evidence
are bound in the [cold provisioning result](evidence/2026-11-23-stopwatch-factory-provisioning/summary.json).

Cardputer ADV can use `runtime=qemu-wifi` with
`network={"profile":"cardputer-adv-local-time-fixture"}`. The guest joins
the open `fixturetest` AP and receives DHCP, DNS and SNTP through one
session-owned Unix socketpair. Only the fixed time-service names resolve.
The fixture has no host IP backend. A configured runtime ACL must grant
`network.sta.time.probe`. Set `withhold_ntp:true` for a control that keeps
DHCP and DNS active while withholding the time response. Packet capture is
mandatory and caller-supplied identity, paths and destinations are outside
this profile's contract. The `sta_time_fixture` network receipt covers
peer observations. Use the original guest's serial markers to prove it
accepted the time.

Classic ESP32 boards other than Core2 also accept
`runtime=qemu-wifi, network.profile=generic-observe`, with the board's native
`misc.esp32_wifi` MAC and the same explicit AP/security/network policy fields.
The original Atom Matrix factory image has exercised WPA2, DHCP, DNS and an
HTTP response through this path. Its fixed HTTP target returns 404; this is a
real peer response, not a passing factory verdict. A plain `qemu` session keeps
the on-chip MAC registers, DMA and IRQ available with its radio disabled and
no implicit test AP or host networking.

Core2 retains `qemu-wifi` and `qemu-ble` as compatibility runtimes when the
service starts with `M5_CORE2_RADIO_QEMU` pointing at a QEMU build containing
the classic ESP32 WiFi and Bluetooth models. The canonical combined paths are
`runtime=qemu-unified` with `profile=core2-unified` or
`profile=core2-native-hci`. The latter is the preferred stock-firmware path.
`profile=core2-native-vhci` is retained for GDB diagnosis and compatibility.
`M5_CORE2_WIFI_QEMU` remains a compatibility alias for existing deployments.

```json
{
  "device_id": "core2",
  "runtime": "qemu-wifi",
  "network": {
    "profile": "core2-openmac",
    "expected_markers": ["CORE2_WIFI_RESULT: PASSED"],
    "attempts": 5
  }
}
```

This is the same QEMU instance as the Core2 board lane, so framebuffer, serial,
QMP and QOM remain available while the stock WiFi driver runs. The model uses
the fixed test AP `myssid` and QEMU user networking. Core2 radio QEMU uses
deterministic `tcg,thread=single,tb-size=128` plus `icount` scheduling; `attempts` remains
a diagnostic retry setting, but retries are not used as evidence that a failed
first attempt was repaired.
For a Core2 `qemu-wifi` session, the service also recognizes the classic
UIFlow `deviceCfg` document in the firmware's `config` partition. When the
partition label/type, JSON schema, length prefix and checksum all match, the
request's `wifi_ssid` and `wifi_password` are applied only to the
session-isolated Flash copy before QEMU starts. The session records the base
and effective Flash SHA, `legacy_wifi_config_applied`, the partition
offset/size and hashed SSID; it does not expose the raw password. Firmware
without that exact schema remains byte-for-byte unchanged. This fixture makes
the guest's normal legacy `wifiCfg.auto_connect` path reachable; it does not
bypass guest WiFi code or broaden the RF/protocol claim.
The input must already be a complete, flash-sized merged image. The service
validates its SHA256, bootloader, partition table, app partitions and ESP32 chip
ID, then mounts that exact copy as the QEMU MTD drive without invoking esptool.
A partial image is rejected instead of being silently padded in this lane.
This runtime remains environment-gated and is not enabled without the
environment-selected patched QEMU.

The BLE controller bootstrap uses the same QEMU instance and guest UART/frame/
QOM paths:

```json
{
  "device_id": "core2",
  "runtime": "qemu-ble",
  "network": {
    "profile": "core2-ble-advertise",
    "expected_markers": [
      "CORE2_BLE_ACTIVE True",
      "CORE2_BLE_RESULT: PASSED"
    ],
    "attempts": 5
  }
}
```

This service profile proves stock UIFlow2 NimBLE activation, GAP configuration,
controller reset and advertising enable. Separate standalone runners now
bridge the same stock firmware's VHCI boundary to Bumble; the BLE-only runner
passes external NUS GATT 5/5 and the same-guest board+WiFi+public-network
variant passes 3/3. The canonical stock-firmware service path is
`qemu-unified/profile=core2-native-hci`; it requires a matching ELF, resolves
API/HLI hook addresses, and does not launch GDB. The legacy GDB-based path is
still available as `qemu-unified/profile=core2-native-vhci` for diagnosis and
compatibility.

The `core2-hci-gatt` profile exercises the separate HCI-offload lane:

```json
{
  "device_id": "core2",
  "runtime": "qemu-ble",
  "network": {
    "profile": "core2-hci-gatt",
    "attempts": 3
  }
}
```

The uploaded firmware must use the UIFlow2 HCI-UART test configuration with
the internal controller disabled. The service starts Bumble as an external
controller, connects QEMU's UART1 chardev to it, and uses a second peer to
scan, connect, discover NUS, subscribe, write and validate the guest notify.
The session remains one QEMU instance, so serial, frame, QOM and BLE evidence
are captured together. `/network` returns
`kind=m5stack-qemu-ble-hci-gatt-proof` and the evidence ZIP contains both
serial and `ble-probe.log`.

This is HCI offload. It does not claim a native ESP32 radio/controller model,
RF behavior, pairing/security or production throughput.

NanoC6 uses the same one-guest contract for board peripherals, QEMU C6 WiFi
and HCI-offload BLE:

```json
{
  "device_id": "nanoc6",
  "runtime": "qemu-ble",
  "ready_timeout_seconds": 60,
  "network": {
    "profile": "nanoc6-hci-ble",
    "attempts": 3
  }
}
```

The firmware is built with the C6 internal controller disabled and HCI UART1
on GPIO16/17. The USB-Serial-JTAG console remains on QEMU serial2; UART0 is
unused and UART1 is attached to Bumble. One QEMU C6 guest runs the
`misc.esp32c6.wifi` NIC, obtains DHCP through SLiRP, reaches the controlled
HTTP fixture, and completes the external Bumble NUS exchange. The service
injects GPIO9 press/release through QOM and captures WS2812/IR symbols.
`/network` returns
`kind=m5stack-nanoc6-board-hci-ble-qemu-proof` with unified WiFi and BLE checks.

Nesso N1 extends the same C6 unified lane to its full board peripheral set:

```json
{
  "device_id": "nesso-n1",
  "runtime": "qemu-unified",
  "ready_timeout_seconds": 120,
  "network": {
    "profile": "nesso-unified",
    "attempts": 3
  }
}
```

The service waits for the PI4IOE rail setup, injects BQ27220/AW32001 and
BMI270 QOM values, sends touch and key input, captures a nonblank/touch-redrawn
135x240 frame, checks SX1262 loopback, RMT IR and buzzer PCM, and waits for an
external Bumble peer to complete NUS scan/connect/subscribe/write/notify.
The same guest obtains DHCP, reaches the controlled HTTP fixture and keeps the
WiFi path active while the external peer completes the NUS exchange.
`/network` returns
`kind=m5stack-nesso-board-hci-ble-qemu-proof` with unified WiFi and BLE checks.

Core2 also has a combined WiFi and BLE profile through the same board/QMP/
UART1 instance:

```json
{
  "device_id": "core2",
  "runtime": "qemu-unified",
  "ready_timeout_seconds": 180,
  "network": {
    "profile": "core2-unified",
    "attempts": 3
  }
}
```

The image uses the Core2 HCI-UART build, QEMU `-m 0`, the OpenMAC
`misc.esp32_wifi` device, UART1 H4, a Bumble controller/peer and a controlled
HTTP endpoint on port `18089`. QOM is written while the guest runs.
The profile exercises display/touch, AXP2101, INA3221, MPU6886, PCF8563,
NS4168 speaker, SPM1423 microphone, WiFi DHCP/HTTP, public IPv4 DNS/HTTP and
external HCI-offload BLE NUS in one guest. Ten independent first attempts
passed 10/10 with no retry under deterministic TCG/icount scheduling. This is
simulation-only evidence and is not equivalent to physical cache/PSRAM timing.
The `core2-unified` service profile still uses HCI-offload. Stock VHCI runners
also pass external NUS GATT 5/5 and same-guest unified 3/3 without rebuilding
for UART HCI; they execute Bumble in place of the bit-exact Espressif BT
baseband/controller.

The preferred stock-firmware path is `core2-native-hci`:

```json
{
  "device_id": "core2",
  "runtime": "qemu-unified",
  "ready_timeout_seconds": 180,
  "network": {
    "profile": "core2-native-hci",
    "elf_artifact_id": "<matching-xtensa-elf-sha256>",
    "attempts": 1,
    "capture_pcap": true
  }
}
```

`elf_artifact_id` is mandatory and must point to the matching symbol ELF.
The service starts one `m5core2` guest with CLI `-m 0`, the OpenMAC WiFi NIC
and the QEMU `esp32-native-hci` device. QOM reports the resolved machine
memory as 8 MiB with `has_psram=true`; evidence keeps the CLI request and
effective value separate. Before launch it strictly resolves every
API-boundary, HLI queue, ATT trace and task-recycle address required by the
device arguments. No QEMU GDB endpoint is created. Event and ACL delivery use
the firmware HLI queue/IRQ; H2C ownership is isolated at
`API_vhci_host_send_packet`. A second Bumble peer performs NUS discovery,
subscription, write and notification readback.

The network evidence `runtime.memory` object records the requested CLI and
QOM-effective QEMU PSRAM size, the selected policy, and
`physical_cache_psram_timing=NOT RUN`. Native-controller profiles report
`cli_requested_psram_mib=0`; for Core2 the resolved
`effective_psram_mib=8` comes from the current `m5core2` QOM. The normal
ESP32 DRAM1 heap remains the architectural 4 MiB mapped window; the upper
4 MiB requires the modelled MMU bank switch. Other profiles report the CLI
model unless another board-specific resolution is documented.
This makes memory policy auditable without claiming physical PSRAM or cache
timing.

`/network` returns `kind=m5stack-core2-unified-qemu-proof`,
`profile=core2-native-hci`, and
`hci_transport=ESP32 native HCI device + HLI to Bumble`. The evidence ZIP
contains serial, peer log, frame, audio source PCM, QOM snapshot, pcap and
manifest. `HCI-4` passed five independent leases with
`gdb_bridge=false`; each lease also passed frame, QOM, WiFi DHCP/HTTP,
public DNS/HTTP and external NUS GATT:
[`hci4-service-5x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-service-5x.json).
For two simultaneous cold starts, `0008` keeps two real guest HCI-event
buffers and two ACL mbufs preallocated while CPU0 is idle. Two independent
`4×120s` gates pass `8/8`; every lease records 36 events and 9 ACLs on the
fast path, HLI `45/45`, `hli-errors=0`, no scheduler reset and no panic.
The observed Command Status receive-to-HLI delay falls from about `3.660s`
to `0.328s`. Two additional three-instance `3×120s` gates pass `6/6`.
The first four-instance `4×120s` batch is explicitly `1 PASS / 3 FAIL`: one
lease reports `hli-errors=1` and `hli-prealloc-failures=2`, while two leases
panic before READY in NimBLE `ble_hs_hci_process_ack` at `0x402630cc`.
After retaining that failure, `0009` expands the real guest reserve from two
event/two ACL objects to eight event/four ACL objects. Two independent
four-instance `4×120s` batches then pass `4/4` each (`8/8`), ending with QOM
spare depth `8/4`, HLI `45/45`, 36 events/9 ACLs and zero
errors/reset/panic. One passing first-batch lease records two transient refill
failures before recovery; the confirmation batch records none.
For unified profiles, the external BLE peer scan window follows the session
readiness budget within `40–120s`; the former fixed `40s` window expired
before guest BLE initialization under three-instance startup load.
This remains functional virtual-device evidence, not a bit-exact Espressif BT
controller/baseband or hardware/RF result. The API/HLI/trace hook offsets are
pinned to the validated UIFlow2 v2.5.3 build; `elf_artifact_id` must come from
that exact firmware build. Another Core2 firmware build is `NOT RUN` even when
the ELF exposes the same symbol names.

Use the reconnect fields when the same peer process must prove more than one
GATT lifecycle:

```json
{
  "device_id": "core2",
  "runtime": "qemu-unified",
  "network": {
    "profile": "core2-native-hci",
    "elf_artifact_id": "<matching-xtensa-elf-sha256>",
    "ble_reconnect_cycles": 121,
    "ble_reconnect_delay_seconds": 2
  }
}
```

The stock Core2 guest passes 121 cycles in each of three independent
artifact-bound leases. Earlier 20, 30, 60 and 120-cycle gates each passed
`3/3`. The former failure was a stale ACK caused by the Bumble compatibility
layer returning Command Status for the no-response
`HCI_Host_Number_of_Completed_Packets (0x0c35)` command. The fields still
describe the peer workload and must be verified per firmware/runtime.

The legacy `core2-native-vhci` profile remains available for diagnosis:

```json
{
  "device_id": "core2",
  "runtime": "qemu-unified",
  "network": {
    "profile": "core2-native-vhci",
    "elf_artifact_id": "<matching-xtensa-elf-sha256>",
    "attempts": 1,
    "capture_pcap": true
  }
}
```

It starts a QEMU GDB endpoint and uses the supervised bridge for pause,
callback injection and synthetic return. That path passed one service lease
but only `1/2` repeated leases, so it must be labeled diagnostic/compatibility
and is not the preferred production profile.

The StickS3 unified profile closes WiFi and BLE in that same instance:

```json
{
  "device_id": "sticks3",
  "runtime": "qemu-unified",
  "ready_timeout_seconds": 60,
  "network": {
    "profile": "uiflow2-sticks3-unified",
    "attempts": 2
  }
}
```

The uploaded image must contain the repository's unified StickS3 probe and the
UIFlow2 HCI-UART test configuration. The service starts one QEMU `m5sticks3`
guest with the ESP32-S3 WiFi MAC/DMA NIC, routes UART1 H4 to Bumble, and starts
a controlled HTTP endpoint on port 18080. `/network` returns
`kind=m5stack-sticks3-unified-qemu-proof`; the evidence ZIP includes the frame,
audio PCM, QOM snapshot, serial, BLE peer log, HTTP request record and network
evidence.

This profile proves a functional open virtual AP on one fixed channel and an
HCI-offload BLE controller. It does not claim WPA2/WPA3, native S3 RF/PHY,
RF-range/security behavior or a native ESP32-S3 Bluetooth controller model.

`network.ble_peer_role` defaults to `central`, preserving the existing
external scan/connect/NUS observer. The `peripheral` fixture is admitted for
CoreS3 and Cardputer-ADV: the session-owned Bumble peer advertises `M5-API`,
registers a real Nordic UART Service, requires the guest to enable the TX
notification CCCD, verifies the exact profile payload written by the guest,
and sends `ACK:` plus those bytes through ATT. This role supports one exchange
and rejects reconnect cycles above one or post-pass continuity. Its own
advertising, connection, subscription, write and notification markers are
retained in the same evidence ZIP; they do not pretend to be central-role
observations. Guest reception remains a separate serial oracle. The peer
uses the service interpreter and `M5_PYTHON_DEPS` (fallback `.work/py`), plus
the inherited Python path; dependencies must match that interpreter.

CoreS3 uses the same one-guest contract:

```json
{
  "device_id": "cores3",
  "runtime": "qemu-unified",
  "ready_timeout_seconds": 60,
  "network": {
    "profile": "uiflow2-cores3-unified",
    "attempts": 2
  }
}
```

The CoreS3 image exercises the 320x240 display, touch redraw, AXP2101 power
state, BMI270 IMU, AW88298 speaker PCM, WiFi scan/association/DHCP and a
controlled HTTP request on port `18081`, plus HCI-UART BLE
NUS discovery/subscription/write and notification. `/network` returns
`kind=m5stack-cores3-unified-qemu-proof`; the evidence ZIP includes the frame,
audio PCM, QOM snapshot, serial, BLE peer log, HTTP request record and network
evidence.

Cardputer ADV uses the same one-guest contract:

```json
{
  "device_id": "cardputer-adv",
  "runtime": "qemu-unified",
  "ready_timeout_seconds": 60,
  "network": {
    "profile": "uiflow2-cardputer-adv-unified",
    "attempts": 2
  }
}
```

The Cardputer image exercises the 240x135 display, TCA8418 keyboard redraw,
BMI270 IMU, ES8311/NS4150B speaker PCM, WiFi scan/association/DHCP and a
controlled HTTP request on port `18082`, plus HCI-UART BLE NUS
discovery/subscription/write and notification. UART1 uses GPIO15/16 because
GPIO33-38 drive the display; BLE payloads stay within the default attribute
length.

StopWatch uses the same one-guest contract:

```json
{
  "device_id": "stopwatch",
  "runtime": "qemu-unified",
  "ready_timeout_seconds": 60,
  "network": {
    "profile": "uiflow2-stopwatch-unified",
    "attempts": 2
  }
}
```

The StopWatch image exercises the 466x466 CO5300 display, CST820 touch,
M5PM1 power telemetry, M5IOE1 G10/AW8737A amplifier state, BMI270 IMU,
ES8311 I2S speaker PCM, WiFi scan/association/DHCP and a controlled HTTP
request on port `18083`, plus HCI-UART BLE NUS discovery/subscription/write
and notification. StopWatch routes PA enable through M5IOE1, not M5PM1; the
device-state expander probe reads the real G10 output state.

AtomS3R uses the same one-guest contract:

```json
{
  "device_id": "atoms3r",
  "runtime": "qemu-unified",
  "ready_timeout_seconds": 60,
  "network": {
    "profile": "uiflow2-atoms3r-unified",
    "attempts": 2
  }
}
```

The AtomS3R image exercises the 128x128 display, GPIO41 button, BMI270,
BMM150, LP5562 RGB PWM, WiFi scan/association/DHCP and a controlled HTTP
request on port `18084`, plus HCI-UART BLE NUS discovery/subscription/write
and notification.

PaperColor uses the same one-guest contract:

```json
{
  "device_id": "papercolor",
  "runtime": "qemu-unified",
  "ready_timeout_seconds": 60,
  "network": {
    "profile": "uiflow2-papercolor-unified",
    "attempts": 2
  }
}
```

The PaperColor image exercises the 400x600 Spectra 6 display, GPIO buttons,
M5PM1 power, SHT40, ES8311/AW8737A audio, WiFi scan/association/DHCP and a
controlled HTTP request on port `18085`, plus HCI-UART BLE NUS
discovery/subscription/write and notification. GPIO43 is the e-paper DC pin,
so the probe routes its audit UART output through GPIO44/45.

PaperMono uses the same one-guest contract:

```json
{
  "device_id": "papermono",
  "runtime": "qemu-unified",
  "ready_timeout_seconds": 60,
  "network": {
    "profile": "uiflow2-papermono-unified",
    "attempts": 2
  }
}
```

The PaperMono image exercises the 480x800 four-gray SSD1677 display, FT6336
touch, GPIO keys, M5PM1/IP2315 power and charging state, BMI270, RX8130,
RGB LED, GPIO42 speaker, WiFi scan/association/DHCP and a controlled HTTP
request on port `18086`, plus HCI-UART BLE NUS discovery/subscription/write
and notification.

StackChan uses the same one-guest contract:

```json
{
  "device_id": "stackchan",
  "runtime": "qemu-unified",
  "ready_timeout_seconds": 60,
  "network": {
    "profile": "uiflow2-stackchan-unified",
    "attempts": 2
  }
}
```

The StackChan image exercises the 320x240 ILI9342 display, FT6336 and Si12T
touch, GC0308 camera, BMI270/BMM150, AXP2101/AW9523/M5IOE1, INA226, LTR553,
PCF8563, two SCS servos, ES7210/AW88298 audio, ST25R3916 NFC and RMT IR,
together with WiFi DHCP/HTTP on port `18087` and UART2 HCI BLE NUS. UART1
remains the servo bus; UART2 uses GPIO31/32 to avoid the camera, audio and
servo pins. The service pauses the guest at the post-driver IMU setup marker,
injects the configured peripheral state, and resumes it before readiness.
Its evidence ZIP also retains microphone source PCM and NEC IR capture.

StamPLC uses the same one-guest contract:

```json
{
  "device_id": "stamplc",
  "runtime": "qemu-unified",
  "ready_timeout_seconds": 60,
  "network": {
    "profile": "uiflow2-stamplc-unified",
    "attempts": 2
  }
}
```

The StamPLC image exercises the 240x135 ST7789 display, keys/RGB,
AW9523 relay/input banks, INA226, LM75, RX8130, TWAI CAN, PWR-485 and the
G44 buzzer together with WiFi DHCP/HTTP on port `18088` and UART1 HCI BLE.
UART2 remains the PWR-485 bus on G0/G39/G46; UART1 HCI uses the documented
custom G40/G41 pins.

State machine:

```text
provisioning -> flashing -> booting -> running
                                  \-> failed
any active state -> stopping -> stopped / failed
```

`POST /api/v1/sessions` is asynchronous and returns `202 Accepted` while the
session is provisioning. Poll the session or call `wait`.

Stop is also valid during provisioning, flashing or booting. If the current
resource transaction has not left its slow preparation/launch boundary within
the stop lock wait, the response is `state: stopping, stop_pending: true`.
This acknowledgement contains the required session/device/state fields and
selected identity/worker metadata; optional live fields may be absent. Poll
`GET /sessions/{id}` until terminal. Pending cancellation continues to occupy
capacity and its worker lease, and does not purge files or release Flash early.
The transaction owner completes cleanup automatically; repeated stop is safe.

Purge intent is monotonic. A later explicit `retain_flash=false` can narrow an
earlier retention request, including during teardown; an internal/default
retry preserves the first retention choice. Delayed purge runs after cleanup,
and DELETE does not forget a still-stopping session. Cancellation cannot
transition back to booting/running. Cleanup or lease-release uncertainty keeps
the session stopping; the service does not assert successful termination.

`running` means the QEMU process and QMP control channel are alive. It does
not guarantee that the application reached its first frame or a serial marker.
For application-level readiness, provide `ready_marker` in the create request
or call `/wait`, then inspect serial and/or `/frame.png`.

`M5EMU_UART_REPL_READY` belongs only to the service-composed `uiflow-live`
bootstrap (`program_mode="uiflow-live"`). Stock/community BINs do not print it,
so a marker wait on an unmodified image can only time out. Use frame readiness
(`ready.frame_nonblank`), an application-specific serial marker, or a
`uiflow-live` session for those images.

Plain `runtime=qemu` on CoreS3, Cardputer, Cardputer ADV, StopWatch, StickS3 and Core2
enables the emulated I2S DMA completion path and session-owned speaker PCM
capture by default. A generated one-second 440 Hz microphone fixture uses
16 kHz signed 16-bit little-endian PCM. CoreS3 uses two identical interleaved
channels and the other profiles use mono, matching each board's native
microphone input. It is an explicit virtual input source, with bytes/hash and
provenance in the evidence ZIP. The six listed plain profiles receive this
default. Speaker capture retains each board's native output format.
Playback completion still requires guest and controller observations; source
preparation alone is not a functional PASS.

Audio data-plane tests can additionally provide a narrow, trusted-local `runtime_env`
object when creating a session:

```json
{
  "device_id": "cores3",
  "firmware_id": "<firmware-id>",
  "runtime_env": {
    "M5SW_I2S_DMA_IRQ": "1",
    "M5SW_I2S_PCM_FILE": "/private/tmp/session/speaker.pcm",
    "M5SW_I2S_RX_PCM_FILE": "/private/tmp/session/microphone.pcm"
  }
}
```

Cardputer ADV QEMU sessions start with the bare board. To mount the optional
Cap CC1101 at boot, pass `{"M5SW_CARDPUTER_ADV_CAP_CC1101": "1"}` as
`runtime_env`. This mounts both the CC1101 and ST25R3916 on the expansion
connector.

For native StickS3 `runtime=qemu` with patch `0173`, set
`runtime_env={"M5SW_USB_SERIAL_JTAG_CAPTURE":"1"}` to attach a virtual
host to the fixed USB Serial/JTAG CDC IN endpoint. The service captures
guest bytes in the session-owned `usb-serial-jtag.log` evidence ZIP member
when `include=serial` and `serial.read` are allowed. The `/serial` endpoint
still reads UART0. The capture lane advances SOF and guest timers on an
instruction-counted virtual clock with both virtual CPUs. Key taps use a
450 ms guest-clock pulse. This opt-in covers transmit capture from the fixed
controller. USB OTG, USB Serial/JTAG input and the JTAG channel are separate.

Core2 board-revision probes may additionally set
`M5SW_CORE2_PMIC=axp192` or `M5SW_CORE2_PMIC=axp2101`. Only
`M5SW_CARDPUTER_ADV_CAP_CC1101`, `M5SW_USB_SERIAL_JTAG_CAPTURE`,
`M5SW_CORE2_PMIC`, `M5SW_ESPNOW_LOOPBACK`,
`M5SW_ESPNOW_PEER_LOCAL_PORT`, `M5SW_ESPNOW_PEER_REMOTE_PORT`,
`M5SW_ESPNOW_PEER_PMK`, `M5SW_ESPNOW_PEER_LMK`,
`M5SW_ESPNOW_PEER_FABRIC`, `M5SW_ESPNOW_PEER_PUBLIC_MAC`,
`M5SW_ESPNOW_PEER_TX_PN_START`, `M5SW_ESPNOW_PEER_TRACE`,
`M5SW_I2S_DMA_IRQ`, `M5SW_I2S_PCM_FILE`,
`M5SW_I2S_RX_PCM_FILE`, `M5SW_I2S_TRACE`, `M5SW_RMT_TX_FILE`,
`M5SW_RMT_RX_FILE`, `M5SW_RMT_TRACE`, `M5SW_INPUT_TRACE`,
`M5SW_FT_TRACE`, `M5SW_I2C_TRACE`, `M5SW_CAMERA_TRACE`,
`M5SW_GDMA_TRACE`, `M5SW_GPSPI_TRACE`, `M5SW_LCD_TRACE`, and
`M5SW_SPI_XFER_TRACE` are accepted.
The camera/GDMA/GP-SPI/RMT trace keys accept only the
string `"1"`; omit them to disable tracing. They enable existing controller
diagnostics in the session's retained QEMU stderr and do not accept paths.
This is a
trusted-workstation control surface; do not expose it to untrusted tenants.
Explicit diagnostic microphone overrides are labeled separately with unknown
format until independently verified. Their arbitrary host files are not copied
into the evidence ZIP as if they were the generated fixture.

ESP-NOW external peer fixtures set both loopback UDP ports as a pair and cannot
combine them with `M5SW_ESPNOW_LOOPBACK`. Optional
`M5SW_ESPNOW_PEER_PMK` and `M5SW_ESPNOW_PEER_LMK` enable the key-bound CCMP
bridge; each must contain exactly 32 hexadecimal characters and both must be
present. These values are passed to QEMU but are returned as `<redacted>` in
session snapshots and are not written to persisted session JSON. The generated
guest probe may still contain its own fixed test keys, so callers must keep that
source and raw evidence in trusted-local storage when stronger secrecy is
required. `M5SW_ESPNOW_PEER_FABRIC=1` enables the three-guest fabric;
`M5SW_ESPNOW_PEER_PUBLIC_MAC` supplies a 12-hex-digit synthetic identity and
is likewise redacted. `M5SW_ESPNOW_PEER_TX_PN_START` is a decimal 48-bit
test seed used to validate fail-closed PN exhaustion and rekey behavior.

A session that omits `storage` gets a fresh writable copy of an empty 64 MiB
FAT32 card when its selected runtime supports the board's SD slot. Send
`"storage": null` to start without a card. An explicit image or filesystem
fixture takes precedence.

Devices whose `features.storage` is true accept a content-addressed raw SD
image through `storage.sd_image_artifact_id` in the session request:

```json
{
  "device_id": "papermono",
  "firmware_id": "<firmware-id>",
  "storage": {
    "sd_image_artifact_id": "<sha256-artifact-id>"
  }
}
```

The service validates that the target device has a modeled SD card, copies
the artifact into the session directory and re-hashes the isolated copy.
Core2, CoreS3, Cardputer, Cardputer-ADV, PaperColor and PaperS3 use
the board-wired SPI SD endpoint and report `interface: spi`. PaperDIY also
reports `interface: spi` when its native QEMU exposes the read-only
`sd-card-detect-model` machine property. At startup its GPIO48 reads low
with attached media and high with an empty slot. Older binaries advertise
`features.storage: false` for PaperDIY and return `409 storage_not_supported`
on SD attachment requests. Attach the image at session creation. Legacy QEMU
SDMMC profiles report `interface: sdmmc` and attach the block backend with
`-drive if=sd,format=raw` using a power-of-two image size.
SPI profiles attach the image only to the native SPI endpoint.
The separate `runtime=network` diagnostic lane rejects SD fixtures with
`409 storage_not_supported`. The source artifact stays immutable.

Tab5 attaches raw media to the esp32sim SDMMC slot 0 and shares the card
with the board's SPI socket wiring. Supply `storage.sd_image_artifact_id` to
a normal Tab5 session. The card size must be a nonzero multiple of 512 KiB.
The service attaches a writable session copy and reuses it on guest reset.
The C6 ESP-Hosted companion uses slot 1. After a retained stop, use the
same inventory and export endpoints to inspect or reuse the modified image.
`fixtures.sd.admission=eligible` reports readiness for this attachment.
[Native same-card SPI/SDMMC validation](validation-ledger.md#2026-12-11-tab5-原生音频sdmmc-与默认路由).
Session snapshots, persisted records and evidence bundles
expose the artifact SHA, size, interface and session-isolated copy boundary.
`platform/tools/sd_image.py` creates deterministic FAT32+MBR or FAT16
superfloppy fixtures for reproducible storage-dependent firmware tests.
FAT32 defaults to 512-byte clusters. For 66–96 MiB FAT32 images, use
`--sectors-per-cluster 2` to create 1,024-byte clusters.
FAT16 defaults to 2 KiB clusters. For a 64 MiB card with 16 KiB clusters, use
`--format fat16-superfloppy --size-mib 64 --sectors-per-cluster 32`.
The tool checks the FAT cluster count before creating an image.

A PaperDIY backend advertising `fixtures.sd.hotplug: true` accepts
`storage.sd_initially_ejected: true` with the SD artifact and `runtime: qemu`.
The card starts ejected. Omitting the field keeps the regular attached-media boot.
On an active session use `POST /sessions/{id}/qom` with
`{"path":"/machine/et047tc1","property":"sd-card-present","value":true}` to
insert the prepared card, or `false` to eject it. The same path and property
on `GET /sessions/{id}/qom` report presence. A write requires `input.write`.
Insertion without prepared media returns `409 sd_media_not_prepared`.
An unsupported board or older backend rejects the hot-plug request with
`409 sd_hotplug_not_supported`. Complete and unmount guest filesystem writes
before ejecting. Ejection clears SPI transaction state, raises GPIO48 and
leaves the session-owned image available for reinsertion or stopped export.
The session cannot swap to a different image at runtime.

`GET /sessions/{id}/storage/sd/write-stamp` samples the metadata of an attached
writable native SD image when the device reports `fixtures.sd.write_stamp: true`.
The esp32sim Tab5 preflight advertises write stamps for eligible SDMMC fixtures.
Existing coverage also includes SPI on Cardputer, Cardputer ADV and PaperDIY
with the native hot-plug model, plus SDMMC on legacy Tab5 esp-emu sessions. It requires
`storage.read` under a runtime ACL. The response binds a decimal nanosecond
modification stamp to the session, composed firmware, source SD artifact and
opaque media identity. A regular file, the expected size and a running guest
are required. An ejected PaperDIY card returns `409 sd_media_ejected`. A
PaperDIY presence command or Tab5 API reset invalidates the prior media
identity, including when it preserves the same image.

Compare a quiet baseline and a post-input sample with the same media identity
to observe flushed writes during that interval. The stamp includes background
writes. To attribute a write to an action, check guest output and, where
applicable, the stopped image's FAT inventory. Read counters are separate.

`GET /sessions/{id}/storage/sd/read-stats` samples the native SPI SD controller
on Cardputer and Cardputer ADV with plain `qemu` or an esp32sim runtime
advertising `spi-sd-read-stats`. It requires
`storage.read` under a runtime ACL. One controller snapshot reports
`schema_version: 1`, `media_present`, `reset_generation`, `accepted_cmd17`,
`accepted_cmd18` and `completed_blocks`. The command counters count accepted
single-block and multi-block read commands. `completed_blocks` counts full
read blocks transmitted by the controller. The response carries no sector
contents or filenames.

The receipt includes `session_id`, `device_id`, `firmware_sha256`, `runtime`, an
opaque `runtime_generation`, the admitted `source_artifact_id`, an opaque
`media_id` and `attachment_generation`. Compare samples with matching session,
firmware, runtime, media, attachment and reset generations. An increase shows
controller reads during that interval. Use guest or application evidence to
identify a particular file or operation. A confirmed empty slot reports
`media_present: false`, null source and media IDs and zero read counters.

An older QEMU binary without the counters or an unsupported device/runtime
returns `409 sd_read_stats_unsupported`. An inactive session, QEMU transport
failure or reattached session without its original media identity returns
`409 sd_read_stats_unavailable`. Malformed counters and conflicting attachment
metadata return `409 sd_read_stats_invalid`. The counter property is unavailable
through generic QOM reads and snapshots.

Stop the guest with `purge=0` before inspecting or exporting its writable SD
disk. Both endpoints require `storage.read` when runtime ACL is configured.
`GET /sessions/{id}/storage/sd` reports the current disk SHA-256, original
artifact ID, and bounded FAT directory and file-hash metadata. It recognizes a
whole-card FAT volume or FAT primary partitions in an MBR. Unsupported formats
return an explicit inventory error. File contents are absent from the listing.

`POST /sessions/{id}/storage/sd/export` stores the stopped session's SD bytes
as an immutable artifact. Set a later session's `storage.sd_image_artifact_id`
to the returned `artifact_id` to attach a fresh writable copy. Repeated
exports of identical bytes return the same artifact ID. The published
`sha256` identifies exported bytes and `source_artifact_id` identifies the
original upload, which remains unchanged. Session history and artifact
retention use the existing service limits. Active, unavailable and absent media
return 409. A session removed by purge returns 404.

An internal data partition accepts an exact filesystem image through
`storage.filesystem`. It can be used without a modeled SD-card slot.

```json
{
  "device_id": "cardputer",
  "firmware_id": "<firmware-id>",
  "storage": {
    "filesystem": {
      "format": "spiffs",
      "partition_label": "storage",
      "image_artifact_id": "<sha256-artifact-id>"
    }
  }
}
```

Use `littlefs` with a compatible ESP-IDF LittleFS data partition or a
recognized UIFlow2 `vfs`, and `spiffs` with compatible SPIFFS data. The
8-bit partition subtype, expected format and explicitly selected label
must agree. The fixture must be the same size as the partition and its
format and geometry must pass host validation. The service rejects signed
or encrypted firmware, read-only targets, conflicting managed UIFlow
bootstraps and unsupported lanes. When restoring a clean radio boot
attempt, it reapplies the same fixture before NVS or Wi-Fi overrides.
Rebooting the same running session retains guest writes in its own flash.

On admitted boards, the default esp32sim session applies the fixture when
the pinned runtime advertises `flash-snapshot`. Tab5 returns 409 for this field.

The session and evidence `storage.filesystem` receipt binds the original
firmware, target partition and fixture SHA-256, offset/size, geometry and
effective preboot flash SHA-256. `status: PREPARED` confirms the overlay only.
Observe the guest's mount, reads and writes separately. Additional fixture
or guest bytes are not embedded in the receipt.

After the guest has flushed or unmounted the fixture, stop with `purge=0`
and `retain_flash=1`. `GET /sessions/{id}/storage/filesystem` returns the
retained partition's bounded directory and file-hash metadata, together with
its label, original fixture artifact, offset, size, format and SHA-256.
With `?include_source=1`, the response also contains `source_filesystem` in the
same inventory format. The service checks the source bytes against the
applied fixture SHA-256, partition size and geometry. Use both inventories
to identify new or changed files. If the original artifact expired or no
longer matches its identity, the opt-in comparison returns 409. The default
inventory still works from the retained Flash.
`POST /sessions/{id}/storage/filesystem/export` returns the same identity and
an immutable `artifact_id` for only those partition bytes. Provide that ID in
`storage.filesystem.image_artifact_id` on a later session. The later session
receives a fresh mutable copy. The original firmware and original fixture
are preserved.

Both endpoints require `storage.read` and `flash.read` when the runtime ACL
is configured. They read the partition bound during fixture admission and
reject live guests, missing Flash, or an unverified filesystem geometry.
Release retained Flash when the export is complete with
`DELETE /sessions/{id}?purge=0&retain_flash=0`.

Firmware that expects first-boot or provisioned NVS data can attach a complete
NVS partition without changing the firmware artifact:

```json
{
  "device_id": "atoms3r",
  "firmware_id": "<firmware-id>",
  "nvs": {
    "partition_label": "nvs",
    "image_artifact_id": "<sha256-artifact-id>"
  }
}
```

The service parses the firmware partition table, requires an NVS partition
(type `data`, subtype `nvs`) with the requested label, and requires the
artifact size to equal the partition size. It then copies the source firmware
to the session, writes the NVS bytes only into that isolated copy, and records
both the base firmware SHA and effective Flash SHA. The source firmware and
NVS artifacts are never modified. Session snapshots and evidence include the
partition label/offset/size, NVS fixture SHA and overlay boundary. A QEMU
retry restores the clean firmware copy and reapplies the same NVS fixture.
The request field is `nvs.image_artifact_id`; `partition_label` defaults to
`nvs`. NVS fixtures are accepted only by QEMU guest runtimes: `qemu`,
`qemu-wifi`, `qemu-ble` and `qemu-unified`. The separate `runtime=network`
diagnostic lane and the Tab5 backend reject `nvs` with `409
nvs_not_supported`, because neither executes the requested session-isolated
guest Flash path.

`platform/tools/nvs_image.py` creates deterministic NVSv2 fixtures containing
namespace and string values. Its encoder is checked byte-for-byte against
`esp-idf-nvs-partition-gen 0.3.0`. NVS provisioning data is a runtime fixture,
not a firmware-quality PASS; tests must still distinguish missing user data,
WiFi security behavior, cloud credentials and headless/application behavior.
The OpenAI comparison reaches DNS/TCP with both Open and WPA2-PSK fixtures.
Its third control uses a wrong WPA2 password and verifies M2 MIC rejection,
deauthentication, retry and no DHCP. This closes the former `RUNTIME-05`
WPA2 model gap for the validated pairwise/unicast path.

Network sessions use a validated scenario:

```json
{
  "device_id": "sticks3",
  "firmware_id": "<firmware-id>",
  "runtime": "network",
  "network": {
    "profile": "esp-idf-http",
    "timeout_seconds": 45
  }
}
```

Profiles are:

- `esp-idf-http`: WiFi, DHCP and a controlled complete HTTP/TCP download;
- `esp-idf-smoke`: WiFi, DHCP and the upstream comprehensive smoke suite;
- `idf-dns-udp`: WiFi, DHCP, host-forwarder DNS and a controlled UDP round
  trip against a disposable host peer;
- `esp-idf-coex`: the upstream NimBLE/WiFi coexistence application plus an
  external Bumble GATT connect/write/readback while WiFi remains active;
- `uiflow2-sticks3`: UIFlow2 network/BLE probe. BLE requires a matching ELF
  uploaded as an artifact and referenced by `elf_artifact_id`.
- `generic-observe`: runs an arbitrary compatible image for the requested
  timeout window. With no `expected_markers` the result is `PARTIAL` and
  proves only that the process/serial path ran; add up to 16 marker strings to
  obtain an application-level PASS/FAIL assertion. Add
  `net_mode=user,restrict=yes` for untrusted firmware. When `ble=true`, the
  profile runs an external Bumble observer and requires
  `elf_artifact_id`; successful BLE requires GATT discovery, subscription,
  write, and guest-side delivery.

#### Native STA fixture peers

A `runtime=qemu-wifi` session can provision controlled peers in its private
Linux namespace. Set `network.http_fixture=true` on `generic-observe` or
`core2-openmac` for a
fixed HTTP body of `M5_NATIVE_STA_BODY_V1\n` at guest address `10.0.2.2:18192`.
Both profiles leave the HTTP peer off by default. To add a deterministic UDP peer,
set `network.udp_fixture` to an object with a high `port`, `request_hex` and
`response_hex`. Each payload is 1–512 bytes of hex. The peer binds only the
namespace loopback and replies only to an exact request. Both peers require
`policy.isolation=namespace` with `egress=lab-only` or `egress=allowlist`.
The allowlist adds only the specific protocol and fixture port on the guest
gateway. Controlled DNS remains available through `egress=allowlist` and
`dns=controlled` with the existing allowed-name policy.

On the exact native Core2 machine, the explicitly configured classic radio
runtime advertises `native_network.sta.profile=core2-openmac` and
`native_network.sta.http_fixture=true`. Core2 HTTP requires Open Wi-Fi and
allows only the implicit local fixture endpoints, with no forwarding, CNAME
or domain suffix rules. Session creation checks worker namespace capability
independently from the board capability.

The network response and evidence ZIP record the UDP peer's sent and ignored
datagram counts and hashes of the two configured payloads. Check the same
guest's serial or application data plane to prove it consumed the response.
PCAP headers and reverse-direction counts are passive transport observations.

Cardputer and Cardputer ADV `generic-observe` sessions can also opt into
`network.http_post_fixture` and `network.tcp_fixture`. Each takes exactly
`request_hex` and `response_hex`, with 1–512 bytes in each. The HTTP peer at
`10.0.2.2:18193` accepts `POST /native-sta-post` with `Host: post.native-sta.test`
and one bounded `Content-Length` body. The socket peer at `10.0.2.2:19193`
exchanges one frame each way, using a two-byte unsigned big-endian length and
the indicated bytes. Both send the configured response only for an exact
request. Existing GET, DNS and UDP peers can run in the same session.

These two peers require `runtime=qemu-wifi`, pcap capture and a Linux namespace
with `egress=allowlist` and only the local fixture endpoints. Admission rejects
host forwarding, domain suffix/DNS CNAME rules and extra egress endpoints.
The `/network` response and evidence ZIP include listener availability, peer
connection observations, match/reply counts and observed payload digests.
Fixture payloads are omitted from session metadata and these receipts. Guest
readback is an independent application assertion. The namespace receipt records
requested listener closure on teardown.

#### Firmware-created SoftAP and provisioning portal

`generic-observe` can join a SoftAP created by the firmware and expose selected
TCP/UDP guest ports on loopback for provisioning review:

```json
{
  "device_id": "sticks3",
  "firmware_id": "<firmware-id>",
  "runtime": "network",
  "network": {
    "profile": "generic-observe",
    "timeout_seconds": 120,
    "expected_markers": ["PROVISIONING_READY"],
    "firmware_ap_password": "<firmware-ap-password>",
    "hostfwd": [
      {
        "protocol": "tcp",
        "host_port": 18080,
        "guest_port": 80
      }
    ]
  }
}
```

While the session is running, the reviewer can open
`http://127.0.0.1:18080/` or drive the portal from an automated HTTP client.
The host address is fixed to `127.0.0.1`; callers cannot bind a forward to the
workstation LAN. Host ports must be in `1024-65535`, guest ports in `1-65535`,
and duplicate `protocol`/`host_port` pairs are rejected. A session accepts at
most eight forwards.

`firmware_ap_password` is optional. When omitted, esp-emu uses
`wifi_password`; an explicit empty string selects an open AP. Both passwords
are redacted from persisted session JSON, command evidence and serial logs.
The engine supports open and WPA2-PSK firmware APs. WPA3-SAE-only and hidden
SSIDs are `NOT RUN`. TCP `hostfwd` reaches the firmware AP while that path is
up and otherwise uses the station path; UDP `hostfwd` reaches only the station
path.

This path drives the real guest portal and can prove its HTTP behavior. It does
not emulate a physical phone OS, captive-portal detection, mDNS discovery or
RF behavior, and it does not provide framebuffer/input from the same guest.
Keep those boundaries explicit in firmware-review evidence.

For `qemu-wifi`, `qemu-unified` and legacy `qemu-ble` sessions,
`GET /sessions/{id}/network` recomputes evidence from the current serial and
peer logs. Live session snapshots refresh non-PASS network evidence, and stop
captures the final evidence before terminating the guest. A stopping session
therefore retains the markers observed at the end of its run instead of the
initial empty-serial `PARTIAL` result. For a unified session this endpoint
describes the radio slice of the same guest; frame, input, device-state and
audio evidence remain attached to the same session and evidence ZIP.

For `qemu-wifi`, `native_data_plane` reports passive IPv4 transport evidence
from the session's own Ethernet pcap. After the session stops, read
`GET /sessions/{id}/network` again to obtain the finalized receipt.

The open SoftAP fixture includes a `softap_fixture` receipt and the session
ZIP includes `network/softap-fixture.json`. An active peer can complete its
fixed exchange before the capture finalizes. The network result reaches
`PASS` when both that peer and the finalized same-session capture support
DHCP and bidirectional HTTP. A service reset interrupts the current exchange
and increments the peer generation after QEMU resets. The capture retains
traffic across resets. Stopping releases the peer and retains the last
generation's receipt. After a control service restart, the old anonymous
socketpair cannot be adopted and the service fences the interrupted session.

```json
{
  "schema_version": 1,
  "scope": "same-session-native-ipv4-transport",
  "source": "ethernet-pcap",
  "capture_state": "finalized",
  "capture_sha256": "8093d0d0dca631b3dce244ed9cfaf73823633fe50e1ca1f1c085d55a2878b8b1",
  "dhcpv4": {"completed_dora_transactions": 1, "leased_address_count": 1},
  "tcp": {"bidirectional_payload_flows": 1},
  "udp": {"bidirectional_payload_flows": 0}
}
```

`finalized` binds the counters to a complete, supported capture. `capturing`
and `unavailable` return a null digest and zero default counters. Only a
finalized zero describes the contents of a capture. DHCPv4 counts require an
ordered discover, offer, request and acknowledgment for one transaction with
a consistent lease. TCP and UDP counts require payload in both directions on
exactly reversed IPv4 address and port pairs with one leased address. UDP
counts exclude DHCP control traffic. The receipt contains counts and a hash.
Application operations still require their own same-session assertions, and
the existing network status and profile checks retain their meaning.

`network.net_mode` accepts `user` or `user,restrict=yes`. Validated test
profiles default to `user`; callers may explicitly select restricted mode.
Use `user` for unrecognized firmware only inside a disposable VM.

`network.console_mode` accepts `auto`, `uart0` and `usb-jtag`.
`generic-observe` uses the device's matrix `network_console` value when one is
declared; ESP32-C6 UIFlow2 entries currently use `usb-jtag`. Other generic
devices default to `auto`. Validated lane profiles default to `uart0`.

`network.i2c_devices` accepts at most 32 canonical endpoint definitions such as
`0:0x34,fill=0x00,reg=0x03=0x4A`. They are served by the emulated SoC I2C
controller and exist to help a board driver pass identity/bootstrap reads.
This is not full keyboard, PMIC, touch or sensor simulation; a firmware test
must still record those board data planes separately as `PARTIAL` or `NOT RUN`.

For StickS3 BLE-only, use
`{"profile":"uiflow2-sticks3","wifi":false,"ble":true,"elf_artifact_id":"..."}`.
The same guest also supports `wifi=true,ble=true`; the runner stages REPL input
around UIFlow2's WebREPL startup and has passed simultaneous association/DHCP
and BLE GATT.

The service stores the latest captured framebuffer as `last-frame.png` and
`last-frame.json`. When a session stops, `frame.png` returns this last-known
frame instead of failing. Session snapshots expose `last_frame_available` and
`last_frame_captured_at`. QEMU sessions also expose `runtime_memory` with the
CLI request, effective memory, resolution source and physical-timing
`NOT RUN` boundary; `runtime=network` sessions set it to `null`.

Devices with a normalized runtime-state probe also expose
`GET /sessions/{id}/device-state`. StickS3 currently reports M5PM1 power state
and BMI270 IMU values through the same QMP instance. Live sampling is persisted
to the session directory and remains readable as a last-known snapshot after
the session stops. This endpoint does not expose arbitrary QOM internals.

## Local observatory

Open `/observatory` on the local Device Service for the read-only multi-device
display. This page observes sessions created by other workbench/API clients on
the same service. It does not register browser-local WASM guests, proxy remote
worker-local guests, create devices, renew leases, or send guest input. API
requests retain the service's existing Bearer/rotation-token authentication;
live serial and program reads retain the existing runtime ACL checks.

`GET /api/v1/observatory/snapshot` returns `active`, `recent`, `journal_id`,
`cursor`, `status`, `server_time`, `capacity`, and `jobs`. The session lists and
cursor share one SQLite transaction. Capacity and full-queue job counts are
current supporting summaries, not part of that journal transaction or a
session-to-job mapping. `jobs.counts.running` aliases the queue's `leased`
count; device counts and job counts must remain separate. Each session includes
identity, lifecycle state, Unit attachment identity/port, display dimensions,
serial byte count and frame availability, plus `observed_at` and `purged`.
`stopped` means execution ended; it does not establish a successful test.

Poll `GET /api/v1/observatory/events?journal_id=...&after=...&limit=200` after the
snapshot. Responses contain ordered `events` with `{seq, kind: "session",
session}`, `next_cursor`, `has_more`, `resync`, `journal_id`, `status`, and
`server_time`. Each event contains a complete metadata projection. Advance only
to the returned cursor; immediately fetch additional pages while `has_more` is
true. `limit` is 1–500. Epoch mismatch, expired/missing history, or a cursor
beyond the current journal return HTTP 200 with `resync: true` and no events;
fetch a fresh snapshot. Invalid numeric parameters return 400.

The independent `observations.sqlite` journal survives session-directory purge
and service restart, so a short create/stop/purge between polls still leaves a
lifecycle trace. It retains up to 24 hours/5,000 terminal session summaries and
50,000 events; active summaries remain pinned. It does not retain guest serial
text, framebuffer bytes, source, arbitrary event details or runtime environment.
Use the existing content endpoints for unpurged sessions. After purge the trace
remains, but `purged: true` and unavailable content must be shown honestly.
Already purged sessions from before this feature cannot be recovered.

`status.state` is `ok` or `degraded`, with `available` and `gap_possible`. A
journal/storage failure never blocks guest stop or cleanup: the index becomes
unavailable and the snapshot falls back to the currently known sessions with
an explicit gap warning. Restart retries the index and rotates its epoch when
a persisted gap marker exists; the warning remains because already purged data
cannot be reconstructed. Missing/unreadable runtime records are shown as
`state: "unknown"`, not restarted or inferred to be firmware failures. This
display journal is not a replacement for same-session validation evidence.

## Device capabilities

`GET /api/v1/devices/{device_id}/capabilities` is a read-only preflight. A
registered device can have `model_status=supported` while `runtime.local_status`
reports `files_missing` or `machine_missing`. A registered but disabled device
returns `200` with `model_status=unsupported` and `local_status=not_applicable`.
An unknown identifier returns `404 unknown_device`. The response uses
`Cache-Control: no-store` because local files and machine support may change.

The runtime field identifies the default session request mode, its backend and
its machine where applicable. Tab5 reports `esp32sim` for ordinary
sessions. `fixtures.sd` checks that this backend route can accept a raw
SD image and identifies the board's SPI or SDMMC wiring when eligible. A
qualified PaperDIY reports `fixtures.sd.hotplug: true`. The optional
`fixtures.sd.write_stamp: true` identifies support for a live SD write stamp. The
actual image, firmware, worker capacity and policy are checked on session
creation. `network.catalog_profiles` lists catalog selectors. Where present,
`network.native` is the existing board-native STA capability. A network request
still needs the appropriate runtime and policy. Use `GET /api/v1/units?device_id=<device_id>`
for port-specific Unit attachment admission.

Component `model_status` and `device_status` come from the peripheral registry.
`evidence.status=case_registered` refers only to the listed controller cases
for that board. `not_tested` means no exact case is registered for that board
and controller. Firmware behavior requires a session and the matching evidence.
Tab5's USB host component reports `simulated` for DWC2 HID interrupt-IN and
read-only MSC Bulk-Only Transport. Device Service can attach and detach the
modeled endpoint. The registered MSC session verifies the full payload of a
sector read and unplug handling.
[Tab5 USB host validation](validation-ledger.md#2026-12-11-tab5-usb-host-msc-会话拔插).

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/v1/observatory/snapshot` | Atomic local-device display snapshot and journal cursor |
| GET | `/api/v1/observatory/events` | Ordered lifecycle metadata after a journal cursor; resync on gaps |
| GET | `/api/v1/program-revisions/{revision_id}/files` | Read every verified package file as canonical base64 |
| GET/POST | `/api/v1/previews` | List retained Previews or allocate a stable managed UIFlow guest |
| GET | `/api/v1/previews/{preview_id}` | Poll Preview/generation/lease |
| POST | `/api/v1/previews/{preview_id}/runs` | Queue a checkpoint Run with scoped idempotency |
| GET | `/api/v1/previews/{preview_id}/runs/{run_id}` | Poll execution/cancellation evidence |
| POST | `/api/v1/previews/{preview_id}/runs/{run_id}/cancel` | Request cancellation while keeping the VM |
| POST | `/api/v1/previews/{preview_id}/renew` | Renew Preview and managed session |
| POST | `/api/v1/previews/{preview_id}/close` | Capture ZIP then close/release Flash while retaining history |
| POST | `/api/v1/previews/{preview_id}/input` | Host/Unit input fenced to the expected Run |
| GET | `/api/v1/previews/{preview_id}/runs/{run_id}/frame.png` | Run-bound frame with conditional GET |
| GET | `/api/v1/health` | Service health and capacity |
| GET | `/api/v1/devices` | Device catalog; add `?include_unsupported=0` to hide disabled rows |
| GET | `/api/v1/devices/{device_id}` | One device profile |
| GET | `/api/v1/devices/{device_id}/capabilities` | Model support, local backend readiness, SD admission, and registered controller cases |
| GET | `/api/v1/capacity` | Global and per-device active lease counts |
| GET | `/api/v1/worker` | Local worker identity, heartbeat, state, leases and restart classification |
| POST | `/api/v1/worker/drain` | Stop new lease admission; active sessions continue |
| POST | `/api/v1/worker/resume` | Resume admission after a drain |
| GET | `/api/v1/workers` | List remote worker registrations, freshness and aggregate capacity |
| POST | `/api/v1/workers` | Register or idempotently retry a remote worker identity |
| POST | `/api/v1/workers/{worker_id}/heartbeat` | Update identity-bound heartbeat, state, capabilities and active leases |
| POST | `/api/v1/workers/{worker_id}/drain` | Stop accepting new remote leases and report draining/drained |
| POST | `/api/v1/workers/{worker_id}/stop` | Mark the current remote generation stopped |
| POST | `/api/v1/workers/{worker_id}/results` | Append bounded result metadata and optional evidence SHA256 |
| GET | `/api/v1/jobs` | List durable jobs, status counts and optional status filter |
| POST | `/api/v1/jobs` | Submit an idempotent capability-constrained job |
| GET | `/api/v1/jobs/{job_id}` | Read one durable job |
| POST | `/api/v1/jobs/claim` | Claim the oldest compatible job for a ready registered worker |
| POST | `/api/v1/jobs/{job_id}/heartbeat` | Extend the identity-bound worker lease |
| POST | `/api/v1/jobs/{job_id}/result` | Record a terminal result and optional lease-bound evidence ID/SHA256 |
| POST | `/api/v1/jobs/{job_id}/cancel` | Cancel a queued or leased job |
| GET | `/api/v1/storage` | Session/cache/disk usage and retention limits |
| POST | `/api/v1/storage/prune` | Apply retention; `include_cache=0` skips cache GC |
| POST | `/api/v1/evidence` | Upload authenticated worker evidence bound to a live job lease |
| GET | `/api/v1/evidence/{evidence_id}` | Evidence metadata and content digest |
| GET | `/api/v1/evidence/{evidence_id}/content` | Download the stored evidence ZIP |
| DELETE | `/api/v1/evidence/{evidence_id}` | Delete evidence and unreferenced content |
| POST | `/api/v1/artifacts` | Upload a binary artifact |
| GET | `/api/v1/artifacts/{artifact_id}` | Artifact metadata |
| DELETE | `/api/v1/artifacts/{artifact_id}` | Delete an artifact |
| POST | `/api/v1/artifact-uploads` | Start a resumable artifact upload |
| GET | `/api/v1/artifact-uploads/{upload_id}` | Read resumable upload progress |
| POST | `/api/v1/artifact-uploads/{upload_id}/chunks` | Append one contiguous chunk |
| POST | `/api/v1/artifact-uploads/{upload_id}/complete` | Verify and publish the artifact |
| DELETE | `/api/v1/artifact-uploads/{upload_id}` | Abort and clean staging |
| POST | `/api/v1/firmware` | Compose a merged or segmented firmware |
| POST | `/api/v1/firmware/import` | Normalize an uploaded `.bin`/WebBurner/ESP-IDF package |
| GET | `/api/v1/firmware/{firmware_id}` | Firmware metadata |
| POST | `/api/v1/firmware/analyze` | Validate image, chip ID, partition table and app descriptor |
| GET | `/api/v1/firmware/{firmware_id}/analysis` | Read stored static analysis |
| GET | `/api/v1/sessions` | List sessions; history is included by default, `include_stopped=0` shows active leases only |
| POST | `/api/v1/sessions` | Create a session |
| DELETE | `/api/v1/sessions?state=stopped&purge=1` | Clear stopped/failed history |
| GET | `/api/v1/sessions/{id}` | Session status |
| GET | `/api/v1/sessions/{id}/events` | Lifecycle event timeline |
| GET | `/api/v1/sessions/{id}/network` | Machine-readable network/BLE evidence |
| POST | `/api/v1/sessions/{id}/uiflow-push-download` | Set the owner’s per-session UIFlow download consent |
| POST | `/api/v1/sessions/{id}/network-fault` | Set `wifi0` link state or toggle the WiFi model's `radio-enabled` QOM property |
| GET | `/api/v1/sessions/{id}/device-state` | Live or last-known normalized device state |
| POST | `/api/v1/sessions/{id}/wait` | Wait for serial/frame readiness; `wait_for_completion=true` waits for a one-shot network session to finish |
| GET | `/api/v1/sessions/{id}/evidence` | Download a hashed evidence ZIP |
| GET | `/api/v1/sessions/{id}/serial?offset=0&limit=65536` | Incremental serial read |
| GET | `/api/v1/sessions/{id}/logs?offset=0&limit=65536` | Serial plus runtime stdout/stderr tail |
| GET | `/api/v1/sessions/{id}/frame.png` | Live or last-known framebuffer as PNG |
| GET | `/api/v1/sessions/{id}/crash` | Retained panic, watchdog, PC and core-dump observations |
| GET | `/api/v1/sessions/{id}/crash/cpu-pc` | Live PC sample for native Xtensa vCPUs or one native ESP32-C6 vCPU |
| POST | `/api/v1/sessions/{id}/input` | Buttons, keyboard, chords, encoder, touch and drag |
| POST | `/api/v1/sessions/{id}/qom` | Set a QOM property |
| GET | `/api/v1/sessions/{id}/qom?path=...&property=...` | Read a QOM property |
| GET | `/api/v1/sessions/{id}/qom/list?path=/machine` | List QOM properties |
| POST | `/api/v1/sessions/{id}/qom-snapshot` | Store a recursive QOM snapshot |
| GET | `/api/v1/sessions/{id}/qom/diff?before=...&after=...` | Diff stored QOM snapshots |
| GET | `/api/v1/sessions/{id}/flash?format=sha256\|bin` | Read virtual flash hash or bytes |
| POST | `/api/v1/sessions/{id}/flash-snapshot` | Store a virtual flash snapshot |
| GET | `/api/v1/sessions/{id}/flash/diff?before=...&after=...` | Diff flash snapshots |
| GET | `/api/v1/sessions/{id}/storage/sd` | Inventory retained SD after the guest stops |
| GET | `/api/v1/sessions/{id}/storage/sd/write-stamp` | Sample writes to an attached native SPI or Tab5 SDMMC image when the device advertises write stamps |
| GET | `/api/v1/sessions/{id}/storage/sd/read-stats` | Sample accepted read commands and complete read blocks on native Cardputer or Cardputer ADV |
| POST | `/api/v1/sessions/{id}/storage/sd/export` | Export retained SD to a reusable media artifact |
| POST | `/api/v1/sessions/{id}/reset` | Reset the guest |
| POST | `/api/v1/sessions/{id}/renew` | Extend the lease |
| POST | `/api/v1/sessions/{id}/stop` | Stop; full Flash is released unless `retain_flash=true` |
| DELETE | `/api/v1/sessions/{id}` | Stop and optionally purge session files; supports `retain_flash=1` |

## Quick examples

### Historical StickS3 stock BLE HID

This request reproduced the retained QEMU evidence on an older service.

Upload the [original AirMouseS3 v1.0 release BIN](https://github.com/Teapot174/AirMouseS3/releases/tag/v1.0)
as a merged firmware image. Use its returned firmware ID with:

```json
{
  "device_id": "sticks3",
  "firmware_id": "<merged AirMouseS3 firmware ID>",
  "runtime": "qemu-ble",
  "network": {"profile": "sticks3-native-hid", "attempts": 1}
}
```

This profile binds the VHCI hook addresses to the SHA-256 of the original
upload and the composed Flash. Other builds, including a build from the same
tag, are rejected. The peer is local and the guest has no IP network backend.
The guest's native S3 VHCI callback delivers events and ACL packets to its
unmodified NimBLE stack. No ELF or guest UART HCI connection is required.

Wait for the session to reach `running` after the HID subscription. Use the
normal input endpoint to press and release StickS3 BtnA. The session
`/network` result is `AWAITING_INPUT` until the peer receives two valid HID
reports. Inspect `ble-probe.log` in the evidence ZIP to check the exact payload
bytes. Retrieve evidence before stopping the session. This is virtual-device
validation of the Bluetooth host/controller interface and HID behavior; it
does not establish RF or physical pairing security.

### Create a reference UIFlow2 device

If the reference firmware is cached for the device, `firmware_id` can be
omitted:

```bash
curl -sS -H 'Content-Type: application/json' \
  -d '{"device_id":"sticks3","ttl_seconds":600}' \
  http://127.0.0.1:8787/api/v1/sessions
```

An ordinary Tab5 session uses esp32sim and does not accept legacy runtime
selectors. The notes below document retained legacy Flash and DSI receipts.

The first legacy run prepares and verifies a virtual flash through the backend's
flashing path. Core2 and Tab5 use an exact host-image copy: Core2 avoids the
intermittent LX6 ROM download handshake, while the esp-emu 0.50.0 Tab5 esptool
path does not support upper flash regions. Later sessions with the same device
and firmware hash copy the prepared flash cache into a new per-session flash
file.

Tab5 verifies the complete cached and session Flash bytes against the admitted
image, including application and upper Flash regions. Its mutable eFuse seed
and any matching ELF are copied into the session before either companion starts.
Reset keeps the session's eFuse state. On the qualified native DSI runtime,
the service waits for the P4 guest to exit cleanly and write back to its
session-owned virtual Flash before restarting both chips. Committed guest
settings in Flash are available after reset within that session. A nonzero
P4 exit returns `409 tab5_flash_save_failed` and the service does not start a
replacement guest. A shared or invalid writeback target fails provisioning
with `409 tab5_flash_not_isolated`. New sessions still start from the verified
firmware image. The C6 seed and the uploaded firmware are immutable inputs.
`flash.tab5` records the application
identity, firmware/eFuse input hashes, byte preservation, and `symbols_status`
(`matched` or `unavailable`). A single OTA0 upload with a verified app digest
and erased OTA data has `application.selection=ota0_erased_otadata`, a
partition label and subtype, app hashes and the descriptor's declared ELF SHA.
Uploads with multiple app partitions or unresolved OTA metadata report an
unavailable identity with a reason.
The ELF SHA must match the actual app descriptor before symbolic frame/touch
operations. A stale reference ELF fails with `tab5_elf_mismatch`. By default,
an uploaded image without matching symbols may execute, with
`screenshot_requires_matching_elf` for frames and
`input_requires_matching_elf` for input (409).
New sessions record `flash.tab5.frame_capture_admission` as `matching_elf`,
`native_dsi`, `native_dsi_not_configured` or `native_dsi_firmware_not_admitted`.
The last two report why symbol-only capture was selected for an upload without
a matching ELF. The frame error repeats that decision as `error.capture_admission`.
Admission evidence binds the selected capture path. Use `error.capture_status`
or a received frame to observe the native DSI path after boot.

The single-OTA0 identity is static Flash evidence. Symbolic frame and touch
operations continue to require a matched factory ELF. The native DSI path uses
an actual frame from the panel backend to determine availability.

For isolated diagnostics, start the worker with `M5_TAB5_DSI_EMULATOR` set
to the absolute path of the tested macOS arm64 esp-emu 1.1.0 binary
(SHA-256 `633a35f993300a765634ed78a2dbcfd5ffcd5c3f2f354a2dddabeb6108240828`).
The override applies to uploaded Tab5 images without matching symbols. It
selects that binary for the P4 guest and its C6 companion. Matched-ELF
sessions continue to use the configured Tab5 runtime. The worker verifies the
opt-in binary before starting the companions. An invalid selection fails
session provisioning before either guest launches.
On a shared worker, set `M5_TAB5_DSI_FIRMWARE_SHA256S` to a comma-separated
list of exact admitted firmware hashes validated with this board. Use the
`sha256` returned by `POST /firmware/import` for each image.
Unlisted uploads keep the legacy path. This setting scopes the DSI runtime,
board selection and native touch Parts together.

`M5_TAB5_DSI_BOARD_OVERRIDES` accepts a JSON object from admitted firmware
SHA-256 to board revision. When a DSI allowlist is configured, every key
must also be in that allowlist. A matching override takes precedence over
`M5_TAB5_DSI_BOARD`. For example, one worker can use
`M5_TAB5_DSI_BOARD=gt911-ili9881c` for CarPlay and assign `st7123` to an
admitted Arduventure image. Uploaded firmware outside the allowlist keeps the
legacy path.

M5TabOS 0.9.1 with normalized Flash SHA-256
`8def8f22155f9b7459c75de9aea02f6401ccc5f65341fcf52a5e6992b9c875ec`
uses the `st7123` override. The native ST7123 touch Part produced the stock
720 × 1280 welcome screen and advanced to the time-zone screen through one
touch. The GT911 comparison stayed at 0 × 0.
[Original firmware board and touch evidence](evidence/2026-11-18-tab5-stock-frame-comparison/m5tabos-stock-board-touch-summary.json)

For the original ILI9881C/GT911 board revision, set
`M5_TAB5_DSI_BOARD=gt911-ili9881c`. By default the board adds the stock BSP's
GT911 probe acknowledgement, product ID and idle registers on HP I²C
controller 1. This mode returns `409 input_requires_matching_elf` for touch.
The session records `flash.tab5.panel_board` and `flash.tab5.touch_model`.
Omit the board setting to use the existing wiring. An unknown board selection
fails provisioning.

To enable native input for this board, build the [GT911 ESP Part](../platform/esp-parts/tab5-gt911/README.md)
and set `M5_TAB5_GT911_PART` to the absolute path of `m5_tab5_gt911.wasm`.
The worker verifies its SHA-256 and stages an owned copy with the board
configuration. Touch reports go through GT911 I²C registers and GPIO INT.
`POST /sessions/{id}/input` accepts `{"kind":"touch","x":640,"y":160}` and
`{"kind":"drag","x1":120,"y1":200,"x2":620,"y2":1000}`.
Coordinates in `panel-native` space start at the top left of the raw 720×1280
DSI frame. A drag schedules a contact, five moves including the endpoint, and
release at 60 ms intervals on the guest clock. The response includes
`controller="gt911"` and `controller_reports.reports` and
`controller_reports.acknowledged` deltas after the guest acknowledges the
contact and release reports. A controller acknowledgement proves guest driver
consumption. Check the frame or another application output to verify the
interaction. Invalid coordinates return `400 invalid_input`. An unacknowledged
gesture returns `409 tab5_gt911_ack_timeout`. If release cannot be queued, the
worker stops the session and returns `409 tab5_gt911_release_uncertain`.
Long press and multitouch are outside this native input path.

For `st7123`, build the [ST7123 ESP Part](../platform/esp-parts/tab5-st7123-gpio/README.md)
and set `M5_TAB5_ST7123_TOUCH_PART` to the absolute module path. The worker
verifies its SHA-256. The Part supplies board identification on the
GPIO31/32 software I²C bus and delivers touch reports on HP I²C controller 1
at address `0x55` with GPIO23 interrupt. The session records
`board_probe=esp-emu-gpio-i2c`, `board_probe_part_sha256`,
`touch_model=esp-emu-st7123`, and `touch_coordinate_space=panel-native`.
Use `{"kind":"touch","x":530,"y":770}` for a native tap. A successful
response includes `controller="st7123"` and the guest-consumed press and
release counts. An unread report returns `409 tab5_st7123_ack_timeout`.
Use `controller_reports.acknowledged` for guest ST7123 register readback and an
application-specific check on `GET /sessions/{id}/frame.png?max_age_ms=0` for
the UI result. On a running Tab5 this samples the most recent complete DSI
frame. To measure redraw after a tap, sample again before sending the next
action. The [M5TabOS time-zone replay](validation-ledger.md#2026-11-19-tab5-m5tabos-原版连续触摸复验)
records both the controller readback and the actual page and offset on screen.
A hold-capable module also accepts
`{"kind":"touch","action":"hold","x":240,"y":780,"seconds":1.2}` with a
duration of 0.25–5 seconds, defaulting to one second. It retains one coordinate
for the requested guest-clock duration and refreshes its IRQ report. An accepted hold includes
`timing.guest_hold_ms` and `timing.refresh_acknowledged` in addition to
the contact and release readbacks. Guest resets or unread reports can leave
the hold unverified.

A drag-capable module reports `touch_drag_supported=true` and also accepts
`{"kind":"drag","x1":0,"y1":1279,"x2":719,"y2":0}`. Raw integer endpoints
must differ and lie within the panel. The Part schedules one contact, five
interpolated updates including the endpoint, and release. The guest reads
each report before the Part advances. The reply includes seven controller
readbacks and `timing.guest_drag_ms` and `timing.moves_acknowledged`.
Unread reports or a clock reset can expire an active gesture. Multitouch
remains outside this input path. Previously qualified older Parts retain
their tap or hold capabilities under the same setting.
The current GT911 and ST7123 modules support the board BMI270 initialization
path on HP I²C controller 1 at address `0x68`. Their Part request buffer
accommodates the standard 8 KiB configuration upload. The model accepts the
supported standard configuration through addressed writes to `INIT_DATA`
and reports completion after the guest requests initialization. Its scope
covers configuration transfer and readback. `flash.tab5.touch_part_sha256`
identifies the exact staged module.

With the qualified standby-latch module, `flash.tab5.power_model` is
`esp-emu-tab5-standby-latch`. When guest I²C drives the expander's power-off
output, the board holds the P4 chip EN low.
`GET /sessions/{id}/device-state` reports
`components.power.properties` with `latched`, `chip_enabled`, and
`latched_at_guest_ns` (null before shutdown). The service session stays open
for evidence and reset. In-flight or subsequent touch requests return
`409 tab5_guest_powered_off` if shutdown prevents a guest receipt.
The most recent DSI buffer remains readable as the last captured frame.
Use `GET /sessions/{id}/evidence?include=manifest,frames,device-state` to bind
power state and the captured frame. The session reset starts a fresh board
instance with EN released. Physical backlight and standby power are outside
this model.

Workers with the prior identification-only binary configured as
`M5_TAB5_ST7123_I2C_PART` retain native DSI with touch unavailable for
no-ELF sessions. The new touch setting takes precedence for the ST7123
board only.

With native DSI enabled, `GET /sessions/{id}/frame.png` with default
`orient=panel` returns the latest complete received DPI frame. A still
screen can return the same capture repeatedly. Before a complete frame,
the endpoint returns `409 tab5_dsi_frame_unavailable` with
`error.capture_status` of `starting`, `connecting`, `connected`,
`disconnected` or `protocol_error`. The evidence records the selected
runtime SHA and `flash.tab5.frame_capture=esp-emu-dsi`. Retained frames are
served through the same route. Reset discards the previous process's frame.
If an established stream drops, the receiver discards its frame baseline
and attempts to reclaim virtual channel 0 within a bounded window. The live
endpoint returns 409 until a complete frame arrives on the new connection.
The P4, C6 and session continue operating during capture recovery.
The receiver captures raw DPI pixels, including RGB565 and BGR888. Application
readiness, panel brightness, orientation and touch require separate evidence.

Core2 board inventory and the QEMU machine both expose 8 MiB PSRAM.
Native-controller profiles request CLI `-m 0`, and the current `m5core2`
machine resolves this to an 8 MiB QOM memory with `has_psram=true`; the
evidence records both values. The normal heap is limited to the ESP32 4 MiB
DRAM1 mapping window, while `tests/firmware/core2_psram_himem/` covers the
upper bank through MMU remapping. Always read the session evidence memory
fields before comparing runs. This is not physical cache/PSRAM timing
validation. Tab5 sessions attach the board's
PI4IOE, INA226, RX8130 and BMI270 register devices to I2C1 before boot, so
application firmware sees the documented addresses rather than an empty bus.

### Wait for boot

```bash
SID='<session-id>'
curl -sS -H 'Content-Type: application/json' \
  -d '{"timeout_seconds":60,"ready":{"frame_nonblank":true,"frame_min_bytes":1024,"frame_min_nonblack_pixels":16}}' \
  http://127.0.0.1:8787/api/v1/sessions/$SID/wait
```

For firmware with known serial markers:

```json
{
  "timeout_seconds": 60,
  "ready": {
    "serial_markers": ["APP_READY", "UIFLOW_READY"],
    "frame_nonblank": true,
    "frame_min_bytes": 1024,
    "frame_min_nonblack_pixels": 16,
    "require_all": true
  }
}
```

The response includes `ready`, `ready_reason`, matched serial markers,
`first_serial_at`, `first_frame_at` and frame metrics without embedding the
PNG bytes.

### Cardputer audio fixtures

Plain native Cardputer and Cardputer ADV expose `fixtures.audio` in device
capabilities. Upload a WAV through `POST /api/v1/artifacts`. Pass its artifact
ID to `POST /api/v1/sessions/{id}/audio.inject` while the guest runs.

```json
{"artifact_id":"<WAV SHA-256>"}
```

Use uncompressed 16 kHz mono signed 16-bit PCM, up to 10 seconds per fixture.
The receipt hashes the WAV artifact and the extracted PCM independently. It
reports `staged` and `applies_on: next_i2s_rx_start`. The controller uses the
new source when the guest starts I2S RX again. The endpoint leaves the guest
and its current RX stream running. To verify consumption, read samples or
a test marker from the guest after that RX start.

`GET /api/v1/sessions/{id}/audio.pcm` returns the native I2S DMA byte window.
Cardputer and Cardputer ADV also expose the speaker capture in native
`qemu-wifi` sessions using `generic-observe`. These sessions enable the
modeled I2S DMA interrupts and capture the session's speaker data. WAV
microphone fixture staging remains available in the plain native runtime.
Use `offset` and `limit` to read up to 524,288 bytes per request. Response
headers report the window SHA-256, next offset and observed file size.
The model starts capturing after its first nonzero output. Before that,
the endpoint can report `audio_capture_unavailable`.

For firmware known to write s16le mono, request
`/audio.pcm?format=metrics&sample_rate_hz=48000` with its actual sample rate
and even byte offsets and lengths. The response reports peak, RMS and the
strongest non-DC frequency band in a Hann window of at most 8,192 samples.
It uses the declared sample rate and layout. A constant or shorter than
256-sample window returns a null frequency. These quantities describe digital
samples. Request the evidence ZIP before stopping for the PCM and the current
microphone source digest. Stopped sessions can still read retained output.
If an operator configures a runtime ACL, use `audio.inject` for WAV staging
and `audio.read` for reading the capture or ZIP audio.

### Tab5 I2S1 audio

On esp32sim, set `speaker_capture: true` with the UserDemo V0.4,
`speaker-1-corrected` or `mic-1` image on a pinned runtime advertising
`tab5-stereo-capture`. Admission uses the exact firmware SHA-256. UserDemo
reports `flash.tab5.speaker_capture=esp32sim_i2s1_tx`. The two Arduino
fixtures also require `tab5-stereo-i2s0` and report `esp32sim_i2s0_tx`.
The capture uses a fixed lease of at most 180 seconds. The pin's `tab5-tdm-microphone` feature
accepts four-channel 48 kHz WAV input for Tab5 independently of speaker
capture admission. A virtual recording proves digital PCM behavior.

For the explicit legacy UserDemo route, set `M5_TAB5_USERDEMO_CODEC_PART` to the qualified GT911 module built with
`--codec-control`. Add the exact UserDemo V0.4 normalized Flash SHA-256
`62a86dd0ec80b98f443e1e43aea28e3517ef6877b5c339d111f897a8cc55e9c9`
to the native DSI allowlist and select `gt911-ili9881c` for that hash.
[Original UserDemo playback evidence](evidence/2026-11-18-tab5-stock-frame-comparison/userdemo-native-speaker-summary.json)
The operator setting affects this one firmware. The normal GT911 module
continues to serve other firmware. The codec Part handles ES8388 and ES7210
control transactions on native HP I²C0.

To feed the UserDemo's microphone, upload a 48 kHz, four-channel, signed
16-bit PCM WAV of up to 10 seconds through `POST /api/v1/artifacts`. Set
`microphone_wav_artifact_id` in the session request to the WAV artifact's
SHA-256. This starts the native I2S1 receiver with that source for the
admitted Tab5 image. The UserDemo uses slots 0 and 2 for the left and right
microphones. Validate consumption at the app, for example with the Dual
Mic Test or its record/playback controls. The session readback reports the
source layout, WAV identity and PCM digest under `flash.tab5.microphone`.
The receiver receives silence after the WAV ends. A guest reset opens the
same WAV from the beginning. The runtime ACL's `audio.inject` permission
covers admission.

Set `speaker_capture: true` in the session request to record I²S1; the session
then reports `flash.tab5.speaker_capture=esp_emu_i2s1_tx`. A recording lease
has a maximum TTL of 180 seconds and cannot renew. An ordinary session can
use the codec Part without creating a recording.

The service advertises the esp32sim route under `fixtures.esp32sim_audio`.
Both routes expose the cursor, stereo alignment, exact retained range and
reset contract.

Collect the live input, serial and frame evidence first. Stop with `purge=0`
to finalize the session-owned WAV. Then request `audio.pcm`
or an evidence ZIP with `include=manifest,audio`. The live PCM endpoint
returns `409 audio_capture_pending`. Stereo s16le offsets and lengths align
to four-byte frames. Tab5 metrics derive the sample rate from the WAV and
report left and right channel measurements. The ZIP retains the first 8 MiB
of complete PCM and reports the observed length and truncation. The API
serves additional retained ranges through the same endpoint. This verifies
digital output from the recording's I²S controller.

The configured Tab5 capability reports `fixtures.audio.cursor` and
`fixtures.audio.scoped_evidence`. Both are tied to its normalized
`firmware_sha256`. A reviewer can use this contract to bind an action to
finalized audio:

1. While recording, call `GET /api/v1/sessions/{id}/audio.pcm?format=cursor`.
   Save `recording_id` and the four-byte-aligned `available_bytes` count. The
   count excludes the native WAV header, which the runtime can reserve as
   zeros until stopping. The cursor returns no audio samples or sample
   format. Collect cursors around the selected input.
2. Stop with `purge=0`. Request finalized `audio.pcm` or
   `audio.pcm?format=metrics` with `offset`, `limit`, and
   `expected_recording_id`. A group of aligned offsets can delimit a quiet
   window before input and an output window after input. The JSON metrics
   include `recording_id`. The binary response includes
   `X-Audio-Recording-ID`.
3. To retain just those bytes, request
   `evidence?include=manifest,audio&audio_offset=<offset>&audio_limit=<length>&expected_recording_id=<id>`.
   The offset and length must align to four bytes, and length must be at most
   1 MiB. The manifest binds `audio/speaker.pcm` to its SHA-256,
   `recording_id`, `offset`, `next_offset`, and full `observed_bytes`.

Cursor, PCM, and scoped ZIP access require `audio.read`. An exact request
whose range exceeds the finalized recording returns `416 audio_range_unavailable`.
An API reset begins a new recording and changes its identity. A finalized read
for an earlier recording returns `409 audio_recording_changed`. A recording
retained across a Device Service restart preserves its finalized identity.

### Dial AudioPlayer WAV media

`fixtures.unit_audio` appears on Dial when the configured native QEMU
supports AudioPlayer PCM. Upload up to 16 immutable tracks and attach
one `audioplayer` Unit when creating the session.

```json
{
  "id": "player",
  "unit_id": "audioplayer",
  "port_id": "port-b",
  "media_wav_artifact_ids": ["<track 1 WAV SHA-256>", "<track 2 WAV SHA-256>"]
}
```

Each track is a 16 kHz signed 16-bit mono PCM WAV of up to 10 seconds.
The list sets the visible track count and index order. Units can still use
the existing `media-track-count` scalar fixture on its own.

`GET /api/v1/sessions/{id}/audio.pcm?source=unit` reads the digital samples
emitted by the N9301 model in response to the guest UART controls.
Use aligned byte offsets and lengths, or add `format=metrics` for native
16 kHz metrics. Packet reads are bounded to 512 KiB and session capture to
16 MiB. Include `audio` in the ZIP request for the track digests and
`audio/unit-output.pcm`. Both routes use `audio.read`. The fixture covers
indexed WAV playback before the DAC. MP3, the Unit's physical SD interface,
stereo output and analog measurements have their own validation scope.

### Retained crash observations

`GET /api/v1/sessions/{id}/crash` returns a receipt for the same session and
normalized firmware SHA-256. The receipt identifies the last 512 KiB at most
from each primary console and runtime stderr by byte range and SHA-256. A
separate USB stream remains available through the serial API. The runtime
policy requires `serial.read`.

`status: observed` means the latest bounded captures contain a recognized panic,
watchdog report, repeated boot, core-dump event or backend report. Each has its
own field. `no_evidence` means the available console window contains no
recognized evidence. `observation_unavailable` means the console had no
captured bytes and stderr supplied no recognized event.

The primary console and every separately retained stream (for example
`usb-serial-jtag.log` or the UART0 capture of a USB Serial/JTAG board) are
analysed on their own, and `boot` combines them without adding mirrored copies:
banner, reboot and reset counts use the largest per-stream count, and a reset
that appears on only one stream still counts. `boot_by_source` reports each
stream's counts and `sources` carries its byte range and SHA-256. `serial0`
remains the merged console stream for existing consumers, while the per-source
logs preserve each console separately. A ROM banner printed on two consoles
during one boot is therefore one boot, while a real second reset on either
console remains visible.

`panic` preserves the most recent guest panic line, reported core and reason.
`cpus` records the core-tagged registers and backtraces the guest printed.
An abort call-site address belongs to `panic.abort_call_site_pc`. On Core2
with `runtime=esp32sim`, if concurrent UART writes damage the abort opening
line, the service can recover the core and call site from the SHA-256-checked
ESP-IDF UART core dump. This receipt preserves the raw opening line, requires
the matching guest ELF prefix and a complete console backtrace before the dump,
and records `panic.source: uart_core_dump_panic_details`. The guest's observed
reset reports remain separate. Stderr
backend hart/PC warnings belong to `backend_observations`. Boot banners and
reset reports remain in `boot`, including watchdog resets without a panic.
A task watchdog warning alone is recorded under `task_watchdog_reports`.
Core-dump status records guest-reported delimiters or Flash checks. The
retained crash receipt does not perform live register sampling.

`boot.application_load_count` counts complete ESP-IDF bootloader
`Loaded app from partition at offset ...` lines in the same latest console
window. `boot.application_loads` retains the last 16 in console order. Each
record has a numeric Flash `offset`, the printed `idf_log_ms`, and a one-based
`console_line` in the complete, ANSI-stripped lines used by the parser. Source
byte ranges and hashes remain in `sources.console`; a truncated first line and
unfinished last line are excluded from parsing. The IDF time is a guest log
value which may restart on each boot, not a host elapsed-time measurement.

`boot_ordinal` is the one-based ROM-banner ordinal within that captured window,
or `null` when a preceding ROM boundary is unavailable. An explicit reboot or
a later reset/bootloader boundary without a new ROM banner clears the known
association. It is not a lifetime boot number. The count may exceed the 16
retained records. An app-load line proves only that the bootloader reported
loading that offset: it does not establish application readiness, successful
display output, an authenticated firmware identity or a reset cause. It does
not by itself change the crash `status` from `no_evidence` to `observed`.

`core_dump.write_attempts` retains at most 16 write-report groups, with
`write_attempt_count` counting all groups observed in the same console window.
An explicit `Save core dump to flash...` starts a new group with status
`incomplete`; it does not overwrite the earlier top-level report. A failure or saved report without that start line
creates a group with `start_line: null`; its transport is `unknown` until a
Flash-specific report is seen. Line numbers and nullable `boot_ordinal` use the
same capture-local coordinates as the application-loading records.

An explicit write failure keeps that group's status `write_failed`, even if
the guest later prints that it saved the dump. The independent
`saved_reported` and `conflicting_reports` fields preserve both statements.
A new write start, panic, boot/reset boundary or UART transfer starts a new
association, so an earlier failure does not contaminate a later saved report.
The bounded `last_terminal_write_attempt` preserves the latest group with a
reported failure or saved outcome, even when a later boot or write is
incomplete or the group has left the last-16 list. These are terminal *reports*,
not proof that a valid dump exists. A conflicting saved report or a later
incomplete write does not initiate Flash dump decoding. Neither the report nor the conflict establishes the reset
cause, firmware readiness or physical Flash behavior.

On native ESP32-S3, an instrumented QEMU started with host setting
`M5SW_S3_IWDT_TRACE=1` can supply one `esp32s3_iwdt_stage0` entry in
`backend_observations`. Its versioned `timing` object records virtual
nanoseconds, accepted TIMG1 watchdog feeds and the last feeder, SYSTIMER
TARGET0/1 alarm and per-CPU clear counters, and the watchdog/timer interrupt
route and register snapshot. The entry comes from the same session's bounded
runtime stderr. It remains a backend observation and does not assign a
guest panic or firmware root cause. The runtime emits at most one entry
per process, at its first interrupt-stage event. If unavailable or outside
the retained stderr window, the entry is absent.

When the console tail is truncated and its parsed lines contain no panic,
the service also checks the first 512 KiB of the same console capture.
If it finds a panic, optional `earlier_console` carries its own `panic`,
`cpus`, and prefix byte offset, length and SHA-256. Top-level status,
panic, registers, boot counts and ELF binding still describe the latest
windows. The prefix checks complete lines. Console history between the
two windows remains outside the capture used by this receipt.

Pass an uploaded ELF's SHA-256 as `elf_artifact_id` to compare its exact bytes
against the normalized firmware's valid application descriptor and the guest's
panic-time hash prefix. With a unique exact match, the service can attach
function names to addresses that fall within Xtensa ELF32 function ranges.
The native ESP32-C6 `qemu` path also accepts little-endian RISC-V ELF32
ILP32 soft-float executables, with optional compressed instructions. It
reports `matched_riscv_elf_function_ranges` and keeps the guest `MEPC`
separate from `panic.abort_call_site_pc`. Unsupported, ambiguous and
unresolved addresses are explicit. This endpoint reports symbol ranges.
DWARF line decoding and stack unwinding remain outside this symbol lookup.

On native `runtime=qemu` for Core2, Cardputer ADV (ESP32-S3), and ESP32-C6,
a completed ESP-IDF UART transfer within the latest console window adds
`core_dump.decoding`. The
service binds one transfer to the latest observed panic and verifies the
ELF32 machine, the chip-specific container version, and its application digest
note. Core2 supports ELF32 CRC32. Native Cardputer ADV and ESP32-C6 support
ELF32 CRC32 and ELF32 SHA-256. The receipt reports the verified embedded checksum and the full
transfer's SHA-256 separately. It records the crashed task handle and up to 64
captured task contexts with saved PC and SP. An SDK placeholder is labeled `sdk_placeholder` and has null
registers. A skipped crashed task has a null handle. If a matching ELF artifact
also agrees with the dump application note, task PC symbol ranges appear
under `core_dump.decoding.symbols`. This symbol lookup is separate from the
panic register and backtrace symbols. Unsupported or damaged data returns
`decoding.status=unavailable` with a reason, while the original delimiter
observation is retained.

For these Core2, Cardputer ADV and Nesso N1 dumps, the exact matching application
ELF can also provide the ESP-IDF 5.5 FreeRTOS TCB field layout from uncompressed
DWARF 4. Nesso N1 supports little-endian RV32 ILP32 soft-float ELF32 for this
lookup. Other ESP32-C6 native boards keep existing saved register contexts.
With the optional `pyelftools` runtime dependency, the receipt combines
that layout with unique captured TCB memory. A task may report `metadata.name`,
`metadata.priority`, `metadata.base_priority` and optional
`metadata.stack.used_bytes/free_bytes`. Stack values are byte distances
from the saved TCB stack pointer to its upper and lower bounds. They do
not measure high-water marks or walk the stack. Partial or unavailable
metadata leaves saved PC/SP and symbolization intact. An absent or
mismatched ELF does not expose metadata. The
[local offline decoder](../tests/firmware/crash_diagnostics/README.md)
remains available for independently checking the same Core2 artifacts.

Exact-ELF Nesso N1 UART receipts may also report each task's
`saved_backtrace` using the matched application's RV32 `.debug_frame`
rules and that task's captured stack. The response carries at most 16
saved PC/SP pairs, its completion state and the reason it stopped.
Incomplete information preserves any established prefix. These frames
describe the saved task state, separately from live CPU PCs and the
panic's console backtrace.
Plain native Cardputer ADV also decodes ELF32 CRC32 and SHA-256 dumps from
virtual Flash. In addition to `serial.read`, this path requires
`flash.read`. One ESP-IDF completion line must follow the latest panic and
its application ELF hash before a reboot. The service checks for one
unflagged core-dump partition in the admitted layout and reads at most
512 KiB. It checks that the data changed from the admitted image, then
verifies length, checksum, chip, and application digest. The receipt adds
`source: virtual_flash` and `flash_offset`. A matching ELF can still
provide symbols and task details. Keep the crash receipt or download the
ZIP before stopping. Default teardown releases the writable Flash, while
`retain_flash=1` allows a subsequent read. The crash ZIP includes the
bounded JSON receipt and leaves the binary dump in session Flash. Other
ESP32-S3 boards and diagnostic network lanes keep their existing coverage.

### Live native CPU PCs

`GET /api/v1/sessions/{id}/crash/cpu-pc` samples the current program counters
on native Xtensa QEMU or a board-selected native ESP32-C6 `runtime=qemu`
session. The ACL requires `serial.read`. The API uses the existing local QMP
monitor and returns CPU index, current PC, session and firmware identity,
sample time, and the two QEMU run-state checks. For C6 it confirms the QMP
`riscv32` target and returns observed `machine_type=esp32c6-machine` and
`cpu_model=espressif-riscv-cpu` with the single CPU0 PC. The QMP commands are
fixed and read-only. Running samples are sequential and the two status checks
cannot detect a transient reset that completes between them. A QEMU guest
that was already paused remains paused.

Unsupported runtimes or targets, a stopped session, an inconsistent state
or incomplete register output return HTTP 409 with a specific code. The
read is on demand and is independent of the captured guest panic PCs, including
RISC-V `MEPC`. Save the sample response beside the same session ZIP when
retaining evidence.

### Evidence bundle

The serial selection includes `diagnostics/crash.json` for callers with
`serial.read`. Use `include=crash` to request the receipt alone. The optional
`elf_artifact_id` query parameter also applies to the ZIP receipt.

```bash
curl -sS \
  'http://127.0.0.1:8787/api/v1/sessions/<session-id>/evidence?include=manifest,serial,frames,logs,qom' \
  -o /tmp/m5-evidence.zip
```

### Portable review-sta network review

`network.profile=review-sta` on esp32sim gives a firmware review
one same-guest Wi-Fi station path that runs on macOS and Linux workers without
a network namespace, root, nftables or iproute2. The station's NIC is wired to
a per-session Unix socketpair. The far end is an in-process peer that answers
only for the fixed gateway `10.0.2.2` and leases `10.0.2.15/24`. It never opens
an IP socket, so the guest cannot reach the host, LAN or Internet. Frames to
any other destination are dropped and counted.

`GET /devices/{device_id}/network-capabilities` lists admitted runtimes in
`review_sta.runtimes`. Admission requires the pinned `review-sta` feature
and a modeled on-chip Wi-Fi path.
The runtime lock controls when that capability is available.
Tab5 uses a separate ESP-Hosted co-processor path and reports unsupported.
The esp32sim AP sends and receives Ethernet frames through the modeled
Wi-Fi controller and the same isolated fixture peer. Its normal NAT gateway
is disabled while the fixture socket is selected. esp32sim SSIDs and WPA2
passphrases use printable characters and exclude commas.

```json
{
  "device_id": "sticks3",
  "firmware_id": "[firmware-id]",
  "network": {
    "profile": "review-sta",
    "ssid": "M5-REVIEW",
    "security": "wpa2-psk",
    "password": "[8-63 byte passphrase]",
    "fixtures": {
      "dns": {"A": {"example.test": "10.0.2.2"}},
      "http": {"routes": [{"method": "GET", "path": "/api/status", "status": 200, "body": "OK"}]},
      "tcp": {"port": 19193, "request_hex": "...", "response_hex": "..."},
      "udp": {"port": 19090, "request_hex": "...", "response_hex": "..."},
      "mqtt": {"port": 1883, "topics": ["review/#"]}
    },
    "setup_inputs": [
      {"kind": "wait", "seconds": 30, "serial_marker": "Hold B"},
      {"kind": "button", "control": "b", "action": "hold", "seconds": 2}
    ],
    "assertions": [
      {"type": "dhcp_lease"},
      {"type": "dns_query", "name": "example.test"},
      {"type": "http_request", "method": "GET", "path": "/api/status", "status": 200}
    ],
    "timeout_seconds": 90
  }
}
```

- `security` is `open` or `wpa2-psk`. WPA3 returns `409 unsupported_wifi_security`.
- `fixtures.dhcp` is always on. DNS answers must be `10.0.2.2`; other answers
  return `400 fixture_rejected`. HTTP, raw TCP and MQTT need distinct ports.
  Unknown names get NXDOMAIN; unknown TCP ports get RST.
- `setup_inputs` run in order after the session reaches `running`, on the same
  guest and through the same input path and ACL as `POST /input`. A `wait` step
  can block on a serial marker. A failed step is recorded and ends the setup.
  A step may carry `"until": "joined"` (advertised as
  `setup_input_conditions`). Once the station holds a lease the step is
  recorded as `SKIPPED` with `reason=station_joined` and not injected. A
  caller can use that for a bounded, exploratory navigation sequence; record
  it as a probe, not as proof that a specific feature works.
- `assertions` defaults to `wifi_auth` + `dhcp_lease`. Types are `wifi_auth`,
  `dhcp_lease`, `dns_query`, `tcp_connect`, `http_request`, `udp_exchange`,
  `mqtt_connect` and `mqtt_publish`.
- `network_code` may be `present`, `absent` or `unknown` (default). It lets the
  caller declare that a firmware has no network function.
- `capture_pcap` is always true.
- `preset.sd_card="blank"` attaches a session-local blank FAT32 card when the
  request has no `storage` and the board models an SD slot.
  `preset.saved_station=true` writes the review SSID into saved-network NVS
  layouts that are verified against an application's source and present in
  the image (currently CardRadio `mp3net`). The source firmware is not
  modified. `/network` reports `preset.requested` and `preset.applied`
  (`not_modeled`, `no_known_layout` or the artifact used).

`GET /sessions/{id}/network` returns `status`, `data_plane`, `failure_codes`,
`events`, `assertions`, `isolation`, `pcap_isolation`, `pcap_sha256`,
`fixture_log_sha256`, `window`, `station_joined` and `external_requests`
(DNS names and destinations the firmware asked for outside the fixture). Events come from the peer (DHCP, DNS, TCP,
HTTP, UDP, MQTT, egress drops), from the controller WPA trace (`wifi_auth`),
and from setup steps. Guest serial text is never used as an event source.

| `status` | Meaning |
| --- | --- |
| `RUNNING` | The observation window is still open |
| `PASS` | Every assertion was observed and succeeded |
| `FAIL` | An explicit failure: see `failure_codes` |
| `PARTIAL` | The Wi-Fi driver ran or scanned but the station never joined (`no_network_activity`, optionally `wifi_scan_only`) |
| `NOT_USED` | The window closed with no station activity and `reason` is `wifi_not_initialized` (the controller never saw the guest program the Wi-Fi MAC), `no_wifi_stack` or `network_code=absent` |

`wifi_initialized` is `true` or `false` on the ESP32-S3 NIC, where the model
traces the guest's Wi-Fi DMA ring set-up, and `null` on the classic ESP32 NIC,
which has no such signal and therefore keeps `PARTIAL` for an idle window. It
comes from the controller model, never from image strings or serial text. A
firmware that links a Wi-Fi stack but never starts it is `NOT_USED`; the
caller decides whether an unused network is acceptable for the claim.
On esp32sim, `wifi_initialized=true` requires AP-side controller activity,
and a closed window with no scan, auth, association or DHCP reports
`NOT_USED` with `reason=no_station_activity` when the firmware links a Wi-Fi
stack. This establishes whether the station used this fixture during the
window. Each native setup step records serial offsets and a frame SHA when
a framebuffer is available. A UDP
packet to `0.0.0.0` (an unresolved name) is dropped as `unroutable_dropped` and
is not counted as egress.

Stable failure codes: `wifi_auth_failed` (EAPOL 2/4 or 4/4 MIC mismatch on the
controller), `dhcp_timeout`, `dns_failed`, `tcp_refused`, `http_status`,
`fixture_rejected`, `host_egress_denied`, `no_network_activity`.

The window closes early on PASS or after three WPA2 rejections. Otherwise it
runs until `timeout_seconds`. The pcap is finalized at stop; read `/network`
again after stop for the retained `pcap_isolation` and capture hash. The
evidence ZIP contains `network/review-sta-fixture.json` and
`network/review-sta-verdict.json`.

`external_dependencies` in the capability lists families that no in-session
peer can serve: RF attacks and monitor mode, LoRa/Meshtastic peers, NFC cards,
IR receivers, phone provisioning, USB hosts and arbitrary Internet/TLS
services. A review should record those as not verified because of an external
dependency.

This is virtual-device validation of the station data plane. It does not
establish RF behavior, WPA3, enterprise authentication, TLS to real services or
an untrusted-firmware sandbox. Control-firmware results are in
[tests/network/review_sta_controls](../tests/network/review_sta_controls/README.md).

### Native StickS3 monitor probe

With `sticks3-monitor-probe`, start the pinned Evil-StickS3 v1.5.1-beta
merged image using `runtime="esp32sim"` and `network: null`. In Probe
Sniffing, set `/machine/soc/wifi` property `monitor-probe` to boolean
`true` with `POST /sessions/{session_id}/qom`. This requires
`input.write` and queues one channel-1 Probe Request for the fixed
synthetic SSID `m5-fixture-07`. Query `rx_frames` on the same node for
DMA delivery and read the guest's USB Serial/JTAG or framebuffer for
the application result. A fresh session is required for a second sample.

### Native StickS3 provisioning and PaperColor unified profiles

A pinned esp32sim runtime with `sticks3-provisioning` accepts the StickS3
`sticks3-open-softap-provisioning` profile. The virtual station joins the
guest portal and submits the fixed fixture credentials. The same guest then
connects to the simulated uplink AP. Both phases use a per-session Unix
socketpair and the `network.softap.provision` ACL. The final network verdict
uses the two DHCP leases, portal HTTP responses and closed packet capture.
Call `GET /sessions/{id}/network` after stopping to read that verdict.

A pinned runtime with `papercolor-unified` accepts
`uiflow2-papercolor-unified` for the HCI-UART PaperColor probe firmware. Its
HTTP peer runs over the isolated Wi-Fi fixture socket. Its BLE controller
connects to the guest's UART1 H4 through a local Bumble peer. The native
profile uses a fixed fixture configuration and rejects custom host policy and
DNS overrides.

### Wait for a network session

```bash
curl -sS -H 'Content-Type: application/json' \
  -d '{"timeout_seconds":90,"wait_for_completion":true}' \
  http://127.0.0.1:8787/api/v1/sessions/$SID/wait
```

`GET /sessions/{id}/network` returns the final `evidence.json`, including
checks, artifact hashes, log hashes and explicit simulation-only limits.

Add `flash` to include the full isolated virtual flash while it is still
available. A stopped session releases it by default, so request the evidence
ZIP before stop or stop with `retain_flash=1`. The ZIP always contains
`manifest.json` with session timeline, file hashes, device warnings and flash
metadata; released images remain represented by their firmware hash.

### Replay a full Flash in a new session

A sparse merged image leaves bytes beyond its supplied content erased. A
filesystem partition in that region starts blank, so a first-boot mount
failure can precede a successful format. Creating another session with the
original firmware ID starts from those same initial bytes.

To test whether the guest reads persisted state on the next boot, use the
existing Flash evidence and [merged firmware upload](#upload-and-boot-an-arbitrary-merged-image)
routes.

1. Boot session A and wait for an application marker confirming the write.
   Request evidence with `include=manifest,serial,flash` and stop A with
   `purge=0&retain_flash=1`. For a stable replay image, request the retained
   evidence again after A reaches `stopped`. The runtime ACL must allow
   `flash.read`.
2. Extract only `flash/virtual-flash.bin`. Verify its exact device Flash
   size and SHA-256 against `manifest.json` under `flash` and `files`.
   Upload those verified bytes to `POST /api/v1/artifacts`, then create
   firmware with `kind=merged`, the same `device_id`, and the returned
   `artifact_id`. A full StickS3 image is 8,388,608 bytes. The uploaded
   artifact and resulting firmware SHA-256 should match the export.
3. Start session B with the new firmware ID. Check the application's readback
   marker and B's evidence manifest. `session.firmware_sha256` identifies
   B's initial image, `session.flash.session_isolated_copy` records its
   isolated copy, and `flash.sha256` identifies the bytes captured after
   boot. A's retained Flash can be re-exported to verify it stayed unchanged.
   After collecting evidence, release both sessions' mutable Flash with
   `purge=0&retain_flash=0`.

The whole image goes through the normal merged firmware admission checks.
Use resumable artifact upload with `expected_sha256` when the service
should verify the final upload hash. Keep raw Flash and configuration
contents local and publish only bounded evidence such as hashes and markers.

On 2026-11-09, the original StickS3 M5Gotchi v0.7 image formatted its blank
LittleFS partition and saved its configuration in A. The first B stopped
short of the config-load marker in a 35-second observation. A replay of the
same full export and a separate fresh A/B pair both reached
`Conf file found, loading data` in the guest. The independent A/B pair
verified source isolation, oversize rejection and upload hash rejection.
[Virtual-device evidence](evidence/2026-11-09-issue-fixes/flash-replay-summary.json)

### QOM and flash snapshots

```bash
curl -sS -H 'Content-Type: application/json' \
  -d '{"path":"/machine","depth":2,"max_nodes":500}' \
  http://127.0.0.1:8787/api/v1/sessions/<session-id>/qom-snapshot

curl -sS -H 'Content-Type: application/json' \
  -d '{}' \
  http://127.0.0.1:8787/api/v1/sessions/<session-id>/flash-snapshot
```

Use the returned `snapshot_id` values with the corresponding `diff` endpoint.
Flash snapshot diff reports changed byte count and contiguous ranges.
To initialize another session, use the full Flash export and merged upload
above. Session creation has no general Flash fixture field for a snapshot ID
or arbitrary partition label.

### Network fault and reconnect evidence

```bash
curl -sS -H 'Content-Type: application/json' \
  -d '{"action":"down","target":"radio"}' \
  http://127.0.0.1:8787/api/v1/sessions/$SID/network-fault

sleep 2

curl -sS -H 'Content-Type: application/json' \
  -d '{"action":"up","target":"radio"}' \
  http://127.0.0.1:8787/api/v1/sessions/$SID/network-fault
```

`target=link` (the compatibility default) invokes QMP `set_link` on `wifi0`.
`target=radio` locates the QEMU WiFi device's `radio-enabled` QOM property,
stops/starts beacon and management replies, and records the QOM path in the
timeline event. The radio action requires a model exposing that property; an
unsupported model returns `radio_fault_not_supported`.

A reconnect PASS needs guest-side failure/recovery and DHCP/data-plane
evidence after radio restoration; the control command alone is not a PASS.
The retained StickS3 probe also performs HTTP `/before` and `/after` requests,
yielding a pcap with the full before/after exchange.

### Read serial incrementally

```bash
curl -sS \
  'http://127.0.0.1:8787/api/v1/sessions/<session-id>/serial?offset=0&limit=65536'
```

Use `next_offset` on the next request. Serial content is decoded as UTF-8 with
replacement characters; the underlying file remains the authoritative evidence.

`channel` defaults to `console`, the existing primary log and byte-offset
contract. It does **not** imply UART0: NanoC6 HCI and Nesso unified profiles
route their USB Serial/JTAG console there. For a separately captured native
USB stream, request `channel=usb-serial-jtag`. Use `channel=uart0` for
the independent native UART0 capture, or `channel=usb-cdc` for the CoreS3 USB
OTG CDC capture. `serial_channels` in the session and observation metadata
lists the readable captures and their byte counts. Each separate option
appears when its capture file exists. A default console already carried by USB
has no duplicate USB option. An esp32sim console that combines both sources
advertises `merged: true` on the `console` entry.

Set `raw=1` to also receive the exact chunk bytes as `data_base64`, including
line endings and any bytes that are invalid UTF-8. The native workbench uses
this field to decode UTF-8 across chunk boundaries, copy byte-exact selections
and download the full capture for the selected source. Valid UTF-8 stays
readable, a literal `⟦` is shown as `⟦⟦`, and malformed or incomplete trailing
bytes are rendered as `⟦HH⟧` while remaining recoverable as their original
bytes. In Chromium, selection Copy and the Copy button write the exact capture
bytes for the selected range as a `web application/octet-stream` clipboard
flavor alongside the readable `text/plain` rendering. Byte-exact paste requires
a reader that accepts the binary flavor. If binary clipboard writes are
unavailable or denied, the workbench cancels Copy, shows an error, and directs
the user to **下载原始日志** (Download raw log) for the full channel capture.
The default JSON text and byte cursors are the same with or without this option.

Every chunk and session snapshot carries `serial_epoch`, which increments
whenever the capture is truncated or recreated (for example a legacy Tab5
reset or relaunch). The generation is saved with the capture across Device
Service restarts. When the epoch changes, the workbench clears cached sources
and reads from byte zero. When it first sees an already-open session restored
with the same epoch, it replays the capture from byte zero because older
session records can reuse an epoch. For a channel whose restored size reaches
or exceeds the cached cursor, including unchanged or growing captures, the
serial pane and Copy retain the previous cached output while replay pages are
fetched. Only a complete replay replaces that cache. If the final page and
its retry both fail, the pane and Copy still use the full previous cache.

A paging download must verify that every page keeps the snapshot's epoch,
and reject a missing or different epoch with an explicit error instead of
returning bytes mixed from two capture generations.

Every chunk echoes `channel` and `session_id`. Maintain offsets separately
for each channel. Unknown channel names return `400 invalid_serial_channel`;
a known separate channel without a capture returns
`409 serial_channel_unavailable`. The existing `serial.read` runtime ACL and
HTTP authorization apply to every channel; a denied session advertises no
readable channels. Stopped retained history remains readable, while purging
removes content. The `/logs` convenience endpoint and REPL/program output
continue to use the default console. Browser-WASM retains its existing single
console. The native workbench, sessions page and observatory select channels
explicitly and fence late responses across switches.

### Get a screenshot

```bash
curl -sS \
  http://127.0.0.1:8787/api/v1/sessions/<session-id>/frame.png \
  -o /tmp/device.png
```

The response headers include `X-Frame-Width`, `X-Frame-Height` and
`X-Frame-SHA256`. With no `max_age_ms` (or zero), every request retains the
fresh capture path, even when `If-None-Match` is sent. Evidence, readiness and
stop also capture directly. QEMU clients may opt into shared preview sampling:

```bash
curl -sS -D /tmp/m5-frame-headers.txt \
  'http://127.0.0.1:8787/api/v1/sessions/<session-id>/frame.png?max_age_ms=125' \
  -o /tmp/m5-frame.png
```

`max_age_ms` accepts an integer from 1 to 1000. The cache is per session,
demand-driven and single-flight: callers share one successful sample/capture
inside the requested age; no background frame worker or SSE is implied. TTL
starts at source capture, so PNG encoding does not extend it. A slow capture
can already be older than the reuse window when delivered; this parameter is
not a guest-to-browser latency guarantee. Failures do not return an older
successful frame. Program replacement, reset, stop and process identity changes
invalidate prior reuse. Tab5 and network sessions reject shared preview with
`frame_preview_not_available`; their existing default capture behavior remains.

Opt-in replies add quoted PNG SHA256 `ETag`, `X-Frame-Captured-At`,
`X-Frame-Capture-Seq` and `X-Frame-Source` (`live` or `persisted`). When recorded,
they also carry `X-Frame-Execution-ID`, `X-Frame-Revision-ID` and
`X-Frame-Program-State`. These label the execution current during capture;
they do not prove application readiness or atomic sampling with Unit/serial
state. Cache hits retain the original timestamp/context. A stopped session
returns retained history with its old timestamp; unknown legacy fields stay
absent. The sequence counts preview samples published by this process,
including re-read history; it is neither guest draws nor all fresh API captures.
Internal monotonic TTL clocks are excluded from JSON, persisted metadata and ZIPs.

Send the previous `ETag` as `If-None-Match` on the opt-in URL. Matching pixels
return 304 with no body and the current sample metadata headers, even when a
new execution produces identical pixels. Retain the displayed blob on 304 and
process its metadata separately. Headers are CORS-exposed; conditional access
keeps existing Bearer authorization and does not enable disk caching.

API 1.59 keeps the default `orient=panel` PNG in raw panel coordinates. Native
SPI TFT runtimes with the read-only `frame-presentation` QOM observer also return
`X-Frame-Orientation` (`known`, `mirrored`, `unknown` or `unstable`) and, only
when known, `X-Frame-Rotation` (`0`, `90`, `180` or `270`, clockwise). The angle
maps the raw panel image to the controller's logical address axes; it does not
infer text direction or prove a redraw is complete. Actual MADCTL state,
`apply_madctl`, fixed glass rotation, visible/memory sizes and offsets determine
the hint. CASET/RASET partial-write window dimensions do not determine it.
`X-Frame-Presentation` is a JSON string containing this bounded snapshot and
its controller generation. The service reads the observer before and after
capture; a changed generation is `unstable`, including A-to-B-to-A changes.

Request `?orient=display` explicitly to receive a losslessly rotated derivative
of that captured image. `X-Frame-Coordinate-Space` identifies `panel` or
`display`; `X-Frame-Raw-SHA256` identifies the original PNG, while
`X-Frame-SHA256` and ETag identify the returned PNG. Width/height describe the
returned representation. Shared requests for both representations reuse the
same sample and capture sequence while within `max_age_ms`. Rotation never
changes the stored raw frame, 3D texture, physical touch coordinates or guest
controller state. Metadata persists with the raw frame and evidence ZIP.

Old runtimes, legacy history and unsupported display controllers report
`unknown`; mirrored MADCTL states report `mirrored` with no rotation angle.
These and unstable captures reject `orient=display` with HTTP 409
`frame_orientation_unavailable`, while raw capture remains available. Invalid
or repeated `orient` parameters return HTTP 400 `invalid_frame_orientation`.
Devices without a framebuffer retain `display_not_available`. On a 304,
consumers must still process the current orientation headers: identical raw
pixels can accompany a changed controller orientation. This native API contract
does not change the separately pinned browser-WASM presentation path.

The Live Sessions page uses 125 ms shared sampling for QEMU and polls active framebuffers independently
from session metadata, targets about 8 FPS, and skips texture updates when the
frame hash is unchanged. For a recently stopped session it returns the persisted
last-known frame.

### Inject input

For a Tab5 USB stick, upload a raw disk image to `POST /api/v1/artifacts`.
Use 1 or more complete 512-byte sectors and at most 64 MiB. Create a Tab5
session with `runtime:"esp32sim"` and set `usb_msc_image_artifact_id` to that
artifact's SHA-256 ID. The pinned runtime must advertise `tab5-usb-msc`.
The session loads this image read-only at startup and starts with the stick
unplugged. To use a different image, create a new session. The session
response and history retain the image artifact ID.

To plug in or unplug the full-speed USB stick, send one of these bodies to
`POST /api/v1/sessions/{session_id}/input` with `input.write` permission:

```json
{"kind":"usb-msc","action":"attach"}
{"kind":"usb-msc","action":"detach"}
```

An optional `settle_seconds` (0–5, default 0.3) delays the receipt after
controller submission. Use guest serial or application output to verify
USB enumeration, reads and removal. The Tab5 root port holds one virtual
USB device. Detach the current device before switching between MSC and HID.
An invalid image ID or size returns `400 invalid_usb_msc_image`. An unknown
artifact returns `404 unknown_artifact`. Unsupported boards or runtimes
return `409 not_supported_on_runtime` at session creation. MSC input without
a bound image on native Tab5 returns `409 unsupported_input`.

On standalone native CoreS3 sessions, `kind:"usb-cdc"` uses the emulated
USB OTG port and the guest's CDC-ACM interface. It is available with the
`usb-otg-cdc` runtime feature. These requests enumerate and open the interface,
send exact bytes and poll bulk IN, and disconnect the virtual cable:

```json
{"kind":"usb-cdc","action":"open"}
{"kind":"usb-cdc","action":"transfer","tx_hex":"0d","read_ms":150}
{"kind":"usb-cdc","action":"close"}
```

`open` reports VID, PID and the two bulk endpoint addresses. `transfer`
accepts an optional `tx_hex` with at most 256 bytes, and 1–500 virtual ms
for `read_ms` (default 150). The response reports transferred byte counts.
Read CDC output at `/serial?channel=usb-cdc` using its own offset. Each
transfer captures up to 4096 bytes at USB packet boundaries. Issue read-only
transfers while waiting for output, including after a reply reaches the capture
limit. Bulk IN polling runs only during a transfer. Start polling promptly
after a guest action that prints asynchronously to reduce gaps in the capture.
The evidence ZIP includes captured bytes in `usb-cdc.log`. Reopen the cable
after a guest reset. This input requires
`input.write`. Transfers also require `serial.read`, and transfers containing
bytes require `serial.write`. This explicit permission allows arbitrary
console input, including code at the firmware’s REPL.

For independent native sessions, send a physical board control or a keyboard
key by name. A board without the requested control returns HTTP 409
`unsupported_input`. Cardputer and Cardputer-ADV expose Fn as `fn` and use
their respective GPIO matrix and TCA8418 controller. The QEMU ADV runtime
must expose the `/machine` property `keyboard-full-map`. The ADV's boot button
has no QEMU input mapping.

On native AtomS3 (C123), both the default ST7735S and legacy GC9107 variants
use `kind:"button"` with `control:"a"` (alias `"button"`) for a screen press.
This drives the active-low GPIO41 button. Semantic touch actions return
HTTP 409 `unsupported_input`. A 0.6-second hold queues 600 virtual milliseconds
and returns `timing.completion:"queued"`.

```json
{"kind":"button","control":"b","action":"hold","seconds":5}
{"kind":"button","control":"a","action":"double_click"}
{"kind":"chord","target":"button","keys":["a","b"]}
{"kind":"chord","target":"keyboard","keys":["fn","semicolon"]}
{"kind":"encoder","delta":3,"edge_period_ms":50}
{"kind":"touch","x":67,"y":160,"action":"hold","seconds":1}
```

- `button`, `keyboard` and explicit touch actions accept `click`, `hold`
  and `double_click`. A click is 120 ms. A double click submits two 120 ms
  presses with a 120 ms release gap. `seconds` is for a hold only, defaults
  to 1. Semantic buttons accept 0.001–10, and keyboard and touch accept 0.001–5.
  A standalone QMP key uses the existing virtual queue. A semantic
  StickS3 button submitted with QMP status `suspended` uses direct press
  and release edges with a host wait between them. The receipt reports
  `timing.clock:"host"` and `timing.completion:"events_sent"`. This allows a
  configured wake input to reach the model while the virtual key queue is
  frozen. The receipt establishes dispatch only. Pair a fresh frame with
  guest run state when diagnosing wake or startup. In the
  [native StickS3 All day watch comparison](validation-ledger.md#2026-11-19-sticks3-原版手表两次浅睡唤醒),
  a B click restored a lit frame on both wakes. Each later black frame
  coincided with a new guest suspension while the session still held its
  lease. Touch and the NanoC6 GPIO button also use synchronous host timing.
- A QEMU chord presses two to four distinct model controls in one QMP input
  batch, holds them for 0.45 host seconds by default, and releases them in
  reverse order in one batch. `target` defaults to `keyboard` on either
  Cardputer and to `button` elsewhere. Chords use physical key names. Core2
  touch buttons share a single contact and cannot form a simultaneous
  chord. These host-timed controls are separate from the legacy virtual
  key queue. Avoid overlapping queued and direct input on the same key.
- esp32sim uses the board's press and release mappings for button chords and
  double clicks. The chord presses all controls before waiting and releases
  them in reverse order. A board with missing or shared button edges returns
  HTTP 409 `unsupported_input` before any edges are sent. The host timing
  receipt describes dispatch. Check guest evidence for the application action.
- Cardputer and Cardputer-ADV on esp32sim accept the same keyboard chord
  payload. A key without an esp32sim mapping, such as `alt_r` on the original
  Cardputer, returns HTTP 409 `unsupported_input`.
  Keys go down in list order and up in reverse order through the
  board's keyboard controller, followed by `settle_seconds`. For Fn+Left,
  send `["fn", "comma"]`. Use `dot`, `slash` and `semicolon` for
  Fn+Down, Fn+Right and Fn+Up. Direct `kind:"key"` or `kind:"keyboard"`
  inputs for `esc`, the arrow keys and `delete` use the mapped Fn chord.
  Use `tap`, `click` or `hold` for these actions. Raw physical edges
  continue to use their physical key names, such as `grave_accent` or `del`.
- Dial `encoder` accepts a signed nonzero integer between -128 and 128 and
  changes the native quadrature controller's detent target. A second
  request while movement is pending returns HTTP 409 `input_busy`. A
  successful response gives the new target and the prior controller
  state with `controller.completion=queued`. The service selects 35 ms per
  physical edge when `edge_period_ms` is omitted on a paced runtime.
  An explicit value selects 5–100 ms per edge for that motion. Each detent
  uses four edges, so 128 default detents schedule about 17.9 seconds of
  virtual motion. The receipt reports the selected interval. Runtimes with
  the legacy controller still report 5 ms for an omitted interval and
  reject an explicit interval with HTTP 409 `unsupported_input`.
  Poll `/machine/encoder` `delivered-detents` and `gpio-edges` to observe
  physical delivery and check the guest application output separately.

Semantic inputs accept `settle_seconds` between 0 and 5 as a host wait
after dispatch. Acceptance and timings do not establish an application
response. Managed Preview, Tab5 and the diagnostic network backend do
not implement this semantic contract. Existing `key` and pointer commands
remain available on their supported paths.

Automatic key tap in an independent QMP session:

```json
{"kind":"key","key":"a","action":"tap","hold_seconds":0.1,"settle_seconds":0.3}
```

Omitting `action` selects `tap`. Its `hold_seconds` defaults to `0.45` and
must be finite and between `0.001` and `5`, inclusive. The service rounds the
duration up to whole milliseconds and submits QMP `send-key`. QEMU schedules
the press and release on its **virtual clock**, so host load does not shorten
the requested guest hold. Multiple taps use QEMU's ordered keyboard queue;
the existing queue also inserts a release gap equal to the hold duration.
`settle_seconds` is only a host wait after submission.

The response and input event include, for example,
`"timing":{"clock":"virtual","hold_seconds":0.1,"hold_time_ms":100,"completion":"queued"}`.
`accepted:true` confirms command submission, not queue completion or an
application click. Observe the guest's actual output separately. Explicit
down/up events do not join or cancel this queue. `system_reset` does **not**
guarantee cancellation of already queued input; stopping the owned VM destroys
its queue. There is no per-Run queue completion/cancellation protocol.

Managed Preview sessions therefore retain their synchronous default tap:
450 ms of host time between press and release. NanoC6 retains its GPIO-button
tap, whose host hold is `settle_seconds`. Both return `timing.clock:"host"`
and `timing.completion:"events_sent"`; neither guarantees a guest duration or
application response. Explicit key `hold_seconds` on either path returns
HTTP 409 `unsupported_input`. This preserves Preview Run replacement fencing.

Physical hold uses separate key-down and key-up requests. The Live Sessions 3D
shells use this form so a model button is down only while the pointer is held:

```json
{"kind":"key","key":"a","action":"down","settle_seconds":0.02}
{"kind":"key","key":"a","action":"up","settle_seconds":0.02}
```

`hold_seconds` with key `down` or `up` returns HTTP 400 `invalid_input`.
These immediate edges and browser pointer-held controls retain their existing
timing. The existing QEMU touch, longpress and drag paths use host timing.
The optional native Tab5 GT911 tap and drag use the controller's virtual scan clock.

Touch:

```json
{"kind":"touch","x":67,"y":160,"settle_seconds":0.3}
```

Long press:

```json
{"kind":"longpress","x":67,"y":160,"hold_seconds":1.0}
```

Drag:

```json
{"kind":"drag","x1":20,"y1":200,"x2":100,"y2":200}
```

### Set a QOM value

```bash
curl -sS -H 'Content-Type: application/json' \
  -d '{"path":"/machine/bmi270","property":"accel-x","value":0.25}' \
  http://127.0.0.1:8787/api/v1/sessions/<session-id>/qom
```

QOM is a trusted-local control surface. Do not expose arbitrary QOM access to
untrusted tenants.

### Upload and boot an arbitrary merged image

```bash
curl -sS -X POST \
  -H 'Content-Type: application/octet-stream' \
  -H 'X-Artifact-Name: webburner.bin' \
  --data-binary @webburner.bin \
  http://127.0.0.1:8787/api/v1/artifacts
```

Then create firmware:

```bash
curl -sS -H 'Content-Type: application/json' \
  -d '{"device_id":"cores3","kind":"merged","artifact_id":"<sha256>"}' \
  http://127.0.0.1:8787/api/v1/firmware
```

Then create the session with the returned `firmware_id`:

```bash
curl -sS -H 'Content-Type: application/json' \
  -d '{"device_id":"cores3","firmware_id":"<firmware-id>","ttl_seconds":900}' \
  http://127.0.0.1:8787/api/v1/sessions
```

This accepts a merged image or segmented image. It does not prove that a vendor
artifact is complete; if the source provides only an app image, the caller must
upload the bootloader, partition table and filesystem segments as well.

When esp32sim expands the board Flash capacity beyond the firmware record's
capacity, the session and evidence manifest retain the normalized firmware
record digest in `firmware_sha256`. `artifact_sha256` identifies the first
source artifact, and `source_artifacts` lists all source artifacts.
`flash.firmware_sha256` identifies the prepared Flash image at the runtime
capacity before guest writes.

### Renew or delete

```bash
curl -sS -H 'Content-Type: application/json' \
  -d '{"ttl_seconds":900}' \
  http://127.0.0.1:8787/api/v1/sessions/<session-id>/renew

curl -sS -X DELETE \
  'http://127.0.0.1:8787/api/v1/sessions/<session-id>?purge=0&retain_flash=0'
```

Both `POST /sessions/{id}/stop` and `DELETE /sessions/{id}` apply the same
Preview protections. A purge returns `409 retained_preview_history` when
retention protects the session or cannot establish that deletion is safe.
Preview-managed session mutations require the Preview management handle.

Without `purge=1`, `session.json`, the event timeline, serial/QEMU logs, the
last frame and device state remain under the state directory. The mutable
`virtual-flash.bin` is deleted by default because it is the largest per-session
artifact and is usually not needed after the evidence bundle and frame are
collected. Pass `retain_flash=1` when a stopped session must continue to support
flash reads, snapshots or before/after diffs. The session is removed from the
active capacity count immediately and is restored as history after a service
restart.

## Concurrency and lifecycle rules

- one session owns one flash copy and one QEMU process;
- a session cannot be shared by two leases;
- `max_sessions` is global;
- `max_per_device` applies to each device model;
- capacity limits can be changed with `--max-sessions`, `--max-per-device`,
  `M5_SERVICE_MAX_SESSIONS`, or `M5_SERVICE_MAX_PER_DEVICE`;
- expired sessions are stopped by a janitor thread;
- expired sessions release their mutable Flash unless
  `M5_SERVICE_RETAIN_SESSION_FLASH=1`;
- stopped/failed sessions remain queryable across service restarts while they
  satisfy the configured age/count/byte retention limits;
- the janitor prunes the oldest stopped/failed sessions first and never touches
  active states;
- unreferenced artifact, firmware and prepared-flash cache entries become
  eligible for GC after `M5_SERVICE_CACHE_GRACE`; protected entries referenced
  by a retained session or firmware record remain;
- abandoned resumable-upload staging and expired upload-control records are
  removed by the same janitor;
- writes and new leases fail with HTTP `507 storage_exhausted` before consuming
  the configured free-space reserve. The error includes `available_bytes`,
  `required_bytes`, and `reserve_bytes`;
- a session that was still active when the service stopped is re-attached only
  after PID start-time, QMP-socket ownership and `query-status=running` checks;
  unverified sessions become `failed` with `interrupted=true` and an explicit
  event. Trusted-host unified sessions additionally recreate the HTTP fixture
  with durable request generations and adopt a surviving BLE peer only after
  exact process ownership checks. Namespace-managed, Tab5 and cross-host
  companion recovery remain unsupported and fail closed;
- `GET /sessions?include_stopped=0` hides stopped/failed history from a UI;
- the web dashboard shows active leases plus sessions completed in the last
  30 minutes when a last-known frame or serial-only view is available;
  “显示全部历史” expands the list;
- `DELETE /sessions?state=stopped&purge=1` removes stopped/failed history and
  their per-session files; a later `POST /storage/prune?include_cache=1`
  garbage-collects caches that are no longer referenced;
- a guest reset does not make a session safe for a different tenant;
- delete and recreate for tenant isolation.
- `running` is an emulator-process state; use serial markers or screenshots to
  establish application and visual readiness.
- capacity errors return `429` with `Retry-After: 2`.

## Retired runtime evidence and limitations

These results apply to the archived QEMU and esp-emu runtime profiles.
See [Native esp32sim sessions](#native-esp32sim-sessions) for current
admission and [the runtime gap register](runtime-model-gap-register.md)
for known model limits.

- `runtime=network` sessions were diagnostic lanes; StickS3, CoreS3,
  Cardputer ADV, StopWatch, AtomS3R, PaperColor, PaperMono, StackChan,
  StamPLC, NanoC6 and Nesso N1 instead use `runtime=qemu-unified` with their
  unified profiles for one combined guest (`qemu-ble` remains a legacy alias);
- supported S3 unified profiles exercise an Open AP on one fixed virtual
  channel. `qemu-wifi/profile=generic-observe` additionally validates
  WPA2-PSK M1-M4, pairwise CCMP RX and the correct/incorrect-password split.
  WPA3, group-key multicast and a native S3 PHY/radio model remain out of
  scope. BLE is HCI-offload over UART1 (UART2 on StackChan);
- Core2 radio support remains environment-gated; `qemu-wifi` and `qemu-ble`
  are compatibility runtimes. `qemu-unified` with
  `profile=core2-unified` combines OpenMAC WiFi, UART1 BLE NUS and board
  peripherals in one `m5core2` guest;
  `core2-ble-advertise` stops at native controller/advertising control;
  `core2-hci-gatt` closes external Bumble GATT without WiFi.
  `core2-native-hci` closes stock-firmware external NUS GATT together with
  board/frame/QOM, WiFi/public network, pcap and evidence in five independent
  service leases without GDB. Two independent `5×10s` hold batches also pass
  `10/10`; three `60s` holds pass `3/3`, and two `120s` holds pass `2/2`,
  with zero HLI errors and empty HLI/meta queues. Patch `0008` preallocates
  real guest HCI-event buffers and ACL mbufs; two independent no-stagger
  `4×120s` gates pass `8/8`, with 36 events and 9 ACLs per lease on the fast
  path and zero errors/reset/panic. Two three-instance `3×120s` gates also
  pass `6/6`; their peer scan window is derived from session readiness and
  the current fixed-clock sustained PSRAM sweep floor is `hold/12`. The first four-instance
  `4×120s` batch failed `1/4` in NimBLE ACK/HLI handling; `0009` expands the
  real guest reserve to `8/4`, after which two independent four-instance
  batches pass `8/8`. Two independent five-instance `5×120s` batches with a
  30-second startup stagger pass `5/5` each (`10/10`) at maximum concurrency 5.
  The earlier `shift=auto` zero-stagger implementation passed one `5/5`
  batch but an independent confirmation failed `3/5`. The current default is
  fixed `icount shift=5,align=off,sleep=off`; `M5_CORE2_ICOUNT_SHIFT` accepts
  `auto` or `0-10` only as an explicit diagnostic override, while the
  concurrency gate requires the fixed value. The adaptive `auto` override
  sets `sleep=on,max-shift=5` on the classic ESP32 backend. At the bound,
  virtual time can fall behind the host clock. Core2 also
  defaults the QEMU per-vCPU icount slice cap to `10000` ns; set
  `M5_CORE2_ICOUNT_MAX_PERCPU_NS=0` to reproduce the uncapped scheduler or
  provide an explicit `1000-1000000000` value for a diagnostic A/B. The cap
  does not change the guest API or watchdog configuration. The unified test
  workload starts its BLE server before WiFi and sustained PSRAM stress. Two new independent
  zero-stagger `5×120s` batches then pass `5/5` each (`10/10`) at maximum
  concurrency 5, with 14-15 PSRAM sweeps per lease and zero HLI/reset/panic/
  dropped counters. Two independent zero-stagger `6×120s` batches then pass
  `6/6` each (`12/12`) at maximum concurrency 6, with 12-13 PSRAM sweeps per
  lease. An eight-instance control under the old floor failed `4/8` only
  because four leases completed 11 contiguous sweeps while all other checks
  passed. After calibrating to `hold/12`, two independent `8×120s` batches
  pass `8/8` each (`16/16`) at the service per-device cap of 8. The current
  runtime instead uses a `hold/40` floor with at least three PSRAM sweeps and
  bounded HTTP/public recheck recovery; two independent `2x60s` controls pass
  `4/4`. Two independent nine-instance runs passed `9/9`, but a third failed
  `8/9` after a `ble_hs_hci_process_ack` panic at `0x402630cc`, so the default
  cap remains 8 and runner concurrency 9 is rejected. Three independent
  leases pass
  each of the 20, 30, 60, 120 and 121 same-guest reconnect gates; the
  121-cycle runs balance HLI 3405/3405, deliver 2316 events and 1089 ACLs,
  and return the connection/L2CAP/GATT pools to 3/9/3.
  `network.ble_linger_seconds` can keep the external GATT peer connected
  beyond its initial exchange; two active-link `600s` holds pass `2/2` with
  `peer-closed=0`, `tx-queue-depth=0` and `last-error=0`. A `7200s`
  artifact-bound active-BLE hold passes the functional gate with frozen
  firmware/ELF/QEMU hashes, frame/QOM/WiFi/public DNS/HTTP/GATT/pcap and
  cleanup; QEMU host RSS grows from 744160 to 1202176 KiB, so memory growth
  remains the historical unbounded-TCG `REVIEW`. The later `tb-size=128`
  artifact-bound `7200s` rerun also passes with 240 resource samples, RSS
  `323536→252992 KiB` and phys footprint `250880→188416 KiB`; the tested
  host-memory workload shows no sustained growth, while physical PSRAM/cache
  timing remains `NOT RUN`.
  `network.ble_reconnect_cycles` (1-121) asks one external peer process to run
  multiple complete scan/connect/GATT/disconnect cycles without restarting the
  guest; `network.ble_reconnect_delay_seconds` controls the pause before the
  next scan. Stock Core2 passes 20, 30, 60 and 120 complete cycles in each of
  three leases after the peer compatibility layer stopped returning a response
  for no-response opcode `0x0c35`;
  the historical failure and root cause remain in
  `evidence-2026-10-24-reconnect2-fail.json`;
  the ten-, twenty-, thirty-, sixty- and 120-cycle evidence is
  `evidence-2026-10-24-hci4-reconnect10-3x.json`,
  `evidence-2026-10-24-hci4-reconnect20-3x.json`,
  `evidence-2026-10-24-hci4-reconnect30-3x.json`,
  `evidence-2026-10-24-hci4-reconnect60-3x.json` and
  `evidence-2026-10-24-hci4-reconnect120-3x.json`. Three independent leases
  pass 120 cycles each. The first 121-cycle run completed 29 cycles and
  started cycle 30 before a fixed 180-second readiness budget terminated a
  healthy session with no guest panic. Device Service and the runner now use
  the same workload-aware budget
  `min(7200, 60 + cycles * (6 + reconnect_delay_seconds))`; 121 cycles with
  a two-second delay therefore receive 1028 seconds. The failed run remains
  in
  `evidence-2026-10-25-hci4-reconnect121-readiness-timeout-1x.json`. A later
  reconnect-only run completed `121/121` but exposed accelerator sampling
  only inside the hold path; after moving that sample to first-running state,
  all three independent artifact-bound 121-cycle leases pass every required
  check. The aggregate evidence is
  `evidence-2026-10-25-hci4-reconnect121-3x.json`; it binds identical
  firmware/ELF/QEMU/tool hashes across runs and includes the earlier
  single-lease evidence. The first four-instance `4x120s` batch fails `1/4`
  in NimBLE ACK/HLI handling; `0009` expands the real guest reserve and two
  independent four-instance batches then pass `8/8`. Two independent
  five-instance staggered batches then pass `10/10`; fixed-icount zero-stagger
  five-instance batches also pass `10/10`; two six-instance batches pass
  `12/12`, and two calibrated eight-instance batches pass `16/16`, while the
  earlier `shift=auto` `5/5 PASS`/`3/5 FAIL` and eight-instance threshold
  `4/8` controls remain historical evidence. The remaining validation gates
  are more than eight instances, long-run throughput and additional teardown modes;
  `core2-native-vhci` remains a GDB diagnostic/compatibility profile whose
  repeated-lease result was `1/2`; neither profile is a bit-exact BT
  controller model;
- `network.ble_post_pass_continuity=true` is an explicit trusted-host test
  mode: the BLE peer emits its initial PASS, waits for the session-local
  `ble-continuity.trigger`, then performs one extra GATT cycle. Combined with a
  bounded worker `request.evidence_delay_seconds`, a runtime restart fixture
  can adopt the peer, recreate the HTTP fixture, trigger the second GATT cycle,
  observe a second guest HTTP request, and only then collect evidence. The
  trigger is not a production guest-control API;
- NanoC6 `nanoc6-hci-ble` closes board peripherals, QEMU C6 WiFi DHCP/HTTP
  and UART1 HCI BLE in one C6 guest;
- Nesso N1 `nesso-unified` adds display/touch, PI4IOE, BQ27220/AW32001,
  BMI270, SX1262, IR, buzzer, QEMU C6 WiFi DHCP/HTTP and UART1 HCI BLE in
  one C6 guest. Stock Nesso UIFlow2 `hardware.RGB()` remains `NOT RUN`;
- CardputerZero is not enabled;
- Tab5 camera/audio/USB/SDIO and dynamic peripheral state remain incomplete;
- uploaded Tab5 firmware can execute without an ELF. Default screenshots and
  touch input require matching symbols. The opt-in esp-emu DSI receiver
  captures native frames and the optional GT911 ESP Part enables taps and single-contact drags
  for the GT911/ILI9881C board without guest symbols;
- normalized `device-state` probes currently exist for StickS3, CoreS3,
  Cardputer ADV, StopWatch, AtomS3R, PaperColor, PaperMono, StackChan and
  StamPLC, plus environment-gated Core2; other devices expose session
  metadata, framebuffer and serial without inventing component values;
- a verified running QEMU process can be re-attached across service restart;
  Tab5/network lanes, paused QEMU, stale PIDs, changed start times and missing
  QMP sockets remain interrupted history;
- local Linux QEMU namespace sessions use the process boot identity, start
  time and session-specific launch receipt for restart cleanup. The service
  requests cooperative supervisor stop without a QMP connection. It releases
  the old lease and writable Flash only after the supervisor exits and the
  sandbox confirms the guest and its fixtures were cleaned up. If ownership
  or cleanup is uncertain, the session stays `stopping` and keeps its resources
  for another check. A named egress gateway also needs a matching outer
  supervisor journal and verification that the old namespace binding, host
  virtual link and NAT table are gone. After the outer supervisor disappears,
  version-2 journals allow cleanup using the launch-bound inner supervisor and
  kernel resource identities. Cooperative recovery requires the same Linux boot
  and worker PID, mount and network namespaces, verified guest termination
  and an empty old network namespace. Version-3 journals also record a
  per-launch inherited lock and a committed inner process before the guest
  can start. The outer launcher transfers the lock and permit above the three
  standard-stream descriptors, including when it starts with stdin closed.
  The inner still validates the descriptor identities and launch receipt
  before starting QEMU. The original CardputerDict firmware passed a
  [closed-stdin allow/deny comparison](validation-ledger.md#2026-11-19-linux-网关闭合-stdin-复验)
  on a Linux worker with no virtual NIC. An exited outer also ends the initial
  QMP wait without holding the startup transaction until its normal timeout.
  If the outer exits
  before inner evidence exists, the service
  can release fully identified resources after the original lock is
  available and the namespace contains no tasks. Legacy or incomplete
  kernel ownership and conflicting evidence leave cleanup pending. The
  [active cold-boot comparison](validation-ledger.md#2026-11-19-linux-活动审核冷启动恢复)
  observed `stopping` and `stop_pending` after the kernel scope changed.
  The old evidence remained readable while its lease and writable Flash
  were retained. Reviewer returned HTTP 409 on the same saved-snapshot
  retry while session recovery remained pending. A matching controller receipt
  permits [cold retirement](#local-worker-lifecycle) for the exact stopped
  launch;
- reference firmware must already exist in `platform/.cache/firmware`;
- custom firmware must match the selected device's SoC, flash size, partition
  layout and modeled controllers;
- Core2 startup starvation is mitigated by deterministic TCG/icount scheduling
  (10/10 first attempts), but physical cache/PSRAM equivalence remains
  unverified. `core2-native-hci` passed `HCI-4` in five independent Device
  Service leases with no GDB bridge, and the halt-gated `5×10s`
  extended-run gate passes two independent batches. The `0008` fast path also
  closes two-instance no-stagger cold start with two independent `8/8`
  aggregate gates; two three-instance gates add `6/6`. The first four-instance
  batch failed `1/4`; `0009` expands the real guest reserve and two independent
  four-instance gates then pass `8/8`. Two five-instance 30-second-stagger
  gates pass `10/10`, and two fixed-`shift=5` zero-stagger gates pass `10/10`;
  the earlier adaptive-time `5/5 PASS`/`3/5 FAIL` evidence remains retained.
  Two fixed-icount zero-stagger six-instance gates pass `12/12`; after the
  historical `hold/12` calibration, two eight-instance gates pass `16/16`.
  Current tool-hash `2x60s` controls pass `4/4`. Nine-instance capacity is
  rejected because one of three independent attempts reproduced the NimBLE
  ACK panic at `0x402630cc`; a fresh eight-instance cold-start rebind under
  host overload remains open. Long-run throughput, additional teardown modes,
  bit-exact controller/baseband, coexistence and
  same-firmware hardware validation remain open;
- CoreS3 UIFlow startup palette/alpha PNG images have a known striped-rendering
  boundary; ordinary opaque drawing is unaffected. See
  [`cores3-image-rendering-boundary.md`](cores3-image-rendering-boundary.md);
- the API creates simulation evidence only, not real-hardware PASS;
- QEMU stderr/stdout and serial logs can contain firmware-controlled text and
  must be treated as untrusted evidence.
