#!/usr/bin/env python3
"""Replay NanoC6 active scanning and a virtual-central connection through the
Device Service. The scan exchange, the connection's link-layer procedures, the
GATT read of the example's characteristic and the clean disconnect are
required with --require-connection. --encryption verifies the isolated test
bond or its mismatched-key control on a separate connection."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ADV_ACCESS_ADDRESS = "8e89bed6"
DEVICE = "nanoc6"
SERVICE = "4fafc201-1fb5-459e-8fcc-c5c9c331914b"
CHARACTERISTIC = "beb5483e-36e1-4688-b7f5-ea07361b26a8"
VALUE = "Hello World says Neil"
FRAME = re.compile(r"^\[ble-(observer|central)\] rx channel=(\d+) us=(\d+) aa=([0-9a-f]+) pdu=([0-9a-f]+)$")
PANIC = re.compile(r"Guru Meditation Error: Core\s+0 panic'ed \(([^)]+)\)")
MEPC = re.compile(r"MEPC\s*:\s*(0x[0-9a-f]+)")


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Api:
    def __init__(self, url, token):
        self.url = url.rstrip("/") + "/api/v1"
        self.token = token

    def request(self, path, method="GET", data=None):
        headers = {"Authorization": "Bearer " + self.token}
        if isinstance(data, bytes):
            headers["Content-Type"] = "application/octet-stream"
        elif data is not None:
            data = json.dumps(data).encode()
            headers["Content-Type"] = "application/json"
        request = Request(self.url + path, method=method, headers=headers, data=data)
        try:
            with urlopen(request, timeout=30) as response:
                return response.read()
        except HTTPError as error:
            raise RuntimeError(f"{method} {path}: {error.code} {error.read().decode(errors='replace')}") from error

    def json(self, *args):
        return json.loads(self.request(*args))


def wait_for(observe, timeout=15):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if result := observe():
            return result
        time.sleep(0.05)
    raise TimeoutError(f"Timed out waiting for {observe.__name__}")


def read_frames(lines):
    frames = []
    for line in lines:
        if match := FRAME.fullmatch(line):
            who, channel, timestamp, access, raw = match.groups()
            pdu = bytes.fromhex(raw)
            if len(pdu) < 2 or len(pdu) != 2 + pdu[1]:
                raise ValueError("malformed LL PDU in observation")
            frames.append((who, int(channel), int(timestamp), access, pdu))
    return frames


def validate_scan(lines):
    """Verify both T_IFS gaps, same channel/AdvA, and the guest's AD bytes."""
    counts = Counter()
    frames = read_frames(lines)
    for adv, request, response in zip(frames, frames[1:], frames[2:]):
        if (adv[0], request[0], response[0]) != ("observer", "central", "observer"):
            continue
        if not adv[3] == request[3] == response[3] == ADV_ACCESS_ADDRESS:
            continue
        if not adv[1] == request[1] == response[1]:
            continue
        if (adv[4][0] & 15, request[4][0] & 15, response[4][0] & 15) != (0, 3, 4):
            continue
        if not adv[4][2:8] == request[4][8:14] == response[4][2:8]:
            raise ValueError("AdvA changed across a scan exchange")
        for first, second in [(adv, request), (request, response)]:
            if second[2] - first[2] - (len(first[4]) + 8) * 8 != 150:
                raise ValueError("scan exchange has an incorrect T_IFS")
        if response[4][8:] != b"\x13\x09BLE Server Example":
            raise ValueError("scan response payload differs from the firmware")
        counts[response[1]] += 1
    return counts if set(counts) == {37, 38, 39} else None


def input(api, path, action):
    if not api.json(path + "/input", "POST", action)["accepted"]:
        raise ValueError(f"central command {action['action']} was not queued")


