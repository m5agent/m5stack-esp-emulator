#!/usr/bin/env python3
"""Validate frozen UIFlow2 SDK APIs in esp32sim, with a socketpair-only peer."""

import argparse
import base64
from contextlib import suppress
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import ssl
import struct
import subprocess
import sys
import threading
import time
from urllib.parse import urlencode
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "platform" / "tools"))
from firmware_analysis import parse_partition_table
from review_sta_config import GATEWAY
from review_sta_peer import ReviewStaPeer
from user_firmware_matrix import HttpError, request_bytes, request_json

HERE = Path(__file__).resolve().parent
TLS_PORT = 19167
MODBUS_PORT = 19166
HTTP_PORT = 19165
# Grove signal pins from the two board guides. The byte peer is attached to
# the UART1 peripheral and exercises neither an external transceiver nor power.
UART_PINS = {"stopwatch": (10, 11), "sticks3": (9, 10)}
FORM = b"a%26=%E4%B8%AD+%2B%F0%9F%9A%80"
ROUTES = [{"method": "POST", "path": path, "body": "sdk peer"} for path in ("/form", "/utf8")]
MODBUS_WRITES = {
    bytes.fromhex("050020ff00"): (1, bytes.fromhex("0101")),
    bytes.fromhex("06002010e1"): (3, bytes.fromhex("0210e1")),
    bytes.fromhex("0f002000020101"): (1, bytes.fromhex("0101")),
    bytes.fromhex("10002000020408350836"): (3, bytes.fromhex("0408350836")),
}
BLE_SERVICE = "4fafc201-1fb5-459e-8fcc-c5c9c331914b"
BLE_CHARACTERISTIC = "beb5483e-36e1-4688-b7f5-ea07361b26a8"
BLE_AD = bytes.fromhex("0201060a094d3553444b4c494e4b050578563412")
BLE_EVENTS = "/qom?" + urlencode({"path": "/machine/soc/ble", "property": "events"})
RESPONSE = b"HTTP/1.0 200 OK\r\nContent-Length: 10\r\n\r\nSDK_TLS_OK"


class BindingPeer(ReviewStaPeer):
    """Extend the test peer over its existing Ethernet socketpair, with no egress."""

    tls_context = None

    def start(self):
        self.tls_connections = 0
        super().start()

    def _tcp_kind(self, port):
        if port == TLS_PORT:
            return "tls"
        if port == MODBUS_PORT:
            return "modbus"
        return super()._tcp_kind(port)

    def _serve_modbus(self, stream):
        if len(stream.inbound) < 7:
            return b"", False
        transaction, protocol, length, unit = struct.unpack(">HHHB", stream.inbound[:7])
        if protocol or not 6 <= length <= 12 or unit not in (0, 1) or transaction not in (1, 2):
            self.event("modbus_fixture_error", request_hex=stream.inbound.hex())
            return b"", True
        size = 6 + length
        if len(stream.inbound) < size:
            return b"", False
        request = bytes(stream.inbound[:size])
        del stream.inbound[:size]
        pdu = request[7:]
        code, register, value = struct.unpack(">BHH", pdu[:5])
        result = None
        if register == 0 and value == 2 and code in (1, 2, 3, 4):
            result = bytes([code]) + (b"\x01\x02" if code <= 2 else b"\x04\x03\xe8\x03\xe9")
        if register == 16 and value == 2 and code == 3 and unit == 0:
            result = b""
        if register == 32 and unit == 1 and pdu in MODBUS_WRITES:
            reader, readback = MODBUS_WRITES[pdu]
            stream.state.update(reader=reader, readback=readback, count=value if code in (15, 16) else 1)
            result = pdu[:5]
        if register == 32 and unit == 1 and code == stream.state.get("reader") and value == stream.state["count"]:
            result = bytes([code]) + stream.state["readback"]
        if result is None:
            self.event("modbus_fixture_error", request_hex=request.hex())
            return b"", True
        response = struct.pack(">HHHB", transaction, 0, len(result) + 1, unit) + result if result else b""
        self.event("modbus_exchange", request_hex=request.hex(), response_hex=response.hex(), code=code,
                   register=register, stimulus="response" if response else "silent")
        return response, False

    def _serve_tls(self, stream):
        if not stream.state:
            inbound, outbound = ssl.MemoryBIO(), ssl.MemoryBIO()
            wrapped = self.tls_context.wrap_bio(inbound, outbound, server_side=True)
            self.tls_connections += 1
            self.event("tls_client_hello", connection=self.tls_connections)
            stream.state.update(inbound=inbound, outbound=outbound, wrapped=wrapped,
                                handshake=False, request=bytearray(), connection=self.tls_connections)
        state = stream.state
        state["inbound"].write(bytes(stream.inbound))
        stream.inbound.clear()
        wrapped = state["wrapped"]
        response_sent = False
        try:
            if not state["handshake"]:
                wrapped.do_handshake()
                state["handshake"] = True
                self.event("tls_handshake", result="PASS", version=wrapped.version(), connection=state["connection"])
            state["request"].extend(wrapped.read(2048))
            if b"\r\n\r\n" in state["request"]:
                request = bytes(state["request"])
                expected = b"GET /binding HTTP/1.0\r\nHost: m5-api.test\r\n\r\n"
                response_sent = request == expected
                self.event("tls_request", request_sha256=sha256(request).hexdigest(),
                           result="PASS" if response_sent else "FAIL", connection=state["connection"])
                if response_sent:
                    wrapped.write(RESPONSE)
        except ssl.SSLWantReadError:
            pass
        except ssl.SSLError as error:
            self.event("tls_handshake", result="REJECTED", reason=error.reason, connection=state["connection"])
            return state["outbound"].read(), True
        return state["outbound"].read(), response_sent


