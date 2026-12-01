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

## PaperColor and StackChan startup

Apply `reviewer-native-startup.diff` on the same staging checkout after
`reviewer-device-profiles.diff` and `reviewer-job-parity.diff`.

```sh
git apply --check "$profiles/reviewer-native-startup.diff"
git apply "$profiles/reviewer-native-startup.diff"
python3 -m unittest discover -s tests
```

Merge the PaperColor and StackChan entries in `reviewer-native-startup.json` into the resident
runtime map after the Device Service rollout qualifies. Keep the existing
qualified Atom startup entries and the flag enabled. These additions apply to
ordinary saved startup jobs with no explicit network or peripheral plan. Each
startup job reached `SIM_VERIFIED` in two trials on each backend with submission
disabled. [Paired qualification](https://github.com/m5agent/agent-work-logs/blob/a3a1e192794e3e7e795a7c58c500e6cdaf01bce1/records/m5stack-esp-emulator/2026-12-01-native-papercolor-stackchan-defaults/report.md)

## Tab5 UserDemo playback

Apply `reviewer-native-tab5.diff` after the two reviewer parity patches and
`reviewer-native-startup.diff`. Run the reviewer tests from the same staged
checkout. The Tab5 addition in `reviewer-native-startup.json` enables the
saved `tab5_userdemo_touch` route for the pinned UserDemo, including its
speaker option. The native lane has independent input and post-input frame
windows. The stereo proof preserves the quiet and playback thresholds and
measures the complete second after the two seconds of initial native PCM.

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

## Reviewer job parity

On the same staging checkout, apply `reviewer-job-parity.diff` after
`reviewer-device-profiles.diff`.

```sh
git apply --check "$profiles/reviewer-job-parity.diff"
git apply "$profiles/reviewer-job-parity.diff"
python3 -m unittest discover -s tests
```

For the Cardputer ADV fixed SoftAP comparison, set the shadow runtime map
entry `cardputer-adv.native_softap_fixture` to `esp32sim`. The Device
Service must advertise `runtimes.esp32sim.fixed_softap_profile`.
Saved jobs with explicit network setup steps use their QEMU path.
The reviewer binds the stopped lease and finalized capture to the
selected backend.

The pronunciation v2 seed uses one StarDict `hello` entry and an empty audio
cache. Build it in a Python 3.12 virtual environment.

```sh
python3 -m pip install -r "$profiles/pronunciation-v2-requirements.txt"
PYTHONPATH="$profiles/.." python3 "$profiles/build_pronunciation_seed.py" pronunciation-v2.img
```

The builder prints SHA-256
`6b412922ae6359ea88126b5e6d26d34d25c5e003bc5a189c1e869bbc581a482a`.
Upload the image to the shadow Device Service and request a saved snapshot
with these validation fields.

```json
{
  "cardputerdict_pronunciation": {"expect": "playback", "fixture_version": "v2"},
  "storage": {"sd_image_artifact_id": "6b412922ae6359ea88126b5e6d26d34d25c5e003bc5a189c1e869bbc581a482a"}
}
```

The version binds both the admission artifact and the stopped FAT readback.
Requests without a version use the original v1 seed. Both versions require
the existing Linux namespace policy for the pinned HTTPS path.

## Native control under host load

Apply `reviewer-native-pacing.diff` after `reviewer-native-tab5.diff` in
the staging checkout. The native startup path gives the first eligible
frame up to 30 seconds. Native observation requests have an 18-second
transport timeout. The Device Service gives frame commands and the control
stream a 15-second limit. Keep the same native frame, input and stability
assertions and the 60-second observation window.

```sh
git apply --check "$profiles/reviewer-native-pacing.diff"
git apply "$profiles/reviewer-native-pacing.diff"
python3 -m unittest discover -s tests
```

## CoreMatrix native startup

Apply the CoreMatrix overlay after the pacing overlay on the same pinned
reviewer checkout. It maps the CoreMatrix product code to the native startup
job. Admission requires an enabled runtime-map entry and a ready esp32sim
backend. The job accepts a merged firmware image for ordinary startup.
Network claims and custom validation steps require their own qualification.

```sh
git apply --check "$profiles/reviewer-native-corematrix.diff"
git apply "$profiles/reviewer-native-corematrix.diff"
python3 -m unittest discover -s tests
```

After the stock and Arduino startup replays pass with submission disabled,
merge the entry in `reviewer-native-corematrix.json` into the reviewer runtime
map. Back up the installed application and configuration and wait for the
review queue and worker leases to drain before restarting the control plane.

## Dedicated StopWatch managed STA worker

Apply the managed StopWatch overlay to the pinned reviewer after the native
pacing overlay. Keep the existing managed binding. Enable the dedicated
route with a separately sealed Linux instance, a distinct loopback origin
and worker identity, and its owner-only credential file. The new binding
admits only `stopwatch_preconfigured_sta`. It requires the existing runtime
flag and `stopwatch.stopwatch_preconfigured_sta = esp32sim` in the runtime map.

```sh
git apply --check "$profiles/reviewer-managed-stopwatch-binding.diff"
git apply "$profiles/reviewer-managed-stopwatch-binding.diff"
python3 -m unittest discover -s tests
```

Set `managed_stopwatch_worker` to the instance's `base_url`, `token_file`,
`worker_id`, `openapi_sha256`, `native_commit`, and `admit` containing the
single StopWatch case. The companion `managed_stopwatch_review_sta_ssid`
matches the sealed fixture identified by the pinned NVS. The guest must
report the exact ARM64 esp32sim commit in interpreter mode.

Seal the guest inputs with the managed-worker installer. Build from esp32sim
tag `m5-milestone-255-uart-units-20261201` and verify it resolves to
`8ab86940e20a3c87e00faafc6e09aa1812146431`. Apply the Device Service control
patch with a three-way merge before building the ARM64 Linux binary. Keep
the new CoreS3 UART fixture condition in `uses_uart_pins` alongside the
overlay's `servo_angles` accessor. Record the resolved overlay hash in
the sealed guest's runtime lock and use `M5_ESP32SIM_NO_JIT=1`.
Seal only the exact firmware and NVS admission with the fixed isolated
DHCP profile. The normal Device Service runtime lock remains independent.

Qualify the dedicated instance with two submission-disabled saved StopWatch
jobs. Replay one exact legacy job through the existing binding. Back up
the reviewer code and configuration, wait for active leases and drain the review queue, then activate
the new binding. The existing Linux worker continues serving its routes. For rollback, restore the reviewer
binding and drain and stop only the new instance.
