# Cardputer-ADV PORT.CUSTOM Unit replay

The stock UIFlow2 2.5.5 app supplies the Unit drivers. The Device Service
live-program bootstrap changes the filesystem to run the
[guest probe](../../uiflow2/cardputer_adv_units/main.py) over USB Serial/JTAG.
The [2.5.5 ADV board definition](https://github.com/m5stack/uiflow-micropython/blob/bc51a63d03ec50b9e0df1ecc4fdc509a218f6e92/m5stack/boards/M5STACK_CardputerADV/mpconfigboard.h)
maps hardware I2C0 to SDA G2 and SCL G1. The HY2.0-4P connector is PORT.CUSTOM.
The EXT header on SDA G8 and SCL G9 shares the keyboard, IMU and codec bus.
[Official pin map](https://docs.m5stack.com/en/core/Cardputer-Adv)

| Unit | Address | Stock driver path | Observable transition |
| --- | --- | --- | --- |
| [Joystick2](https://docs.m5stack.com/en/unit/Unit_Joystick2) | `0x63` | `unit/joystick2.py` | Two axis/button fixtures and BGR register write/readback |
| [ENV III](https://docs.m5stack.com/en/unit/Unit_ENV-III) | `0x44`, `0x70` | `unit/env.py`, `driver/sht30.py`, `driver/qmp6988.py` | Two temperature/humidity/pressure profiles |
| [ToF4M](https://docs.m5stack.com/en/unit/Unit_ToF4M) | `0x29` | `unit/tof4m.py`, `driver/vl53l1x.py` | Two distances, then address change to `0x2a` and model ID readback |
| [CardKB v1.1](https://docs.m5stack.com/en/unit/Unit_CardKB_v1.1) | `0x5f` | `unit/cardkb.py` | Two key codes, FIFO drain and firmware version readback |

The official ADV package lists the controller. The Grove examples for external
CardKB, ENV III and VL53L1X ranging are listed on the
[Cardputer-ADV M5Burner device page](https://burner.m5stack.com/device/cardputer-adv).

Provision the current pinned runtime using
`scripts/bootstrap-esp32sim-runtime.py` and the supplied S3 ROM. Select an
unused owned port in 19100–19299. Set `runtime_dir`, `port`, `token_file`
and `state_dir` for the isolated Device Service.

```sh
ESP_EMU_DEBUG=i2c M5_ESP32SIM_UIFLOW_CLOUD=0 M5_ESP32SIM_RUNTIME_DIR="$runtime_dir" \
  python3 platform/tools/serve.py "$port" --bind 127.0.0.1 --state-dir "$state_dir" \
  --api-token-file "$token_file"
```

Set `firmware` to the [official v2.5.5 Cardputer-ADV download](https://m5burner-cdn.m5stack.com/community/1/1897200000000000936/2122949439364481025/bin/2122949439364481026.bin)
and `output` to a new evidence directory. Run from the repository root with
Python 3.12+ and Pillow.

```sh
python3 tests/units/cardputer_adv/run_service.py \
  --url "http://127.0.0.1:$port" --token-file "$token_file" \
  --firmware "$firmware" --out "$output"
```

Use `--case joystick2` for the connectivity control. The complete run uses
eight independent sessions with creation-time fixture changes plus a session
with no Unit attached. Each attached session checks a wrong address with an
address-only probe before running the driver. The runner checks controller transactions, guest output,
panel pixels, the firmware and runtime identities, ZIP capture before
`purge=0` and release of the mutable Flash. The Rust CLI case also checks
that probing from EXT leaves the four Grove Units unreachable while the
onboard keyboard still ACKs on G8/G9.

Do not use `readfrom()` at a missing address as the wrong-address negative
control. The stock v2.5.5 image carries an ESP-IDF v5.5.5 `i2c_master`
defect that leaves read state behind after an address NACK and then stores
one FIFO byte through a stale stack pointer at the next completed
transaction; espressif/esp-idf fixed it in
[83b6b876](https://github.com/espressif/esp-idf/commit/83b6b87669e4caf54dde9f641d64f9afebc563c2).
Zero-byte writes use `i2c_master_probe()` and keep that path out. The
[evidence note](../../../docs/evidence/2026-12-11-cardputer-adv-units/README.md#首轮诊断)
keeps the FAIL.

[Validation receipt](../../../docs/evidence/2026-12-11-cardputer-adv-units/summary.json)
