#!/usr/bin/env python3
"""Boot the source-pinned NimBLE broadcaster through the C6 mask ROM."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ADV_DATA = bytes.fromhex("02010603030f180909657370333273696d")
STARTED = "advertiser: STARTED name=esp32sim service=180f interval_units=160 channels=37,38,39"
PEER = re.compile(r"^\[ble-observer\] rx channel=(\d+) us=(\d+) aa=([0-9a-f]+) pdu=([0-9a-f]+)$", re.M)
GUEST_ADDR = re.compile(r"Bluetooth MAC: ((?:[0-9a-f]{2}:){5}[0-9a-f]{2})")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--rom", type=Path, required=True)
    parser.add_argument("--build", type=Path, required=True, help="ESP-IDF advertiser build directory")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    images = {
        "bootloader": args.build / "bootloader/bootloader.bin",
        "ptable": args.build / "partition_table/partition-table.bin",
        "app": args.build / "ble_advertiser.bin",
    }
    identities = {
        name: hashlib.sha256(path.read_bytes()).hexdigest()
        for name, path in {"runtime": args.runtime, "rom": args.rom, **images}.items()
    }
    args.output.mkdir(parents=True, exist_ok=True)
    argv = [
        str(args.runtime.resolve()), "--chip", "c6", "--board", "m5stack-nanoc6",
        "--boot", "rom", "--rom", str(args.rom), "--flash-mb", "4",
        "--ble", "full", "--ble-observe", "--max-seconds", "2",
        "--timeout", "30s", "--no-dump",
    ]
    for name, path in images.items():
        argv.extend([f"--{name}", str(path)])
    run = subprocess.run(argv, capture_output=True, timeout=35, check=False)
    (args.output / "serial.log").write_bytes(run.stdout)
    (args.output / "simulator.log").write_bytes(run.stderr)
    serial = run.stdout.decode("utf-8", "replace")
    diagnostics = run.stderr.decode("utf-8", "replace")
    controller = re.search(r"ble controller commit:\[[\da-f,]+\]", serial)
    address = GUEST_ADDR.search(serial)
    adv_address = bytes.fromhex(address[1].replace(":", ""))[::-1] if address else b""

    packets = []
    for channel, tick, access_address, encoded in PEER.findall(diagnostics):
        pdu = bytes.fromhex(encoded)
        valid = (
            len(pdu) >= 8 and pdu[0] & 0xF == 6 and pdu[1] == len(pdu) - 2
            and access_address == "8e89bed6" and pdu[2:8] == adv_address
            and pdu[8:] == ADV_DATA
        )
        packets.append((int(channel), int(tick), valid))
    counts = Counter(channel for channel, _, valid in packets if valid)
    times = [tick for _, tick, _ in packets]
    bt_irqs = sum(
        int(n) for n, sources in re.findall(r"int\s*\d+\s+(\d+)\s+sources \[([\d,]*)\]", diagnostics)
        if sources == "4"
    )
    checks = {
        "normal_exit": run.returncode == 0 and "emulated 2.000s" in diagnostics,
        "original_controller_enabled": controller is not None and STARTED in serial,
        "single_boot_without_pll_timeout": serial.count("ESP-ROM:esp32c6") == 1
        and not any(error in serial for error in ("pll_cal exceeds", "assert failed", "Guru Meditation")),
        "bt_mac_irq_delivered": bt_irqs >= 3,
        "valid_peer_pdus": len(packets) >= 6 and all(valid for _, _, valid in packets),
        "repeated_all_channels": set(counts) == {37, 38, 39} and min(counts.values()) >= 2,
        "air_timestamps_advance": len(times) >= 2 and all(a < b for a, b in zip(times, times[1:])),
    }
    summary = {
        "qualification": "virtual-device validation",
        "device": "nanoc6",
        "sha256": identities,
        "serial_sha256": hashlib.sha256(run.stdout).hexdigest(),
        "serial_bytes": len(run.stdout),
        "guest_controller_marker": controller[0] if controller else None,
        "guest_advertising_marker": STARTED if STARTED in serial else None,
        "exclusive_bt_mac_cpu_interrupts": bt_irqs,
        "peer_pdus": len(packets),
        "valid_pdus_by_channel": dict(sorted(counts.items())),
        "peer_ad_data_hex": ADV_DATA.hex() if counts else None,
        "checks": checks,
    }
    encoded_summary = json.dumps(summary, indent=2) + "\n"
    (args.output / "summary.json").write_text(encoded_summary, encoding="utf-8")
    sys.stdout.write(encoded_summary)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
