#!/usr/bin/env python3
"""Verify the native default STA, explicit offline, and saved configuration on stock UIFlow2."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlencode
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "platform/tools"))
from firmware_analysis import parse_partition_table
from nanoc6_ble_link.run_service import Api, digest, wait_for
from pcap_summary import summarize_pcap

FIRMWARE = {
    "corematrix": "5771534cb16108d9333f62c2e249830f9b6e13811ece472a9f639e9371e3cf38",
    "nanoc6": "7f7026279984787095c5a9d5a0d8dc77bcc8fa18f2c3919ef173ca7e825219b9",
}
SAVED_SSID = "net08-saved"
SAVED_PSK = "net08-fixture"
PROBE_NAME = "corematrix-net08.test"
NTP_REQUEST = b"\x23" + bytes(39) + b"net08ntp"
DORA = ["DISCOVER", "OFFER", "REQUEST", "ACK"]
MAC_ACTIVITY = re.compile(r"wifi_mac tx_dma=(\d+) rx_dma=(\d+) irq_acks=(\d+)")
REPL = 'Type "help()" for more information.'
STA = """import network
sta = network.WLAN(network.STA_IF)
print('NET08_STA', sta.isconnected(), sta.ifconfig()[0])
"""
REPLY = STA + f"""
import socket
server = socket.getaddrinfo({PROBE_NAME!r}, 123, socket.AF_INET, socket.SOCK_DGRAM)[0][-1]
print('NET08_DNS', server[0])
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
try:
    sock.settimeout(5)
    sock.sendto({NTP_REQUEST!r}, server)
    packet, peer = sock.recvfrom(48)
finally:
    sock.close()