def connection_outcome(api, path):
    """Connect, read the characteristic and disconnect through the central."""
    input(api, path, {"kind": "ble", "action": "connect"})
    input(api, path, {"kind": "ble", "action": "read-uuid", "service": SERVICE,
                      "characteristic": CHARACTERISTIC})

    def connected():
        log = api.json(path + "/serial?limit=65536")["data"]
        if "server: connect status=0" in log or PANIC.search(log):
            return log
        return None

    log = wait_for(connected, timeout=10)
    if PANIC.search(log):
        return {"status": "guest_controller_panic", "gatt_value": False,
                "panic": PANIC.search(log).group(1), "mepc": MEPC.search(log).group(1) if MEPC.search(log) else None}

    def value_read():
        lines = api.json(path + "/qom?" + urlencode({"path": "/machine/soc/ble",
                                                      "property": "events"}))["value"]
        log = api.json(path + "/serial?limit=65536")["data"]
        if any(f'text="{VALUE}"' in line for line in lines) or PANIC.search(log):
            return log, lines
        return None

    try:
        log, lines = wait_for(value_read, timeout=15)
    except TimeoutError:
        return {"status": "no_reply", "gatt_value": False, "kind": None, "handle": None}
    if PANIC.search(log):
        return {"status": "guest_controller_panic", "gatt_value": False,
                "panic": PANIC.search(log).group(1), "mepc": MEPC.search(log).group(1) if MEPC.search(log) else None}
    reply = next(line for line in lines if f'text="{VALUE}"' in line)
    input(api, path, {"kind": "ble", "action": "disconnect"})

    def disconnected():
        log = api.json(path + "/serial?limit=65536")["data"]
        tail = log.split("server: characteristic read", 1)[-1]
        return log if "server: disconnected reason=" in tail and tail.count("server: advertising") >= 1 else None

    try:
        log = wait_for(disconnected, timeout=10)
    except TimeoutError:
        return {"status": "no_disconnect", "gatt_value": True, "reply": reply}
    reason = re.search(r"server: disconnected reason=(\d+)", log)
    return {
        "status": "gatt_read",
        "gatt_value": True,
        "reply": reply,
        "disconnect_reason": int(reason.group(1)) if reason else None,
        "advertising_resumed": log.count("server: advertising") >= 2,
    }


