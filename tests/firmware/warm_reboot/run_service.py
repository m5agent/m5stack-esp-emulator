#!/usr/bin/env python3
"""Verify RTC retention and two reboots of each kind in a single esp32sim session."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlsplit
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "platform" / "tools"))
from user_firmware_matrix import request_bytes, request_json

# ROM reason, ESP-IDF reason, both specified by IDF v5.5.5 reset_reason.c.
RESETS = {
    "restart": (12, 3),
    "sw-system": (3, 3),
    "mwdt0": (7, 6),
    "twdt": (12, 6),
    "iwdt": (12, 5),
    "rwdt-core": (9, 7),
    "rwdt-system": (16, 7),
}
STORE_COOKIE = 0x17A5C0DE
BOOT = re.compile(r"^WARM_BOOT count=(\d+) raw=(\d+) idf=(\d+) store=([0-9a-f]+)", re.M)
TRIGGER = re.compile(r"^WARM_TRIGGER kind=([\w-]+) count=(\d+)", re.M)


def oracle(serial):
    boots = [[int(count), int(raw), int(idf), int(store, 16)]
             for count, raw, idf, store in BOOT.findall(serial)]
    triggers = [[kind, int(count)] for kind, count in TRIGGER.findall(serial)]
    kinds = [kind for kind in RESETS for _ in range(2)]
    expected = [[i, *RESETS[kind], 0 if kind == "rwdt-system" else STORE_COOKIE ^ (i - 1)]
                for i, kind in enumerate(kinds, 1)]
    rom_causes = [int(raw, 16) for raw in re.findall(r"rst:0x([0-9a-f]+)", serial, re.I)]
    bootloader_count = serial.count("2nd stage bootloader")
    valid = (rom_causes == [1] + [row[1] for row in expected]
             and bootloader_count == len(expected) + 1 and bool(boots) and boots[0][:3] == [0, 1, 1]
             and boots[1:] == expected and triggers == [[kind, i] for i, kind in enumerate(kinds, 1)]
             and "WARM_DONE" in serial and "WARM_BAD_RTC" not in serial
             and serial.count("Task watchdog got triggered") == 2
             and len(re.findall(r"Interrupt wdt timeout", serial, re.I)) == 2)
    return {"boots": boots, "triggers": triggers, "rom_causes": rom_causes,
            "bootloader_count": bootloader_count, "pass": valid}



def mwdt1_app_oracle(serial):
    boot = re.findall(r"^MWDT1_APP_PROBE_BOOT pro=(\d+) app=(\d+) idf=\d+", serial, re.M)
    armed = re.findall(r"^MWDT1_APP_PROBE_ARM action=cpu_reset app_boots=(\d+)", serial, re.M)
    observed = re.findall(
        r"^MWDT1_APP_PROBE_OBS pro=(\d+) app=(\d+) app_boots=(\d+) boot_core=(\d+)", serial, re.M
    )
    rom_causes = [int(raw, 16) for raw in re.findall(r"rst:0x([0-9a-f]+)", serial, re.I)]
    bootloader_count = serial.count("2nd stage bootloader")
    valid = (
        len(boot) == 1 and armed == ["0"] and observed == [(boot[0][0], "11", "1", "1")]
        and rom_causes == [1] and bootloader_count == 1
        and "MWDT1_APP_PROBE_UNEXPECTED_PRO_REBOOT" not in serial
        and "MWDT1_APP_PROBE_ERROR" not in serial
    )
    return {
        "initial_cause": boot, "observed_cause": [row[:2] for row in observed],
        "armed_app_boots": [int(count) for count in armed],
        "app_restart": [[int(count), int(core)] for _, _, count, core in observed],
        "rom_causes": rom_causes, "bootloader_count": bootloader_count, "pass": valid,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", required=True)
    parser.add_argument("--token-file", type=Path, required=True)
    parser.add_argument("--device", choices=["cores3", "atoms3", "core2", "nesso-n1"], required=True)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--timeout", type=float, default=90)
    parser.add_argument("--probe", choices=["matrix", "mwdt1-app"], default="matrix")
    args = parser.parse_args()
    app_probe = args.probe == "mwdt1-app"
    if app_probe and args.device != "core2":
        parser.error("the MWDT1 APP CPU probe targets Core2")
    terminal = (
        "MWDT1_APP_PROBE_OBS", "MWDT1_APP_PROBE_UNEXPECTED_PRO_REBOOT", "MWDT1_APP_PROBE_ERROR",
    ) if app_probe else ("WARM_DONE", "WARM_BAD_RTC")
    url = urlsplit(args.service)
    if (url.scheme != "http" or url.hostname != "127.0.0.1" or url.port not in range(19100, 19300)
            or url.username or url.password or url.path not in {"", "/"} or url.query or url.fragment):
        parser.error("provide the loopback URL of the dedicated Device Service")
    args.out.mkdir(parents=True)
    base = args.service.rstrip("/") + "/api/v1/"
    headers = {"Authorization": f"Bearer {args.token_file.read_text().strip()}"}

    def call(endpoint, **kwargs):
        return request_json(base + endpoint, headers=headers, **kwargs)

    def save(name, data):
        (args.out / name).write_text(json.dumps(data, indent=2) + "\n")

    image = args.image.read_bytes()
    digest = sha256(image).hexdigest()
    artifact = request_json(base + "artifacts", method="POST", body=image, timeout=60, headers=headers | {
        "X-Artifact-Name": args.image.name, "Content-Type": "application/octet-stream",
    })
    if artifact["sha256"] != digest:
        raise ValueError("service artifact differs from the fixture")
    firmware = call("firmware", method="POST", payload={
        "device_id": args.device, "kind": "merged", "artifact_id": artifact["artifact_id"],
    })
    lease = call("sessions", method="POST", payload={
        "device_id": args.device, "firmware_id": firmware["firmware_id"], "runtime": "esp32sim",
        "ttl_seconds": int(args.timeout) + 120,
    })
    route = "sessions/" + lease["session_id"]
    result = {"device": args.device, "firmware_sha256": digest, "lease": lease, "pass": False}
    try:
        if lease["runtime"] != "esp32sim":
            raise ValueError("service selected a different runtime")
        call(route + "/wait", method="POST", payload={"timeout_seconds": 60})
        end = time.monotonic() + args.timeout
        offset = 0
        serial_tail = ""
        while True:
            chunk = call(route + f"/serial?channel=console&offset={offset}&limit=65536")
            offset = chunk["next_offset"]
            serial_tail = (serial_tail + chunk["data"])[-65536:]
            complete = serial_tail[:serial_tail.rfind("\n") + 1] if app_probe else serial_tail
            if (any(marker in complete for marker in terminal)
                    or time.monotonic() >= end or call(route)["state"] != "running"):
                break
            time.sleep(0.3)
        (args.out / "live-console-tail.txt").write_text(serial_tail)
        result["session"] = call(route)
    finally:
        try:
            evidence, _ = request_bytes(base + route + "/evidence", headers=headers)
            with ZipFile(BytesIO(evidence)) as archive:
                manifest = json.loads(archive.read("manifest.json"))
                if set(archive.namelist()) != manifest["files"].keys() | {"manifest.json"}:
                    raise ValueError("evidence ZIP differs from the manifest")
                for name, metadata in manifest["files"].items():
                    member = archive.read(name)
                    if len(member) != metadata["size"] or sha256(member).hexdigest() != metadata["sha256"]:
                        raise ValueError(f"evidence member differs from the manifest: {name}")
                # A combined live console can mirror ESP32-S3 output on USB Serial/JTAG.
                # Score one hardware UART channel from the evidence ZIP.
                channel = "uart0.log" if "uart0.log" in manifest["files"] else "serial.log"
                serial = archive.read(channel).decode(errors="replace")
                (args.out / "console.txt").write_text(serial)
                result["observations"] = mwdt1_app_oracle(serial) if app_probe else oracle(serial)
            session = result.get("session", {})
            result["serial_member"] = channel
            expected_count, expected_reason = (0, None) if app_probe else (
                2 * len(RESETS), RESETS["rwdt-system"][0])
            result["pass"] = (result["observations"]["pass"] and session.get("state") == "running"
                              and session.get("reset_count") == expected_count
                              and session.get("reset_reason") == expected_reason)
            (args.out / "evidence.zip").write_bytes(evidence)
            result["evidence_sha256"] = sha256(evidence).hexdigest()
        finally:
            try:
                state = call(route + "?purge=0", method="DELETE")["state"]
                end = time.monotonic() + 15
                while state == "stopping" and time.monotonic() < end:
                    time.sleep(0.25)
                    state = call(route)["state"]
                result["stop_state"] = state
                result["pass"] &= state == "stopped" and "evidence_sha256" in result
            finally:
                save("result.json", result)
    print(json.dumps({"device": args.device, "pass": result["pass"],
                      "observations": result["observations"]}, indent=2))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
