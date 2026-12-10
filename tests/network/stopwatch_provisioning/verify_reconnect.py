#!/usr/bin/env python3
"""Verify the guest side of a StopWatch provisioning reset from evidence ZIPs."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import BadZipFile, ZipFile


FIRMWARE_SHA256 = "606aac7831cb4ca2bd45fdac40f0755fc918d1c7772caeaafa7965ef72c64bac"
PROFILE = "stopwatch-open-softap-provisioning"
RESETS = re.compile(rb"^rst:0x([0-9a-f]+) \(([^)]+)\)", re.MULTILINE)
FAULT = re.compile(
    rb"stack overflow|stack smashing|Guru Meditation|\bpanic(?:'ed|ked)?\b|"
    rb"assert failed|Interrupt wdt timeout|Backtrace:|Rebooting\.\.\.",
    re.IGNORECASE,
)
EXIT = b"Config exit requested from web"
START = b"WifiManager: Starting station"
ADDRESS = b"WifiStation: Got IP:"
USB_LOG = "usb-serial-jtag.log"


def read_evidence(path):
    with ZipFile(path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        logs = {}
        for name in (USB_LOG, "uart0.log"):
            member = archive.read(name)
            receipt = manifest["files"][name]
            if len(member) != receipt["size"] or sha256(member).hexdigest() != receipt["sha256"]:
                raise ValueError(f"{name} differs from its manifest entry")
            logs[name] = member
    return manifest, logs


def require_order(log, markers):
    offset = 0
    for marker in markers:
        index = log.find(marker, offset)
        if index < 0:
            raise ValueError(f"Missing or out-of-order guest marker: {marker.decode()}")
        offset = index + len(marker)


def verify_reconnect(before_path, after_path):
    before, old_logs = read_evidence(before_path)
    after, new_logs = read_evidence(after_path)
    source = before["session"]
    target = after["session"]
    identity_keys = ("session_id", "device_id", "runtime", "artifact_sha256", "firmware_sha256", "runtime_identity")
    if any(source[key] != target[key] for key in identity_keys):
        raise ValueError("Evidence must come from the same session, firmware and runtime")
    if (target["device_id"], target["runtime"], target["artifact_sha256"]) != (
        "stopwatch", "esp32sim", FIRMWARE_SHA256,
    ) or any(m["session"]["network"]["profile"] != PROFILE for m in (before, after)):
        raise ValueError("Evidence does not exercise the original StopWatch provisioning profile")

    service_resets = [
        sum(event["event"] == "reset" for event in manifest["timeline"])
        for manifest in (before, after)
    ]
    if service_resets != [0, 1]:
        raise ValueError("Expected one Device Service reset after the cold evidence")
    for name, log in new_logs.items():
        if not log.startswith(old_logs[name]):
            raise ValueError(f"{name} is not an append-only serial capture")
        match = FAULT.search(log)
        if match:
            raise ValueError(f"Guest fault on {name}: {match[0].decode()}")

    cold = old_logs[USB_LOG]
    warm = new_logs[USB_LOG][len(cold):]
    expected_boot = [(b"1", b"POWERON")]
    if RESETS.findall(cold) != expected_boot or RESETS.findall(warm) != expected_boot:
        raise ValueError("Expected one cold POWERON and exactly one post-request POWERON")
    if EXIT in warm:
        raise ValueError("The guest returned to the provisioning portal after reset")
    require_order(cold, (b"rst:0x1 (POWERON)", EXIT, START, ADDRESS))
    require_order(warm, (b"rst:0x1 (POWERON)", START, ADDRESS))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path, help="Evidence ZIP captured after cold provisioning")
    parser.add_argument("after", type=Path, help="Evidence ZIP captured after saved STA reconnect")
    args = parser.parse_args()
    try:
        verify_reconnect(args.before, args.after)
    except (BadZipFile, ValueError, KeyError, OSError) as error:
        parser.exit(1, f"FAIL: {error}\n")
    print("PASS: one Device Service reset, one guest POWERON, saved STA IP and no guest fault")


if __name__ == "__main__":
    main()
