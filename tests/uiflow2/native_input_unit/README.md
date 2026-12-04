# Native 8Angle and CardKB2 probe

Use stock UIFlow2 v2.5.5 on virtual CoreS3 with its native Port A controller.
Attach 8Angle and CardKB2 on the same Port A. Set the 8Angle first and last
ADC12 channels to 2048 and 4095, first and last ADC8 channels to 128 and 255,
and its switch to pressed. Set the CardKB2 fixture key to 65 in legacy I2C mode.
The key appears after the stock driver's first empty startup poll.

Run `main.py` through the Device Service matrix runner. Collect the serial
markers and evidence before stopping with `purge=0`.

[Bounded evidence](../../../docs/evidence/2026-12-04-native-input-unit/summary.json)