def certificate(out):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "m5-api.test")])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(datetime(2020, 1, 1, tzinfo=timezone.utc))
            .not_valid_after(datetime(2035, 1, 1, tzinfo=timezone.utc))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("m5-api.test")]), critical=False)
            .sign(key, hashes.SHA256()))
    (out / "cert.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    descriptor = os.open(out / "key.pem", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "wb") as file:
        file.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                     serialization.NoEncryption()))
    return cert.public_bytes(serialization.Encoding.DER)


def serve(out, port, uart_port):
    import device_service
    import serve as device_server
    import device_service_esp32sim

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.maximum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(out / "cert.pem", out / "key.pem")
    BindingPeer.tls_context = context
    device_service.ReviewStaPeer = BindingPeer
    native_command = device_service_esp32sim.spawn_command

    def command_with_uart(*args, **kwargs):
        return native_command(*args, **kwargs) + ["--uart1-tcp", f"127.0.0.1:{uart_port}"]

    if uart_port:
        device_service_esp32sim.spawn_command = command_with_uart
    sys.argv = ["serve.py", str(port), "--api-token-file", str(out / "token"),
                "--state-dir", str(out / "service-state")]
    device_server.main()


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def marker_rows(serial):
    return [json.loads(line.removeprefix("SDK_RESULT ")) for line in serial.splitlines()
            if line.startswith("SDK_RESULT ")]


def frame_oracle(frame):
    from PIL import Image

    with Image.open(BytesIO(frame)) as image:
        rgb = image.convert("RGB")
        triangle = rgb.getpixel((170, 142))
        outside = rgb.getpixel((127, 116))
        magenta = [(x, y) for y in range(105, 170) for x in range(250, 335)
                   if rgb.getpixel((x, y)) == (255, 0, 255)]
        bounds = None
        if magenta:
            xs, ys = zip(*magenta)
            bounds = [min(xs), min(ys), max(xs), max(ys)]
        return {"dimensions": list(rgb.size), "triangle_sample": list(triangle),
                "triangle_outside": list(outside), "image_magenta_bounds": bounds,
                "spinbox_region_sha256": sha256(rgb.crop((140, 250, 280, 300)).tobytes()).hexdigest(),
                "sha256": sha256(frame).hexdigest()}


def fixture_image():
    from PIL import Image

    payload = BytesIO()
    Image.new("RGB", (20, 20), (255, 0, 255)).save(payload, format="PNG")
    return base64.b64encode(payload.getvalue()).decode("ascii")


def wait_running(api, route, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        session = api(route)
        if session["state"] == "running":
            return session
        if session["state"] in {"failed", "stopped"}:
            raise RuntimeError(session.get("error") or session.get("stop_reason") or session["state"])
        time.sleep(0.3)
    raise TimeoutError("Device Service did not reach REPL readiness")


def rtu_crc(data):
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xA001 if crc & 1 else 0)
    return struct.pack("<H", crc)


