#!/usr/bin/env python3
"""Run the S3 controller against the virtual central in a dedicated Device Service."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zipfile import is_zipfile

STOCK_SHA = "bdb567de990ef5c2a0fd113c033b259acd17e49717c9fdb5e9cc9d3776b208d8"
STOCK_FLASH_SHA = "08d4806570618bc41ab73a481d6a9d7f1e95833af735dc075344427950d8a03a"
SERVICE = "4fafc201-1fb5-459e-8fcc-c5c9c331914b"
CHARACTERISTIC = "beb5483e-36e1-4688-b7f5-ea07361b26a8"
GATT_VALUE = b"Hello World says Neil"
HID_REPORTS = ["01000000", "00000000"]
HID_REPORT = re.compile(r"\[ble-hid\] notification handle=(0x[0-9a-f]+) value=([0-9a-f]+)")
BLE_EVENTS = "/qom?" + urlencode({"path": "/machine/soc/ble", "property": "events"})


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Api:
    def __init__(self, base_url, token):
        self.base_url = base_url.rstrip("/") + "/api/v1"
        self.token = token

    def request(self, path, method="GET", data=None):
        headers = {"Authorization": f"Bearer {self.token}"}
        if isinstance(data, bytes):
            headers["Content-Type"] = "application/octet-stream"
        elif data is not None:
            data = json.dumps(data).encode()
            headers["Content-Type"] = "application/json"
        try:
            with urlopen(Request(self.base_url + path, data, headers, method=method), timeout=30) as reply:
                return reply.read()
        except HTTPError as exc:
            raise RuntimeError(f"{method} {path}: {exc.code} {exc.read().decode(errors='replace')}") from exc

    def json(self, *args):
        return json.loads(self.request(*args))


def wait_for(label, sample, timeout=20):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if value := sample():
            return value
        time.sleep(0.08)
    raise TimeoutError(f"Timed out waiting for {label}")


def collect_att(events):
    """Return direction and ATT bytes from complete on-air L2CAP packets."""
    packets = []
    for line in events:
        match = re.fullmatch(r"\[ble-(air|central)\] hus=\d+ channel=\d+ type=DATA pdu=([0-9a-f]+)", line)
        if match is None:
            continue
        packet = bytes.fromhex(match[2])
        if packet[0] & 3 == 2 and packet[1] + 2 == len(packet) and packet[4:6] == b"\x04\x00":
            if int.from_bytes(packet[2:4], "little") != len(packet) - 6:
                raise ValueError("ATT bytes did not match the link PDU length")
            packets.append((match[1], packet[6:].hex()))
    return packets


def require_att(packets, wanted):
    actual = iter(packets)
    if any(not any(direction == who and data.startswith(prefix) for direction, data in actual)
           for who, prefix in wanted):
        raise ValueError("missing or out-of-order on-air ATT exchange")


def run(api, mode, image, output):
    stock = mode == "stock"
    device = "sticks3" if stock else "cores3"
    result = {"mode": mode, "device": device, "input_sha256": digest(image), "status": "FAIL"}
    if stock and result["input_sha256"] != STOCK_SHA:
        raise ValueError("expected the unchanged AirMouseS3 v1.0 release")
    artifact = api.json("/artifacts", "POST", image)
    if artifact["sha256"] != result["input_sha256"]:
        raise ValueError("upload SHA-256 differs from local input")
    firmware = api.json("/firmware", "POST", {
        "device_id": device, "kind": "merged", "artifact_id": artifact["artifact_id"],
    })
    result["flash_sha256"] = firmware["sha256"]
    if stock and result["flash_sha256"] != STOCK_FLASH_SHA:
        raise ValueError("normalized stock Flash SHA-256 differs from receipt")
    request = {
        "device_id": device, "runtime": "esp32sim", "firmware_id": firmware["firmware_id"],
        "ble": {"active_scan": True}, "ttl_seconds": 180, "ready_timeout_seconds": 45,
    }
    if not stock:
        request["ready_marker"] = "server: advertising"
    session = api.json("/sessions", "POST", request)
    path = "/sessions/" + session["session_id"]

    def running():
        current = api.json(path)
        if current["state"] in {"failed", "stopped", "expired"}:
            raise RuntimeError(current.get("error") or current["state"])
        return current if current["state"] == "running" else None

    def events():
        return api.json(path + BLE_EVENTS)["value"]

    def observe(label, pattern, timeout=20):
        return wait_for(label, lambda: next((line for line in events() if re.search(pattern, line)), None), timeout)

    def send(kind, action, **fields):
        receipt = api.json(path + "/input", "POST", {"kind": kind, "action": action, **fields})
        if not receipt["accepted"]:
            raise ValueError(f"{kind} {action} was rejected")

    def notifications():
        return [match.groups() for line in events() if (match := HID_REPORT.fullmatch(line))]

    try:
        result["runtime_identity"] = wait_for("running session", running, 50)["runtime_identity"]
        pattern = r'type=ADV_IND .*name="AirStick" service=1812\b' if stock else r"type=ADV_IND .*service=" + SERVICE
        advertising = observe("guest advertisement", pattern, 35)
        result["advertising"] = re.sub(r"AdvA=\S+ | pdu=\S+", "", advertising)
        if not stock:
            observe("guest scan response", r'type=SCAN_RSP .*name="BLE Server Example"')
        send("ble", "connect")
        result["connected"] = observe("connection event", r"\[ble-state\] connected ")
        if stock:
            send("ble", "subscribe-hid")
            subscription = observe("HID subscription", r"\[ble-hid\] subscribed handle=")
            handle = subscription.split("handle=")[1]
            result["report_handle"] = handle
            result["notifications_before_input"] = len(notifications())
            if result["notifications_before_input"]:
                raise ValueError("received a HID report before button input")
            for action, report in zip(("down", "up"), HID_REPORTS, strict=True):
                send("key", action, key="a", settle_seconds=0.2)
                observe(f"BtnA {action} report", re.escape(f"handle={handle} value={report}") + "$")
            result["reports"] = [report for _, report in notifications()]
            if notifications() != [(handle, value) for value in HID_REPORTS]:
                raise ValueError("unexpected HID notification sequence")
            handle_bytes = int(handle, 16).to_bytes(2, "little").hex()
            expected = [("central", "060100ffff00281218"), ("air", "07"),
                        ("central", "08"), ("air", "09"), ("central", "04"), ("air", "05"),
                        ("central", "12"), ("air", "13")]
            expected += [("air", f"1b{handle_bytes}{value}") for value in HID_REPORTS]
        else:
            send("ble", "read-uuid", service=SERVICE, characteristic=CHARACTERISTIC)
            result["att"] = observe("GATT value", r"\[ble-att\] value=" + GATT_VALUE.hex() + r"\b")
            expected = [("central", "06"), ("air", "07"), ("central", "08"), ("air", "09"),
                        ("central", "0a"), ("air", "0b" + GATT_VALUE.hex())]
        trace = collect_att(events())
        require_att(trace, expected)
        result["att_exchange"] = trace
        send("ble", "disconnect")
        result["disconnect"] = observe("advertising resumed", r"\[ble-state\] disconnected advertising_resumed ")
        serial = api.json(path + "/serial?limit=65536")["data"]
        marks = ("auto detect board:26",) if stock else (
            "server: advertising", "server: connect status=0", "server: disconnected reason=531",
        )
        if any(marker not in serial for marker in marks) or "Guru Meditation Error" in serial:
            raise ValueError("missing guest serial markers or unexpected guest panic")
        result["guest_markers"] = list(marks)
        result["status"] = "PASS"
    except (RuntimeError, TimeoutError, ValueError) as exc:
        result["error"] = str(exc)
    finally:
        try:
            for name, route in [
                ("serial.json", "/serial?limit=65536"),
                ("events.json", BLE_EVENTS),
                ("frame.png", "/frame.png"),
                ("session.zip", "/evidence?include=serial,logs,telemetry"),
            ]:
                try:
                    data = api.request(path + route)
                    (output / name).write_bytes(data)
                    result[name + "_sha256"] = digest(data)
                except (OSError, RuntimeError) as exc:
                    result.setdefault("capture_errors", {})[name] = str(exc)
            if not is_zipfile(output / "session.zip"):
                result["status"] = "FAIL"
                result.setdefault("error", "missing session ZIP")
        finally:
            try:
                api.json(path + "?purge=0", "DELETE")
                result["cleanup"] = api.json(path)["state"]
                if result["cleanup"] != "stopped":
                    raise ValueError("expected a stopped retained session")
            finally:
                (output / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("nimble", "stock"), required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--token-file", type=Path, required=True)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    result = run(Api(args.base_url, args.token_file.read_text().strip()),
                 args.mode, args.image.read_bytes(), args.output)
    print(json.dumps(result, indent=2))
    raise SystemExit(result["status"] != "PASS")


if __name__ == "__main__":
    main()
