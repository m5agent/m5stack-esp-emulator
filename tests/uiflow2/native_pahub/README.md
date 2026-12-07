# Native PaHub channel-routing probe

Run `main.py` on the stock CoreS3 UIFlow2 v2.5.5 image through an isolated
Device Service. Attach the PaHub to `port-a` with instance ID `hub`.
Attach Joystick2 fixtures behind `parent_id: "hub"` on `channel-0` and
`channel-1` with positions (321, 654) and (777, 888). Run the probe once
for `pahub-v20` and once for `pahub-v21`. It checks the mask readback and
that each stock driver reaches its own peer at the shared address 0x63.

The [PaHub readbacks](../../../docs/evidence/2026-12-04-native-pahub/summary.json)
and [C6 and P4 readbacks](../../../docs/evidence/2026-12-04-native-pahub/cross-chip.json)
bind the results to the firmware and runtime binaries used.