def serve_uart(connection, report):
    pending = bytearray()
    connection.settimeout(50)
    registers = (0, 8, 24, 16)
    try:
        while len(report) < len(registers):
            part = connection.recv(8 - len(pending))
            if not part:
                return
            pending.extend(part)
            if len(pending) != 8:
                continue
            request = bytes(pending)
            pending.clear()
            unit, code, register, quantity = struct.unpack(">BBHH", request[:-2])
            expected_register = registers[len(report)]
            row = {"request_hex": request.hex(), "register": register}
            report.append(row)
            if ((unit, code, quantity) != (1, 3, 2) or register != expected_register
                    or request[-2:] != rtu_crc(request[:-2])):
                row["error"] = "unexpected UART1 RTU request"
                return
            response = bytes.fromhex("01030403e803e9")
            response += rtu_crc(response)
            if register == 8:
                response = response[:-1] + bytes([response[-1] ^ 1])
            if register == 16:
                response = b""
            row["response_hex"] = response.hex()
            if response:
                connection.sendall(response)
    except OSError as error:
        report.append({"error": str(error)})


def apply_peer_oracles(report):
    events = report.get("peer", {}).get("events", [])
    rows = report["results"]

    def apply(api, evidence):
        for row in rows:
            if row["api"] == api and row["status"] == "PASS":
                row["peer_or_frame_observed"] = evidence
                if not evidence:
                    row["status"] = "FAIL"

    for api, path, status, body in (
        ("requests2.post.form", "/form", 200, FORM),
        ("requests2.post.utf8", "/utf8", 200, "中文🚀".encode()),
        ("requests2.post.not_found", "/missing", 404, b"x"),
    ):
        apply(api, any(event.get("path") == path and event.get("status") == status
                       and event.get("request_body_bytes") == len(body)
                       and event.get("request_body_sha256") == sha256(body).hexdigest()
                       for event in events))
    apply("modbus.tcp.sync", any(event.get("response_hex") == "00010000000701030403e803e9"
                                for event in events))
    for code, method in ((1, "read_coils"), (2, "read_discrete_inputs"),
                         (3, "read_holding_registers"), (4, "read_input_registers")):
        exchanges = sum(event.get("type") == "modbus_exchange" and event.get("code") == code
                        and event.get("register") == 0 and event.get("request_hex", "")[12:14] == "00"
                        and bool(event.get("response_hex"))
                        for event in events)
        apply("modbus.tcp." + method + "_async", exchanges == 1)
    for code, method in ((5, "write_single_coil"), (6, "write_single_register"),
                         (15, "write_multiple_coils"), (16, "write_multiple_registers")):
        apply("modbus.tcp." + method + "_async",
              any(event.get("type") == "modbus_exchange" and event.get("code") == code
                  and event.get("register") == 32 and bool(event.get("response_hex"))
                  for event in events))
    apply("modbus.tcp.async_timeout", any(event.get("request_hex") == "000100000006000300100002"
                                         and event.get("stimulus") == "silent" for event in events))
    uart = {row.get("register"): row for row in report.get("uart1", []) if "error" not in row}
    apply("modbus.rtu.async", uart.get(0, {}).get("response_hex") == "01030403e803e9bb3d")
    apply("modbus.rtu.async_bad_crc", uart.get(8, {}).get("response_hex") == "01030403e803e9bb3c")
    apply("modbus.rtu.async_after_bad_crc", uart.get(24, {}).get("response_hex") == "01030403e803e9bb3d")
    apply("modbus.rtu.async_timeout", uart.get(16, {}).get("response_hex") == "")
    for connection, api in enumerate(("tls.context.correct_clock", "tls.module.correct_clock",
                                      "tls.context.wrong_clock", "tls.module.wrong_clock"), start=1):
        received_request = any(event.get("type") == "tls_request" and event.get("result") == "PASS"
                               and event.get("connection") == connection for event in events)
        if api.endswith(".wrong_clock"):
            # The guest rejects at CERT_REQUIRED and the peer receives no HTTP.
            expired = any(event.get("type") == "tls_handshake" and event.get("connection") == connection
                          and event.get("reason") == "SSLV3_ALERT_CERTIFICATE_EXPIRED" for event in events)
            apply(api, expired and not received_request)
        else:
            apply(api, received_request)
    frame = report.get("frame", {})
    baseline = report.get("baseline_frame", {})
    apply("m5ui.spinbox.step", bool(frame.get("spinbox_region_sha256")
                                   and baseline.get("spinbox_region_sha256")
                                   and frame["spinbox_region_sha256"] != baseline["spinbox_region_sha256"]))
    apply("m5ui.canvas.triangle", frame.get("triangle_sample") == [0, 255, 0]
          and frame.get("triangle_outside") == [0, 0, 0])
    bounds = frame.get("image_magenta_bounds")
    initial = baseline.get("image_magenta_bounds")
    # At 384/256 the 20-pixel source covers 30 geometric pixels. The software
    # transform can drop the final sample when its interpolation crosses the
    # source bounds. Check the solid interior, equal axes and anchored origin.
    apply("m5ui.image.scale_float", bool(initial == [280, 130, 299, 149]
                                        and bounds and bounds[:2] == initial[:2]
                                        and bounds[2] - bounds[0] == bounds[3] - bounds[1]
                                        and bounds[2] - bounds[0] in (28, 29)))


