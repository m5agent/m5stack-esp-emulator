#!/usr/bin/env python3
"""Check the original NanoC6 light against a Zigbee coordinator on esp32sim."""

import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen
from zipfile import ZipFile


LIGHT_SHA256 = "a736daf26ca51983bf6a9bd30dd79c3148631291edf50acea1b8f29600183504"
BOARD = "m5stack-nanoc6"
BLUE = [0, 0, 100]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def marker(serial, pattern, after=-1):
    for line in serial.splitlines():
        if match := re.search(pattern, line):
            seconds = float(line.split(maxsplit=1)[0])
            if seconds > after:
                return seconds, match
    raise ValueError(f"Missing guest marker {pattern!r} after {after:.6f}s")


def transmission_summary(frames):
    return dict(sorted(Counter(f"node{row['node']}-ch{row['ch']}" for row in frames).items()))


def check_lifecycle(coordinator, light, rows):
    marker(coordinator, r"COORD_IEEE_MATCH=1")
    before_reply, _ = marker(coordinator, r"IEEE_RESPONSE stage=before status=0")
    before, before_eui = marker(coordinator, r"LIGHT_IEEE=([0-9a-f]{16})", before_reply - 0.000001)
    if before < before_reply:
        raise ValueError("IEEE output precedes its ZDO success status")
    join, _ = marker(light, r"Joined network successfully")
    first_on, _ = marker(light, r"Light sets to On", max(before, join))
    first_off, _ = marker(light, r"Light sets to Off", first_on)
    second_on, _ = marker(light, r"Light sets to On", first_off)
    request, _ = marker(coordinator, r"LEAVE_REQUEST rejoin=1", second_on)
    response, _ = marker(coordinator, r"LEAVE_RESPONSE status=0", request)
    leave, _ = marker(light, r"ZDO Leave \(0x3\), status: ESP_OK", request)
    reboot, _ = marker(light, r"Device rebooted", max(response, leave))
    announcement, _ = marker(coordinator, r"New device commissioned or rejoined", leave)
    after_reply, _ = marker(coordinator, r"IEEE_RESPONSE stage=after status=0", max(reboot, announcement))
    after, after_eui = marker(coordinator, r"LIGHT_IEEE=([0-9a-f]{16})", after_reply - 0.000001)
    if after < after_reply or before_eui[1] != after_eui[1] or int(after_eui[1], 16) == 0:
        raise ValueError("Light IEEE response changed across leave or was invalid")
    last_off, _ = marker(light, r"Light sets to Off", after)
    if re.search(r"assert failed|abort\(\) was called|watchdog got triggered", light):
        raise ValueError("Light logged an assertion, abort or watchdog")

    leds = [row for row in rows if row["node"] == 1 and row["type"] == "leds"]
    states = [row["rgb"][0] for row in leds]
    if states != [[0, 0, 0], BLUE, [0, 0, 0], BLUE, [0, 0, 0]]:
        raise ValueError(f"Unexpected light LED order: {states}")
    for log_time, row in zip((first_on, first_off, second_on, last_off), leds[1:], strict=True):
        if abs(log_time - row["t"] / 1e9) > 0.1:
            raise ValueError("LED transition did not follow the stock image's application marker")
    frames = [row for row in rows if row["type"] == "tx"]
    if {row["node"] for row in frames if row["ch"] == 15} != {0, 1}:
        raise ValueError("No bidirectional controller traffic on Zigbee channel 15")

    return bytes.fromhex(before_eui[1]), {
        "guest_seconds": {
            "join": join, "on": first_on, "off": first_off, "on_again": second_on,
            "leave_request": request, "leave_response": response, "leave": leave,
            "stack_reboot": reboot, "device_announcement": announcement,
            "ieee_before": before, "ieee_after": after, "off_after": last_off,
        },
        "coordinator_efuse_stack_and_mac_readback_match": True,
        "light_ieee_before_and_after_match": True,
        "light_led_rgb": states,
        "tx_counts": transmission_summary(frames),
    }


def frame_summary(row, frame):
    return {
        "node": row["node"], "guest_seconds": round(row["t"] / 1e9, 6), "channel": row["ch"],
        "mac_fcf": f"0x{int.from_bytes(frame[:2], 'little'):04x}",
        "sequence": frame[2], "bytes_without_fcs": len(frame),
    }


def ack_for(frames, tx, payload):
    return next(
        (frame_summary(row, frame) for row, frame in frames if row["ch"] == tx["ch"]
         and row["node"] != tx["node"] and 0 < row["t"] - tx["t"] < 10_000_000
         and len(frame) == 3 and frame[0] & 7 == 2 and frame[2] == payload[2]),
        None,
    )


