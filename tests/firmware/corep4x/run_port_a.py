"""Verify Joystick2 transactions on Core P4X through an isolated Device Service."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import time
from urllib.request import Request, urlopen
from zipfile import ZipFile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--firmware", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    token = os.environ["M5_SERVICE_API_TOKEN"]
    base = args.base.rstrip("/") + "/api/v1"
    args.out.mkdir(parents=True, exist_ok=True)

    def request(path, payload=None, *, artifact_name=None, binary=False):
        headers = {"Authorization": f"Bearer {token}"}
        if artifact_name:
            headers.update({"Content-Type": "application/octet-stream", "X-Artifact-Name": artifact_name})
        elif payload is not None:
            headers["Content-Type"] = "application/json"
            payload = json.dumps(payload).encode()
        with urlopen(Request(base + path, data=payload, headers=headers), timeout=90) as response:
            data = response.read()
        return data if binary else json.loads(data)

    inventory = request("/units?device_id=corep4x")
    port, = inventory["hosts"][0]["ports"]
    assert (port["id"], port["pins"]) == ("port-a", {"yellow": 18, "white": 16}), port
    assert [row["id"] for row in inventory["units"] if row["host_admission"]["admitted"]] == ["joystick2"]

    image = args.firmware.read_bytes()
    artifact = request("/artifacts", image, artifact_name=args.firmware.name)
    firmware = request("/firmware", {"device_id": "corep4x", "kind": "merged",
                                     "artifact_id": artifact["artifact_id"]})
    fixture = {
        "id": "joystick",
        "unit_id": "joystick2",
        "port_id": "port-a",
        "initial": {"x-position": 1234, "y-position": -2345, "button-pressed": True},
    }
    for label, units, expected in [
        ("detached", [], "COREP4X_PORT_A_NO_ACK status=2"),
        ("attached", [fixture], "COREP4X_PORT_A_JOYSTICK2 x=1234 y=-2345 button=0"),
    ]:
        session = request("/sessions", {"device_id": "corep4x", "runtime": "esp32sim",
                                        "firmware_id": firmware["firmware_id"],
                                        "units": units, "ttl_seconds": 180})
        path = f"/sessions/{session['session_id']}"
        try:
            deadline = time.monotonic() + 35
            while True:
                serial = request(path + "/serial?offset=0&limit=65536")
                output = serial["data"]
                if "COREP4X_PORT_A_" in output or time.monotonic() >= deadline:
                    break
                time.sleep(0.5)
            snapshot = request(path)
            (args.out / f"{label}-snapshot.json").write_text(json.dumps(snapshot, indent=2))
            (args.out / f"{label}-serial.json").write_text(json.dumps(serial, indent=2))
            evidence = request(path + "/evidence?include=manifest,serial,logs,qom,telemetry", binary=True)
            (args.out / f"{label}.zip").write_bytes(evidence)
            with ZipFile(io.BytesIO(evidence)) as archive:
                assert "runtime/controller-report.json" in archive.namelist(), archive.namelist()
            assert expected in output, output[-2000:]
        finally:
            request(path + "/stop?purge=0", {})
            stopped = request(path)
            assert stopped["state"] == "stopped", stopped["state"]
        print(f"{label}: {expected}; guest stopped; ZIP SHA-256 {hashlib.sha256(evidence).hexdigest()}")
    print(f"Firmware SHA-256 {hashlib.sha256(image).hexdigest()}")


if __name__ == "__main__":
    main()