def run_ble_peer(api, route, evidence):
    events = api(route + BLE_EVENTS)["value"]

    def action(name, **fields):
        response = api(route + "/input", {"kind": "ble", "action": name, **fields})
        if not response["accepted"]:
            raise RuntimeError(f"virtual central action rejected: {name}")

    for line in events:
        if "type=ADV_IND " in line and " pdu=" in line:
            packet = bytes.fromhex(line.rsplit(" pdu=", 1)[1])
            if packet[1] == len(packet) - 2 and packet[8:] == BLE_AD:
                evidence["advertisement_hex"] = packet[8:].hex()
                break
    if "advertisement_hex" in evidence and "connect_sent" not in evidence:
        action("connect")
        evidence["connect_sent"] = True
    if any(line.startswith("[ble-state] connected ") for line in events) and "read_sent" not in evidence:
        evidence["connected"] = True
        action("read-uuid", service=BLE_SERVICE, characteristic=BLE_CHARACTERISTIC)
        evidence["read_sent"] = True
    expected = "[ble-att] value=" + b"SDK_BLE_VALUE".hex() + " "
    if any(line.startswith(expected) for line in events) and "disconnect_sent" not in evidence:
        evidence["att_read_hex"] = b"SDK_BLE_VALUE".hex()
        action("disconnect")
        evidence["disconnect_sent"] = True
    if any(line.startswith("[ble-state] disconnected advertising_resumed ") for line in events):
        evidence["advertising_resumed"] = True


def apply_ble_oracles(report):
    peer = report.get("ble_peer", {})
    rows = report["results"]
    by_api = {row["api"]: row for row in rows}
    ad = by_api.get("m5ble.Server.AD_payload")
    if ad:
        ad["status"] = "PASS" if ad["value"] == peer.get("advertisement_hex") == BLE_AD.hex() else "FAIL"
    for row in rows:
        if row["status"] != "PASS":
            continue
        if row["api"].endswith(".uuid32_advertised"):
            if not ad or ad["status"] != "PASS":
                row["status"] = "FAIL"
        elif row["api"].startswith("m5ble.Server.get_client") or row["api"].endswith(".disconnect_callback"):
            if not (peer.get("connected") and peer.get("att_read_hex") and peer.get("advertising_resumed")):
                row["status"] = "FAIL"