def check_direct(directory):
    inputs = json.loads((directory / "inputs.json").read_text())
    if inputs["firmware_sha256"][1] != LIGHT_SHA256 or inputs["board"] != BOARD:
        raise ValueError("Direct trace was not captured on the exact light BIN and NanoC6 profile")
    rows = [json.loads(line) for line in (directory / "radio.ndjson").read_text().splitlines()]
    light = (directory / "node1.log").read_text()
    frames = [(row, bytes.fromhex(row["frame"])) for row in rows if row["type"] == "tx"]
    if inputs["isolated"]:
        if (re.search(r"Joined network successfully|Light sets to |ZDO Leave \(0x3\)", light)
                or any(row["type"] == "leds" and row["node"] == 1 and row["rgb"][0] == BLUE for row in rows)
                or not any(row["node"] == 1 and frame[:2] == b"\x03\x08" for row, frame in frames)):
            raise ValueError("Isolated light must scan without joining or responding")
        return {**inputs, "status": "PASS", "control": "scan without joining, On/Off or leave"}

    coordinator = (directory / "node0.log").read_text()
    ieee, result = check_lifecycle(coordinator, light, rows)
    wire_ieee = ieee[::-1]
    # Legacy MAC command with an uncompressed PAN, short destination and
    # extended source. The separate source PAN precedes the eight address bytes.
    associates = [(row, frame) for row, frame in frames if row["node"] == 1 and row["ch"] == 15
                  and frame[:2] == b"\x23\xc8" and frame[17:18] == b"\x01"]
    if not associates or associates[0][1][9:17] != wire_ieee:
        raise ValueError("Light association request source differs from its ZDO IEEE response")
    association_reply = next(
        (frame_summary(row, frame) for row, frame in frames if row["node"] == 0 and row["ch"] == 15
         and row["t"] > associates[0][0]["t"] and frame[:2] == b"\x63\xcc"
         and frame[5:13] == wire_ieee and frame[21:22] == b"\x02"),
        None,
    )
    if not association_reply:
        raise ValueError("Coordinator did not address an association response to the light")
    diagnostics = (directory / "node1.stderr").read_text()
    mac = re.search(r"\[cooja\] node 2 \(rom\), mac ((?:[0-9a-f]{2}:){5}[0-9a-f]{2}),", diagnostics)
    if not mac:
        raise ValueError("Missing ROM-booted node eFuse seed receipt")
    seed = bytes.fromhex(mac[1].replace(":", ""))
    if ieee != seed[:3] + b"\xff\xfe" + seed[3:]:
        raise ValueError("Light IEEE response differs from the expected C6 eFuse MAC/MAC_EXT")
    register_writes = [(int(word), int(value, 16)) for word, value in re.findall(
        r"W EXTEND_ADDR([01])\[0\] = ([0-9a-f]{8})", diagnostics
    )]
    expected = [(index, int.from_bytes(wire_ieee[index * 4:index * 4 + 4], "little"))
                for index in range(2)]
    matching_writes = sum(register_writes[index:index + 2] == expected
                          for index in range(len(register_writes) - 1))
    if matching_writes < 2:
        raise ValueError("Expected the original light to program its EUI-64 at startup and after leave")

    times = result["guest_seconds"]
    leave_frames = [(row, frame) for row, frame in frames
                    if row["node"] == 0 and row["ch"] == 15 and frame[:2] == b"\x61\x88"
                    and abs(row["t"] / 1e9 - times["leave_request"]) < 0.003]
    if len(leave_frames) != 1 or not (leave_ack := ack_for(frames, *leave_frames[0])):
        raise ValueError("No acknowledged coordinator TX at the management leave request")
    # Zigbee NWK Frame Control is clear even when the payload is secured. Find
    # command frames both ways immediately before the original light reports reboot.
    rejoin = [(row, frame) for row, frame in frames if row["ch"] == 15 and
              times["stack_reboot"] - 0.08 < row["t"] / 1e9 < times["stack_reboot"] and
              frame[:2] == b"\x61\x88" and len(frame) > 11 and frame[9] & 3 == 1 and frame[10] & 2]
    if [row["node"] for row, _ in rejoin] != [1, 0] or any(wire_ieee not in frame for _, frame in rejoin):
        raise ValueError("Missing bidirectional NWK command exchange after leave")
    rejoin_acks = [ack_for(frames, row, frame) for row, frame in rejoin]
    if any(ack is None for ack in rejoin_acks):
        raise ValueError("Missing peer MAC ACK for a post-leave NWK command")
    result.update({
        "light_ieee_matches_efuse_association_and_registers": True,
        "light_eui64_register_write_pairs": matching_writes,
        "association_request": frame_summary(*associates[0]),
        "association_response": association_reply,
        "leave_request_and_mac_ack": [frame_summary(*leave_frames[0]), leave_ack],
        "post_leave_secured_nwk_commands": [frame_summary(row, frame) for row, frame in rejoin],
        "post_leave_mac_acks": rejoin_acks,
        "rom_boots": light.count("ESP-ROM:esp32c6"),
        "wifi_mac_accesses": re.findall(r"^\[wifi\] (?:rd|wr) \+0x[0-9a-f]+", diagnostics, re.MULTILINE),
        "raw_radio_sha256": sha((directory / "radio.ndjson").read_bytes()),
    })
    return {**inputs, "status": "PASS", **result}


