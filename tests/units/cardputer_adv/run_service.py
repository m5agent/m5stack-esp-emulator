#!/usr/bin/env python3
"""Replay Cardputer-ADV PORT.CUSTOM cases through an owned Device Service."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
from urllib.parse import urlsplit
from zipfile import ZipFile

from PIL import Image


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUNNER = ROOT / "tests/uiflow2_interface_matrix/run.py"
PROBE = ROOT / "tests/uiflow2/cardputer_adv_units/main.py"
STOCK_SHA256 = "4aec480e7253d11447dec99df56e60e1d79133cf7fc5ca3424357a67e738a0e7"
START = re.compile(r"\[i2c\] start addr (0x[0-9a-f]+) read=(true|false)")
BYTE = re.compile(r"\[i2c\]\s+(?:read|write)\s+(0x[0-9a-f]+)")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def transactions(log):
    current = None
    for line in log.splitlines():
        if match := START.fullmatch(line):
            if current is not None:
                yield current
            current = (int(match[1], 16), match[2] == "true", bytearray())
        elif current is not None and (match := BYTE.fullmatch(line)):
            current[2].append(int(match[1], 16))
    if current is not None:
        yield current


def expected_transactions(name, value):
    if name == "joystick2":
        x, y, pressed = value
        return [(0x63, False, b"\x50"), (0x63, True, struct.pack("<hh", x, y)),
                (0x63, True, bytes((not pressed,))), (0x63, False, bytes.fromhex("30563412")),
                (0x63, True, bytes.fromhex("563412"))]
    if name == "env-iii":
        return [(0x44, False, bytes.fromhex("2c10")), (0x70, False, b"\xd1"), (0x70, True, b"\x5c")]
    if name == "tof4m":
        return [(0x29, False, bytes.fromhex("008740")), (0x29, False, bytes.fromhex("0096")),
                (0x29, True, struct.pack(">H", value)), (0x29, False, bytes.fromhex("00012a")),
                (0x2a, True, bytes.fromhex("eacc10"))]
    if name == "cardkb":
        return [(0x5f, True, bytes((value,))), (0x5f, False, b"\xf1"), (0x5f, True, b"\x01")]
    return []


def observe(directory, name, config, addresses, expected_runtime):
    serial = (directory / "serial.json").read_bytes()
    markers = [
        line for line in json.loads(serial)["data"].splitlines()
        if line.startswith(("ADV_UNIT_BUS ", "ADV_UNIT_RESULT ", "ADV_UNIT_NACK "))
    ]
    assert any(line.startswith(f"ADV_UNIT_RESULT {name} ") for line in markers), markers
    evidence_path = directory / "evidence.zip"
    with ZipFile(evidence_path) as archive:
        log = archive.read("qemu.stderr")
    assert b"Guru Meditation Error" not in serial and b"[emu] chip reset" not in log, "guest panic or reset"
    bus = list(transactions(log.decode(errors="replace")))
    excerpts = []
    nack_addresses = config["nack"] + ([0x29] if name == "tof4m" else [])
    for address in nack_addresses:
        assert any(f"ADV_UNIT_NACK {address:#04x} " in line for line in markers), markers
        assert (address, False, bytearray()) in bus, (name, address, "missing controller address probe")
    for address in addresses:
        writes = [data.hex() for target, read, data in bus if target == address and not read and data]
        reads = [data.hex() for target, read, data in bus if target == address and read and data]
        assert writes and reads, (name, address, writes[:5], reads[:5])
        excerpts.append({"address": f"{address:#04x}", "write": list(dict.fromkeys(writes))[:16],
                         "read": list(dict.fromkeys(reads))[:16]})
    verified = []
    for address, read, data in expected_transactions(name, config["expected"]):
        assert (address, read, data) in bus, (name, address, read, data.hex())
        verified.append({"address": f"{address:#04x}", "read": read, "bytes": data.hex()})
    frame = directory / "frame.png"
    with Image.open(frame) as image:
        pixels = image.convert("RGB")
        assert pixels.size == (240, 135), pixels.size
        background = pixels.getpixel((0, 0))
        assert all(abs(channel - expected) <= 8 for channel, expected in zip(background, (0x17, 0x32, 0x4a)))
        assert any(min(color) >= 235 for _, color in pixels.getcolors(240 * 135)), "missing white text"
        pixel_sha256 = sha256(pixels.tobytes())
    terminal = json.loads((directory / "terminal.json").read_text())
    assert terminal["state"] == "stopped", terminal["state"]
    assert terminal["flash_retained"] is False, "mutable Flash was retained"
    identity = terminal["runtime_identity"]
    assert identity["commit"] == expected_runtime and identity["board"] == "m5stack-cardputer-adv", identity
    stock_flash = json.loads((directory / "firmware.json").read_text())["sha256"]
    firmware = terminal["firmware_provenance"]["metadata"]
    assert firmware["base_sha256"] == stock_flash
    assert firmware["base_provenance"]["artifact_source_sha256"] == STOCK_SHA256
    receipt = json.loads((directory / "program.json").read_text())
    program = receipt["program"]
    source = "MATRIX_CONFIG = " + repr(config) + "\n" + PROBE.read_text()
    source_sha256 = sha256(json.dumps({"main.py": source}, ensure_ascii=False, separators=(",", ":")).encode())
    assert receipt["session_id"] == terminal["session_id"]
    assert program["source_sha256"] == source_sha256 and program["firmware_sha256"] == terminal["firmware_sha256"]
    assert program["execution_mode"] == "same-guest-uart-repl"
    attachments = terminal["units"]
    if addresses:
        attachment, = attachments
        assert attachment["unit_id"] == name and attachment["port_id"] == "custom", attachment
        assert attachment["pins"] == {"yellow": 2, "white": 1}, attachment
    else:
        assert not attachments, attachments
    result = {
        "device": "cardputer-adv", "unit": name, "verdict": "PASS",
        "session_id_sha256": sha256(terminal["session_id"].encode()),
        "stock_flash_sha256": stock_flash, "bootstrapped_flash_sha256": terminal["firmware_sha256"],
        "program_source_sha256": source_sha256,
        "runtime_commit": identity["commit"], "runtime_binary_sha256": identity["binary_sha256"],
        "rom_sha256": identity["rom_sha256"], "service_patch_sha256": identity["service_patch_sha256"],
        "markers": markers, "transactions": excerpts, "matched_transactions": verified,
        "nack_address_phase": [f"{address:#04x}" for address in nack_addresses],
        "serial_sha256": sha256(serial), "controller_log_sha256": sha256(log),
        "frame_sha256": sha256(frame.read_bytes()), "frame_rgb_sha256": pixel_sha256,
        "zip_sha256": sha256(evidence_path.read_bytes()), "terminal_state": terminal["state"],
        "flash_retained": terminal["flash_retained"], "guest_reset": False,
    }
    write_json(directory / "observed.json", result)
    return result


def main():
    cases = json.loads((HERE / "cases.json").read_text())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--token-file", type=Path, required=True)
    parser.add_argument("--firmware", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--case", action="append", choices=[*cases, "detached"])
    args = parser.parse_args()
    origin = urlsplit(args.url)
    if origin.scheme != "http" or origin.hostname != "127.0.0.1" or not 19100 <= (origin.port or 0) <= 19299:
        parser.error("use a dedicated loopback Device Service on port 19100–19299")
    if sha256(args.firmware.read_bytes()) != STOCK_SHA256:
        parser.error("firmware must match the official Cardputer-ADV UIFlow2 v2.5.5 archive")
    expected_runtime = json.loads((ROOT / "scripts/esp32sim-runtime.lock.json").read_text())["commit"]

    args.out.mkdir(parents=True, exist_ok=False)
    all_addresses = sorted({address for case in cases.values() for address in case["addresses"]})
    selected = args.case or [*cases, "detached"]
    failures = []
    for name in selected:
        case = cases.get(name, {"addresses": [], "wrong_addresses": all_addresses, "profiles": [{}]})
        results = []
        for index, profile in enumerate(case["profiles"], start=1):
            directory = args.out / f"{name}-{index}"
            assembly = []
            if profile:
                assembly.append({
                    "id": "external", "unit_id": name, "port_id": "custom", "initial": profile["initial"],
                })
            config = {"unit": name, "nack": case["wrong_addresses"], "expected": profile.get("expected")}
            assembly_path = directory.with_suffix(".assembly.json")
            config_path = directory.with_suffix(".config.json")
            write_json(assembly_path, assembly)
            write_json(config_path, config)
            cmd = [
                sys.executable, str(RUNNER), "--url", args.url, "--token-file", str(args.token_file),
                "--device", "cardputer-adv", "--runtime", "esp32sim", "--firmware", str(args.firmware),
                "--probe", str(PROBE), "--probe-config", str(config_path), "--assembly", str(assembly_path),
                "--out", str(directory), "--settle", "1", "--probe-timeout", "25",
            ]
            try:
                subprocess.run(cmd, check=True)
                result = observe(directory, name, config, case["addresses"], expected_runtime)
            except (subprocess.CalledProcessError, AssertionError, OSError, KeyError) as error:
                failures.append(directory.name)
                print(f"FAIL {directory.name} {error}", file=sys.stderr, flush=True)
            else:
                results.append(result)
                print(f"PASS {directory.name} {result['markers']}", flush=True)
        if len(results) == 2:
            if results[0]["frame_rgb_sha256"] == results[1]["frame_rgb_sha256"]:
                failures.append(name)
                print(f"FAIL {name} fixture profiles rendered identical pixel buffers", file=sys.stderr, flush=True)
    if failures:
        raise SystemExit("Failed cases: " + ", ".join(failures))


if __name__ == "__main__":
    main()
