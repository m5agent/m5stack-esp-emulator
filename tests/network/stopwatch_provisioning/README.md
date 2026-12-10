# StopWatch saved Wi-Fi reconnect

Use a dedicated Device Service with the pinned native esp32sim assets and the
original StopWatch Demo Plus V0.6-OPT merged image. Its source artifact SHA-256
is `606aac7831cb4ca2bd45fdac40f0755fc918d1c7772caeaafa7965ef72c64bac`.
The 16 KiB NVS partition at `0x9000` starts erased.

1. Register the image for `stopwatch`. Start a session with `runtime=esp32sim`
   and `network.profile=stopwatch-open-softap-provisioning`.
2. Apply the six input actions in [the navigation record](../../../docs/evidence/2026-12-10-stopwatch-provisioning/summary.json)
   after matching each framebuffer region. Wait for all four portal HTTP
   stages, STA DHCP and ARP, the Connected frame and the guest IP marker.
3. Download the default evidence ZIP. Submit one `POST /api/v1/sessions/{id}/reset`
   to the same lease. Wait for the second-generation fixture receipt to show
   saved-STA DHCP and ARP without a new portal submit or exit. Read the
   reconnect PCAP interval and confirm a third DORA and a new STA ARP reply.
4. Download a second evidence ZIP, then stop with `purge=0` and confirm that
   the fixture released its socketpair. Verify the guest serial and service
   reset timeline from the two ZIPs.

```sh
python3 tests/network/stopwatch_provisioning/verify_reconnect.py \
  cold-evidence.zip evidence.zip
```

The verifier reads the complete USB Serial/JTAG and UART0 captures. It expects
one initial `POWERON` and one post-request `POWERON`, with the saved station
reporting its address on that boot. A panic or extra reset fails the case even
when the guest later gets an address. This verifier covers the reset and serial
checks. The frame, DHCP and ARP checks use the captures and receipts above.
