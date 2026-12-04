"""Run the pinned Core P4X archive cases through Device Service."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--case", action="append")
    args = parser.parse_args()
    base = args.base.rstrip("/") + "/api/v1"
    token = os.environ.get("M5_SERVICE_API_TOKEN")

    def request(path, payload=None, *, binary=False, headers=None):
        headers = dict(headers or {})
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if isinstance(payload, dict):
            headers["Content-Type"] = "application/json"
            payload = json.dumps(payload).encode()
        try:
            with urlopen(Request(base + path, data=payload, headers=headers), timeout=90) as response:
                data = response.read()
                return data if binary else json.loads(data)
        except HTTPError as error:
            raise RuntimeError(f"{path}: HTTP {error.code} {error.read().decode()[:800]}") from None

    for row in json.loads(Path(__file__).with_name("cases.json").read_text()):
        case = row["case"]
        if args.case and case not in args.case:
            continue
        out = args.out / case
        out.mkdir(parents=True, exist_ok=True)
        firmware_path = args.archive / row["path"]
        data = firmware_path.read_bytes()
        if hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise ValueError(f"{case}: archive SHA-256 differs")
        artifact = request("/artifacts", data, headers={
            "Content-Type": "application/octet-stream", "X-Artifact-Name": firmware_path.name})
        firmware = request("/firmware", {"device_id": "corep4x", "kind": "merged",
                                         "artifact_id": artifact["artifact_id"]})
        session = request("/sessions", {"device_id": "corep4x", "firmware_id": firmware["firmware_id"],
                                        "runtime": "esp32sim", "ttl_seconds": 180})
        path = f"/sessions/{session['session_id']}"
        inputs = []
        try:
            time.sleep(12 if case == "user-demo" else 4)
            (out / "session.json").write_text(json.dumps(request(path), indent=2))
            (out / "before.png").write_bytes(request(path + "/frame.png", binary=True))
            if case in {"touch", "multi-touch", "user-demo"}:
                if case == "multi-touch":
                    for contact_id, x in enumerate((120, 240, 360)):
                        payload = dict(kind="touch-contact", contact_id=contact_id, x=x, y=220, action="down")
                        inputs.append(request(path + "/input", payload))
                else:
                    payload = (dict(kind="drag", x1=390, y1=245, x2=90, y2=245)
                               if case == "user-demo" else dict(kind="touch", action="tap", x=240, y=240))
                    inputs.append(request(path + "/input", payload))
                time.sleep(3 if case == "user-demo" else 1)
                (out / "after.png").write_bytes(request(path + "/frame.png", binary=True))
                if case == "touch":
                    inputs.append(request(path + "/input", dict(kind="drag", x1=180, y1=245, x2=275, y2=245)))
                    time.sleep(2)
                    (out / "drag.png").write_bytes(request(path + "/frame.png", binary=True))
                elif case == "multi-touch":
                    for contact_id, x in enumerate((120, 240, 360)):
                        payload = dict(kind="touch-contact", contact_id=contact_id, x=x, y=220, action="up")
                        inputs.append(request(path + "/input", payload))
                (out / "inputs.json").write_text(json.dumps(inputs, indent=2))
        finally:
            try:
                (out / "serial.json").write_text(json.dumps(request(path + "/serial?offset=0&limit=65536"), indent=2))
                (out / "session.zip").write_bytes(request(path + "/evidence?include=manifest,serial,frames,logs,qom", binary=True))
            finally:
                request(path + "/stop?purge=0", {})
        print(f"{case}: evidence collected in {out}", flush=True)


if __name__ == "__main__":
    main()