def encryption_outcome(api, path, query, out, *, mismatch):
    """Start encryption, then read on the authenticated link or require MIC failure."""
    def observe(name, ready):
        def capture():
            lines = api.json(path + "/qom?" + query)["value"]
            log = api.json(path + "/serial?limit=65536")["data"]
            (out / f"{name}-observations.json").write_text(json.dumps(lines, indent=2) + "\n")
            (out / "serial.log").write_text(log)
            if PANIC.search(log):
                raise ValueError(f"guest panicked during {name}")
            return (log, lines) if ready(log, lines) else None
        capture.__name__ = name
        return wait_for(capture)

    input(api, path, {"kind": "ble", "action": "connect"})
    observe("connected", lambda log, _: "server: connect status=0" in log)
    input(api, path, {"kind": "ble", "action": "encrypt-test-bond", "mismatch": mismatch})
    connected = "server: connect status=0"
    bond = "server: test bond matched"
    start = "[ble-encryption] started peer START_ENC_RSP MIC verified counter=0"
    start_mic = "[ble-ccm] controller DMA MIC verified counter=0"
    failure = "[ble-ccm] controller DMA MIC failure counter=0"

    att_air = []
    if mismatch:
        log, lines = observe("mic-failure", lambda log, lines:
                             failure in lines and "server: disconnected reason=573" in log
                             and log.count("server: advertising") >= 2)
        forbidden = ["server: encryption status=0", "server: characteristic read"]
        if any(marker in log for marker in forbidden) or any(
                line.startswith(("[ble-encryption] started", "[ble-att] value="))
                for line in lines):
            raise ValueError("wrong LTK reached encryption completion or ATT")
        status = "mismatched_key_rejected"
        reply = None
        markers = [connected, bond, "server: disconnected reason=573"]
        start_lines = lines
        link_markers = [failure]
    else:
        encrypted = "server: encryption status=0"
        _, start_lines = observe("encrypted", lambda log, lines: start in lines and encrypted in log)
        if start_mic not in start_lines:
            raise ValueError("the initial encrypted central response did not reach guest CCM DMA")
        input(api, path, {"kind": "ble", "action": "read-uuid", "service": SERVICE,
                          "characteristic": CHARACTERISTIC})

        def read_ok(log, lines):
            return ("server: characteristic read" in log
                    and any(f'text="{VALUE}" MIC verified counter=' in line for line in lines))

        log, lines = observe("encrypted-read", read_ok)
        reply = next(line for line in lines if f'text="{VALUE}" MIC verified counter=' in line)
        att_mic = next((line for line in lines
                        if re.fullmatch(r"\[ble-ccm\] controller MIC verified counter=[1-9]\d* llid=2 opcode=0a", line)), None)
        if att_mic is None:
            raise ValueError("encrypted ATT Read Request was not authenticated by the controller")
        for marker, direction, length in [(att_mic, "central", 11), (reply, "observer", 9 + len(VALUE))]:
            frames = read_frames(lines[:lines.index(marker)])
            packet = next((row for row in reversed(frames) if row[0] == direction), None)
            if packet is None or packet[4][0] & 3 != 2 or packet[4][1] != length:
                raise ValueError("missing encrypted ATT packet next to its authenticated result")
            att_air.append(packet)
        input(api, path, {"kind": "ble", "action": "disconnect"})
        observe("disconnected", lambda log, _:
                "server: disconnected reason=531" in log and log.count("server: advertising") >= 2)
        status = "encrypted_gatt_read"
        markers = [connected, bond, encrypted, "server: characteristic read"]
        link_markers = [start_mic, start, att_mic, reply]

    captured = set(start_lines).union(lines)
    if any(marker not in log for marker in markers) or any(marker not in captured for marker in link_markers):
        raise ValueError("missing encryption markers")
    data = [row for row in read_frames(start_lines) if row[3] != ADV_ACCESS_ADDRESS]
    air = [
        next((row for row in data if row[0] == direction and row[4][0] & 3 == 3
              and row[4][1] == length and (opcode is None or row[4][2] == opcode)), None)
        for direction, length, opcode in [
            ("central", 23, 3), ("observer", 13, 4), ("observer", 1, 5), ("central", 5, None)
        ] + ([] if mismatch else [("observer", 5, None)])
    ]
    if any(row is None for row in air) or any(a[2] >= b[2] for a, b in zip(air, air[1:])):
        raise ValueError("missing or out-of-order Encryption Start air exchange")
    if att_air and (att_air[0][2] >= att_air[1][2] or any(row[3] != air[0][3] for row in att_air)):
        raise ValueError("encrypted ATT packets belong to a different exchange")

    def describe(row):
        return {"direction": row[0], "channel": row[1], "time_us": row[2], "pdu": row[4].hex()}

    return {
        "status": status,
        "gatt_value": not mismatch,
        "reply": reply,
        "guest_markers": markers,
        "link_markers": link_markers,
        "start_pdus": [describe(row) for row in air],
        "encrypted_att_pdus": [describe(row) for row in att_air],
    }


