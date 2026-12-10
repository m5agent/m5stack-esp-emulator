#!/usr/bin/env python3
"""Exercise the NanoC6 coexistence fixture and two single-peer controls."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlencode, urlsplit
from zipfile import BadZipFile, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "platform/tools"))
from nanoc6_ble_link.run_service import ADV_ACCESS_ADDRESS, Api, digest, input, read_frames
from pcap_summary import summarize_pcap

DEVICE = "nanoc6"
SSID = "esp32sim"
PSK = "esp32sim-pass"  # Public virtual-AP fixture value.
SERVICE = "59462f12-9543-9999-12c8-58b459a2712d"
CHARACTERISTIC = "5c3a659e-897e-45e1-b016-007107c96df7"

WPA2 = "wifi:security: WPA2-PSK"
DHCP = re.compile(r"wifi_prph_coex: got ip:([0-9.]+)")
PING = re.compile(r"\d+ *bytes from ([0-9.]+) icmp_seq=(\d+)")
PING_END = re.compile(r"(\d+) *packets transmitted, (\d+) received")
BOOT = re.compile(r"boot: ESP-IDF .* 2nd stage bootloader")
RESET = re.compile(r"^rst:", re.MULTILINE)
CRASH = re.compile(r"assert(?:ion)? failed|abort\(\)|guru meditation|BLE assert|ESP_ERROR_CHECK failed",
                   re.IGNORECASE)
CONNECTED = "wifi_prph_coex: connection established; status=0"
DISCONNECTED = "wifi_prph_coex: disconnect; reason=531"
PING_COUNT = 4  # CONFIG_EXAMPLE_ESP_PING_COUNT in sdkconfig.defaults.
APP_DESC = 0x10000 + 0x20  # Factory app offset plus image and segment headers.
APP_DESC_ELF_SHA = 0x90
BLE_QUERY = urlencode({"path": "/machine/soc/ble", "property": "events"})


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def has_advertising(frames):
    return any(who == "observer" and access == ADV_ACCESS_ADDRESS and pdu[0] & 15 == 0
               for who, _, _, access, pdu in frames)


def initial_lease(capture):
    if not capture or capture["truncated_records"] or capture["malformed_records"]:
        return None
    dhcp = capture["dhcp"]
    if dhcp["transactions_truncated"]:
        return None
    leases = [
        {"xid": row["xid"], **row["ack"]}
        for row in dhcp["transactions"]
        if row["message_sequence"] == ["DISCOVER", "OFFER", "REQUEST", "ACK"]
        and row.get("ack", {}).get("address") and row["ack"].get("router")
    ]
    return leases[0] if len(leases) == 1 else None


def inspect(serial, events, *, wifi, ble, capture):
    replies = list(PING.finditer(serial))
    end = PING_END.search(serial)
    connected = serial.find(CONNECTED)
    leases = DHCP.findall(serial)
    ack = initial_lease(capture)
    gateway = ack["router"] if ack else None
    sequences = {int(reply[2]) for reply in replies if reply[1] == gateway}
    icmp_flows = [
        flow for flow in (capture or {}).get("flows", ()) if flow["protocol"] == "ICMP"
    ]
    pairs = {(flow["source"], flow["destination"]): flow["packets"] for flow in icmp_flows}
    frames = read_frames(events)
    att = [
        (who, us, access, pdu[6:])
        for who, _, us, access, pdu in frames
        if access != ADV_ACCESS_ADDRESS and pdu[0] & 3 == 2 and pdu[4:6] == b"\x04\x00"
    ]
    errors = {payload.hex() for who, _, _, payload in att
              if who == "observer" and payload.startswith(b"\x01")}
    read = any(
        who == "central" and req.startswith(b"\x0a") and len(req) == 3
        and any(peer == "observer" and t > us and link == access and rsp == b"\x0b\x00"
                for peer, t, link, rsp in att)
        for who, us, access, req in att
    ) and any(line.startswith("[ble-att] value=00 ") for line in events)
    checks = {
        "wpa2_association": (WPA2 in serial) == wifi,
        "dhcp": bool(ack and leases == [ack["address"]]) if wifi else not leases,
        "icmp": bool(end and int(end[1]) == PING_COUNT and int(end[2]) == PING_COUNT
                     and len(sequences) == PING_COUNT
                     and all(reply[1] == gateway for reply in replies))
        if wifi else not replies,
        "icmp_pcap": bool(ack and len(sequences) >= 2
                          and pairs.get((ack["address"], gateway), 0) >= len(sequences)
                          and pairs.get((gateway, ack["address"]), 0) >= len(sequences))
        if wifi else not icmp_flows,
        "advertising": has_advertising(frames) == ble,
        "connection": (connected >= 0) == ble,
        "att_read": read == ble and not errors,
        "disconnect": (DISCONNECTED in serial) == ble,
        "single_boot_no_crash": (len(BOOT.findall(serial)) == 1 and len(RESET.findall(serial)) == 1
                                 and not CRASH.search(serial)),
    }
    if wifi and ble:
        # The link must be established after the first reply and released only after
        # the last one, so the guest's two radio stacks overlap on one UART0 stream.
        checks["interleaving"] = bool(replies
                                      and replies[0].start() < connected < replies[-1].start()
                                      < serial.find(DISCONNECTED))
    return {
        "checks": checks,
        "dhcp_leases": leases,
        "dhcp_ack": ack,
        "icmp_targets": sorted({reply[1] for reply in replies}),
        "icmp_sequences": [int(reply[2]) for reply in replies],
        "icmp_pcap_flows": icmp_flows,
        "ping_totals": [int(end[1]), int(end[2])] if end else None,
        "att_errors": sorted(errors),
        "serial_excerpt": [
            line for line in serial.splitlines()
            if any(marker in line for marker in (WPA2, CONNECTED, DISCONNECTED))
            or any(pattern.search(line) for pattern in (DHCP, PING, PING_END, BOOT, RESET, CRASH))
        ][:30],
        "att_excerpt": [line for line in events if line.startswith("[ble-att]")][:15],
    }


def run(api, image, elf_sha, out, mode, timeout):
    sha = digest(image)
    firmware_artifact = api.json("/artifacts", "POST", image)
    if firmware_artifact["sha256"] != sha:
        raise ValueError("upload digest differs from the local image")
    firmware = api.json("/firmware", "POST", {
        "device_id": DEVICE, "kind": "merged", "artifact_id": firmware_artifact["artifact_id"],
    })
    wifi, ble = mode != "no-wifi", mode != "no-ble"
    # A null network explicitly disables the default virtual station on NanoC6.
    network = {"profile": "esp32sim-sta", "mode": "restricted", "ssid": SSID, "psk": PSK}
    session = api.json("/sessions", "POST", {
        "device_id": DEVICE, "runtime": "esp32sim", "firmware_id": firmware["firmware_id"],
        "network": network if wifi else None, "ttl_seconds": max(90, int(timeout) + 30),
        **({"ble": {"active_scan": True}} if ble else {}),
    })
    path = "/sessions/" + session["session_id"]
    serial, events, actions = "", {}, []
    status, pcap_sha, zip_sha, stopped = session, None, None, False
    failures = []
    capture = None

    def send(action, **fields):
        input(api, path, {"kind": "ble", "action": action, **fields})
        actions.append(action)

    try:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = api.json(path)
            if any(stream["channel"] == "usb-serial-jtag"
                   for stream in status.get("serial_channels", ())):
                serial = api.json(path + "/serial?channel=usb-serial-jtag&limit=65536")["data"]
            if CRASH.search(serial):
                break
            if status["state"] in {"failed", "stopped"}:
                failures.append(f"session state={status['state']}")
                break
            if status["state"] == "running" and ble:
                events.update(dict.fromkeys(api.json(path + "/qom?" + BLE_QUERY)["value"]))
                if ("connect" not in actions and events
                        and (not wifi or PING.search(serial))
                        and has_advertising(read_frames(events))):
                    send("connect")
                if "read-uuid" not in actions and CONNECTED in serial:
                    send("read-uuid", service=SERVICE, characteristic=CHARACTERISTIC)
                if ("disconnect" not in actions and (not wifi or PING_END.search(serial))
                        and any(line.startswith("[ble-att] value=00 ") for line in events)):
                    send("disconnect")
            if PING_END.search(serial) and (not ble or DISCONNECTED in serial):
                break
            time.sleep(0.04)
        else:
            failures.append("observation deadline")
    except (OSError, RuntimeError, ValueError) as error:
        failures.append(str(error))
    finally:
        (out / "serial.log").write_text(serial, encoding="utf-8")
        save_json(out / "ble-events.json", list(events))
        try:
            status = api.json(path)
            save_json(out / "session.json", status)
            receipt = api.request(path + "/evidence?include=serial,logs,telemetry,network")
            (out / "session.zip").write_bytes(receipt)
            zip_sha = digest(receipt)
            with ZipFile(BytesIO(receipt)) as bundle:
                # NanoC6 can mirror UART0 onto USB. Use a single retained
                # stream for counts and for ordering within the guest.
                serial = bundle.read("uart0.log").decode(errors="replace")
                (out / "serial.log").write_text(serial, encoding="utf-8")
                if "network/capture.pcap" in bundle.namelist():
                    pcap = bundle.read("network/capture.pcap")
                    (out / "capture.pcap").write_bytes(pcap)
                    pcap_sha = digest(pcap)
                    capture = summarize_pcap(
                        out / "capture.pcap", include_dns_names=False, include_dhcp_ack=True,
                    )
        except (BadZipFile, KeyError, OSError, RuntimeError, ValueError) as error:
            failures.append(f"evidence: {error}")
        finally:
            try:
                stop = api.json(path + "?purge=0", "DELETE")
                save_json(out / "stop.json", stop)
                stopped = api.json(path)["state"] == "stopped"
            except (OSError, RuntimeError, ValueError) as error:
                failures.append(f"stop: {error}")

    result = inspect(serial, list(events), wifi=wifi, ble=ble, capture=capture)
    identity = status.get("runtime_identity") or {}
    result["checks"].update(
        firmware_binding=status.get("firmware_sha256") == sha and status.get("device_id") == DEVICE,
        peer_configuration=("ble" in status) == ble
        and ((status.get("network") or {}).get("profile") == "esp32sim-sta") == wifi,
        runtime_identity=all(identity.get(key) for key in ("commit", "binary_sha256", "rom_sha256")),
        pcap_available=bool(pcap_sha) == wifi,
        zip_before_stop=bool(zip_sha),
        stopped_with_history=stopped,
    )
    result.update(
        validation="virtual-device validation", physical_rf="NOT RUN",
        device=DEVICE, mode=mode, session_id=session["session_id"],
        firmware_sha256=sha, elf_sha256=elf_sha,
        runtime_identity={key: identity.get(key) for key in
                          ("commit", "binary_sha256", "rom_sha256", "board")},
        virtual_ap=wifi, virtual_ble=ble,
        inputs=actions, pcap_sha256=pcap_sha, zip_sha256=zip_sha, failures=failures,
        passed=all(result["checks"].values()) and not failures,
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--token-file", type=Path, required=True)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--elf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--mode", choices=("coex", "no-ble", "no-wifi"), default="coex")
    parser.add_argument("--timeout", type=float, default=35)
    args = parser.parse_args()
    url = urlsplit(args.base_url)
    if not (url.scheme == "http" and url.hostname == "127.0.0.1"
            and url.port in range(19100, 19300) and not url.path and not url.query and not url.fragment):
        parser.error("--base-url must point to an isolated loopback service on port 19100–19299")
    image, elf_sha = args.image.read_bytes(), digest(args.elf.read_bytes())
    offset = APP_DESC + APP_DESC_ELF_SHA
    if (image[APP_DESC:APP_DESC + 4] != bytes.fromhex("3254cdab")
            or image[offset:offset + 32].hex() != elf_sha):
        parser.error("ELF SHA-256 differs from the factory app descriptor")
    args.output.mkdir(parents=True, exist_ok=False)
    result = run(Api(args.base_url, args.token_file.read_text().strip()), image,
                 elf_sha, args.output, args.mode, args.timeout)
    save_json(args.output / "summary.json", result)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
