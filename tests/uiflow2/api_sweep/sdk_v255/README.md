# UIFlow2 v2.5.5 stock SDK binding replay

This fixture exercises StopWatch and StickS3 through a dedicated esp32sim
Device Service. Fetch the stock originals from the
[firmware archive](https://github.com/m5agent/m5stack-firmware-archive/tree/9803a2ebb182082470cf9bc8485822e93bfd5a8e/devices).
Use the archive SHA-256 and keep the original BIN outside Git.

The service imports the original BIN with erased Flash padding and creates a
live programming session with its application partitions preserved. The
service installs a REPL bootstrap in the session filesystem and runs the same
probe through the modeled UART. This tests the original frozen bindings with
a controlled application. The factory launcher and UIFlow account are outside
this fixture.

A test-only `review-sta` peer serves HTTP, Modbus TCP and TLS over the
Device Service's virtual Ethernet socketpair. The TLS server uses a disposable
certificate valid from 2020 through 2035. Every lane in a run uses that same
certificate, tests January 1, 2026 at noon and repeats at January 1, 2036 at
noon. The UART1 socket attaches the independent RTU peer to the simulated
controller. It verifies the request CRC, then sends a correct frame, a
wrong-CRC frame or no response as requested by the register number. The BLE
decoder test supplies literal 16-bit and 32-bit Service UUID AD structures.
It runs independently of the native BLE link tests.

Use Python 3.12 or newer with `Pillow`, `cryptography` and
`littlefs-python==0.19.0`. Provision the runtime and ROM assets pinned by
`scripts/esp32sim-runtime.lock.json` and export `M5_ESP32SIM_RUNTIME_DIR`.
Use free service and UART ports in `19100–19299`.

```sh
/usr/bin/lockf -k "$HOME/.cache/m5agent/heavy.lock" nice -n 10 \
  python3 tests/uiflow2/api_sweep/sdk_v255/run.py --port 19164 --uart-port 19168 \
  --out .work/sdk-v255-replay \
  --image stopwatch stock /path/to/stopwatch-v2.5.5.bin 2d97255a3f1429234606a5e7e68cbe16f5856068c310043979e9eb6c10507513 \
  --image sticks3 stock /path/to/sticks3-v2.5.5.bin b6e024fe156b7d4d418b2d3674b94687d7d66fb88dcd7e4b2c8c3672b8b162eb
```

Add `--image BOARD rebuild BIN SHA256` and
`--image BOARD candidate BIN SHA256` for the same-version SDK build and
candidate firmware. The build receipt should identify the release source,
submodule revisions, ESP-IDF, board configuration, ELF and packaged BIN.
The candidate applies 0001's Canvas hunk and patches 0002, 0021, 0022, 0023 and
0025 to the release tree. See the [patch sources](../../../../patches/uiflow2-api/README.md).
The release reference already contains distinct TLS, Image and Spinbox
changes. Record their behavior independently on the stock bytes.

To rebuild the matching release, use an authorized checkout of the SDK
maintainer tag `release/2.5.5` at
`2d611096d6fa7b8729d16129e175490e06b010c6`. The exact tag is served by the
maintainer repository. Verify the submodule pins and source hashes in the
[build receipt](../../../../docs/evidence/2026-12-11-uiflow2-v255-sdk/builds.json).
Use ESP-IDF v5.5.5 (`b774170ff46c393eeb5e495ea37936038d3f4f4f`), CMake 3.30.2
and the complete Xtensa GCC `esp-14.2.0_20260121` distribution. On Linux ARM64,
verify the compiler archive SHA-256 from the receipt before extracting it.
Install the normal release build dependencies including Quilt and Ninja.

```sh
. "$IDF_PATH/export.sh"
python -m pip install future
make -C m5stack submodules
make -C m5stack patch
make -C m5stack littlefs
make -C m5stack BOARD=M5STACK_StopWatch pack_all
make -C m5stack BOARD=M5STACK_StickS3 pack_all
```

Run from the SDK root. For the candidate, check out the same release again
and apply the following patches from this platform checkout, then run the
same release build. Set `PLATFORM_SOURCE` to the platform checkout.

```sh
patches="$PLATFORM_SOURCE/patches/uiflow2-api"
git apply --include=m5stack/libs/m5ui/canvas.py "$patches/0001-m5ui-native-marshalling.patch"
git apply "$patches/0002-requests2-form-encoding.patch" \
  "$patches/0021-ble-advertising-uuid32.patch" \
  "$patches/0022-modbus-transform-frame.patch" \
  "$patches/0023-modbus-async-socket.patch"
git apply "$patches/0025-m5ble-server-client-index.patch"
```

To exercise the RTU CRC follow-up, also apply
`0027-modbus-rtu-async-invalid-response.patch` and pass the new packaged
firmware and its SHA-256 to the runner. The fixed guest must return an
empty result for the actual corrupted UART response, read registers for
the valid responses on either side of it, and return an empty result
within the timeout bound when the peer is silent.

The runner keeps the per-case serial, fresh initial and final frames, UART
peer receipt, network PCAP and pre-stop evidence ZIP in its ignored output.
The report separates runtime or fixture errors from SDK errors. It checks
peer body length and SHA-256 for HTTP and correlates exact Modbus request and
response frames. Compare frame and native state for M5UI, and review the
actual per-API rows because a successful command can contain reproduced stock
defects. The session is stopped with `purge=0` after the ZIP is collected.

Replay the advertising and connection checks with `--ble-only` on a platform
checkout that pins the merged S3 BLE runtime (platform `bba5fab3` or a
compatible successor). The central verifies the 32-bit service AD bytes,
connects, reads a known GATT value and disconnects. The guest compares the
`get_client(0)` object and handle with its connection callback and checks
invalid indexes before the session ends. StopWatch returned 409 at `bba5fab3`,
which admitted only CoreS3 and StickS3; the branch now lists StopWatch in
`S3_BLE_BOARDS` and the review pass records one StopWatch UUID32 end-to-end
session on the same merged model. The decoder-only lane remains available for
both boards.
