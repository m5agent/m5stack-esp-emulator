#!/usr/bin/env python3
"""Observe Tab5 Arduino I2C drivers before and after native session inputs."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen
from zipfile import ZipFile

POWER = re.compile(r"^TAB5_POWER mv=(\d+) ma=(-?\d+) chg_stat=([01])$", re.M)
IOE = re.compile(r"^TAB5_IOE addr=(43|44) id=([\da-f]{2}) before=([\da-f]{2}) after=([\da-f]{2}) write=1$", re.M)
RTC = re.compile(r"^RTC   UTC  :(\d{4}/\d{2}/\d{2}) \(\w{3}\)  (\d\d:\d\d:\d\d)$", re.M)
IMU = re.compile(r"^TAB5_IMU accel=(-?[\d.]+),(-?[\d.]+),(-?[\d.]+) gyro=(-?[\d.]+),(-?[\d.]+),(-?[\d.]+)$", re.M)
PROBES = {"power-1": POWER, "rtc-1": RTC, "imu-1": IMU}
I2C_EXPECTED = {
    "power-1": ((0x41, 0x02, "1860"), (0x41, 0x04, "e51f"),
                (0x43, 0x05, "7c"), (0x44, 0x05, "8b"),
                (0x44, 0x0F, "89"), (0x44, 0x0F, "c9")),
    "rtc-1": ((0x32, 0x10, "03020110221026"), (0x32, 0x10, "04020110221026")),
    "imu-1": ((0x68, 0x00, "24"), (0x68, 0x04, "0000000000000000000800fc000c000800fc0002")),
}


def wait_for(observe, description, timeout=90):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = observe()
        if result:
            return result
        time.sleep(0.25)
    raise TimeoutError(description)


def observe_power(check):
    before = check.sample(POWER)
    assert tuple(map(int, before.groups()[:2])) != (7800, 420), before[0]
    steps = [
        ("bus-voltage-mv", 7800), ("current-ma", 420),
    ]
    for prop, value in steps:
        check.set("ina226", prop, value)
    check.after_input()
    after = check.sample(POWER, lambda m: abs(int(m[1]) - 7800) <= 1 and abs(int(m[2]) - 420) <= 2)
    ina = check.component("ina226")
    assert all(ina[prop] == value for prop, value in steps), ina

    expanders = {}
    for address, mask in (("43", 0x08), ("44", 0x02)):
        edge = check.sample(IOE, lambda m: m[1] == address, offset=0)
        state = check.component("pi4ioe-" + address)
        assert int(edge[2], 16) & 0xFC == 0xA0, edge[0]
        assert int(edge[3], 16) ^ int(edge[4], 16) == mask, edge[0]
        assert state["output-bits"] == int(edge[4], 16), state
        expanders[address] = {"serial": edge[0], "state": state}

    charging = []
    for enabled in (True, False):
        event = {"kind": "battery", "mv": 7800, "ma": 420, "charging": enabled}
        response = check.api(check.path + "/input", "POST", event)
        assert response["accepted"], response
        check.inputs.append(event)
        check.after_input()
        phase = check.sample(POWER, lambda m: int(m[3]) == int(not enabled))
        state = check.component("pi4ioe-44")
        assert bool(state["input-bits"] & 0x40) is not enabled, state
        charging.append({"serial": phase[0], "input_bits": state["input-bits"]})
    return {"before": before[0], "after": after[0], "ina226": ina,
            "expanders": expanders, "charging": charging}


def observe_rtc(check):
    before = check.sample(RTC, lambda m: m[1] == "2021/12/31")
    target = 1792630923
    check.set("rtc", "unix-time", target)
    check.after_input()

    def timestamp(match):
        dt = datetime.strptime(f"{match[1]} {match[2]}", "%Y/%m/%d %H:%M:%S")
        return int(dt.replace(tzinfo=timezone.utc).timestamp())

    first = check.sample(RTC, lambda m: target <= timestamp(m) <= target + 5)
    second = check.sample(RTC, lambda m: 0 < timestamp(m) - timestamp(first) <= 5)
    return {"before": before[0], "after": [first[0], second[0]], "rtc": check.component("rx8130")}


def observe_imu(check):
    before = check.sample(IMU)
    values = (0.5, -0.25, 0.75, 125.0, -62.5, 31.25)
    assert tuple(map(float, before.groups())) != values, before[0]
    for prop, value in zip(("accel-x", "accel-y", "accel-z", "gyro-x", "gyro-y", "gyro-z"),
                           values, strict=True):
        check.set("imu", prop, value)
    check.after_input()

    def expected(match):
        return all(abs(float(actual) - wanted) <= tolerance
                   for actual, wanted, tolerance in zip(match.groups(), values, (0.02,) * 3 + (0.15,) * 3,
                                                       strict=True))

    after = check.sample(IMU, expected)
    return {"before": before[0], "after": after[0], "imu": check.component("bmi270")}


class SessionCheck:
    def __init__(self, api, session_id):
        self.api = api
        self.session_id = session_id
        self.path = "/sessions/" + session_id
        self.offset = 0
        self.inputs = []

    def serial(self, offset=0):
        return self.api(f"{self.path}/serial?offset={offset}")

    def sample(self, pattern, accept=lambda _: True, *, offset=None):
        def read():
            data = self.serial(self.offset if offset is None else offset)["data"].replace("\r", "")
            return next((m for m in pattern.finditer(data) if accept(m)), None)

        return wait_for(read, f"No matching guest serial after inputs {self.inputs}: {pattern.pattern}",
                        timeout=25)

    def after_input(self):
        self.offset = self.serial()["next_offset"]

    def set(self, component, prop, value):
        event = {"path": "/machine/board/" + component, "property": prop, "value": value}
        response = self.api(self.path + "/qom", "POST", event)
        assert response["session_id"] == self.session_id and response["qom_set"] == {"return": {}}, response
        self.inputs.append(event)

    def component(self, name):
        state = self.api(self.path + "/device-state")
        assert state["source"] == "live" and state["session_id"] == self.session_id
        return state["components"][name]["properties"]


def verify_bus(trace, name):
    transactions = []
    for addr, reg, data in I2C_EXPECTED[name]:
        expected = [
            f"[i2c] start addr 0x{addr:02x} read=false",
            f"[i2c]   write 0x{reg:02x}",
            f"[i2c] start addr 0x{addr:02x} read=true",
            *(f"[i2c]   read  0x{byte:02x}" for byte in bytes.fromhex(data)),
        ]
        assert "\n".join(expected) in trace, (hex(addr), hex(reg), data)
        transactions.append({"address": hex(addr), "register": hex(reg), "read_hex": data})
    return transactions


def run(api, name, firmware, out):
    firmware_hash = sha256(firmware).hexdigest()
    upload = api("/artifacts", "POST", firmware)
    assert upload["artifact_id"] == firmware_hash
    imported = api("/firmware/import", "POST", {
        "device_id": "tab5", "kind": "merged", "artifact_id": upload["artifact_id"],
    })
    session = api("/sessions", "POST", {
        "device_id": "tab5", "firmware_id": imported["firmware_id"], "network": None,
        "ttl_seconds": 300,
    })
    check = SessionCheck(api, session["session_id"])

    def running():
        state = api(check.path)
        if state["state"] in {"failed", "stopped"}:
            raise RuntimeError(state.get("error") or state["state"])
        return state if state["state"] == "running" else None

    evidence = None
    try:
        state = wait_for(running, "Tab5 guest failed to start")
        identity = state["runtime_identity"]
        assert identity["board"] == "m5stack-tab5-auto"
        assert "expanded-board-state" in identity["service_features"]
        assert state["firmware_sha256"] == imported["sha256"]
        observations = {"power-1": observe_power, "rtc-1": observe_rtc, "imu-1": observe_imu}[name](check)
    finally:
        try:
            evidence = api(check.path + "/evidence?include=manifest,serial,logs,events,telemetry", raw=True)
            (out / f"{name}.zip").write_bytes(evidence)
        finally:
            stopped = api(check.path + "?purge=0", "DELETE")

    assert stopped["state"] == "stopped" and stopped["flash_retained"] is False
    assert stopped["worker"]["lease_active"] is False
    assert api(check.path)["state"] == "stopped"
    with ZipFile(io.BytesIO(evidence)) as bundle:
        assert bundle.testzip() is None
        serial = bundle.read("serial.log")
        assert PROBES[name].search(serial.decode(errors="replace").replace("\r", ""))
        assert not re.search(rb"Guru Meditation|panic'ed|assert failed|abort\(\) was called", serial)
        captured_identity = json.loads(bundle.read("runtime/identity.json"))
        for key in ("board", "commit", "binary_sha256", "rom_sha256"):
            assert captured_identity[key] == identity[key], key
        controller_trace = bundle.read("qemu.stderr")
        transactions = verify_bus(controller_trace.decode(errors="replace"), name)
    return {
        "case": name, "status": "PASS", "device": "tab5", "validation": "virtual-device validation",
        "board": identity["board"], "runtime_commit": identity["commit"],
        "runtime_binary_sha256": identity["binary_sha256"], "runtime_rom_sha256": identity["rom_sha256"],
        "firmware_artifact_sha256": firmware_hash, "firmware_bytes": len(firmware),
        "firmware_sha256": state["firmware_sha256"],
        "session_id_sha256": sha256(check.session_id.encode()).hexdigest(),
        "serial_sha256": sha256(serial).hexdigest(), "serial_bytes": len(serial),
        "evidence_zip_sha256": sha256(evidence).hexdigest(), "evidence_zip_bytes": len(evidence),
        "inputs": check.inputs, "observations": observations, "i2c1_readback": transactions,
        "i2c1_trace_sha256": sha256(controller_trace).hexdigest(), "i2c1_trace_bytes": len(controller_trace),
        "cleanup": {"stopped": True, "history_available": True, "flash_retained": False, "lease_active": False},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--token-file", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    for case in PROBES:
        parser.add_argument("--" + case, type=Path)
    args = parser.parse_args()
    cases = [(case, getattr(args, case.replace("-", "_"))) for case in PROBES]
    if not any(firmware for _, firmware in cases):
        parser.error("provide at least one of --power-1, --rtc-1, or --imu-1")
    args.out.mkdir(parents=True, exist_ok=True)
    token = args.token_file.read_text().strip()

    def api(path, method="GET", body=None, *, raw=False):
        headers = {"Authorization": "Bearer " + token}
        if isinstance(body, bytes):
            headers["Content-Type"] = "application/octet-stream"
        elif body is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(body).encode()
        request = Request(args.url.rstrip("/") + "/api/v1" + path, method=method, headers=headers, data=body)
        with urlopen(request, timeout=60) as response:
            data = response.read()
        return data if raw else json.loads(data)

    for case, firmware in cases:
        if firmware is not None:
            summary = run(api, case, firmware.read_bytes(), args.out)
            (args.out / f"{case}-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
            print(case, summary["status"], flush=True)


if __name__ == "__main__":
    main()
