# Native Servos8 V2 and INA226 probe

Run `main.py` on a stock CoreS3 UIFlow2 v2.5.5 guest with an isolated
Device Service. Attach Servos8 V2 on Port A with DC voltage 11800 mV.
Attach PaHub to the same Port A and put INA226 1A on `channel-0` with
5.5 V and 0.35 A and INA226 10A on `channel-1` with 12.25 V and 1.25 A.

The stock drivers check the servo angle and RGB writeback, plus the
calibrated voltage, current and power values for the two INA226 peers.
Collect evidence before stop with `purge=0`.

[Bounded evidence](../../../docs/evidence/2026-12-04-native-servo-ina/summary.json)
