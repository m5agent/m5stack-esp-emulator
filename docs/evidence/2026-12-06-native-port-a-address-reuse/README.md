# Native Port A Unit at an on-board I2C address

Date: `2026-12-06` — virtual-device validation.

A board's internal I2C bus and its Grove/Port A connector are separate nets on
most M5Stack boards. This check proves that a native Port A Unit may reuse an
on-board address without shadowing the board peer, and that the peer still
answers on its own pins. It also records why Basic v2.7, M5GO v2.6, Fire v2.6
and the NanoC6 ENV III variant keep their reservations.

## Result

| device | runtime board | Port A SDA/SCL | Unit | session | result |
| --- | --- | --- | --- | --- | --- |
| core2 | `m5stack-core2` | G32/G33 | DoF9 @ 0x68 | `ab2167a882ab4c52ae47f47801bb5290` | PASS |
| stickc-plus2 | `m5stack-stickc-plus2` | G32/G33 | DoF9 @ 0x68 | `911172513e6240b18f1e21c5141b580c` | PASS |
| atoms3 | `m5stack-atoms3` | G2/G1 | DoF9 @ 0x68 | `8315a83cccd740ae8bc92c630c08768a` | PASS |

Each guest read the DoF9 fixture through the Port A pins and `M5.Imu` through
the internal bus in the same session. On core2 and stickc-plus2 the internal
MPU6886 sits at 0x68 on G21/G22; on AtomS3 it sits at 0x68 on G38/G39. The
fixture acceleration/gyro/magnetometer values and the rest-state IMU values are
distinct, so neither device shadows the other.

## Evidence

- [summary.json](summary.json): runtime commit/binary hash, firmware hashes,
  session ids, guest lines and the full pin table.
- Host command: `python3 scripts/report_port_a_i2c.py`.
- Host tests: `test_unit_runtime.py`, `test_pr_scope.py`,
  `test_device_api_sweep_inventory.py` and the access-sweep planner.
- esp32sim: `cargo test -p esp32sim --test port_a_i2c_isolation`.

## Limits

- Virtual-device execution only. No physical bus, electrical or RF claim.
- The AtomS3R stock image boot-looped in this lane; AtomS3 is the ESP32-S3
  proof. AtomS3R's model is covered by the esp32sim isolation test.
- DoF9's BMM350 maps the fixture axes; the guest assertions use the mapped
  values rather than the raw fixture orientation.
