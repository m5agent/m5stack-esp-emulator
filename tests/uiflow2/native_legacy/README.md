# CoreS3 legacy Port A regression

Run the stock UIFlow2 v2.5.5 CoreS3 firmware in an isolated Device Service
with the native runtime pin for this branch. Use
`tests/uiflow2_interface_matrix/run.py` with `--device cores3`,
`--runtime esp32sim`, `--probe tests/uiflow2/native_legacy/main.py` and
`--assembly tests/uiflow2/native_legacy/assembly.json`.

The two Joystick revisions share address 0x52 on separate PaHub channels.
The root bus also carries NCIR at 0x5a and Unit ID at 0x35. The probe
requires independent axis and switch values, two temperature readings,
the synthetic Unit ID revision and serial, and a deterministic random
value before emitting `MATRIX_PASS`.
