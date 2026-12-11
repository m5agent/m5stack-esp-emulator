#!/usr/bin/env python3
"""Exercise Tab5's P4 host, SDIO sidecar and C6 LE radio through Device Service."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "nanoc6_ble_link"))
from run_service import ADV_ACCESS_ADDRESS, Api, input as enqueue, read_frames, wait_for

SERVICE = "59462f12-9543-9999-12c8-58b459a2712d"
CHARACTERISTIC = "33333333-2222-2222-1111-111100000000"
QOM = "/qom?" + urlencode({"path": "/machine/soc/ble", "property": "events"})
HCI_QOM = "/qom?" + urlencode({"path": "/machine/soc/ble", "property": "hosted-hci"})


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_receipt(lines, after_us):
    if not any(line.startswith("[ble-att] value=00 ") for line in lines):
        return None
    for who, channel, timestamp, access, pdu in reversed(read_frames(lines)):
        # Cleartext ATT Read Response carrying the fixture's initial byte.
        if (who == "observer" and access != ADV_ACCESS_ADDRESS and timestamp > after_us
                and pdu[0] & 3 == 2 and pdu[2:] == b"\x02\x00\x04\x00\x0b\x00"):
            return {"time_us": timestamp, "channel": channel, "access_address": access, "value": "00"}
    return None


def run(api, image, out, *, stock, hold_seconds):
    firmware = image.read_bytes()
    uploaded = api.json("/artifacts", "POST", firmware)
    assert uploaded["artifact_id"] == digest(firmware)
    imported = api.json("/firmware/import", "POST", {"device_id": "tab5", "artifact_id": uploaded["artifact_id"]})
    ble = {"active_scan": True}
    if stock:
        ble["sidecar_version"] = "1.4.1"
    session = api.json("/sessions", "POST", {
        "device_id": "tab5", "runtime": "esp32sim", "firmware_id": imported["firmware_id"],
        "network": None, "storage": None, "ble": ble, "ttl_seconds": 240,
    })
    path = "/sessions/" + session["session_id"]
    report = {"status": "FAIL", "validation": "virtual-device validation", "device": "tab5",
              "firmware_artifact_sha256": uploaded["artifact_id"], "firmware_sha256": imported["sha256"]}

    def serial():
        return api.json(path + "/serial?limit=65536")["data"]

    def observe():
        return api.json(path + QOM)["value"]

    def hosted_hci():
        return api.json(path + HCI_QOM)["value"]

    try:
        def running():
            state = api.json(path)
            if state["state"] in {"failed", "stopped"}:
                raise RuntimeError(state["state"])
            return state if state["state"] == "running" else None

        state = wait_for(running, timeout=60)
        report["runtime"] = state["runtime_identity"]
        assert state["firmware_sha256"] == report["firmware_sha256"]
        if stock:
            def stock_scan():
                hci = hosted_hci()
                return hci if hci["reset-status"] == 0 and hci["scan-enable-status"] == 0 else None

            report.update(status="PARTIAL", hci=wait_for(stock_scan, timeout=40),
                          boundary="The virtual C6 air peer operates as a central and has no HID peripheral.")
        else:
            def advertised():
                return next((row for row in observe()
                             if "[ble-observer]" in row and "aa=8e89bed6" in row
                             and b"nimble-bleprph".hex() in row), None)

            report["advertisement"] = wait_for(advertised, timeout=45)
            read = {"kind": "ble", "action": "read-uuid", "service": SERVICE,
                    "characteristic": CHARACTERISTIC}
            report["input"] = [{"kind": "ble", "action": "connect"}, read]
            for command in report["input"]:
                enqueue(api, path, command)

            def gatt_value():
                return read_receipt(observe(), 0)

            first = wait_for(gatt_value, timeout=20)
            report["gatt_read"] = first
            reads = 1
            if hold_seconds:
                deadline_us = first["time_us"] + hold_seconds * 1_000_000

                def connection_held():
                    return any(who == "observer" and access == first["access_address"]
                               and timestamp >= deadline_us
                               for who, _, timestamp, access, _ in read_frames(observe()))

                wait_for(connection_held, timeout=160)
                enqueue(api, path, read)
                report["input"].append(read)

                def later_gatt_value():
                    return read_receipt(observe(), deadline_us)

                last = wait_for(later_gatt_value, timeout=20)
                assert last["access_address"] == first["access_address"]
                report.update(gatt_read_after_hold=last, held_us=last["time_us"] - first["time_us"])
                reads += 1
            log = serial()
            markers = ("connection established; status=0", "Characteristic read; conn_handle=")
            assert log.count(markers[0]) == 1 and "disconnect; reason=" not in log, "P4 NimBLE link dropped"
            assert log.count(markers[1]) == reads, "P4 NimBLE characteristic read callback count differs"
            report.update(status="PASS", serial_markers=list(markers))
    finally:
        try:
            (out / "serial.txt").write_text(serial())
            (out / "air.json").write_text(json.dumps(observe(), indent=2) + "\n")
            report["hosted_hci"] = hosted_hci()
        finally:
            try:
                bundle = api.request(path + "/evidence?include=manifest,serial,logs,qom,telemetry")
                (out / "session.zip").write_bytes(bundle)
                report["evidence_zip_sha256"] = digest(bundle)
            finally:
                stopped = api.json(path + "?purge=0", "DELETE")
                report["cleanup"] = {"state": stopped["state"], "flash_retained": stopped["flash_retained"],
                                     "lease_active": stopped["worker"]["lease_active"]}
                (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
                assert report["cleanup"] == {"state": "stopped", "flash_retained": False, "lease_active": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Base URL of the isolated Device Service")
    parser.add_argument("--token-file", type=Path, required=True)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stock", action="store_true", help="Check Bluetooth initialization in original 98TAB5")
    parser.add_argument("--hold-seconds", type=int, default=0, help="Guest seconds between two GATT reads")
    args = parser.parse_args()
    if not 0 <= args.hold_seconds <= 60 or (args.stock and args.hold_seconds):
        parser.error("--hold-seconds must be between 0 and 60 and requires the NimBLE probe")
    args.out.mkdir(parents=True)
    run(Api(args.url, args.token_file.read_text().strip()), args.image, args.out,
        stock=args.stock, hold_seconds=args.hold_seconds)


if __name__ == "__main__":
    main()