assert peer == server and len(packet) == 48 and packet[0] & 7 == 4
assert packet[12:16] == b'LOCL' and packet[24:32] == b'net08ntp'
print('NET08_NTP', len(packet), 'LOCL', 'net08ntp')
"""
SAVE = f"""
import esp32
nvs = esp32.NVS('uiflow')
nvs.set_str('ssid0', {SAVED_SSID!r})
nvs.set_str('pswd0', {SAVED_PSK!r})
nvs.commit()
print('NET08_SAVED')
"""
READ_SAVED = STA + f"""
import esp32
nvs = esp32.NVS('uiflow')
print('NET08_NVS', nvs.get_str('ssid0') == {SAVED_SSID!r}, nvs.get_str('pswd0') == {SAVED_PSK!r})
"""


def upload(api, device, image):
    artifact = api.json("/artifacts", "POST", image)
    assert artifact["sha256"] == digest(image)
    return api.json("/firmware", "POST", {
        "device_id": device, "kind": "merged", "artifact_id": artifact["artifact_id"],
    })["firmware_id"]


class StationSession:
    def __init__(self, api, device, firmware, sha, out, **options):
        self.api = api
        self.device = device
        self.sha = sha
        self.out = out
        self.out.mkdir()
        source = {"firmware_id": firmware} if firmware else {"program_transport": "uart-repl"}
        session = api.json("/sessions", "POST", {
            "device_id": device, "ready_marker": REPL, "ready_timeout_seconds": 120,
            "ttl_seconds": 240, **source, **options,
        })
        self.path = "/sessions/" + session["session_id"]
        self.result = {"session_id_sha256": digest(session["session_id"].encode()),
                       "device": device, "firmware_sha256": sha, "passed": False}
        self.execution = None

    def read(self, suffix=""):
        return self.api.json(self.path + suffix)

    def serial(self, offset=0):
        return self.read(f"/serial?offset={offset}&limit=65536")

    def wifi_counter(self, name):
        query = urlencode({"path": "/machine/soc/wifi", "property": name})
        return int(self.read("/qom?" + query)["value"] or 0)

    def running(self):
        def running_with_prompt():
            state = self.read()
            if state["state"] in {"failed", "stopped"}:
                raise RuntimeError(f"session ended in state={state['state']}")
            return state if state["state"] == "running" else None

        state = wait_for(running_with_prompt, timeout=120)
        assert state["runtime"] == "esp32sim" and state["firmware_sha256"] == self.sha
        self.result["runtime_identity"] = {key: state["runtime_identity"][key]
                                           for key in ("commit", "binary_sha256", "rom_sha256", "board")}
        self.result["network"] = self.read("/network")

    def submit_program(self, source):
        offset = self.serial()["next_offset"]
        record = self.api.json(self.path + "/program", "POST", {
            "source": source, "expected_execution_id": self.execution, "timeout_seconds": 14,
        })["program"]
        self.execution = record["execution_id"]
        assert record["firmware_sha256"] == self.sha, record
        return offset

    def program(self, source, marker):
        offset = self.submit_program(source)

        def program_finished():
            current = self.read("/program")["program"]
            assert current["execution_id"] == self.execution
            return current if current["state"] in {"completed", "failed", "interrupted"} else None

        final = wait_for(program_finished, timeout=18)
        assert final["state"] == "completed", final
        output = self.serial(offset)["data"]
        lines = [line for line in output.splitlines() if line.startswith(marker)]
        assert lines, f"missing {marker} marker"
        return lines

    def evidence(self):
        payload = self.api.request(self.path + "/evidence?include=serial,frames,telemetry,network")
        (self.out / "session.zip").write_bytes(payload)
        self.result["evidence_sha256"] = digest(payload)
        with ZipFile(BytesIO(payload)) as bundle:
            manifest = json.loads(bundle.read("manifest.json"))
            assert manifest["session"]["firmware_sha256"] == self.sha
            pcaps = "network/capture.pcap" in bundle.namelist()
            frame = "frames/current.png" in bundle.namelist()
            if frame:
                self.result["frame_sha256"] = digest(bundle.read("frames/current.png"))
            if self.device == "corematrix":
                report = json.loads(bundle.read("runtime/controller-report.json"))
                match = MAC_ACTIVITY.search(report["soc"])
                assert match, "C61 MAC counts missing"
                self.result["controller"] = dict(zip(("tx_dma", "rx_dma", "irq_acks"), map(int, match.groups()), strict=True))
            serial = bundle.read("serial.log").decode(errors="replace")
            if pcaps:
                capture_path = self.out / "capture.pcap"
                capture_path.write_bytes(bundle.read("network/capture.pcap"))
                capture = summarize_pcap(capture_path, include_dhcp_ack=True)
                assert not capture["truncated_records"] and not capture["malformed_records"]
                assert not capture["dhcp"]["transactions_truncated"]
                self.result["pcap"] = {
                    "sha256": capture["input"]["sha256"], "packets": capture["packets"],
                    "dhcp_message_types": capture["dhcp"]["message_types"],
                    "complete_dora": sum(t["message_sequence"] == DORA for t in capture["dhcp"]["transactions"]),
                    "probe_dns": all(f"{PROBE_NAME}." in capture["dns"][direction]
                                     for direction in ("queries", "responses")),
                }
                return serial, capture
        return serial, None

    def __enter__(self):
        return self

    def __exit__(self, _failure_type, failure, _traceback):
        if failure is not None:
            self.result["failure"] = str(failure)
            if "evidence_sha256" not in self.result:
                try:
                    self.evidence()
                except (AssertionError, KeyError, OSError, RuntimeError, ValueError) as error:
                    self.result["evidence_error"] = str(error)
        try:
            self.api.json(self.path + "/stop", "POST", {"purge": False})
            assert self.read()["state"] == "stopped"
            events = {event["event"] for event in self.read("/events")["events"]}
            assert {"worker_lease_released", "flash_released"} <= events
            self.result["cleanup"] = "stopped, history retained, worker and Flash released"
        finally:
            (self.out / "summary.json").write_text(json.dumps(self.result, indent=2) + "\n")


def default(api, device, sha, out):
    # A DHCP ACK can appear in the capture before the guest has handled it.
    # Let stock startup return to its prompt before sending any UART input.
    with StationSession(api, device, None, sha, out) as session:
        session.running()
        assert session.result["network"]["mode"] == "restricted"
        assert session.result["network"]["policy"] == {
            "isolation": "emulator", "egress": "deny-all", "dns": "emulated",
        }
        assert session.result["network"]["cloud_egress"]["reason"] == "operator_disabled"
        session.result["dhcp_acks_before_program"] = session.wifi_counter("dhcp_acks")
        assert session.result["dhcp_acks_before_program"] > 0
        lines = session.program(REPLY, "NET08_")
        session.result["guest_markers"] = lines
        _, capture = session.evidence()
        assert capture is not None, "restricted session returned no capture"
        assert "NET08_NTP 48 LOCL net08ntp" in lines
        lease = next(t["ack"] for t in capture["dhcp"]["transactions"] if t["message_sequence"] == DORA)
        assert f"NET08_STA True {lease['address']}" in lines
        dns = next(line.split()[-1] for line in lines if line.startswith("NET08_DNS "))
        assert session.result["pcap"]["probe_dns"], "DNS query or response is missing from the capture"
        request_sha = digest(NTP_REQUEST)
        ntp_out = next(f for f in capture["flows"] if f["protocol"] == "UDP"
                       and f["source"].startswith(lease["address"] + ":") and f["destination"] == f"{dns}:123"
                       and request_sha in f["payload_sha256"])
        ntp_reply = next(f for f in capture["flows"] if f["protocol"] == "UDP"
                         and f["source"] == ntp_out["destination"] and f["destination"] == ntp_out["source"])
        assert ntp_reply["payload_bytes"] == 48 and ntp_reply["payload_sha256"]
        session.result["pcap"]["probe_ntp"] = {
            "request_sha256": request_sha, "reply_sha256": ntp_reply["payload_sha256"][0],
        }
        if device == "corematrix":
            assert all(count > 0 for count in session.result["controller"].values())
        session.result["passed"] = True


def offline_save(api, stock, out):
    with StationSession(api, "corematrix", None, digest(stock), out, network=None) as session:
        session.running()
        assert session.result["network"]["status"] == "DISABLED"
        assert session.program(STA, "NET08_STA") == ["NET08_STA False 0.0.0.0"]
        assert session.program(SAVE, "NET08_SAVED") == ["NET08_SAVED"]
        # A software reset ends this raw REPL program without a DONE marker.
        # Check the LP_AON CPU reset reason, ROM startup, and saved settings.
        before = session.read()["reset_count"]
        offset = session.submit_program(
            "import machine\nprint('NET08_RESET_NOW')\nmachine.reset()",
        )

        def booted_with_saved_ssid():
            serial = session.serial(offset)["data"]
            return all(marker in serial for marker in (
                "NET08_RESET_NOW", "ESP-ROM:esp32c61", f"Connecting to {SAVED_SSID}", REPL,
            ))

        wait_for(booted_with_saved_ssid, timeout=120)
        reset = session.read()
        assert reset["reset_count"] == before + 1 and reset["reset_reason"] == 12
        session.result["reset"] = {"count_before": before, "count_after": reset["reset_count"],
                                   "reason": reset["reset_reason"], "source": "machine.reset()"}
        lines = session.program(READ_SAVED, "NET08_")
        assert lines == ["NET08_STA False 0.0.0.0", "NET08_NVS True True"]
        session.result["guest_markers"] = lines
        assert session.evidence()[1] is None and session.result["controller"]["rx_dma"] == 0
        assert session.wifi_counter("dhcp_acks") == 0
        nvs = next(p for p in parse_partition_table(stock)["partitions"] if p["label"] == "nvs")
        start, end = nvs["offset"], nvs["offset"] + nvs["size"]
        flash = session.api.request(session.path + "/flash?format=bin")
        assert len(flash) == 16 << 20 and flash[start:end] != stock[start:end]
        session.result["saved_nvs_sha256"] = digest(flash[start:end])
        session.result["passed"] = True
        # Session intake canonicalizes merged uploads to the board's Flash size.
        return (stock[:start] + flash[start:end] + stock[end:]).ljust(len(flash), b"\xff")


def precedence(api, image, out):
    firmware = upload(api, "corematrix", image)
    with StationSession(api, "corematrix", firmware, digest(image), out) as session:
        session.running()
        wait_for(lambda: session.wifi_counter("tx_frames") >= 3
                 and session.wifi_counter("rx_frames") >= 3, timeout=120)
        serial, capture = session.evidence()
        assert capture is not None, "restricted session returned no capture"
        assert f"Connecting to {SAVED_SSID}" in serial
        session.result["guest_used_saved_ssid"] = True
        assert session.result["network"]["mode"] == "restricted" and capture["dhcp"]["packets"] == 0
        assert session.result["network"]["cloud_egress"]["reason"] == "unrecognized_image"
        session.result["passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--token-file", type=Path, required=True)
    parser.add_argument("--firmware", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--device", choices=FIRMWARE, default="corematrix")
    args = parser.parse_args()
    image = args.firmware.read_bytes()
    if digest(image) != FIRMWARE[args.device]:
        parser.error("firmware SHA-256 differs from the pinned stock image")
    api = Api(args.base_url, args.token_file.read_text().strip())
    args.output.mkdir(parents=True)
    default(api, args.device, digest(image), args.output / "default")
    if args.device == "corematrix":
        saved = offline_save(api, image, args.output / "offline-save-reset")
        precedence(api, saved, args.output / "saved-precedence")


if __name__ == "__main__":
    main()