def run(api, image, out, *, connect, require_connection, encryption=None):
    sha = digest(image)
    artifact = api.json("/artifacts", "POST", image)
    if artifact["sha256"] != sha:
        raise ValueError("upload digest differs from the local image")
    firmware = api.json("/firmware", "POST", {
        "device_id": DEVICE, "kind": "merged", "artifact_id": artifact["artifact_id"],
    })
    session = api.json("/sessions", "POST", {
        "device_id": DEVICE, "runtime": "esp32sim", "firmware_id": firmware["firmware_id"],
        "ble": {"active_scan": True}, "ready_marker": "server: advertising",
        "ready_timeout_seconds": 15, "ttl_seconds": 90,
    })
    path = "/sessions/" + session["session_id"]
    query = urlencode({"path": "/machine/soc/ble", "property": "events"})

    def running():
        status = api.json(path)
        if status["state"] == "failed":
            raise RuntimeError(status.get("error", "session failed"))
        return status if status["state"] == "running" else None

    def active_scan():
        lines = api.json(path + "/qom?" + query)["value"]
        counts = validate_scan(lines)
        return (lines, counts) if counts else None

    evidence_saved = False
    try:
        identity = wait_for(running)["runtime_identity"]
        scan, scan_counts = wait_for(active_scan)
        (out / "scan-observations.json").write_text(json.dumps(scan, indent=2) + "\n")
        if encryption is not None:
            connection = encryption_outcome(api, path, query, out, mismatch=encryption == "mismatch")
        else:
            connection = connection_outcome(api, path) if connect else {"status": "not_run"}
        lines = api.json(path + "/qom?" + query)["value"]
        (out / "connection-observations.json").write_text(json.dumps(lines, indent=2) + "\n")
        serial = api.json(path + "/serial?limit=65536")["data"]
        (out / "serial.log").write_text(serial)
        markers = ["ble controller commit:[4adb29e,7f63735]", "server: advertising",
                   "server: connect status=0", "server: characteristic read"]
        if "ble controller commit:[4adb29e,7f63735]" not in serial or "server: advertising" not in serial:
            raise ValueError("missing guest advertising marker")
        if require_connection and connection.get("status") != "gatt_read":
            raise ValueError(f"connection did not complete: {connection}")
        if connection.get("status") == "gatt_read":
            if not all(marker in serial for marker in markers):
                raise ValueError("connection succeeded without the expected guest markers")
            if not connection.get("advertising_resumed"):
                raise ValueError("the device did not advertise again after the disconnect")
            if not 0x213 <= connection.get("disconnect_reason", 0) <= 0x216:
                raise ValueError(f"unexpected disconnect reason {connection.get('disconnect_reason')}")
        frames = read_frames(lines)
        requests = [row for row in frames if row[0] == "central" and row[3] == ADV_ACCESS_ADDRESS
                    and row[4][0] & 15 == 5]
        data = [row for row in frames if row[3] != ADV_ACCESS_ADDRESS]
        control = [row[4][2] for row in data if row[0] == "observer" and row[4][0] & 3 == 3 and len(row[4]) > 2]
        att = [row[4][6] for row in data if row[0] == "observer" and row[4][0] & 3 == 2
               and len(row[4]) > 6 and row[4][3:6] == b"\x00\x04\x00"]
        if connection.get("status") == "gatt_read":
            if 9 not in control or 0x0c not in control:
                raise ValueError(f"missing LL_FEATURE_RSP/LL_VERSION_IND from the guest: {control}")
            if not ({0x07, 0x09, 0x0b} <= set(att)):
                raise ValueError(f"missing ATT discovery/read PDUs from the guest: {att}")
        evidence = api.request(path + "/evidence?include=serial,logs,telemetry")
        (out / "session.zip").write_bytes(evidence)
        evidence_saved = True
        return {
            "device": DEVICE,
            "validation": "virtual-device validation",
            "firmware_sha256": sha,
            "runtime_identity": identity,
            "scan_counts": scan_counts,
            "scan_ifs_us": 150,
            "connect_ind_count": len(requests),
            "data_channels": sorted({row[1] for row in data}),
            "data_pdus": dict(Counter(row[0] for row in data)),
            "connection": connection,
            "ll_control_opcodes": sorted(set(control)),
            "att_opcodes": sorted(set(att)),
            "guest_markers": [marker for marker in markers if marker in serial],
            "serial_sha256": digest(serial.encode()),
            "zip_sha256": digest(evidence),
        }
    finally:
        try:
            if not evidence_saved:
                evidence = api.request(path + "/evidence?include=serial,logs,telemetry")
                (out / "session.zip").write_bytes(evidence)
        finally:
            result = api.json(path + "?purge=0", "DELETE")
            (out / "stop.json").write_text(json.dumps(result, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--token-file", type=Path, required=True)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--connect", action="store_true", help="also attempt the virtual central")
    parser.add_argument("--require-connection", action="store_true",
                        help="fail unless the GATT read completes")
    parser.add_argument("--encryption", choices=("test-bond", "mismatch"),
                        help="require encrypted ATT read or a mismatched-bond MIC failure")
    args = parser.parse_args()
    if args.encryption and (args.connect or args.require_connection):
        parser.error("--encryption performs its own connection")
    args.output.mkdir(parents=True, exist_ok=True)
    summary = run(Api(args.base_url, args.token_file.read_text().strip()),
                  args.image.read_bytes(), args.output,
                  connect=args.connect, require_connection=args.require_connection, encryption=args.encryption)
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
