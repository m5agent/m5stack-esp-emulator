#!/usr/bin/env python3
"""Verify M5TabOS 0.9.2 stock Camera preview on the virtual Tab5 touchscreen."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import statistics
import sys
import time
from zipfile import ZipFile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "platform/tools"))
from user_firmware_matrix import HttpError, request_bytes, request_json

STOCK_SHA = "f880f4cfa22242ce5e9dcce486666c4fd458b751ad94d071151dbb32c432b99b"
TITLE = (26, 108, 502, 156)
CAMERA_ICON = (230, 844, 306, 925)
STEPS = (
    (TITLE, "c7f1bbe6c65b57bbf04f84ce92e42708f64b2dd2d68bffbbd73b0fbc76480358", 530, 1140),
    (TITLE, "8ada71541c1ad0e610f060eddfa15e5da03af6aa34a7a79c19a7724104cf926c", 530, 1140),
    (TITLE, "7f19532c25281e9f984ae3dacd83ecff09937a8bba7d8ebb10e85300c7e369e4", 360, 580),
    (None, None, 530, 1140),
    (TITLE, "6e31bfd3159ce6a0914f2fe8c58456512a3b190e6092d7dd3d91868558c72217", 530, 1140),
    (CAMERA_ICON, "da2c3d27c7830fe4c85c2b6a6c6ed6e26186a1262120f95aedf9b16277b78626", 270, 880),
)
# Rotating the landscape sensor 270° then mirroring x transposes the tile positions.
TILES = ((36, 156, 92, 220), (208, 60, 168, 108))
PREVIEW = (90, 220, 630, 1020)
SAMPLES = [(x, y) for y in (350, 900) for x in (180, 540)]
I2C_START = re.compile(r"^\[i2c\] start addr (0x[0-9a-f]+) read=(true|false)$")
I2C_WRITE = re.compile(r"^\[i2c\] +write (0x[0-9a-f]+)$")


def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def stream_writes(lines):
    transfers = []
    writes = None
    for line in lines:
        if match := I2C_START.fullmatch(line):
            writes = [] if match.groups() == ("0x36", "false") else None
            if writes is not None:
                transfers.append(writes)
        elif writes is not None and (match := I2C_WRITE.fullmatch(line)):
            writes.append(int(match[1], 16))
    return [tx[2] for tx in transfers if len(tx) == 3 and tx[:2] == [1, 0]]


def brightness(image):
    return [statistics.median(image.crop((x-8, y-8, x+8, y+8)).convert("L").tobytes())
            for x, y in SAMPLES]


def match_preview(image, tiles):
    values = brightness(image)
    expected = [tiles[i] for i in (0, 2, 1, 3)]
    ordered = sorted(range(4), key=expected.__getitem__)
    return values if (max(values) - min(values) > 45 and
                      all(values[b] - values[a] >= 12 for a, b in zip(ordered, ordered[1:]))) else None


def run(args, variant):
    base = args.service.rstrip("/") + "/api/v1/"
    headers = {"Authorization": "Bearer " + args.token_file.read_text().strip()}

    def call(endpoint, **kwargs):
        return request_json(base + endpoint, headers=headers, **kwargs)

    def upload(name, data):
        reply = request_json(base + "artifacts", method="POST", body=data, headers=headers | {
            "Content-Type": "application/octet-stream", "X-Artifact-Name": name,
        })
        require(reply["sha256"] == sha256(data).hexdigest(), "upload identity differs")
        return reply["artifact_id"]

    out = args.out / f"pattern-{variant}"
    out.mkdir(parents=True)
    firmware = args.firmware.read_bytes()
    require(sha256(firmware).hexdigest() == STOCK_SHA, "expected the original M5TabOS 0.9.2 P4v1 BIN")
    image = b"P6\n2 2\n255\n" + b"".join(bytes([v]) * 3 for v in TILES[variant])
    fw = call("firmware/import", method="POST", payload={
        "device_id": "tab5", "artifact_id": upload("M5TabOS-0.9.2-p4v1.bin", firmware),
    })
    padded = sha256(firmware.ljust(16 << 20, b"\xff")).hexdigest()
    require(fw["sha256"] == padded, "imported image bytes differ")
    session = call("sessions", method="POST", payload={
        "device_id": "tab5", "runtime": "esp32sim", "runtime_variant": "auto",
        "firmware_id": fw["firmware_id"], "camera_image_artifact_id": upload("tab5-pattern.ppm", image),
        "network": None, "ttl_seconds": 240,
    })
    route = f"sessions/{session['session_id']}"
    report = {"result": "FAIL", "stock_sha256": STOCK_SHA, "padded_flash_sha256": padded,
              "input_sha256": sha256(image).hexdigest(), "input_tiles": TILES[variant], "touches": []}
    index = 0
    start = last_touch = time.monotonic()
    frame = None
    matches = []
    preview_verified = False
    evidence_checked = False
    try:
        while time.monotonic() - start < 115:
            status = call(route)
            require(status["state"] not in {"failed", "stopped"}, f"session state {status['state']}")
            try:
                frame, _ = request_bytes(base + route + "/frame.png?max_age_ms=0", headers=headers, timeout=12)
            except HttpError:
                time.sleep(0.5)
                continue
            pixels = Image.open(BytesIO(frame)).convert("RGB")
            if pixels.size != (720, 1280):
                time.sleep(0.5)
                continue
            if index < len(STEPS):
                box, expected, x, y = STEPS[index]
                due = (time.monotonic() - last_touch > 3 if box is None
                       else sha256(pixels.crop(box).tobytes()).hexdigest() == expected)
                if due:
                    response = call(route + "/input", method="POST",
                                    payload={"kind": "touch", "action": "click", "x": x, "y": y})
                    require(response["accepted"], "guest did not accept the touch")
                    report["touches"].append([x, y])
                    index += 1
                    last_touch = time.monotonic()
            else:
                values = match_preview(pixels, TILES[variant])
                if values:
                    receipt = {"preview_luma": values, "frame_png_sha256": sha256(frame).hexdigest(),
                               "crop_rgb_sha256": sha256(pixels.crop(PREVIEW).tobytes()).hexdigest()}
                    if not matches or time.monotonic() - last_touch > 8:
                        matches.append(receipt)
                        (out / f"preview-{len(matches)}.png").write_bytes(frame)
                    if len(matches) >= 2:
                        break
                if time.monotonic() - last_touch > 32:
                    break
            time.sleep(0.6)
        report["runtime"] = status["runtime_identity"]
        report["reset_count"] = status["reset_count"]
        report["frames"] = matches
        if frame is not None:
            (out / "last.png").write_bytes(frame)
        require(status["reset_count"] == 0 and status["firmware_sha256"] == padded and
                status["runtime_identity"]["commit"] == args.runtime_commit and
                status["runtime_identity"]["board"] == "m5stack-tab5-auto", "unexpected runtime or firmware")
        require(index == len(STEPS) and len(matches) >= 2, "Camera did not show the rotated input tiles")
        preview_verified = True
    finally:
        try:
            full = call(route + "/serial?channel=console")["data"]
            (out / "console.log").write_text(full)
            report["serial"] = [line for line in full.splitlines() if any(marker in line for marker in (
                "abrindo 'Camera'", "Detected Camera sensor PID", "capturando:", "camera no ar",
                "preview ", "quadros/s", "PPA falhou", "INTERFACE PRESA"))]
            data, _ = request_bytes(base + route + "/evidence?include=manifest,frames,logs,serial", headers=headers)
            (out / "evidence.zip").write_bytes(data)
            report["evidence_zip_sha256"] = sha256(data).hexdigest()
            with ZipFile(BytesIO(data)) as bundle:
                for name, md in json.loads(bundle.read("manifest.json"))["files"].items():
                    member = bundle.read(name)
                    require(len(member) == md["size"] and sha256(member).hexdigest() == md["sha256"],
                            f"invalid evidence member {name}")
                trace = bundle.read("qemu.stderr").decode(errors="replace").splitlines()
            report["stream_writes"] = stream_writes(trace)
            dma = [line for line in trace if line.startswith("[csi]") and "dw-gdma=complete" in line]
            report["dma_frames"] = len(dma)
            report["dma_first_last"] = dma[:1] + dma[-1:]
            require(1 in report["stream_writes"] and len(dma) >= 3, "stream-on or repeated DW-GDMA missing")
            require(any("camera no ar" in line for line in report["serial"]), "stock app did not report readiness")
            evidence_checked = True
        finally:
            stopped = call(route + "?purge=0", method="DELETE")
            cleanup = {"state": stopped["state"], "lease_active": stopped["worker"]["lease_active"],
                       "flash_retained": stopped["flash_retained"]}
            report["cleanup"] = cleanup
            cleaned = cleanup == {"state": "stopped", "lease_active": False, "flash_retained": False}
            if preview_verified and evidence_checked and cleaned:
                report["result"] = "PASS"
            (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
            require(cleaned, "owned session did not clean up")
    print(f"stock pattern {variant}: {report['result']}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", required=True)
    parser.add_argument("--token-file", required=True, type=Path)
    parser.add_argument("--runtime-commit", required=True)
    parser.add_argument("--firmware", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"http://127\.0\.0\.1:19[12]\d\d/?", args.service):
        parser.error("use the loopback URL of your dedicated Device Service")
    for variant in range(len(TILES)):
        run(args, variant)


if __name__ == "__main__":
    main()
