# esp32sim WDT warm reboot

Virtual-device validation on the native Device Service. The ESP-IDF v5.5.5
[fixture and build recipe](../../../tests/firmware/warm_reboot/README.md)
run the same seven reset triggers twice in each session. The
[machine receipt](summary.json) binds the merged firmware, normalized virtual
Flash, runtime commit, executable, ROM, board, and single-channel serial to
each result.

| Device | Reboots / bootloader entries | Result |
| --- | --- | --- |
| CoreS3, former runtime `334b8fcb` | 4 / 5 | FAIL, first TIMG0 watchdog action left the guest at `WARM_TRIGGER kind=mwdt0 count=5` |
| CoreS3, candidate | 14 / 15 | PASS |
| AtomS3, candidate | 14 / 15 | PASS |
| Core2, candidate | 14 / 15 | PASS |
| Nesso N1, candidate | 14 / 15 | PASS |

The former and candidate CoreS3 results use the identical merged firmware
`d4f2f650fae693100f4436ad351a72f89dd90046f626b6276ce9dee5c2a7cff1`.
Both retained their Device Service session through the observation and stopped
after the evidence ZIP was collected. The candidate returned the following
UART0 results.

```text
WARM_BOOT count=1 raw=12 idf=3 store=17a5c0de
WARM_BOOT count=2 raw=12 idf=3 store=17a5c0df
WARM_BOOT count=3 raw=3 idf=3 store=17a5c0dc
WARM_BOOT count=4 raw=3 idf=3 store=17a5c0dd
WARM_BOOT count=5 raw=7 idf=6 store=17a5c0da
WARM_BOOT count=6 raw=7 idf=6 store=17a5c0db
WARM_BOOT count=7 raw=12 idf=6 store=17a5c0d8
WARM_BOOT count=8 raw=12 idf=6 store=17a5c0d9
WARM_BOOT count=9 raw=12 idf=5 store=17a5c0d6
WARM_BOOT count=10 raw=12 idf=5 store=17a5c0d7
WARM_BOOT count=11 raw=9 idf=7 store=17a5c0d4
WARM_BOOT count=12 raw=9 idf=7 store=17a5c0d5
WARM_BOOT count=13 raw=16 idf=7 store=00000000
WARM_BOOT count=14 raw=16 idf=7 store=00000000
WARM_DONE
```

The first integrated replay used runtime `f03d840b31041f87fb6eaa0d609447ad76e1cf6c`,
with native service executable SHA-256
`fd8173f19a3fee024d0310ca22d2d7a105222eedeb7d5699651bfc9e57589545`.
The four candidate boards also passed with fresh builds from the clean ESP-IDF
tag using the checked-in recipe. Independent CoreS3 build directories produced
byte-identical merged images.

| Board | Firmware SHA-256 for the pinned-runtime replay |
| --- | --- |
| CoreS3 | `313390c6568eeafaa70a21bf3b05eeaf5fd5a0c8b8e0c44ca98a663404c0b6e5` |
| AtomS3 | `f89b08df849c56f47998ad8a48f03f4ed1607a07be7faefe20c907df9545053c` |
| Core2 | `f2fb2df872a6bcd9d648d0de5975d2006f09c90efef7dd29ad68e1fbed69a752` |
| Nesso N1 | `7a2295b3d4e23f2591bf20207860275a4269879def774a9299150b3a0d974162` |

The raw software CPU reason remains `0x0c` after an ESP-IDF watchdog panic.
ESP-IDF decodes the preserved STORE6 panic hint as TASK_WDT or INT_WDT. The
direct TG0 MWDT stage reports `0x07`, while the RTC watchdog core and RTC
domain resets report `0x09` and `0x10` respectively. The full RTC-domain
reset clears STORE7 and keeps the RTC_NOINIT SRAM counter on the tested
targets.

The receipt uses UART0 as its serial source. CoreS3's combined console
can contain duplicate UART0 and USB Serial/JTAG output. The raw ZIPs, frames
and mutable session artifacts are kept outside source control. The
firmware uses the ESP-IDF UART0 console and does not draw to the panel.
Physical hardware, hosted browser execution, and P4 are NOT RUN.

