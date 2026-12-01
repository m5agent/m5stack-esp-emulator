# esp32sim browser execution glue

The ES modules and MIT license in this directory come from the
[M5Stack esp32sim fork](https://github.com/m5agent/esp32sim/tree/22e198350d26498d38f29fc63ecbf55ee8040dfd).
The browser runtime extends the
[backend completion milestone](https://github.com/m5agent/esp32sim/tree/m5-milestone-backend-complete-20261201).
It includes PaperMono and PaperColor timed PM1 input and PaperColor SPI SD.
The SCSCL model uses the protocol header, packet length and checksum to frame
StackChan's UART messages across guest scheduling gaps.
The CoreS3 fixture profiles use per-session Port A
Ultrasonic-I²C and Port B Relay models. The Dual Kmeter preset uses the optional
I²C board profile `m5stack-cores3+dual-kmeter`. Cardputer-ADV's CAP profiles
connect the modeled radios through a same-origin browser pair. LoRa1262 and
LoRa868 CAP GNSS fixes use the modeled UART2 receive path.
The optional CoreS3 QRCode Module profile combines a PI4IOE5V6408 expander
with a baud-timed M14 UART endpoint for its four documented scan modes.
The browser pin extends `m5-milestone-service-parity-20261127` with classic
ESP32 PSRAM sizes, board eFuse parity, Tab5 revision selection, and board
input and media transport. The browser API descends from the CoreS3 and Cardputer-ADV milestone
`76e8b35710d1879e073f73c4a03bd11b216fb95f`. It adds Web protocol commands for
physical keyboard edges and PMIC power presses, queue acknowledgements, resume,
and ADV presentation rotation. The existing `esp32sim_in_text` WASM export
dispatches input through the board model. The Worker publishes panel RGB565,
console bytes and speaker PCM.

The optional CoreS3 profiles add FACES, ENV, CardKB, Modbus RTU,
Fingerprint2, Mini Scales, Unit 8Servos and ACSSR Modbus RTU.
The Worker routes the documented browser network cases through in-memory peers.

`legacy/` preserves the exact previously reviewed sources from
[esp-online-tester](https://github.com/zhuzhe1983/esp-online-tester/tree/3cd3db3b7202e9fc559328c7247c11134c0437f9)
for the original PaperS3 and StopWatch preview. The browser milestone ships
updated profiles for both boards and preserves StopWatch's interpreter
configuration for the V0.5 IMU example. Each `source.json` records the source
paths, byte counts and SHA-256 values of its modules and license.

```sh
rustup toolchain install 1.99.1 --profile minimal --target wasm32-unknown-unknown
python3 platform/tools/bootstrap_browser_runtime.py --fetch-rom
python3 platform/tools/bootstrap_browser_runtime.py --legacy --fetch-rom
python3 platform/tools/build_public_site.py --output .work/browser-site \
  --browser-runtime .work/browser-runtime \
  --legacy-browser-runtime .work/browser-runtime-legacy
```

The bootstrap uses a clean Git archive, `Cargo.lock`, offline Cargo resolution
and fixed production compiler flags. If Cargo's dependency cache is empty, run
`cargo +1.99.1 fetch --locked --target wasm32-unknown-unknown` in the matching
source checkout first. `--rom` accepts an existing ELF with the reviewed SHA-256.
The build writes the runtime, reviewed ROM and their receipts to ignored storage.
The optional `--diagnostic-wasm` path is limited to the old deployed WASM and
requires explicit diagnostic export. Firmware stays outside the export.

The browser Worker uses ordinary WebAssembly memory. Input receipts confirm
queueing. Serial and controller frames establish what the guest did. Reset
reopens the original Flash bytes and stops the previous Worker. Session Flash
contents do not persist across runs.
