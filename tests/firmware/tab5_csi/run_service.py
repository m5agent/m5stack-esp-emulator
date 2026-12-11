#!/usr/bin/env python3
"""Verify SCCB enumeration and three guest DMA buffers for each Tab5 pattern."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlsplit
from zipfile import ZipFile

from pattern import fixture

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "platform" / "tools"))
from user_firmware_matrix import request_bytes, request_json

FRAME = re.compile(r"^TAB5_CSI_FRAME (\d+) bytes=(\d+) crc32=([0-9a-f]{8}) sha256=([0-9a-f]{64})$")
SHA_PREFIX = "TAB5_CSI_SHA_PSRAM bytes="
SHA_LENGTHS = (0, 1, 63, 64, 65, 4097)
SHA_IRQ_PREFIX = "TAB5_CSI_SHA_IRQ bytes="
SHA_IRQ_LENGTHS = (55, 56, 64, 119, 120)
BLOCK_TS_ZERO = "TAB5_CSI_BLOCK_TS tt_fc=4 original=115199 programmed=0"


def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def capture(base, headers, image, expected, out, runtime_commit, *, sha_lengths=False,
            zero_block_ts=False, sha_irq=False):
    def call(endpoint, **kwargs):
        return request_json(base + endpoint, headers=headers, **kwargs)

    def upload(data, name):
        receipt = request_json(base + "artifacts", method="POST", body=data, headers=headers | {
            "Content-Type": "application/octet-stream", "X-Artifact-Name": name,
        })
        require(receipt["sha256"] == sha256(data).hexdigest(), f"{name} upload SHA differs")
        return receipt["artifact_id"]

    out.mkdir(parents=True, exist_ok=False)
    firmware = call("firmware/import", method="POST", payload={
        "device_id": "tab5", "artifact_id": upload(image, "tab5-csi.bin"),
    })
    raw_sha = sha256(image).hexdigest()
    padded = sha256(image.ljust(16 << 20, b"\xff")).hexdigest()
    require(firmware["sha256"] == padded, "import changed bytes beyond erased Flash padding")
    ppm, oracle = expected
    cam = upload(ppm, "tab5-csi-pattern.ppm")
    require(cam == oracle["image_sha256"], "camera image identity differs")
    lease = call("sessions", method="POST", payload={
        "runtime": "esp32sim", "runtime_variant": "auto", "device_id": "tab5",
        "firmware_id": firmware["firmware_id"], "camera_image_artifact_id": cam, "network": None,
    })
    route = f"sessions/{lease['session_id']}"
    report = {"pass": False, "firmware_sha256": raw_sha, "padded_flash_sha256": padded, "oracle": oracle}
    present = ""
    matched = []
    try:
        deadline = time.monotonic() + 110
        while time.monotonic() < deadline:
            status = call(route)
            require(status["state"] != "failed", status.get("error", "guest failed"))
            present = call(route + "/serial?channel=console")["data"]
            if "TAB5_CSI_DONE" in present:
                break
            time.sleep(0.5)
        report["runtime"] = status["runtime_identity"]
        report["reset_count"] = status["reset_count"]
        require(status["firmware_sha256"] == padded, "wrong running firmware")
        require(status["runtime_identity"]["commit"] == runtime_commit and
                status["runtime_identity"]["board"] == "m5stack-tab5-auto", "wrong runtime or board")
        require(status["reset_count"] == 0, "guest reset during capture")
        lines = present.splitlines()
        require({"TAB5_CSI_SCCB_RESET_NACK", "TAB5_CSI_SCCB_ID=0xeb52", "TAB5_CSI_DONE"} <= set(lines),
                "reset NACK, chip identity or completion marker missing")
        matched = [line for line in lines if FRAME.fullmatch(line)]
        expected_rows = [(str(i), str(oracle["size"]), oracle["crc32"], oracle["frame_sha256"])
                         for i in range(1, 4)]
        require([FRAME.fullmatch(line).groups() for line in matched] == expected_rows, "DMA SHA/CRC mismatch")
        if zero_block_ts:
            require([line for line in lines if line.startswith("TAB5_CSI_BLOCK_TS ")] == [BLOCK_TS_ZERO],
                    "missing first-frame BLOCK_TS readback")
            matched.append(BLOCK_TS_ZERO)
        if sha_lengths:
            psram = bytes((i * 29 + 7) & 255 for i in range(max(SHA_LENGTHS)))
            expected_sha = [f"{SHA_PREFIX}{n} sha256={sha256(psram[:n]).hexdigest()}" for n in SHA_LENGTHS]
            require([line for line in lines if line.startswith(SHA_PREFIX)] == expected_sha,
                    "Missing or incorrect PSRAM SHA-256 vector")
            matched += expected_sha
        if sha_irq:
            data = bytes((i * 29 + 7) & 255 for i in range(max(SHA_IRQ_LENGTHS)))
            expected_irq = [
                f"{SHA_IRQ_PREFIX}{n} desc={2 if n == 120 else 1} callbacks={i} sha256={sha256(data[:n]).hexdigest()}"
                for i, n in enumerate(SHA_IRQ_LENGTHS, 1)
            ]
            require([line for line in lines if line.startswith(SHA_IRQ_PREFIX)] == expected_irq,
                    "missing or incorrect SHA DMA interrupt receipt")
            matched += expected_irq
        report["guest_lines"] = [line for line in lines if line.startswith("TAB5_CSI_")]
    finally:
        (out / "console.log").write_text(present)
        try:
            raw_zip, _ = request_bytes(base + route + "/evidence?include=manifest,serial,logs",
                                       headers=headers)
            zip_path = out / "session.zip"
            zip_path.write_bytes(raw_zip)
            with ZipFile(zip_path) as archive:
                manifest = json.loads(archive.read("manifest.json"))
                for name, metadata in manifest["files"].items():
                    member = archive.read(name)
                    require(len(member) == metadata["size"] and sha256(member).hexdigest() == metadata["sha256"],
                            f"invalid evidence member {name}")
                if matched:
                    serial = archive.read("uart0.log").decode(errors="replace").splitlines()
                    require(all(line in serial for line in matched), "missing retained UART0 checksums")
                # Evidence ZIP retains the native runner's stderr under the
                # service's historical filename for process stderr.
                stderr = archive.read("qemu.stderr").decode(errors="replace")
                controller = [line for line in stderr.splitlines() if line.startswith("[csi]")]
                report["controller_lines"] = controller
                if matched:
                    completions = [line for line in controller
                                   if f"fifo_bytes={oracle['size']} dw-gdma=complete" in line]
                    require(len(completions) == 3 and not any("FIFO stall" in line for line in controller),
                            "missing CSI debug completions or FIFO stalled")
            report["zip_sha256"] = sha256(raw_zip).hexdigest()
        finally:
            stopped = call(route + "?purge=0", method="DELETE")
            cleanup = {"state": stopped["state"], "lease_active": stopped["worker"]["lease_active"],
                       "flash_retained": stopped["flash_retained"]}
            report["cleanup"] = cleanup
            (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
            require(cleanup == {"state": "stopped", "lease_active": False, "flash_retained": False},
                    "owned session did not clean up")

    report["pass"] = True
    (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    print("\n".join(report["guest_lines"]), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", required=True)
    parser.add_argument("--token-file", required=True, type=Path)
    parser.add_argument("--firmware", required=True, type=Path)
    parser.add_argument("--runtime-commit", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--sha-lengths", action="store_true", help="Require the hardware-SHA firmware's PSRAM vectors")
    parser.add_argument("--zero-block-ts", action="store_true", help="Require the first-frame BLOCK_TS=0 readback")
    parser.add_argument("--sha-irq", action="store_true", help="Require SHA DMA IRQ counts and digest vectors")
    args = parser.parse_args()
    url = urlsplit(args.service)
    if (url.scheme != "http" or url.hostname != "127.0.0.1" or url.port not in range(19100, 19300)
            or url.username or url.password or url.path not in {"", "/"} or url.query or url.fragment):
        parser.error("provide the loopback URL of the dedicated Device Service")
    base = args.service.rstrip("/") + "/api/v1/"
    headers = {"Authorization": f"Bearer {args.token_file.read_text().strip()}"}
    device = request_json(base + "devices/tab5", headers=headers)
    require(device["runtimes"]["esp32sim"]["backend_ready"], "pinned Tab5 runtime is unavailable")
    image = args.firmware.read_bytes()
    for variant in (0, 1):
        capture(base, headers, image, fixture(variant), args.out / f"pattern-{variant}", args.runtime_commit,
                sha_lengths=args.sha_lengths, zero_block_ts=args.zero_block_ts, sha_irq=args.sha_irq)


if __name__ == "__main__":
    main()
