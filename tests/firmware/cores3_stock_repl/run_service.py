#!/usr/bin/env python3
"""Replay the unmodified CoreS3 UIFlow2 launcher and its wired USB REPL."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import struct
import sys
import time
from urllib.parse import urlsplit
from zipfile import ZipFile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "platform" / "tools"))
from user_firmware_matrix import HttpError, png_metrics, request_bytes, request_json

FIRMWARE_SHA = "60441fe0dc16ab08865ad3cb4f83bd246a6efae61536103bd915109786bd3833"
TOUCH_PATH = "/machine/board/touch"
QOM_STEPS = [("app-run", 161, 52), ("run-once", 95, 192)]
COMMAND = b'print("CORE_S3_MENU_REPL", 21 * 2)\r'
BURST_COMMAND = b'print("REVIEW_BEGIN"); print("0123456789abcdef"*256); print("REVIEW_END")\r'
BURST_PAYLOAD = "0123456789abcdef" * 256
PASTE_COMMAND = b"\x05a = 20\r\nb = 22\r\nprint('CDC_PASTE', a + b)\r\n\x04"
# RGB rows of the original menu tabs, below the status/RTC and above the content.
MENU_TAB_SHA = {
    "launcher": "d1efe16f1f8a20fa1e447bbf1f14cf239b1c89d79c15534ed8da87ed9956babf",
    "app-run": "54c493890abef74ad5b22e07fecbfc0e1e6083a06167dd67f73c00c283de37dc",
}
PROMPT = ">>> "
RESULT = "CORE_S3_MENU_REPL 42"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def menu_tab_sha(frame):
    """Hash the fixed rows of Device Service's unfiltered 320 × 240 RGB PNG."""
    offset = 8
    compressed = bytearray()
    while offset + 12 <= len(frame):
        length, kind = struct.unpack_from(">I4s", frame, offset)
        if kind == b"IDAT":
            compressed.extend(frame[offset + 8:offset + 8 + length])
        offset += 12 + length
    stride = 320 * 3 + 1
    rows = zlib.decompress(compressed)
    require(len(rows) == 240 * stride and not any(rows[::stride]), "unexpected frame encoder output")
    return sha256(rows[25 * stride:74 * stride]).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", required=True)
    parser.add_argument("--token-file", required=True, type=Path)
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    url = urlsplit(args.service)
    if (url.scheme != "http" or url.hostname != "127.0.0.1" or url.port not in range(19100, 19300)
            or url.username or url.password or url.path not in {"", "/"} or url.query or url.fragment):
        parser.error("provide the loopback URL of the dedicated Device Service")
    base = args.service.rstrip("/") + "/api/v1/"
    headers = {"Authorization": f"Bearer {args.token_file.read_text().strip()}"}

    def call(endpoint, **kwargs):
        return request_json(base + endpoint, headers=headers, **kwargs)

    def get_bytes(endpoint):
        return request_bytes(base + endpoint, headers=headers)[0]

    args.out.mkdir(parents=True, exist_ok=False)
    image = args.image.read_bytes()
    require(sha256(image).hexdigest() == FIRMWARE_SHA, "unexpected original firmware SHA-256")
    artifact = request_json(base + "artifacts", method="POST", body=image, headers=headers | {
        "Content-Type": "application/octet-stream", "X-Artifact-Name": args.image.name,
    })
    require(artifact["sha256"] == FIRMWARE_SHA, "original upload differs")
    firmware = call("firmware/import", method="POST", payload={
        "device_id": "cores3", "artifact_id": artifact["artifact_id"],
    })
    padded = sha256(image.ljust(16 << 20, b"\xff")).hexdigest()
    require(firmware["sha256"] == padded, "import changed firmware bytes beyond erased Flash padding")
    lease = call("sessions", method="POST", payload={
        "device_id": "cores3", "firmware_id": firmware["firmware_id"], "runtime": "esp32sim", "network": None,
    })
    route = "sessions/" + lease["session_id"]
    report = {"pass": False, "firmware_sha256": FIRMWARE_SHA, "padded_flash_sha256": padded,
              "session_id": lease["session_id"], "qom_steps": [], "frames": {}}

    def touch_count():
        return call(route + f"/qom?path={TOUCH_PATH}&property=report_reads")["value"]

    def cdc(action, **payload):
        result = call(route + "/input", method="POST", payload={"kind": "usb-cdc", "action": action, **payload})
        require(result["session_id"] == lease["session_id"] and result["accepted"], "wrong or unaccepted CDC receipt")
        return result["controller"]

    def exchange(source, offset):
        transcript = ""
        for data in (source, b"", b"", b""):
            transfer = cdc("transfer", tx_hex=data.hex(), read_ms=500)
            require(transfer["tx_bytes"] == len(data), "USB bulk OUT transfer count differs")
            received = call(route + f"/serial?channel=usb-cdc&offset={offset}")
            require(received["offset"] == offset and received["bytes"] == transfer["rx_bytes"],
                    "CDC transfer receipt and retained serial cursor differ")
            offset = received["next_offset"]
            transcript += received["data"]
            if transcript.endswith(PROMPT):
                return transcript, offset
        raise RuntimeError("CDC exchange did not return to the prompt")

    def capture(name, frame):
        metrics = png_metrics(frame)
        require((metrics["width"], metrics["height"]) == (320, 240), "unexpected CoreS3 panel geometry")
        require(metrics["unique_colors"] >= 32, f"{name} is not a rendered launcher frame")
        tab_sha = menu_tab_sha(frame)
        require(tab_sha == MENU_TAB_SHA[name], f"{name} tab strip differs from the stock framebuffer")
        report["frames"][name] = {**metrics, "sha256": sha256(frame).hexdigest(), "tab_sha256": tab_sha}
        (args.out / f"{name}.png").write_bytes(frame)

    menu_repl = False
    zip_verified = False
    try:
        call(route + "/wait", method="POST", payload={"timeout_seconds": 60, "ready": {"frame_nonblank": True}})
        running = call(route)
        report["runtime"] = running["runtime_identity"]
        require(running["firmware_sha256"] == padded, "wrong running image")
        require(running["runtime"] == "esp32sim" and running["runtime_identity"]["board"] == "m5stack-cores3",
                "wrong runtime board")
        console = call(route + "/serial?channel=usb-serial-jtag")["data"]
        require("ESP-ROM:esp32s3" in console, "S3 ROM banner missing")
        report["usb_cdc"] = cdc("open")
        require((report["usb_cdc"]["vid"], report["usb_cdc"]["pid"]) == (0x303A, 0x811A), "wrong USB descriptor")
        cdc("transfer", read_ms=500)
        baseline = call(route + "/serial?channel=usb-cdc")
        report["prompt_before_menu_action"] = PROMPT in baseline["data"]
        require(not report["prompt_before_menu_action"], "guest already at a REPL before selecting the menu action")
        deadline = time.monotonic() + 20
        while True:
            frame = get_bytes(route + "/frame.png?max_age_ms=0")
            if menu_tab_sha(frame) == MENU_TAB_SHA["launcher"]:
                capture("launcher", frame)
                break
            require(time.monotonic() < deadline, "launcher did not draw")
            time.sleep(0.25)
        for name, x, y in QOM_STEPS:
            before = touch_count()
            response = call(route + "/input", method="POST", payload={
                "kind": "touch", "x": x, "y": y, "action": "click",
                "settle_seconds": 0 if name == "run-once" else 1,
            })
            if name == "run-once":
                cdc("transfer", read_ms=500)
            after = touch_count()
            report["qom_steps"].append({"step": name, "input": response["input"],
                                        "report_reads_before": before, "report_reads_after": after})
            require(response["accepted"] and after > before, f"{name} did not reach the FT5x06 report path")
            if name == "app-run":
                capture(name, get_bytes(route + "/frame.png?max_age_ms=0"))
        prompt_path = route + f"/serial?channel=usb-cdc&offset={baseline['next_offset']}"
        prompt = call(prompt_path)
        for _ in range(3):
            if PROMPT in prompt["data"]:
                break
            cdc("transfer", read_ms=500)
            prompt = call(prompt_path)
        report["menu_serial"] = prompt["data"]
        require(PROMPT in prompt["data"], "RUN (ONCE) did not release the USB REPL prompt")
        report["transfer"] = cdc("transfer", tx_hex=COMMAND.hex(), read_ms=500)
        response = call(route + f"/serial?channel=usb-cdc&offset={prompt['next_offset']}")
        report["command_serial"] = response["data"]
        lines = response["data"].splitlines()
        require(RESULT in lines and lines[-1] == PROMPT, "USB CDC command did not execute and return to the prompt")
        require(report["transfer"]["tx_bytes"] == len(COMMAND), "USB bulk OUT transfer count differs")
        burst, offset = exchange(BURST_COMMAND, response["next_offset"])
        require(burst.splitlines()[-4:] == ["REVIEW_BEGIN", BURST_PAYLOAD, "REVIEW_END", PROMPT],
                "USB CDC lost or changed bytes in the 4 KiB REPL response")
        report["burst"] = {"bytes": len(BURST_PAYLOAD), "sha256": sha256(BURST_PAYLOAD.encode()).hexdigest()}
        paste, _ = exchange(PASTE_COMMAND, offset)
        require("CDC_PASTE 42" in paste.splitlines(), "USB CDC multi-line paste did not execute")
        report["paste"] = "CDC_PASTE 42"
        report["reset_count"] = call(route)["reset_count"]
        require(report["reset_count"] == running["reset_count"], "guest reset while entering REPL")
        cdc("close")
        try:
            cdc("transfer", read_ms=25)
        except HttpError as error:
            report["closed_transfer_status"] = error.status
            require(error.status == 409, "unexpected error after disconnecting virtual USB")
        else:
            raise RuntimeError("USB CDC transfer accepted while unplugged")
        call(route + "/qom-snapshot", method="POST", payload={"path": TOUCH_PATH, "depth": 0})
        menu_repl = True
    finally:
        try:
            bundle = get_bytes(route + "/evidence?include=manifest,serial,frames,qom")
            (args.out / "session.zip").write_bytes(bundle)
            with ZipFile(BytesIO(bundle)) as archive:
                files = json.loads(archive.read("manifest.json"))["files"]
                report["zip"] = {"sha256": sha256(bundle).hexdigest(), "members": len(archive.namelist())}
                require(set(archive.namelist()) == set(files) | {"manifest.json"}, "ZIP members differ from manifest")
                for name, metadata in files.items():
                    data = archive.read(name)
                    require(len(data) == metadata["size"] and sha256(data).hexdigest() == metadata["sha256"],
                            f"ZIP member differs from manifest: {name}")
                if menu_repl:
                    lines = archive.read("usb-cdc.log").decode().splitlines()
                    require(all(line in lines for line in (RESULT, BURST_PAYLOAD, report["paste"])),
                            "CDC transcript missing from evidence ZIP")
                    require({"frames/current.png", "qom/snapshot.json"} <= files.keys(), "frame or QOM missing from ZIP")
                zip_verified = True
        finally:
            try:
                stopped = call(route + "?purge=0", method="DELETE")
                cleanup = {"state": stopped["state"], "lease_active": stopped["worker"]["lease_active"],
                           "flash_retained": stopped["flash_retained"]}
                report["cleanup"] = cleanup
                require(cleanup == {"state": "stopped", "lease_active": False, "flash_retained": False},
                        "owned session did not clean up")
                if menu_repl and zip_verified:
                    retained = call(route + "/serial?channel=usb-cdc")
                    require(RESULT in retained["data"].splitlines(), "stopped history lost the USB CDC stream")
                    report["pass"] = True
            finally:
                (args.out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    print(RESULT)


if __name__ == "__main__":
    main()