def run_session(url, auth, out, device, lane, image, expected, cert, uart_port, ble):
    out.mkdir()
    source = f"PEER = {str(GATEWAY)!r}\nCERTIFICATE_HEX = {cert.hex()!r}\n"
    source += f"UART_PINS = {UART_PINS[device]!r}\n"
    source += (HERE / ("ble_probe.py" if ble else "probe.py")).read_text(encoding="utf-8")
    report = {"device": device, "lane": lane, "firmware_sha256": expected,
              "certificate_der_sha256": sha256(cert).hexdigest(),
              "validation": "virtual-device validation", "results": []}

    def api(path, payload=None, method=None, **kwargs):
        return request_json(url + path, method=method or ("POST" if payload is not None else "GET"),
                            payload=payload, headers=auth | kwargs.pop("headers", {}), **kwargs)

    raw = image.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"{device} {lane}: firmware SHA-256 mismatch")
    artifact = api("artifacts", method="POST", body=raw,
                   headers={"Content-Type": "application/octet-stream", "X-Artifact-Name": image.name})
    firmware = api("firmware/import", {"device_id": device, "artifact_id": artifact["artifact_id"]})
    flash = raw.ljust((16 if device == "stopwatch" else 8) << 20, b"\xff")
    if firmware["sha256"] != sha256(flash).hexdigest():
        raise RuntimeError("import changed source bytes beyond erased Flash padding")
    report["padded_base_sha256"] = firmware["sha256"]
    report["app_partitions"] = {
        row["label"]: sha256(flash[row["offset"]:row["offset"] + row["size"]]).hexdigest()
        for row in parse_partition_table(flash)["partitions"] if row["type"] == 0
    }
    config = {
        "device_id": device, "runtime": "esp32sim", "program_mode": "uiflow-live",
        "base_firmware_id": firmware["firmware_id"], "expected_base_sha256": firmware["sha256"],
        "network": {"profile": "review-sta", "ssid": "M5-API-SDK", "timeout_seconds": 120,
                    "fixtures": {"dhcp": True, "http": {"port": HTTP_PORT, "routes": ROUTES}}},
    }
    if ble:
        config.update(network=None, ble={"active_scan": True})
    route = None
    uart = None
    try:
        lease = api("sessions", config)
        report["session_id"] = lease["session_id"]
        route = "sessions/" + lease["session_id"]
        ready = wait_running(api, route, 90)
        report["runtime"] = ready["runtime_identity"]
        report["session_firmware_sha256"] = ready["firmware_sha256"]
        if ble:
            report["ble_peer"] = {}
        else:
            try:
                uart = socket.create_connection(("127.0.0.1", uart_port), timeout=3)
                report["uart1"] = []
                worker = threading.Thread(target=serve_uart, args=(uart, report["uart1"]), daemon=True)
                worker.start()
            except OSError as error:
                report["uart1_error"] = str(error)
        source = f"UART_ACTIVE = {uart is not None!r}\n" + source
        (out / "probe.py").write_text(source, encoding="utf-8")
        report["guest_source_sha256"] = sha256(source.encode()).hexdigest()
        payload = {"source": source} if ble else {"files": {
            "main.py": {"encoding": "utf8", "data": source},
            "sdk-fixture.png": {"encoding": "base64", "data": fixture_image()},
        }}
        report["program"] = api(route + "/program", payload | {"expected_execution_id": None}, timeout=150)
        deadline = time.monotonic() + 90
        serial = ""
        offset = 0
        def capture_frame(name):
            try:
                frame, _ = request_bytes(url + route + "/frame.png?max_age_ms=0", headers=auth)
                (out / (name + ".png")).write_bytes(frame)
                report[name] = frame_oracle(frame)
            except Exception as error:
                report[name] = {"error": str(error)}

        while time.monotonic() < deadline:
            page = api(route + f"/serial?offset={offset}&limit=65536")
            offset = page["next_offset"]
            serial += page["data"]
            if "baseline_frame" not in report and '"m5ui.frame_baseline"' in serial:
                capture_frame("baseline_frame")
            if "frame" not in report and '"m5ui.frame_ready"' in serial:
                capture_frame("frame")
            if ble and '"m5ble.Server.AD_payload"' in serial:
                run_ble_peer(api, route, report["ble_peer"])
            if "\nSDK_PROBE_DONE" in serial:
                break
            time.sleep(0.25)
        (out / "serial.txt").write_text(serial, encoding="utf-8")
        report["results"] = marker_rows(serial)
        report["guest_done"] = "\nSDK_PROBE_DONE" in serial
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
        if isinstance(error, HttpError):
            report["http_error_status"] = error.status
    finally:
        if uart:
            with suppress(OSError):
                uart.shutdown(socket.SHUT_RDWR)
            uart.close()
            worker.join(timeout=2)
        if route:
            try:
                if ble:
                    save(out / "ble-events.json", api(route + BLE_EVENTS)["value"])
                include = "manifest,serial,frames,logs," + ("telemetry" if ble else "network")
                evidence, _ = request_bytes(url + route + "/evidence?include=" + include,
                                            headers=auth, timeout=45)
                evidence_file = out / "evidence.zip"
                evidence_file.write_bytes(evidence)
                report["evidence_zip_sha256"] = sha256(evidence).hexdigest()
                with ZipFile(evidence_file) as archive:
                    for name in archive.namelist():
                        if name.endswith(".pcap"):
                            report["pcap_sha256"] = sha256(archive.read(name)).hexdigest()
                        if name == "network/review-sta-fixture.json":
                            report["peer"] = json.loads(archive.read(name))
            except Exception as error:
                report["evidence_error"] = f"{type(error).__name__}: {error}"
            finally:
                try:
                    api(route + "?purge=0", method="DELETE")
                    stopped = api(route)
                    pid = stopped.get("pid")
                    pid_gone = pid is None
                    if pid is not None:
                        try:
                            os.kill(pid, 0)
                        except ProcessLookupError:
                            pid_gone = True
                    report["cleanup"] = {"state": stopped["state"], "pid_gone": pid_gone}
                    with suppress(Exception):
                        report["cleanup"]["network"] = api(route + "/network").get("isolation")
                except Exception as error:
                    report["cleanup_error"] = str(error)
        (apply_ble_oracles if ble else apply_peer_oracles)(report)
        save(out / "report.json", report)
    print(device, lane, report.get("session_id"), report.get("guest_done"), report.get("error", ""), flush=True)
    cleanup = report.get("cleanup", {})
    return bool(report.get("guest_done") and report.get("evidence_zip_sha256")
                and cleanup.get("state") == "stopped" and cleanup.get("pid_gone"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--ble-only", action="store_true")
    parser.add_argument("--uart-port", default=19168, type=int)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--certificate-from", type=Path,
                        help="reuse the disposable keypair from another lane in this replay")
    parser.add_argument("--image", action="append", nargs=4, required=True,
                        metavar=("DEVICE", "LANE", "BIN", "SHA256"))
    args = parser.parse_args()
    if args.port == args.uart_port or any(port not in range(19100, 19300)
                                         for port in (args.port, args.uart_port)):
        parser.error("choose two distinct ports in 19100–19299")
    out = args.out.resolve()
    out.mkdir(parents=True)
    if args.certificate_from:
        for name in ("cert.pem", "key.pem"):
            (out / name).touch(mode=0o600)
            shutil.copyfile(args.certificate_from / name, out / name)
        cert = ssl.PEM_cert_to_DER_cert((out / "cert.pem").read_text(encoding="ascii"))
    else:
        cert = certificate(out)
    (out / "token").touch(mode=0o600)
    (out / "token").write_text(secrets.token_hex(32) + "\n", encoding="ascii")
    auth = {"Authorization": "Bearer " + (out / "token").read_text().strip()}
    url = f"http://127.0.0.1:{args.port}/api/v1/"
    env = os.environ | {"M5_ESP32SIM_UIFLOW_CLOUD": "0"}
    finished = []
    with (out / "service.log").open("wb") as log:
        service = subprocess.Popen([sys.executable, __file__, "serve", str(out), str(args.port), str(0 if args.ble_only else args.uart_port)],
                                   env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(60):
                if service.poll() is not None:
                    raise RuntimeError("Device Service did not bind; see service.log")
                try:
                    request_json(url + "devices", headers=auth, timeout=1)
                    break
                except Exception:
                    time.sleep(0.5)
            else:
                raise RuntimeError("Device Service startup timeout")
            for device, lane, image, expected in args.image:
                if device not in {"stopwatch", "sticks3"} or lane not in {"stock", "rebuild", "candidate"}:
                    parser.error("expected StopWatch/StickS3 and stock/rebuild/candidate lane")
                result_dir = out / f"{device}-{lane}"
                try:
                    finished.append(run_session(url, auth, result_dir, device, lane, Path(image),
                                                expected, cert, args.uart_port, args.ble_only))
                except Exception as error:
                    finished.append(False)
                    failure = f"{type(error).__name__}: {error}"
                    result_dir.mkdir(exist_ok=True)
                    save(result_dir / "runner-error.json", {"error": failure})
                    print(device, lane, failure, flush=True)
        finally:
            service.terminate()
            try:
                service.wait(timeout=20)
            except subprocess.TimeoutExpired:
                service.kill()
                service.wait(timeout=5)
    return 0 if finished and all(finished) else 1


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "serve":
        serve(Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
    else:
        raise SystemExit(main())
