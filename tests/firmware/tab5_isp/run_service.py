#!/usr/bin/env python3
"""Run the Tab5 V4L2 CSI+ISP fixture on an owned Device Service."""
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

from pattern import COLORS, fixture

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "platform/tools"))
from user_firmware_matrix import request_bytes, request_json

FRAME = re.compile(r"^TAB5_ISP_FRAME (\d+) bytes=(\d+) crc32=([0-9a-f]{8}) sha256=([0-9a-f]{64})$")
STATS = re.compile(r"^TAB5_ISP_STATS flags=17 ae=(\d+) awb=(\d+),(\d+),(\d+),(\d+) af=(\d+),(\d+) hist=([\d,]+)$")


def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def run(base, headers, firmware, out, runtime_commit, variant, baseline):
    def call(endpoint, **kwargs):
        return request_json(base + endpoint, headers=headers, **kwargs)

    def upload(name, data):
        reply = request_json(base + "artifacts", method="POST", body=data, headers=headers | {
            "Content-Type": "application/octet-stream", "X-Artifact-Name": name,
        })
        require(reply["sha256"] == sha256(data).hexdigest(), f"{name} upload SHA differs")
        return reply["artifact_id"]

    out.mkdir(parents=True, exist_ok=False)
    ppm, oracle = fixture(variant)
    cam = upload("tab5-isp.ppm", ppm)
    fw = call("firmware/import", method="POST", payload={
        "device_id": "tab5", "artifact_id": upload("tab5-isp.bin", firmware),
    })
    padded_sha = sha256(firmware.ljust(16 << 20, b"\xff")).hexdigest()
    require(padded_sha == fw["sha256"], "firmware import changed the flash bytes")
    session = call("sessions", method="POST", payload={
        "device_id": "tab5", "runtime": "esp32sim", "runtime_variant": "auto",
        "firmware_id": fw["firmware_id"], "camera_image_artifact_id": cam, "network": None,
    })
    route = f"sessions/{session['session_id']}"
    report = {"result": "FAIL", "firmware_sha256": sha256(firmware).hexdigest(),
              "padded_flash_sha256": padded_sha, "oracle": oracle}
    serial = ""
    verdict = "FAIL"
    evidence_checked = False
    try:
        deadline = time.monotonic() + (35 if baseline else 100)
        while time.monotonic() < deadline:
            status = call(route)
            serial = call(route + "/serial?channel=console")["data"]
            if status["state"] == "failed" or status.get("reset_count", 0) > 0 or "TAB5_ISP_DONE" in serial:
                break
            time.sleep(0.5)
        report["runtime"] = status["runtime_identity"]
        report["reset_count"] = status["reset_count"]
        require(status["firmware_sha256"] == padded_sha, "wrong running firmware")
        require(status["runtime_identity"]["commit"] == runtime_commit and
                status["runtime_identity"]["board"] == "m5stack-tab5-auto", "wrong runtime or board")
        require(status["reset_count"] == 0, "guest reset during capture")
        lines = serial.splitlines()
        if baseline:
            calls = [line for line in lines if line.startswith("TAB5_ISP ")]
            require(calls and calls[-1] == "TAB5_ISP begin esp_isp_gamma_configure",
                    "first unfinished driver call differs from esp_isp_gamma_configure")
            verdict = "EXPECTED STALL"
        else:
            require("TAB5_ISP_DONE" in lines, "fixture did not exit after three frames")
            rows = [match.groups() for line in lines if (match := FRAME.fullmatch(line))]
            expected = [(str(i), str(oracle["size"]), oracle["crc32"], oracle["frame_sha256"])
                        for i in range(1, 4)]
            require(rows == expected, "CSI-DMA RGB565 bytes differ from the oracle")
            stats = [match.groups() for line in lines if (match := STATS.fullmatch(line))]
            require(len(stats) == 2, "expected two V4L2 metadata buffers with AE, AWB, AF and histogram")
            for ae, *values in stats:
                actual = {"ae": int(ae), "awb": list(map(int, values[:4])),
                          "af": list(map(int, values[4:6])), "hist": list(map(int, values[6].split(",")))}
                require(actual == oracle["stats"], f"V4L2 statistics differ from tile oracle: {actual}")
            verdict = "PASS"
    finally:
        (out / "console.log").write_text(serial)
        report["guest_lines"] = [line for line in serial.splitlines() if line.startswith("TAB5_ISP")]
        try:
            data, _ = request_bytes(base + route + "/evidence?include=manifest,logs,serial", headers=headers)
            (out / "session.zip").write_bytes(data)
            with ZipFile(BytesIO(data)) as bundle:
                for name, metadata in json.loads(bundle.read("manifest.json"))["files"].items():
                    member = bundle.read(name)
                    require(len(member) == metadata["size"] and sha256(member).hexdigest() == metadata["sha256"],
                            f"invalid evidence member {name}")
                controller = (bundle.read("qemu.stderr").decode(errors="replace").splitlines()
                              if "qemu.stderr" in bundle.namelist() else [])
                report["controller_lines"] = [line for line in controller
                                              if line.startswith(("[isp]", "[csi]"))][:32]
                if baseline:
                    require(not any("dw-gdma=complete" in line for line in controller),
                            "baseline delivered data despite the gamma stall")
                if verdict == "PASS":
                    require(sum(f"fifo_bytes={oracle['size']} dw-gdma=complete" in line
                                for line in controller) >= 3, "CSI DMA completions missing")
                report["evidence_zip_sha256"] = sha256(data).hexdigest()
                evidence_checked = True
        finally:
            stopped = call(route + "?purge=0", method="DELETE")
            report["cleanup"] = {key: stopped[key] for key in ("state", "flash_retained")}
            report["cleanup"]["lease_active"] = stopped["worker"]["lease_active"]
            cleaned = report["cleanup"] == {"state": "stopped", "flash_retained": False, "lease_active": False}
            if evidence_checked and cleaned:
                report["result"] = verdict
            (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
            require(cleaned, "owned session failed to clean up")
    print(f"pattern {variant}: {report['result']}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", required=True)
    parser.add_argument("--token-file", required=True, type=Path)
    parser.add_argument("--firmware", required=True, type=Path)
    parser.add_argument("--runtime-commit", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    url = urlsplit(args.service)
    if (url.scheme != "http" or url.hostname != "127.0.0.1" or url.port not in range(19100, 19300)
            or url.username or url.password or url.path not in {"", "/"} or url.query or url.fragment):
        parser.error("use the loopback URL of your dedicated Device Service")
    base = args.service.rstrip("/") + "/api/v1/"
    headers = {"Authorization": f"Bearer {args.token_file.read_text().strip()}"}
    firmware = args.firmware.read_bytes()
    for variant in range(1 if args.baseline else len(COLORS)):
        run(base, headers, firmware, args.out / f"pattern-{variant}", args.runtime_commit, variant, args.baseline)


if __name__ == "__main__":
    main()
