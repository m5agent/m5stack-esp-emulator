#!/usr/bin/env python3
"""Verify stock StickS3 Probe Sniffing with one isolated virtual Probe Request."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import time
from urllib.parse import urlencode, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "platform/tools"))
from device_service_esp32sim import STICKS3_MONITOR_FEATURE, STICKS3_MONITOR_FIRMWARE_SHA256
from user_firmware_matrix import request_bytes, request_json

WIFI_PATH = "/machine/soc/wifi"
MENU_SHA256 = "3dc4124ce1b2d18eff079e2acf494f73c18e48dd8bb3f32306abbb242f21dec7"
READY = "Probe Sniffing Started..."
FOUND = "Found: m5-fixture-07"


def run_case(firmware, call, read_bytes, out, *, inject):
    out.mkdir()
    created = call("/sessions", method="POST", payload={
        "device_id": "sticks3", "runtime": "esp32sim", "firmware_id": firmware["firmware_id"],
        "network": None, "ttl_seconds": 180,
    })
    route = f"/sessions/{created['session_id']}"

    def serial():
        return call(route + "/serial?channel=usb-serial-jtag")["data"]

    def await_serial(marker, timeout):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            state = call(route)["state"]
            if state == "running" and marker in serial():
                return
            if state in {"failed", "stopped", "exited", "expired"}:
                break
            time.sleep(0.2)
        raise RuntimeError(f"missing USB Serial/JTAG marker {marker!r}")

    def frame(name):
        pixels = read_bytes(route + "/frame.png?max_age_ms=0")
        if not pixels.startswith(b"\x89PNG\r\n\x1a\n"):
            raise RuntimeError("Device Service did not return a PNG")
        (out / f"{name}.png").write_bytes(pixels)
        return sha256(pixels).hexdigest()

    def wifi_state():
        return {prop: call(route + "/qom?" + urlencode({
            "path": WIFI_PATH, "property": prop,
        }))["value"] for prop in ("mode", "rx_frames", "rx_dropped", "tx_frames", "dhcp_acks")}

    def tap(key, hold):
        call(route + "/input", method="POST", payload={
            "kind": "key", "key": key, "action": "tap",
            "hold_seconds": hold, "settle_seconds": 0.25,
        })

    try:
        await_serial("LittleFS initialized", 30)
        time.sleep(7)
        for _ in range(13):
            tap("b", 0.12)
            time.sleep(0.6)
        menu_sha = frame("menu")
        if menu_sha != MENU_SHA256:
            raise RuntimeError("Probe Sniffing selection did not match the stock menu")
        tap("a", 0.45)
        await_serial(READY, 15)
        before = wifi_state()
        before_sha = frame("before")
        if FOUND in serial() or before["mode"] != "offline" or before["rx_frames"] != 0:
            raise RuntimeError("receive path was active before the probe")
        if inject:
            call(route + "/qom", method="POST", payload={
                "path": WIFI_PATH, "property": "monitor-probe", "value": True,
            })
            await_serial(FOUND, 12)
        else:
            time.sleep(12)
        after = wifi_state()
        after_sha = frame("after")
        session = call(route)
        runtime = session["runtime_identity"]
        if (session["firmware_sha256"] != STICKS3_MONITOR_FIRMWARE_SHA256
                or runtime["runtime"] != "esp32sim" or runtime["board"] != "m5stack-sticks3"
                or STICKS3_MONITOR_FEATURE not in runtime["service_features"]
                or call(route + "/network")["status"] != "DISABLED"):
            raise RuntimeError("stock Flash, runtime, board or offline route does not match")
        found_count = serial().count(FOUND)
        if (found_count != int(inject) or after["rx_frames"] != int(inject)
                or after["mode"] != ("monitor" if inject else "offline")
                or after["rx_dropped"] != 0 or after["dhcp_acks"] is not None
                or (before_sha != after_sha) != inject):
            raise RuntimeError("guest results, framebuffer and controller RX disagree")
        result = {
            "result": "PASS", "ready_marker": READY, "found_count": found_count,
            "found_marker": FOUND if inject else None, "before": before, "after": after,
            "menu_frame_sha256": menu_sha,
            "before_frame_sha256": before_sha, "after_frame_sha256": after_sha,
            "runtime": {key: runtime[key] for key in
                        ("commit", "binary_sha256", "rom_sha256", "service_patch_sha256", "board")},
        }
    finally:
        try:
            evidence = read_bytes(route + "/evidence?include=logs,serial,frames")
            (out / "evidence.zip").write_bytes(evidence)
        finally:
            stopped = call(route + "?purge=0", method="DELETE")
    retained = call(route)
    if (stopped["state"] != "stopped" or retained["state"] != "stopped"
            or retained["flash_retained"]):
        raise RuntimeError("the stopped guest must retain history and release working Flash")
    return result | {
        "cleanup": stopped["state"], "flash_retained": retained["flash_retained"],
        "evidence_zip_sha256": sha256(evidence).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", required=True)
    parser.add_argument("--token-file", required=True, type=Path)
    parser.add_argument("--firmware", required=True, type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    args = parser.parse_args()
    service = urlsplit(args.service)
    if (service.scheme != "http" or service.netloc != f"127.0.0.1:{service.port}"
            or service.port in (None, 8787, 8830) or service.path not in ("", "/")
            or service.query or service.fragment):
        parser.error("use a dedicated non-reserved loopback Device Service")
    binary = args.firmware.read_bytes()
    if sha256(binary).hexdigest() != STICKS3_MONITOR_FIRMWARE_SHA256:
        parser.error("expected the unmodified Evil-StickS3 v1.5.1-beta merged BIN")
    args.out_dir.mkdir(mode=0o700, parents=True)
    prefix = f"{args.service.rstrip('/')}/api/v1"
    auth = {"Authorization": f"Bearer {args.token_file.read_text().strip()}"}

    def call(path, **kwargs):
        return request_json(prefix + path, headers=auth, timeout=25, **kwargs)

    def read_bytes(path):
        return request_bytes(prefix + path, headers=auth, timeout=25)[0]

    device = call("/devices/sticks3")["runtimes"]["esp32sim"]
    if not device["backend_ready"] or STICKS3_MONITOR_FEATURE not in device.get("service_features", ()):
        raise RuntimeError("the pinned StickS3 monitor runtime is not ready")
    artifact = request_json(
        prefix + "/artifacts", method="POST", body=binary, timeout=25,
        headers={**auth, "Content-Type": "application/octet-stream", "X-Artifact-Name": args.firmware.name},
    )
    firmware = call("/firmware", method="POST", payload={
        "device_id": "sticks3", "kind": "merged", "artifact_id": artifact["artifact_id"],
    })
    if artifact["sha256"] != STICKS3_MONITOR_FIRMWARE_SHA256 or firmware["sha256"] != artifact["sha256"]:
        raise RuntimeError("upload or boot Flash digest mismatch")
    summary = {
        "validation": "virtual-device validation", "device": "sticks3", "result": "PASS",
        "firmware_sha256": artifact["sha256"],
        "injection": run_case(firmware, call, read_bytes, args.out_dir / "injection", inject=True),
        "no_injection": run_case(firmware, call, read_bytes, args.out_dir / "no-injection", inject=False),
    }
    summary["active_leases_after_cleanup"] = call("/worker")["active_lease_count"]
    if summary["active_leases_after_cleanup"] != 0:
        raise RuntimeError("the dedicated Device Service still holds active leases")
    output = json.dumps(summary, indent=2) + "\n"
    (args.out_dir / "result.json").write_text(output, encoding="utf-8")
    print(output, end="")


if __name__ == "__main__":
    main()
