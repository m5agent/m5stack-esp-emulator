import hashlib
import json
import pathlib
import argparse
import os
import time
import urllib.request
import urllib.error

parser = argparse.ArgumentParser(description="Run the official Chain Captain UserDemo over Device Service.")
parser.add_argument("--base", required=True)
parser.add_argument("--firmware", type=pathlib.Path, required=True)
parser.add_argument("--out", type=pathlib.Path, required=True)
args = parser.parse_args()
token = os.environ.get("M5_SERVICE_API_TOKEN", "")
base = args.base.rstrip("/") + "/api/v1"

def request(path, payload=None, *, binary=False, headers=None):
    headers = dict(headers or {})
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if isinstance(payload, dict):
        headers["Content-Type"] = "application/json"
        payload = json.dumps(payload).encode()
    req = urllib.request.Request(base + path, data=payload, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            data = response.read()
            return data if binary else json.loads(data)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"{path}: HTTP {exc.code} {exc.read().decode()[:1200]}") from None

binary = args.firmware
expected_sha = "fe8404adc64c12638eeec92be6fd545ec456a257bd784509b6c269ee6edc67b0"
if hashlib.sha256(binary.read_bytes()).hexdigest() != expected_sha:
    raise SystemExit("Expected the exact official UserDemo V0.2 merged firmware.")
artifact = request("/artifacts", binary.read_bytes(), headers={
    "Content-Type": "application/octet-stream", "X-Artifact-Name": binary.name})
firmware = request("/firmware", {"device_id": "chain-captain", "kind": "merged",
                                  "artifact_id": artifact["artifact_id"]})
session = request("/sessions", {"device_id": "chain-captain", "firmware_id": firmware["firmware_id"],
                                  "runtime": "esp32sim", "ttl_seconds": 180})
sid = session["session_id"]
print("session", sid, flush=True)
path = f"/sessions/{sid}"
out = args.out / sid
try:
    out.mkdir(parents=True)
    for n in range(6):
        time.sleep(3)
        serial = request(path + "/serial?offset=0&limit=65536")
        (out / "serial.json").write_text(json.dumps(serial, indent=2))
        try:
            frame = request(path + "/frame.png?max_age_ms=0", binary=True)
        except RuntimeError as e:
            print(e, flush=True)
            continue
        (out / f"frame-{n}.png").write_bytes(frame)
        print(n, hashlib.sha256(frame).hexdigest(), flush=True)
    request(path + "/input", {"kind": "button", "control": "a", "action": "tap"})
    time.sleep(5)
    request(path + "/input", {"kind": "button", "control": "c", "action": "tap"})
    time.sleep(0.8)
    request(path + "/input", {"kind": "button", "control": "a", "action": "tap"})
    time.sleep(2)
    (out / "chain-before.png").write_bytes(request(path + "/frame.png?max_age_ms=0", binary=True))
    (out / "chain-before.json").write_text(json.dumps(request(path + "/device-state"), indent=2))
    request(path + "/input", {"kind": "chain-input", "accessory": "encoder",
                                "count": 192, "delta": 192, "button": 0})
    time.sleep(2)
    (out / "injected.png").write_bytes(request(path + "/frame.png?max_age_ms=0", binary=True))
    after = request(path + "/device-state")
    (out / "chain-after.json").write_text(json.dumps(after, indent=2))
    chain = after["components"]["chain"]["properties"]
    if chain["type-reads"] < 5 or chain["encoder-reads"] == 0:
        raise RuntimeError("Guest did not enumerate five nodes and poll the encoder.")
    if (out / "chain-before.png").read_bytes() == (out / "injected.png").read_bytes():
        raise RuntimeError("Encoder input did not change the detail frame.")
    print("Inspect chain-before.png and injected.png for Encoder Value 0 and 192.")
finally:
    try:
        (out / "session.zip").write_bytes(request(path + "/evidence?include=manifest,serial,frames,logs,qom", binary=True))
    finally:
        request(path + "/stop?purge=0", {})
