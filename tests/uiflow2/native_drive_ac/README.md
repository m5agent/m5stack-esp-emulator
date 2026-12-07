# Native BLDC Driver and AC Measure probe

Use a stock CoreS3 UIFlow2 v2.5.5 guest through an isolated Device Service.
On Port A attach BLDC Driver with 1200 RPM, and AC Measure with 234.5 V,
1.25 A and 230 W. Run `main.py` and collect evidence before stopping
with `purge=0`. This exercises the firmware register interface and synthetic
fixtures for both units.

[Bounded evidence](../../../docs/evidence/2026-12-04-native-drive-ac/summary.json)
