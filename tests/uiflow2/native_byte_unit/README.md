# Native ByteButton, ByteSwitch and Dial Port A probes

Use the isolated Device Service and stock UIFlow2 v2.5.5 firmware workflow in the
[native Port A regression](../native_port_a/README.md). For CoreS3, run
`main.py` with ByteButton and ByteSwitch on Port A in the same session. Set
`state-bitmap` to 165 and 90, respectively, and set both brightness values to 91.

For Dial, run `shared_bus.py` with the three CoreS3 fixture rows from the
existing native Port A regression and select GPIO 13/15 in the probe config.
Give each attachment a distinct instance ID. Collect evidence before stop with
`purge=0`.

The [validation summary](../../../docs/evidence/2026-12-04-native-byte-unit/summary.json)
binds the readbacks to the tested runtime and firmware images.
