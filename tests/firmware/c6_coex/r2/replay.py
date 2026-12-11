#!/usr/bin/env python3
"""Run and summarize the fixed-load regression on the native NanoC6."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import statistics
import struct
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "platform/tools"))
from pcap_summary import summarize_pcap

VALUE_HANDLE = 0x1F
CCCD_HANDLE = 0x20
MODES = ("dual", "shifted", "aligned", "wifi-only", "ble-only", "separated", "timer")
WINDOW_US = 3_000_000
WINDOW_S = WINDOW_US / 1_000_000
UDP_COUNT = 600
ATT_COUNT = 20
UDP_RTT_LIMIT_US = 1000
COEX_UDP_MODES = {"dual", "shifted", "aligned", "separated"}
# Upper bounds observed in the original fixed-load replays, in guest µs.
COEX_RTT_MEDIAN_US = 10255
COEX_RTT_P95_US = 51217
FRAME = re.compile(r"\[ble-(central|observer)\] rx channel=\d+ us=(\d+) aa=9a328370 pdu=([0-9a-f]+)")
MAC = re.compile(r"\[wifi\] (TX|RX) .*?us=(\d+) bytes=(\d+)")
MMIO = re.compile(r"\[c6-coex\] us=(\d+) (rd|wr) addr=0x([a-f0-9]+) value=0x([a-f0-9]+) pc=0x([a-f0-9]+)")
FN = re.compile(r"\[fn\] i=(\d+) t=(\d+\.\d+)s c0 (\w+)\(([^)]*)\) ret=(0x[a-f0-9]+)")


def actions(mode):
    if mode == "wifi-only":
        return ["1.40 press button 430"]
    if mode == "timer":
        return ["1.40 press button 430", "11.30 press button 350"]
    script = []
    if mode == "ble-only":
        script.append("0.80 press button 440")
    if mode in {"shifted", "aligned"}:
        script.append("3.32 press button 400")
    start = 8 if mode == "separated" else 4
    connect = {"aligned": 3.45, "separated": 7.3}.get(mode, 2.9)
    script.extend((f"{connect:.3f} ble connect", f"{start - 0.18:.3f} ble subscribe {CCCD_HANDLE:#04x}"))
    for index in range(ATT_COUNT):
        when = start + 0.15 * index
        script.append(f"{when:.3f} ble read {VALUE_HANDLE:#04x}")
    script.append(f"{start + 3:.3f} ble disconnect")
    return script


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def dns_packets(path):
    """Read Ethernet/IPv4 UDP packets of this fixture from native microsecond pcap."""
    with path.open("rb") as file:
        header = file.read(24)
        if len(header) != 24 or header[:4] != b"\xd4\xc3\xb2\xa1" or header[20:24] != b"\x01\x00\x00\x00":
            raise ValueError("expected native, little-endian Ethernet pcap with µs timestamps")
        while record := file.read(16):
            seconds, us, captured, length = struct.unpack("<4I", record)
            packet = file.read(captured)
            if captured != length or len(packet) != length:
                raise ValueError("truncated native pcap")
            if len(packet) < 54 or packet[12:14] != b"\x08\x00" or packet[23] != 17:
                continue
            ip = packet[14:]
            ihl = (ip[0] & 15) * 4
            if ip[0] >> 4 != 4 or not 20 <= ihl <= len(ip) - 8:
                continue
            sport, dport, size, _ = struct.unpack_from("!4H", ip, ihl)
            if not 20 <= size <= len(ip) - ihl:
                continue
            dns = ip[ihl + 8:ihl + size]
            if len(dns) < 12 or dns[12:23] != b"\x04coex\x04test\x00":
                continue
            sequence = int.from_bytes(dns[:2], "big") - 0xA610
            response = bool(dns[2] & 0x80)
            if 0 <= sequence < UDP_COUNT and (sport if response else dport) == 53:
                yield seconds * 1_000_000 + us, sequence, response, len(dns)


def latency(samples):
    if not samples:
        return None
    ordered = sorted(samples)
    return {"min": ordered[0], "median": statistics.median(ordered),
            "p95": ordered[(len(ordered) * 95 + 99) // 100 - 1], "max": ordered[-1]}


def summarize_udp(path):
    tx, rx = {}, {}
    duplicates = 0
    for at, sequence, response, length in dns_packets(path):
        seen = rx if response else tx
        duplicates += sequence in seen
        seen.setdefault(sequence, (at, length))
    complete = {sequence for sequence in tx.keys() & rx.keys() if tx[sequence][0] <= rx[sequence][0]}
    return {
        "tx": len(tx), "replies": len(complete), "duplicate_packets": duplicates,
        "missing_tx_sequences": sorted(set(range(UDP_COUNT)) - tx.keys()),
        "tx_payload_Bps": sum(size for _, size in tx.values()) / WINDOW_S,
        "rx_payload_Bps": sum(rx[sequence][1] for sequence in complete) / WINDOW_S,
        "rtt_us": latency([rx[sequence][0] - tx[sequence][0] for sequence in complete]),
        "first_tx_us": min((t for t, _ in tx.values()), default=None),
        "last_tx_us": max((t for t, _ in tx.values()), default=None),
        "pcap_epoch": "guest microseconds",
    }, {at for at, _ in tx.values()}


def replay_status(checks, expected_failures):
    failures = {name for name, passed in checks.items() if not passed}
    if failures - expected_failures.keys():
        return "FAIL"
    return "EXPECTED-FAIL" if failures else "PASS"


def analyze(directory, mode):
    trace = (directory / "guest.trace").read_text()
    serial = (directory / "uart0.log").read_text()
    ble = mode not in {"wifi-only", "timer"}
    wifi = mode != "ble-only"
    start = (8 if mode == "separated" else 4) * 1_000_000
    end = start + WINDOW_US
    pcap = directory / "wifi.pcap"
    udp, tx_at = summarize_udp(pcap) if pcap.exists() else (None, set())
    capture = summarize_pcap(pcap, include_dns_names=False, include_dhcp_ack=True) if udp else None
    dhcp_sequences = [row["message_sequence"] for row in capture["dhcp"]["transactions"]] if capture else []
    observed = []
    read_requests, read_rtts, notify_sequences = [], [], set()
    last_request = None
    read_retries = 0
    all_notifications = set()
    att_errors = 0
    for source, at, pdu in FRAME.findall(trace):
        at = int(at)
        pdu = bytes.fromhex(pdu)
        payload = pdu[6:] if pdu[0] & 3 == 2 and pdu[4:6] == b"\x04\x00" else b""
        notification = source == "observer" and payload[:1] == b"\x1b" and len(payload) == 7
        if notification:
            all_notifications.add(int.from_bytes(payload[3:7], "big"))
        if not start <= at < end:
            continue
        observed.append((at, at + (len(pdu) + 8) * 8))
        if source == "central" and payload == bytes((0x0a, VALUE_HANDLE, 0)):
            if last_request is None:
                last_request = at
                read_requests.append(at)
            else:
                read_retries += 1
        elif source == "observer" and payload == b"\x0b\x00" and last_request is not None:
            read_rtts.append(at - last_request)
            last_request = None
        elif notification:
            notify_sequences.add(int.from_bytes(payload[3:7], "big"))
        elif source == "observer" and payload[:1] == b"\x01":
            att_errors += 1

    # BLE's event spans are modeled 1M PDU occupancy. The Wi-Fi trace has
    # points at descriptor handling, not the duration of a Wi-Fi transmission.
    points = [(kind, int(at)) for kind, at, _ in MAC.findall(trace)]
    dma_tx_at = {at for kind, at in points if kind == "TX"}
    coincident = [(kind, at) for kind, at in points if any(lo <= at < hi for lo, hi in observed)]
    spans = sorted(observed)
    occupied = last_end = 0
    for lo, hi in spans:
        hi = min(hi, end)
        occupied += max(0, hi - max(lo, last_end))
        last_end = max(last_end, hi)
    registered = re.search(r"R2 mode wifi=(\d) ble=(\d)", serial)
    udp_done = re.search(r"R2 UDP done sent=(\d+) received=(\d+) phase_us=(\d+)", serial)
    notify_done = re.search(r"R2 notify sent=(\d+) rejected=(\d+)", serial)
    interval = [int(i) for i in re.findall(r"conn_itvl=(\d+)", serial)]
    regs = [(int(t), op, int(addr, 16), int(val, 16), int(pc, 16))
            for t, op, addr, val, pc in MMIO.findall(trace)]
    routes = [value for _, op, address, value, _ in regs if op == "wr" and address == 0x60010020]
    calls = Counter()
    tx_calls = []
    prev = None
    for instruction, guest_s, fn, args, ret in FN.findall(trace):
        instruction = int(instruction)
        # The ROM veneer and implementation can share the same symbol.
        if prev != (instruction - 1, fn, args, ret):
            calls[fn] += 1
            if fn in {"pp_coex_tx_request", "pp_coex_tx_release"}:
                tx_calls.append((round(float(guest_s) * 1_000_000), fn))
        prev = (instruction, fn, args, ret)
    received = int(udp_done[2]) if udp_done else 0
    app_rtt = re.search(r"^R2 UDP guest_rtt_us((?: \d+)+)$", serial, re.M)
    application_rtts = [int(sample) for sample in app_rtt[1].split()] if app_rtt else []
    guest_rtt = latency(application_rtts)
    udp_completed = bool(udp_done and udp and int(udp_done[1]) == UDP_COUNT
                         and min(received, udp["replies"]) >= 570
                         and len(application_rtts) == received)
    timely_reads = all(any(t <= at < t + 500_000 for at in read_requests)
                       for t in range(start, end, 500_000))
    checks = {
        "mode": bool(registered and (int(registered[1]), int(registered[2])) == (wifi, ble)),
        "guest_completed": bool(re.search(r"\[emu\] stop: Halted .*emulated 12\.000s", trace))
        and not re.search(r"assert failed|abort\(\)|Guru Meditation", serial, re.I),
        "udp": udp_completed and udp["tx"] == UDP_COUNT if wifi else not udp_done,
        "udp_guest_rtt": bool(guest_rtt and guest_rtt["p95"] <= UDP_RTT_LIMIT_US) if wifi else True,
        "dhcp": ["DISCOVER", "OFFER", "REQUEST", "ACK"] in dhcp_sequences if wifi else not dhcp_sequences,
        "udp_phase": bool(udp_done and int(udp_done[3]) == (2500 if mode in {"shifted", "aligned"} else 0)) if wifi else True,
        "udp_tx_controller": tx_at <= dma_tx_at,
        "ble": (interval and set(interval) == {24} and "[ble-att] write complete" in trace
                and len(read_rtts) >= 19 and len(notify_sequences) >= 40 and not att_errors and timely_reads) if ble else not spans,
        "source8_traced": bool(routes),
    }
    expected_failures = {}
    if (mode in COEX_UDP_MODES and udp_completed and checks["udp_tx_controller"]
            and udp["missing_tx_sequences"] == [UDP_COUNT - 2, UDP_COUNT - 1]
            and len(tx_at) == udp["tx"] == udp["replies"] == received
            and not udp["duplicate_packets"]):
        expected_failures["udp"] = {
            "gap": "RUNTIME-02 R2 software-coexistence TX queueing",
            "expected_tx": UDP_COUNT,
            "observed_tx_dma": len(tx_at & dma_tx_at),
            "missing_tx_sequences": udp["missing_tx_sequences"],
        }
        if (not checks["udp_guest_rtt"] and guest_rtt["median"] <= COEX_RTT_MEDIAN_US
                and guest_rtt["p95"] <= COEX_RTT_P95_US):
            expected_failures["udp_guest_rtt"] = {
                "gap": "RUNTIME-02 R2 software-coexistence TX queueing",
                "expected_p95_us": UDP_RTT_LIMIT_US,
                "observed_median_us": guest_rtt["median"],
                "observed_p95_us": guest_rtt["p95"],
            }
    overlapping_udp = [at for kind, at in coincident if kind == "TX" and at in tx_at]
    examples = [
        {"udp_tx_dma_us": at,
         "ble_pdu_span_us": next([lo, hi] for lo, hi in spans if lo <= at < hi),
         "wifi_function_entries_rounded_us": [
             [t, fn] for t, fn in tx_calls if abs(at - t) <= 300
         ][:8]}
        for at in overlapping_udp[:5]
    ]
    timer_samples = [line for line in serial.splitlines() if line.startswith("R2 timer sample=")]
    timer = None
    if mode == "timer":
        fields = [dict(part.split("=", 1) for part in row.split()[2:]) for row in timer_samples]
        clock_held = len(fields) == 9 and all(int(row["clock"], 16) & 2 for row in fields)
        initial = [row for row in fields if row["sample"] in {"armed", "cancelled"}]
        stimuli = [(int(row["duration"]), int(row["load"], 16) & 0xFFFFFF,
                    int(row["enable"], 16) & 1, int(row["disable"], 16) & 1) for row in initial]
        timer = {"clock_held_at_samples": clock_held, "stimuli": stimuli, "samples": timer_samples}
        checks["timer_stimuli"] = clock_held and stimuli == [
            (5120, 4096, 1, 0), (20480, 16384, 1, 0), (20480, 16384, 0, 1),
        ]
    return {
        "validation": "virtual-device validation", "mode": mode,
        "checks": {name: bool(passed) for name, passed in checks.items()},
        "traffic_passed": all(checks.values()),
        "replay_status": replay_status(checks, expected_failures),
        "expected_failures": expected_failures,
        "source8_map_writes": routes,
        "coex_function_entries": dict(calls),
        "coex_mmio_events": len(regs),
        "dhcp_message_sequences": dhcp_sequences,
        "udp": {**udp, "guest_received": received, "guest_loss": UDP_COUNT - received,
                "TX_DMA_matches": len(tx_at & dma_tx_at),
                "guest_rtt_us": guest_rtt} if udp else None,
        "ble": {"read_requests": len(read_requests), "read_retries": read_retries, "reads": len(read_rtts),
                "read_payload_Bps": len(read_rtts) / WINDOW_S,
                "read_loss": ATT_COUNT - len(read_rtts) if ble else None,
                "read_latency_us": latency(read_rtts), "att_errors": att_errors,
                "notifications": len(notify_sequences), "notification_payload_Bps": len(notify_sequences) * 4 / WINDOW_S,
                "notifications_total": len(all_notifications),
                "notify_guest_enqueued": int(notify_done[1]) if notify_done else None,
                "notify_guest_rejected": int(notify_done[2]) if notify_done else None,
                "notify_loss": int(notify_done[1]) - len(all_notifications) if notify_done else None,
                "pdu_occupancy_us": occupied, "pdu_occupancy_ratio": occupied / WINDOW_US},
        "timeline": {"ble_window_us": [start, end], "wifi_descriptor_points_in_ble_pdus": dict(
            Counter(kind for kind, _ in coincident)),
            "udp_tx_points_in_ble_pdus": len(overlapping_udp),
            "first_udp_coincidences": examples},
        "timer": timer,
        "wifi_airtime": None, "grants": None, "defers": None,
        "pcap_sha256": digest(pcap) if pcap.exists() else None,
        "serial_sha256": digest(directory / "uart0.log"), "trace_sha256": digest(directory / "guest.trace"),
    }


def replay(runtime, app, mode, directory):
    image = app / "merged.bin"
    elf = app / "build/bleprph_wifi_coex.elf"
    rom = runtime / "roms/esp32c6_rev0_rom.elf"
    exe = runtime / "esp32sim"
    manifest = json.loads((runtime / "runtime.json").read_text())
    rom_sha, exe_sha, elf_sha, image_sha = map(digest, (rom, exe, elf, image))
    if rom_sha != manifest["roms"][rom.name] or exe_sha != manifest["binary_sha256"]:
        raise ValueError("native runtime files differ from the installation manifest")
    with image.open("rb") as firmware:
        firmware.seek(0x10020)  # Factory app descriptor in the merged image.
        desc = firmware.read(0xB0)
    if desc[:4] != bytes.fromhex("3254cdab") or desc[0x90:0xB0].hex() != elf_sha:
        raise ValueError("app ELF does not match the merged image")
    directory.mkdir(parents=True)
    script = directory / "peer.script"
    script.write_text("\n".join(actions(mode)) + "\n")
    args = [exe, "--chip", "esp32c6", "--board", "m5stack-nanoc6", "--boot", "rom", "--rom", rom,
            "--flash-image", image, "--elf", elf, "--script", script, "--console", "uart0",
            "--max-seconds", "12", "--debug", "coex,wifi-frames", "--no-dump"]
    for symbol in ("coex_hw_timer_", "coex_wifi_request$", "coex_wifi_release$",
                   "coex_bt_request$", "coex_bt_release$", "pp_coex_tx_",
                   "pm_coex_slice_wifi_timeout$", "pp_timer_coex_slice$", "pm_coex_slice_timeout_process$",
                   "coex_schm_timeout_process$", "esp_coex_common_timer_arm_us_wrapper$",
                   "r_ble_lll_conn_coex_dpc_update_on_event_scheduled$"):
        args.extend(("--trace-fn", symbol))
    if mode != "ble-only":
        args.extend(("--wifi", "ssid=esp32sim,psk=esp32sim-pass", "--net", "restricted",
                     "--pcap", directory / "wifi.pcap"))
    if mode not in {"wifi-only", "timer"}:
        args.extend(("--ble", "full", "--ble-observe", "--ble-scan"))
    with (directory / "uart0.log").open("wb") as serial, (directory / "guest.trace").open("wb") as trace:
        run = subprocess.run(args, stdout=serial, stderr=trace, check=False)
    result = analyze(directory, mode)
    result["identity"] = {
        "board": "m5stack-nanoc6",
        "runtime_commit": manifest["commit"],
        "runtime_sha256": exe_sha, "rom_sha256": rom_sha,
        "image_sha256": image_sha, "elf_sha256": elf_sha, "exit_code": run.returncode,
    }
    if run.returncode:
        result["replay_status"] = "FAIL"
    (directory / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"{mode}: {result['replay_status']} (traffic_passed={result['traffic_passed']})")
    if result["expected_failures"]:
        print(json.dumps(result["expected_failures"], sort_keys=True))
    return int(result["replay_status"] == "FAIL")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--app", type=Path, required=True)
    parser.add_argument("--mode", choices=MODES, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(replay(args.runtime.resolve(), args.app.resolve(), args.mode, args.out.resolve()))
