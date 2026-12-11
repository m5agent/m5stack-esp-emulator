#!/usr/bin/env python3
"""Validate Tab5 USB host MSC through an isolated Device Service."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen
from zipfile import ZipFile


def wait_for(observe, description, timeout=90):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = observe()
        if result:
            return result
        time.sleep(0.25)
    raise TimeoutError(description)


WRITE_PROTECT_MARKERS = ("MSC_WRITE_PROTECTED csw=1 residue=512 sense=07/27/00", "MSC_READ_AFTER_WRITE_UNCHANGED")


def run(api, firmware, out, *, write_protect=False):
    # Make the readback distinguishable from esp32sim's built-in example medium.
    image = b"".join(sha256(bytes([i])).digest() for i in range(128))
    disk_sha = sha256(image).hexdigest()
    image_receipt = api("/artifacts", "POST", image)
    assert image_receipt["artifact_id"] == disk_sha
    uploaded = api("/artifacts", "POST", firmware)
    assert uploaded["artifact_id"] == sha256(firmware).hexdigest()
    imported = api("/firmware", "POST", {
        "device_id": "tab5", "kind": "merged", "artifact_id": uploaded["artifact_id"],
    })
    session = api("/sessions", "POST", {
        "device_id": "tab5", "runtime": "esp32sim", "firmware_id": imported["firmware_id"],
        "usb_msc_image_artifact_id": disk_sha, "ready_marker": "MSC_PROBE_READY",
        "ready_timeout_seconds": 90, "ttl_seconds": 300,
    })
    path = "/sessions/" + session["session_id"]

    def running():
        state = api(path)
        if state["state"] in {"failed", "stopped"}:
            raise RuntimeError(state.get("error") or state["state"])
        return state if state["state"] == "running" else None

    def serial():
        return api(path + "/serial")["data"]

    evidence = None
    try:
        state = wait_for(running, "USB host probe failed to reach readiness")
        identity = state["runtime_identity"]
        assert state["usb_msc_image_artifact_id"] == disk_sha
        assert state["firmware_sha256"] == imported["sha256"]
        assert "MSC_ENUMERATED" not in serial()
        attach = {"kind": "usb-msc", "action": "attach"}
        receipt = api(path + "/input", "POST", attach)
        assert receipt["accepted"] and receipt["input"]["args"] == ["fs"]
        sector = wait_for(lambda: re.search(r"MSC_SECTOR_4 ([0-9a-f]{1024})", serial()),
                          "Guest did not return a complete sector")
        assert bytes.fromhex(sector[1]) == image[2048:2560]
        if write_protect:
            def write_completed():
                log = serial()
                assert "MSC_WRITE_PROTECT_FAILED" not in log, "Guest write protection or sector re-read failed"
                return all(marker in log for marker in WRITE_PROTECT_MARKERS)

            wait_for(write_completed, "Guest did not confirm WRITE(10) failure and unchanged sector")
        detach = {"kind": "usb-msc", "action": "detach"}
        receipt = api(path + "/input", "POST", detach)
        assert receipt["accepted"] and receipt["input"]["op"] == "usb-unplug"
        wait_for(lambda: "MSC_REMOVED" in serial(), "Guest did not report USB removal")
    finally:
        try:
            evidence = api(path + "/evidence?include=manifest,serial,logs", raw=True)
            (out / "session.zip").write_bytes(evidence)
        finally:
            stopped = api(path + "?purge=0", "DELETE")

    assert stopped["state"] == "stopped" and stopped["flash_retained"] is False
    assert stopped["worker"]["lease_active"] is False
    with ZipFile(io.BytesIO(evidence)) as bundle:
        log = bundle.read("serial.log").decode(errors="replace")
        controller = bundle.read("qemu.stderr").decode(errors="replace")
    markers = ("MSC_PROBE_READY", "MSC_ENUMERATED", "MSC_READ_SECTOR_4_OK", "MSC_REMOVED")
    if write_protect:
        markers = (*markers[:-1], *WRITE_PROTECT_MARKERS, markers[-1])
    assert all(marker in log for marker in markers)
    transfers = ("ep=2 out 31/31", "ep=1 in 512/512", "ep=1 in 13/512")
    if write_protect:
        transfers += ("ep=2 out 512/512", "ep=1 in 18/512")
    assert all(transfer in controller for transfer in transfers)
    return {
        "status": "PASS", "device": "tab5", "validation": "virtual-device validation",
        "runtime_commit": identity["commit"], "runtime_binary_sha256": identity["binary_sha256"],
        "runtime_rom_sha256": identity["rom_sha256"], "board": identity["board"],
        "firmware_artifact_sha256": uploaded["artifact_id"], "firmware_sha256": state["firmware_sha256"],
        "image_sha256": disk_sha, "image_bytes": len(image),
        "sector_4_sha256": sha256(bytes.fromhex(sector[1])).hexdigest(),
        "input": [attach, detach], "serial_markers": list(markers),
        "controller_transfers": [next(line for line in controller.splitlines()
                                      if transfer in line) for transfer in transfers],
        "evidence_zip_sha256": sha256(evidence).hexdigest(),
        "cleanup": {"stopped": True, "flash_retained": False, "lease_active": False},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Base URL of the isolated Device Service")
    parser.add_argument("--token-file", type=Path, required=True)
    parser.add_argument("--firmware", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--write-protect", action="store_true", help="Require failed WRITE(10), sense and unchanged readback")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    token = args.token_file.read_text().strip()

    def api(path, method="GET", body=None, *, raw=False):
        headers = {"Authorization": "Bearer " + token}
        if isinstance(body, bytes):
            headers["Content-Type"] = "application/octet-stream"
        elif body is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(body).encode()
        request = Request(args.url.rstrip("/") + "/api/v1" + path, method=method,
                          headers=headers, data=body)
        with urlopen(request, timeout=60) as response:
            data = response.read()
        return data if raw else json.loads(data)

    summary = run(api, args.firmware.read_bytes(), args.out, write_protect=args.write_protect)
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
