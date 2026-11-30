# Reviewer profiles for the final Device Service candidate

Apply `reviewer-device-profiles.diff` at the root of a staging checkout of
firmware-review-service commit `17458c6af369dd2fc2306d1b3b02d6661be2b6ce`.
This is the reviewer source basis used for qualification. The patch includes
the earlier device routing and provisioning additions. Verify the base and
run the reviewer suite in the staging checkout.

```sh
git apply --check "$profiles/reviewer-device-profiles.diff"
git apply "$profiles/reviewer-device-profiles.diff"
python3 -m unittest discover -s tests
```

The reviewer loads the device and job runtime map from its configuration.
Generate the profile additions separately from the resident settings.

```sh
printf '{\n  "esp32sim_review_runtime_map": {}\n}\n' > qualification-profile-additions.json
git apply --check "$profiles/reviewer-profile-overlay.diff"
git apply "$profiles/reviewer-profile-overlay.diff"
```

During an authorized reviewer deployment, install the staged service source
using the existing layout and preserve the review database, jobs, secrets,
and local settings. Merge selected device and job entries from the JSON
overlay into the existing `esp32sim_review_runtime_map`. The overlay includes
Basic v2.7, StickS3 and StopWatch entries from the preceding qualification
round. For this five-board change, merge only the five Atom entries. The
reviewer processes opt-in routes when `esp32sim_review_enabled` is true.
Leave the resident flag off until the rollout owner enables it. In a shadow
comparison, keep the flag on and set the Atom `startup` entries to `qemu`
for the QEMU trials and `esp32sim` for the native trials.

The native button readiness check requires the exact firmware SHA, the
matching running session, an accepted GPIO41 tap and fresh, ordered guest
press and release messages. The same receipt verifies a claimed BtnA
action. Explicit additional inputs must still produce their own evidence.
CAM and M12 report camera initialization
separately from the unverified HTTP stream and remain partial. The existing
observation window and crash checks still gate all results.

## AtomS3 Lite Arduino example

Apply `atoms3-lite-button-serial.diff` in a staging checkout of the firmware
archive to add `Serial.begin(115200)` to the Arduino sketch. The archive's
original image remains the negative control. Its ELF reaches the GPIO41
poll and calls `Print::println` after the button changes. USB Serial/JTAG
`HWCDC::write` returns early with no initialized transmit buffer.

The corrected qualification fixture used Arduino CLI 1.6.0,
`esp32:esp32@3.3.13`, M5AtomS3 1.0.2, FastLED 3.10.10, and the
firmware archive's M5Unified and M5GFX library pins. Compile the patched
sketch as `Button/Button.ino`.

```sh
TZ=UTC SOURCE_DATE_EPOCH=1795651200 arduino-cli compile \
    --fqbn esp32:esp32:esp32s3:CDCOnBoot=cdc,FlashSize=8M,PartitionScheme=default_8MB \
    --build-path "$out" Button
```

The qualification fixture SHA-256 is
`ddd74617f4fb38aaba84b2ee8acc28647485e85d2a8dcc83b341c75236231e03`.
The reviewer uses this exact digest for its automatic button check. The
standard QEMU AtomS3 Lite session exposes UART0. The corrected fixture
prints on USB Serial/JTAG, which the esp32sim session captures.