def run_service(args):
    token = args.token_file.read_text().strip()

    def request(path, data=None, method=None, binary=False):
        headers = {"Authorization": f"Bearer {token}"}
        if isinstance(data, bytes):
            headers.update({"Content-Type": "application/octet-stream", "X-Artifact-Name": "nanoc6.bin"})
        elif data is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(data).encode()
        url = args.base.rstrip("/") + "/api/v1" + path
        with urlopen(Request(url, data=data, method=method, headers=headers), timeout=40) as response:
            body = response.read()
        return body if binary else json.loads(body)

    images = [args.coordinator.read_bytes(), args.light.read_bytes()]
    hashes = [sha(image) for image in images]
    if hashes[1] != LIGHT_SHA256:
        raise ValueError("Unexpected original light image SHA-256")
    firmware_ids = []
    for image in images:
        artifact = request("/artifacts", image)
        firmware = request("/firmware", {
            "device_id": "nanoc6", "kind": "merged", "artifact_id": artifact["artifact_id"],
        })
        firmware_ids.append(firmware["firmware_id"])

    args.out.mkdir(parents=True)
    pair = request("/radio-pairs", {"mode": "nanoc6-zigbee", "firmware_ids": firmware_ids, "ttl_seconds": 150})
    path = f"/radio-pairs/{pair['pair_id']}"
    try:
        deadline = time.monotonic() + 100
        while time.monotonic() < deadline:
            pair = request(path)
            if any(member["state"] == "failed" for member in pair["sessions"]):
                break
            logs = [request(f"/sessions/{sid}/serial?offset=0&limit=65536")["data"]
                    for sid in pair["session_ids"]]
            try:
                after, _ = marker(logs[0], r"IEEE_RESPONSE stage=after status=0")
                marker(logs[1], r"Light sets to Off", after)
            except ValueError:
                time.sleep(0.5)
                continue
            # Allow the deferred WS2812 observation to enter the pair trace.
            time.sleep(0.25)
            break
        bundle = request(path + "/evidence", binary=True)
        (args.out / "pair.zip").write_bytes(bundle)
        roms = set()
        for member, digest in zip(pair["sessions"], hashes, strict=True):
            identity = member["runtime_identity"]
            if (member["artifact_sha256"] != digest or member["state"] != "running"
                    or identity["board"] != BOARD or identity["commit"] != args.runtime_commit
                    or identity["binary_sha256"] != args.runtime_sha256):
                raise ValueError("Pair member failed or does not match the declared artifact and runtime")
            roms.add(identity["rom_sha256"])
        if len(roms) != 1:
            raise ValueError("Pair members report different C6 ROM identities")
        with ZipFile(io.BytesIO(bundle)) as archive:
            rows = [json.loads(line) for line in archive.read("radio.ndjson").splitlines()]
            member_logs = []
            for index in (1, 2):
                with ZipFile(io.BytesIO(archive.read(f"member-{index}.zip"))) as member:
                    member_logs.append(member.read("serial.log").decode(errors="replace"))
        _, result = check_lifecycle(*member_logs, rows)
    finally:
        request(path, method="DELETE")
        stopped = request(path)["sessions"]
        if any(row["state"] != "stopped" or row["flash_retained"] for row in stopped):
            raise ValueError("Both pair members must stop and release their mutable Flash")
    return {
        "status": "PASS", "board": BOARD, "firmware_sha256": hashes,
        "commit": args.runtime_commit, "binary_sha256": args.runtime_sha256,
        "rom_sha256": roms.pop(),
        "pair_zip_sha256": sha(bundle), "evidence_before_stop": True, "leases_stopped_flash_released": True,
        **result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    direct = modes.add_parser("check-direct")
    direct.add_argument("directory", type=Path)
    service = modes.add_parser("run-service")
    service.add_argument("--base", required=True)
    service.add_argument("--runtime-commit", required=True)
    service.add_argument("--runtime-sha256", required=True)
    for flag in ("token-file", "coordinator", "light", "out"):
        service.add_argument("--" + flag, type=Path, required=True)
    args = parser.parse_args()
    result = check_direct(args.directory) if args.mode == "check-direct" else run_service(args)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
