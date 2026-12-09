# ESP-IDF warm reboot

This fixture boots through the mask ROM and the ESP-IDF bootloader. It uses
ESP-IDF v5.5.5 at `b774170ff46c393eeb5e495ea37936038d3f4f4f` and the matching
Espressif GCC `esp-14.2.0_20260121` toolchain. The firmware records an RTC_NOINIT
counter and a separate RTC STORE7 value before each trigger. The two values
exercise different reset domains. The IDF constructor reads and clears the
panic hint in STORE6, so the counter and STORE7 do not interfere with it.

Build each target with a clean checkout of the pinned ESP-IDF tag and
submodules, and export that SDK's environment. The recipe fixes the application
version at `1` to keep the platform checkout's Git description out of the BIN.

```sh
tests/firmware/warm_reboot/build.sh esp32s3 .work/warm-reboot-cores3
tests/firmware/warm_reboot/build.sh esp32s3 .work/warm-reboot-atoms3 8MB
tests/firmware/warm_reboot/build.sh esp32 .work/warm-reboot-core2
tests/firmware/warm_reboot/build.sh esp32c6 .work/warm-reboot-nesso-n1
```

The build uses a fixed source epoch, relocatable build paths, the declared
flash size, and UART0 console. The merged image and its hash are emitted under
the requested output directory. Save the ELF and merged BIN with the receipt.

Run on a dedicated Device Service bound to a free loopback port in 19100–19299,
with the candidate runtime and matching ROMs installed. Set `SERVICE_URL` and
`SERVICE_TOKEN_FILE` to the agent-owned service and its token file. Use
`--device atoms3`, `core2` or `nesso-n1` with the corresponding image.

```sh
python3 tests/firmware/warm_reboot/run_service.py \
  --service "$SERVICE_URL" --token-file "$SERVICE_TOKEN_FILE" --device cores3 \
  --image .work/warm-reboot-cores3/warm-reboot-esp32s3.bin \
  --out .work/warm-reboot-cores3-receipt
```

| Guest trigger | Raw ROM cause | ESP-IDF cause | STORE7 on next boot |
| --- | --- | --- | --- |
| `esp_restart()` | `0x0c` SW CPU | `ESP_RST_SW` | retained |
| `esp_rom_software_reset_system()` | `0x03` SW system | `ESP_RST_SW` | retained |
| TIMG0 MWDT stage reset | `0x07` TG0 WDT system | `ESP_RST_TASK_WDT` | retained |
| Unfed task watchdog with panic enabled | `0x0c` SW CPU | `ESP_RST_TASK_WDT` | retained |
| Interrupt watchdog panic | `0x0c` SW CPU | `ESP_RST_INT_WDT` | retained |
| RTC WDT digital core reset | `0x09` RTC WDT system | `ESP_RST_WDT` | retained |
| RTC WDT digital and RTC reset | `0x10` RTC WDT RTC | `ESP_RST_WDT` | cleared |

The oracle reads a single UART0 stream. It checks two consecutive resets per
trigger, two watchdog panic messages of each kind, RTC_NOINIT continuity
through all boots, and a running session at the end. It verifies the evidence
ZIP, requests a retained session record, and checks the stop state.

The reset-domain expectations follow the
[ESP32-S3 Technical Reference Manual](https://documentation.espressif.com/esp32-s3_technical_reference_manual_en.pdf#page=528)
and the
[ESP-IDF v5.5.5 S3 reset reason decoder](https://github.com/espressif/esp-idf/blob/v5.5.5/components/esp_system/port/soc/esp32s3/reset_reason.c).
The firmware probe exercises virtual-device behavior. Physical reset timing
and PSRAM electrical retention require separate hardware measurements.