## UIFlow2 TWDT

The official M5Burner CoreS3 v2.5.5 image has SHA-256
`60441fe0dc16ab08865ad3cb4f83bd246a6efae61536103bd915109786bd3833`.

The stock image booted the Develop launcher. Its direct UART0 and USB
Serial/JTAG Raw REPL attempts timed out. The stock-only TWDT case is NOT RUN.
A separate `uiflow-live` replay used the official UIFlow2 v2.5.5 application
with a Device Service VFS bootstrap. Byte comparison outside that VFS
partition confirmed identical application and bootloader bytes. It completed
two task watchdog panics and two subsequent ROM boots in the same session.

Submit this fixture to a running CoreS3 session with the supported UIFlow2
UART REPL programming transport. Confirm a fresh `rst:0xc` ROM boot and
`mpy_machine_wdt` panic for each submission before repeating it.

```python
import time
from hardware import WDT
wdt = WDT(timeout=2500)
while True:
    time.sleep_ms(20)
```

The two panic recoveries each produced a fresh application frame under the same lease. The native 320 × 240 panel center was red before the trigger, green after the first reboot, and blue after the second. The evidence receipt records both the ROM boots and the CPU reset pulses. ESP-IDF can pulse the PRO CPU twice when the restart routine runs on the APP CPU. [ESP-IDF v5.5.5 restart routine](https://github.com/espressif/esp-idf/blob/v5.5.5/components/esp_system/port/soc/esp32s3/system_internal.c#L109-L161)

## Independent review follow-up

The original review observed a PRO CPU reboot and raw reason `0x11` after
a Classic MWDT1 CPU-only stage. The same reviewed binary
`ce20ee60d62cc876de8b390e880931e1802bf40e5829685f97c6ea1b11ce8b1c` and a fresh fixture build
`5c61eb26085e905e4818720779d2c6bca1f9da7602d0d7c3358a3db1757f6872` both now leave PRO running and latch APP
reason `0x0b`. Both sessions saw a single PRO ROM and bootloader entry and
zero whole-session reboots. This is virtual-device validation. [Independent
review and original failure](https://github.com/m5agent/agent-work-logs/blob/e87d8e555b7349b55c624b5695229f9ed51d3913/records/m5stack-esp-emulator/2026-12-09-wdt-warm-reboot-review/report.md) · [Final run and paired CPU samples](review-followup.json)

```text
MWDT1_APP_PROBE_BOOT pro=1 app=1 idf=1
MWDT1_APP_PROBE_ARM action=cpu_reset
MWDT1_APP_PROBE_CONFIG config=c01fc000
MWDT1_APP_PROBE_OBS pro=1 app=11
```

The final runtime `e75673f2098d4486bbf798d907e68fed179bdb54` completed 56 warm reboots
across CoreS3, AtomS3, Core2 and Nesso N1. Each session reached 15 ROM and
bootloader entries, kept RTC_NOINIT across all seven triggers, returned an
evidence ZIP while running, and stopped with its retained session record.
The native executable, ROMs, images, STORE7 values and UART0 bytes are bound
in the follow-up JSON. An intermediate clock refactor stopped Core2 at `rwdt-core` after ten
resets. The final build restores Classic RWDT ticks from the RTC slow clock
and checks that they pause during sleep. The earlier UIFlow2 program-mode
evidence remains bound to its original runtime.

Seven paired rounds compared latest fork main `ded278d7e2a1801c2f231a8798319a4672e0386f`,
the blocked review head, and the fixed head in separate build directories.
Every candidate workload matched the baseline's serial SHA-256 and instruction
counts. The C6 windows use the same fixtures and options as the independent
review. S3 Pocket Tank meets the 2% target. The S3 hello series measured
+0.95% during confirmation and +1.84% in the final paired set.
Host user CPU medians follow.

| Guest workload | Base user CPU s | Reviewed user CPU s | Fixed user CPU s | Fixed vs. base |
| --- | ---: | ---: | ---: | ---: |
| C6 hello, 3 s | 0.214474 | 0.256589 | 0.203905 | -4.93% |
| C6 hello, 30 s | 2.013205 | 2.431398 | 1.925662 | -4.35% |
| S3 hello, 3 s | 0.057401 | 0.060640 | 0.058457 | +1.84% |
| C3 hello, 3 s | 0.347347 | 0.358032 | 0.354298 | +2.00% |
| S3 Pocket Tank, first inference | 3.280427 | 3.371404 | 3.315029 | +1.05% |

## APP reset delivery

The second review found that the APP reason could latch while the CPU itself
stayed in the old application. Round completion now delivers the pending pulse
before checking the IRQ flag. Machine tests arm one CPU reset with both Xtensa
cores idle and check the target PC at the ROM vector and its CCOUNT at zero.
The other core keeps its PC and CCOUNT history. A separate C6 test checks the
single HP CPU reset path. [Independent second review](https://github.com/m5agent/agent-work-logs/blob/19c0cc8b9fbde2580035edc7ff6e2928196994d9/records/m5stack-esp-emulator/2026-12-09-wdt-warm-reboot-rereview/README.md)

With the same Core2 firmware `58a5a80a7b3b93b5e5148c3d1c74cb037dec7b0101f4b0b747737875545cb8c5`,
`e75673f2098d4486bbf798d907e68fed179bdb54` reported APP reason 11 with `app_boots=0`.
The fixed runtime `8fb846c93105a47a3ab8e0ae12ec9fc96de0e40f` ran the ROM boot entry
on APP and reached the following UART0 markers.

```text
MWDT1_APP_PROBE_BOOT pro=1 app=1 idf=1
MWDT1_APP_PROBE_ARM action=cpu_reset app_boots=0
MWDT1_APP_PROBE_OBS pro=1 app=11 app_boots=1 boot_core=1
```

PRO ran the original app throughout both probes. The fixed Core2 and CoreS3
matrix sessions each completed 14 warm reboots and supplied evidence ZIPs
before stopping with retained session history. All results are virtual-device
validation. [Same-image negative control, ROM/executable hashes and serial](delivery-followup.json)

Seven paired rounds in separately built release directories matched serial
SHA-256 and instruction counts per workload. C6 hello and S3 Pocket Tank met
the 2% target. The short S3 hello comparison is included as a separate result.

| Workload | Base median user CPU | Fixed median user CPU | Change |
| --- | ---: | ---: | ---: |
| C6 hello, 3 s | 0.213440 s | 0.216492 s | +1.43% |
| S3 hello, 3 s | 0.056525 s | 0.058998 s | +4.37% |
| S3 Pocket Tank, first inference | 3.297280 s | 3.310124 s | +0.39% |

## Third review and merge

The third review replayed the fixture on its own Device Service. The Core2
MWDT1 probe reached `app_boots=1 boot_core=1` with one ROM and bootloader entry
and zero whole-session reboots; CoreS3 completed the 14-reboot matrix.
`esp32sim` merged as `0e7f9e09789a585ebabf776c5a7d7d5dfc4b67e2`, whose tree is
identical to the reviewed `5f7bdb62d45c28dcefd85dbfa5b064f2cbf6175e`; the lock
pins that merge commit.

Paired seven-round runs against the current fork main `dbd246c3` measured C6
hello 3 s `-3.18%`, C6 hello 30 s `-1.97%`, S3 hello 3 s `+3.30%`, S3 Pocket
Tank `+0.82%` and S3 hello 30 s `+12.25%`. The short S3 result is start-up
work: five-, eight- and eleven-second runs keep identical guest instructions
and serial output with a delta that saturates near 5 ms. The 30 s run contains
two `esp_restart` warm reboots, each about 12.7 ms of extra host CPU because
the APP core now runs its ROM wait after the CPU-only reset; serial output
differs only in log timestamps.
