# Classic ESP32 I2C peer clock

Date: `2026-12-06`. Validation: virtual-device validation.

The classic ESP32 controller ran an I2C command list without giving attached
peers the emulated transfer time. Models that gate a ready bit on
`synchronize_time` — MLX90640 conversion, SHT30 measurement, ADS1115
conversion — therefore never advanced. UIFlow2 drivers such as
`unit.ThermalUnit(i2c).get_frame()` polled until the program budget ran out.

This is the throughput difference between the earlier atom-lite sweep and the
pin that first attached the I2C Unit set. It is not per-peer I2C or GPIO-matrix
host cost: a `sample` capture during the hang put 2433 of 3216 main-thread
samples under `machine::run_unmodeled_for_board` → `Core::run` → the Xtensa JIT
`h_read32` leaf, i.e. guest polling.

The fix passes the current CPU time to `I2c::synchronize_peers()` before a
classic transfer, matching the existing S3 path. Guest-visible timing is
retained: the model advances to the time the guest reached; conversion and
measurement delays are not skipped.

## Reproduction

Firmware: stock UIFlow2 v2.5.5 merged images (SHA-256 in
[summary.json](summary.json)). Isolated Device Service on a private port,
state directory and token, with `--max-program-revisions 4096`.

Probe: a 20 000-iteration Python loop, 200 `readfrom_mem()` calls, then
`unit.ThermalUnit(i2c).get_frame()` on Port A.

| Board | Before | After |
| --- | --- | --- |
| atom-lite | `get_frame()` exceeded the 30 s program budget | 2.38 s |
| cores3 | 2.32 s | 2.32 s |

The Python loop and 200 I2C reads are unchanged (atom-lite 33.5 ms / 8.49 ms),
so the normal I2C path did not regress.

Sweep replay with the generated Unit inventory and 16 attachable Units:

| Board | Cases | Before | After |
| --- | --- | --- | --- |
| atom-lite | 150 | 319.19 s, 4 sessions, 14 timeouts | 8.25 s, 1 session, 0 timeouts |
| atom-lite (full inventory) | 338 | 394.87 s | 20.83 s |
| core2 | 150 | 21.49 s | 21.51 s |
| cores3 | 150 | 7.82 s | 7.62 s |

core2 admits a different Unit set that does not attach the deadline-driven
MLX90640/SHT30 models. cores3 already synchronized peers on the S3 controller.
Both are unchanged.

The [summary](summary.json) binds the runtime PR/commit, binary and service
patch hashes, firmware hashes, Unit sets and observed wall times. Raw serial,
session ZIPs and profiler output remain in ignored storage.

Boundary: this is virtual-device validation on stock images. It establishes
guest-visible driver progress and sweep throughput, not physical sensor
conversion, timing accuracy or electrical behavior.
