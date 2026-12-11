# TimerCamera native station probe

Apply [the diagnostic patch](arduino-sta.patch) to the pinned official TimerCAM
STA example. The patch configures the restricted virtual AP and adds DNS/SNTP
observations after the vendor Wi-Fi association code runs. Build with the
M5TimerCAM board and replay on a dedicated esp32sim Device Service.

The [replay instructions and evidence](../../../docs/evidence/2026-12-12-net08-a172-classic/README.md)
bind the default, saved Flash and offline sessions and retain the original
TimerCam and TimerCamRTSP failures.
