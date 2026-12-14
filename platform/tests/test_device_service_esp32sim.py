import hashlib
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import device_service_esp32sim as runtime
from device_service import DeviceService, DeviceSession, Esp32SimDeviceSession
from device_service_errors import ServiceError
from device_service_input import NAVIGATION_KEYS, board_controls
from device_service_specs import load_device_specs


class Esp32SimTests(unittest.TestCase):
    def test_cloud_endpoints_follow_compiled_uiflow_transports(self):
        vendor = "uiflow2.m5stack.com"
        mqtt = b"mqtt://uiflow2.m5stack.com:1883\0"
        webrepl = b"ws://uiflow2.m5stack.com/ws/realtime?role=device\0"
        other_transports = (
            b"wss://uiflow2.m5stack.com/ws/realtime\0"
            b"https://uiflow2.m5stack.com/\0"
            b"mqtts://uiflow2.m5stack.com:8883\0"
            b"wss://ezdata2.m5stack.com/ws\0"
            b"https://ezdata2.m5stack.com/api/v2/device/registerMac\0"
            b"ws://example.org/ws/realtime\0"
        )
        image = mqtt + other_transports + webrepl
        app_size = len(mqtt) + len(other_transports)
        self.assertEqual(runtime.cloud_egress_endpoints(image, [
            {"type": 0, "offset": 0, "size": app_size},
            {"type": 1, "offset": app_size, "size": len(webrepl)},
        ]), [{"name": vendor, "protocol": "tcp", "port": 1883}])
        self.assertCountEqual(runtime.cloud_egress_endpoints(image, [
            {"type": 0, "offset": 0, "size": len(image)},
        ]), [
            {"name": vendor, "protocol": "tcp", "port": 1883},
            {"name": vendor, "protocol": "tcp", "port": 80},
        ])

    def test_cloud_push_download_is_only_an_exact_tls_sni_grant(self):
        name = "m5stack-cloud-project.oss-cn-shenzhen.aliyuncs.com"
        image = b"mqtt://uiflow2.m5stack.com:1883\0ws://uiflow2.m5stack.com/ws/realtime"
        partitions = [{"type": 0, "offset": 0, "size": len(image)}]
        original = runtime.cloud_egress_endpoints(image, partitions)
        features = {runtime.CLOUD_TLS_SNI_FEATURE}
        self.assertEqual(runtime.cloud_egress_endpoints(image, partitions, features=features), original)
        policy = runtime._cloud_egress_policy()
        enabled = dict(policy, endpoints=[row | {"enabled": True} for row in policy["endpoints"]])
        with patch.object(runtime, "_cloud_egress_policy", return_value=enabled):
            endpoints = runtime.cloud_egress_endpoints(image, partitions, features=features)
            opt_in = runtime.cloud_push_download_endpoint()
        scoped = {"name": name, "protocol": "tcp", "port": 443, "require_tls_sni": True}
        self.assertEqual(endpoints, original)
        self.assertEqual(opt_in, scoped)
        resolve = Mock(return_value=["93.184.215.14"])
        binding, _ = runtime.pin_cloud_egress([opt_in], resolve=resolve, external_route=lambda _: True, max_grants=1)
        self.assertEqual(binding["grants"], [{**scoped, "address": "93.184.215.14"}])
        resolve.assert_called_once_with(name)
        with patch.object(runtime, "_cloud_egress_policy", return_value={
            "endpoints": [scoped | {"enabled": False}],
        }):
            self.assertIsNone(runtime.cloud_push_download_endpoint())

    def test_cloud_grant_budget_preserves_the_broker_and_counts_unresolved_names(self):
        broker = "uiflow2.m5stack.com"
        oss = "m5stack-cloud-project.oss-cn-shenzhen.aliyuncs.com"
        endpoints = [
            {"name": oss, "protocol": "tcp", "port": 443, "require_tls_sni": True},
            *({"name": broker, "protocol": "tcp", "port": port} for port in (1883, 80)),
        ]
        installation = runtime.Installation(Path("/asset/esp32sim"), Path("/asset/rom"), Path("/asset/manifest"))
        board = runtime.BOARDS["cores3"]
        for broker_count, oss_count, expected_oss, reason in (
            (12, 9, 8, "grant_budget_truncated"),
            (16, 0, 0, "grant_budget_exhausted"),
            (15, 0, 0, None),
        ):
            with self.subTest(broker_count=broker_count, oss_count=oss_count):
                broker_ips = [f"93.184.215.{index + 1}" for index in range(broker_count)]
                oss_ips = [f"93.184.216.{index + 1}" for index in range(oss_count)]
                lookup = Mock(side_effect={broker: broker_ips, oss: oss_ips}.__getitem__)
                binding, _ = runtime.pin_cloud_egress(endpoints, resolve=lookup, external_route=lambda _: True)
                grants = binding["grants"]
                self.assertCountEqual(
                    [(row["address"], row["port"]) for row in grants if row["name"] == broker],
                    [(ip, port) for ip in broker_ips for port in (1883, 80)],
                )
                self.assertEqual(sum(row["name"] == oss for row in grants), expected_oss)
                unresolved = [oss] if reason is None else []
                self.assertEqual(binding["unresolved_names"], unresolved)
                self.assertEqual(binding.get("grant_omissions", []),
                                 [{"name": oss, "reason": reason}] if reason else [])
                if broker_count == 16:
                    lookup.assert_called_once_with(broker)
                network = {"profile": "esp32sim-sta", "mode": "allowlist", "ssid": "fixture", "psk": "",
                           "policy": binding, "cloud_flash_measurements": [(0, 4096, "ab" * 32)]}
                command = runtime.spawn_command(installation, board, 12, Path("/session/flash"), network=network,
                                                station_mac="02:00:00:00:00:01")
                rules = [command[index + 1] for index, arg in enumerate(command) if arg == "--net-allow"]
                self.assertEqual(len(rules), 2 * broker_count + expected_oss + len(unresolved))
                self.assertLessEqual(len(rules), runtime.MAX_CLOUD_GRANTS)
                self.assertTrue(all(rule.startswith(broker + ",") for rule in rules[:2 * broker_count]))
                if broker_count == 16:
                    binding["unresolved_names"].append(oss)
                    with self.assertRaisesRegex(ValueError, "grant budget exceeded"):
                        runtime.spawn_command(installation, board, 12, Path("/session/flash"), network=network,
                                              station_mac="02:00:00:00:00:01")

    def test_native_egress_audit_keeps_sni_outcome_without_guest_hostname(self):
        row = {"guest_us": 9, "dest_ip": "93.184.215.14", "dest_port": 443, "dns_names": ["cloud.example"],
               "decision": "allowed", "reason": "allowlisted_sni", "sni": "matched"}
        denied = {"guest_us": 10, "dest_ip": "93.184.215.14", "dest_port": 443, "dns_names": ["cloud.example"],
                  "decision": "denied", "reason": "sni_mismatch"}
        report = {"allowed": 1, "denied": 1, "attempts": [row, denied | {"client_hello": "discarded"}]}
        self.assertEqual(runtime.parse_tcp_egress_audit(report), ({"allowed": 1, "denied": 1}, [row, denied]))
        self.assertIsNone(runtime.parse_tcp_egress_audit(report | {"attempts": [row | {"sni": "guest.example"}]}))
        self.assertIsNone(runtime.parse_tcp_egress_audit(report | {"attempts": [denied | {"sni": "matched"}]}))
        capacity = denied | {"reason": "sni_capacity"}
        self.assertEqual(runtime.parse_tcp_egress_audit(report | {"attempts": [capacity]})[1], [capacity])

    def test_an_operator_stamped_policy_is_the_only_admission_source(self):
        policy = json.loads(runtime.CLOUD_EGRESS_POLICY.read_text())
        self.assertFalse(runtime.recognizes_cloud_image("cores3", "00" * 32))
        stamped = dict(policy, official_images={"cores3": {"11" * 32: "stamped deployment"}})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "policy.json"
            path.write_text(json.dumps(stamped))
            with patch.dict(os.environ, {"M5_ESP32SIM_UIFLOW_CLOUD_POLICY": str(path)}):
                self.assertTrue(runtime.recognizes_cloud_image("cores3", "11" * 32))
                self.assertFalse(runtime.recognizes_cloud_image("cores3", "22" * 32))
                self.assertFalse(runtime.recognizes_cloud_image("nanoc6", "11" * 32))
                path.write_text(json.dumps(dict(stamped, endpoints={})))
                with self.assertRaises(ValueError):
                    runtime._cloud_egress_policy()

    def test_cloud_resolver_pins_only_complete_public_gateway_answers(self):
        endpoint = {"name": "cloud.example", "protocol": "tcp", "port": 1883}
        resolve = Mock(return_value=["93.184.215.14", "93.184.215.14"])
        self.assertEqual(runtime.pin_cloud_egress([endpoint], resolve=resolve, external_route=lambda _: True),
                         ({"grants": [{**endpoint, "address": "93.184.215.14"}], "unresolved_names": []}, {}))
        resolve.assert_called_once_with("cloud.example")
        unresolved = ({"grants": [], "unresolved_names": ["cloud.example"]}, {})
        for address in ("127.0.0.1", "10.0.2.2", "192.168.1.4", "169.254.169.254",
                        "168.63.129.16", "100.100.100.200", "198.18.0.45", "::ffff:127.0.0.1"):
            with self.subTest(address=address):
                self.assertEqual(runtime.pin_cloud_egress(
                    [endpoint], resolve=lambda _: ["93.184.215.14", address], external_route=lambda _: True,
                ), unresolved)
        self.assertEqual(runtime.pin_cloud_egress(
            [endpoint], resolve=resolve, external_route=lambda _: False,
        ), unresolved)
        resolve.side_effect = OSError("DNS unavailable")
        self.assertEqual(runtime.pin_cloud_egress([endpoint], resolve=resolve), unresolved)

    def test_doh_only_pins_terminal_addresses_from_the_queried_chain(self):
        name = "Cloud.Example"
        addresses = [{"name": "outside.example.", "type": 1, "data": "1.1.1.1"},
                     {"name": "final.example.", "type": 1, "data": "93.184.215.14"}]
        alias = {"name": "cloud.example.", "type": 5, "data": "Next.Example."}
        second = {"name": "next.example.", "type": 5, "data": "final.example."}
        self.assertEqual(runtime._cloud_a_answers(name, [second, *addresses, alias]), ["93.184.215.14"])
        self.assertEqual(runtime._cloud_a_answers(name, addresses), [])
        self.assertEqual(runtime._cloud_a_answers(name, [
            alias, {**second, "data": "cloud.example."}, *addresses,
        ]), [])
        self.assertEqual(runtime._cloud_a_answers(name, [
            alias, {**alias, "data": "outside.example."}, second, *addresses,
        ]), [])
        self.assertEqual(runtime._cloud_a_answers(name, [
            alias, second, *addresses, {**addresses[0], "name": "Cloud.Example."},
        ]), [])

    def test_executable_measurement_includes_all_app_slots_without_ota_state_or_vfs(self):
        image = bytes(0x10000)
        table = {"valid": True, "offset": 0x8000, "partitions": [
            {"type": 0, "subtype": 0, "offset": 0xB000, "size": 0x1000},
            {"type": 0, "subtype": 0x10, "offset": 0xC000, "size": 0x1000},
            {"type": 1, "subtype": 0, "offset": 0x9000, "size": 0x2000},
            {"type": 1, "subtype": 0x81, "offset": 0xD000, "size": 0x3000},
        ]}
        expected = runtime.cloud_flash_measurements(image, table)
        self.assertEqual([row[:2] for row in expected],
                         [(0, 0x9000), (0xB000, 0x1000), (0xC000, 0x1000)])
        for offset in (0x1000, 0x8000, 0xB007, 0xC000, 0xD000):
            with self.subTest(offset=offset):
                changed = image[:offset] + b"A" + image[offset + 1:]
                measured = runtime.cloud_flash_measurements(changed, table)
                self.assertEqual(measured == expected, offset == 0xD000)
        # The OTA selection sector is boot state: a selection write keeps the same executable set.
        selected = image[:0x9000] + b"\x01\x00\x00\x00" * 1024 + image[0xA000:]
        self.assertEqual(runtime.cloud_flash_measurements(selected, table), expected)

    def test_cloud_resolver_runs_once_per_name_for_multiple_ports(self):
        endpoints = [{"name": "cloud.example", "protocol": "tcp", "port": port} for port in (80, 1883)]
        lookup = Mock(return_value=["93.184.215.14"])
        binding, _ = runtime.pin_cloud_egress(endpoints, resolve=lookup, external_route=lambda _: True)
        self.assertEqual(binding["grants"], [{**endpoint, "address": "93.184.215.14"} for endpoint in endpoints])
        lookup.assert_called_once_with("cloud.example")

    def test_cloud_resolver_list_parses_defaults_override_and_legacy_policy(self):
        default = ["https://dns.google/resolve", "https://cloudflare-dns.com/dns-query",
                   "https://dns.alidns.com/resolve"]
        with patch.dict(os.environ, clear=True):
            self.assertEqual(runtime._cloud_dns_resolvers(), default)
            with patch.object(runtime, "_cloud_egress_policy", return_value={"resolver_https": default[0]}):
                self.assertEqual(runtime._cloud_dns_resolvers(), default[:1])
        for value, expected in (
            (f" {default[1]}, ,{default[0]} ", [default[1], default[0]]),
            (default[1], default[1:2]), ("", [""]), (" , ", []),
        ):
            with self.subTest(value=value), patch.dict(os.environ, {"M5_ESP32SIM_UIFLOW_DNS_HTTPS": value}):
                self.assertEqual(runtime._cloud_dns_resolvers(), expected)

    def test_cloud_resolver_fallback_after_hanging_hostname_lookup_or_private_answer(self):
        endpoint = {"name": "cloud.example", "protocol": "tcp", "port": 1883}
        with tempfile.TemporaryDirectory() as directory:
            trace = Path(directory) / "resolver-order"
            (Path(directory) / "sitecustomize.py").write_text(
                "import http.client, json, socket, time\n"
                "from pathlib import Path\n"
                "class Resolver:\n"
                "    def __init__(self, host, port, timeout):\n"
                "        self.host = host\n"
                "    def request(self, method, target, headers):\n"
                "        assert (method, target, headers) == (\n"
                "            'GET', '/resolve?name=cloud.example&type=A', {'Accept': 'application/dns-json'})\n"
                f"        with Path({str(trace)!r}).open('a') as stream:\n"
                "            print(self.host, file=stream)\n"
                "        if self.host == 'hang.example':\n"
                "            socket.getaddrinfo(self.host, None)\n"
                "    status = 200\n"
                "    def getresponse(self):\n"
                "        return self\n"
                "    def read(self, limit):\n"
                "        answers = [{'name': 'cloud.example.', 'type': 1, 'data': '93.184.215.14'}]\n"
                "        if self.host == 'private.example':\n"
                "            answers = [{'name': 'cloud.example.', 'type': 1, 'data': '10.0.2.2'}, *answers]\n"
                "        return json.dumps({'Status': 0, 'Answer': answers}).encode()\n"
                "    def close(self):\n"
                "        pass\n"
                "http.client.HTTPSConnection = Resolver\n"
                "socket.getaddrinfo = lambda *args: time.sleep(20)\n"
            )
            for first in ("hang.example", "private.example"):
                resolvers = [first, "good.example", "unused.example"]
                with self.subTest(first=first), patch.dict(os.environ, {
                    "PYTHONPATH": directory,
                    "M5_ESP32SIM_UIFLOW_DNS_HTTPS": ",".join(f"https://{host}/resolve" for host in resolvers),
                }), patch.object(runtime, "CLOUD_DNS_DEADLINE_SECONDS", 2):
                    trace.write_text("")
                    route = Mock(return_value=True)
                    start = time.monotonic()
                    binding, indices = runtime.pin_cloud_egress([endpoint], external_route=route)
                    self.assertLess(time.monotonic() - start, 2)
                    self.assertEqual(binding["grants"], [{**endpoint, "address": "93.184.215.14"}])
                    self.assertEqual(indices, {"cloud.example": 2})
                    self.assertEqual(trace.read_text().splitlines(), resolvers[:2])
                    route.assert_called_once_with(runtime.ipaddress.IPv4Address("93.184.215.14"))

    def test_cloud_resolver_hanging_tls_and_no_network_fail_closed(self):
        endpoint = {"name": "cloud.example", "protocol": "tcp", "port": 1883}
        unresolved = ({"grants": [], "unresolved_names": ["cloud.example"]}, {})
        route = Mock()
        with socket.socket() as stub:
            for port in range(19100, 19300):
                try:
                    stub.bind(("127.0.0.1", port))
                    break
                except OSError:
                    continue
            else:
                self.fail("no free resolver fixture port")
            resolver = f"https://127.0.0.1:{port}/resolve"
            with patch.dict(os.environ, {"M5_ESP32SIM_UIFLOW_DNS_HTTPS": f"{resolver},{resolver}"}), \
                    patch.object(runtime, "CLOUD_DNS_DEADLINE_SECONDS", 1.5):
                # No listening socket: the HTTPS path has no network service.
                self.assertEqual(runtime.pin_cloud_egress([endpoint], external_route=route), unresolved)
                stub.listen()
                start = time.monotonic()
                self.assertEqual(runtime.pin_cloud_egress([endpoint], external_route=route), unresolved)
                self.assertLess(time.monotonic() - start, 2)
                # The connection got as far as TLS, and the subprocess was reaped.
                stub.settimeout(1)
                for _ in range(2):
                    connection, _ = stub.accept()
                    with connection:
                        connection.settimeout(1)
                        self.assertTrue(connection.recv(8192))
                        self.assertEqual(connection.recv(1), b"")
        route.assert_not_called()

    def test_cloud_launcher_disables_pcap_and_accepts_only_pinned_grants(self):
        self.assertIn(runtime.CLOUD_EGRESS_FEATURE, json.loads(runtime.LOCK.read_text())["service_features"])
        installation = runtime.Installation(Path("/asset/esp32sim"), Path("/asset/rom"), Path("/asset/manifest"))
        network = {"profile": "esp32sim-sta", "mode": "allowlist", "ssid": "fixture", "psk": "",
                   "policy": {"grants": [{"name": "cloud.example", "protocol": "tcp",
                                           "port": 1883, "address": "93.184.215.14"}]}}
        board = runtime.BOARDS["cores3"]
        with self.assertRaisesRegex(ValueError, "session MAC"):
            runtime.spawn_command(installation, board, 12, Path("/session/flash"), network=network)
        with self.assertRaisesRegex(ValueError, "measured executable Flash"):
            runtime.spawn_command(installation, board, 12, Path("/session/flash"), network=network,
                                  station_mac="02:00:00:00:00:01")
        digest = "ab" * 32
        network["cloud_flash_measurements"] = [(0, 4096, digest)]
        command = runtime.spawn_command(installation, board, 12, Path("/session/flash"), network=network,
                                        station_mac="02:00:00:00:00:01")
        self.assertEqual(command[command.index("--net-flash-region") + 1], f"0,4096,{digest}")
        self.assertEqual(command[command.index("--net") + 1], "allowlist")
        self.assertEqual(command[command.index("--net-allow") + 1], "cloud.example,93.184.215.14,tcp,1883")
        network["policy"]["grants"][0].update(port=443, require_tls_sni=True)
        scoped = runtime.spawn_command(installation, board, 12, Path("/session/flash"), network=network,
                                       station_mac="02:00:00:00:00:01")
        self.assertEqual(scoped[scoped.index("--net-allow") + 1], "cloud.example,93.184.215.14,tcp,443,tls-sni")
        network["policy"] = {"grants": [], "unresolved_names": ["cloud.example"]}
        fallback = runtime.spawn_command(installation, board, 12, Path("/session/flash"), network=network,
                                         station_mac="02:00:00:00:00:01")
        self.assertEqual(fallback[fallback.index("--net-allow") + 1], "cloud.example")
        self.assertNotIn("--hostfwd", command)
        self.assertNotIn("--pcap", command)
        with self.assertRaises(ServiceError):
            runtime.parse_network({"mode": "allowlist", "policy": network["policy"]})

    def test_default_station_requires_a_modeled_radio_and_pinned_restricted_transport(self):
        for device, enabled in (("cores3", True), ("core2", True), ("nanoc6", True),
                                ("tab5", True), ("corep4x", False), ("corematrix", False),
                                ("timercamera", True), ("m5stick", False), ("stickt2", False)):
            with self.subTest(device=device):
                board = runtime.BOARDS[device]
                self.assertEqual(board.supports_default_station(["net-restricted"]), enabled)
                self.assertFalse(board.supports_default_station([]))
        self.assertEqual(runtime.parse_network(None, restricted_supported=True), {})

    def test_corematrix_station_admits_default_and_explicit_offline_with_c61_feature(self):
        service = DeviceService.__new__(DeviceService)
        spec = SimpleNamespace(id="corematrix")
        board = runtime.BOARDS[spec.id]
        features = ["net-restricted", runtime.C61_STATION_FEATURE]
        self.assertFalse(board.has_review_sta_radio)
        self.assertFalse(board.supports_default_station(features[1:]))
        policy, default = service._native_session_network(spec, board, features, {}, False)
        self.assertTrue(default)
        self.assertEqual(policy["mode"], "restricted")
        self.assertEqual(service._native_session_network(spec, board, features, {"network": None}, False), ({}, False))
        with self.assertRaisesRegex(ServiceError, "network is unavailable on CoreMatrix"):
            service._native_session_network(spec, board, features[:1], {"network": {"mode": "restricted"}}, False)

    def test_corep4x_station_requires_the_a172_variant(self):
        service = DeviceService.__new__(DeviceService)
        spec = SimpleNamespace(id="corep4x")
        bare = runtime.BOARDS[spec.id]
        assembled = runtime.BOARD_VARIANTS[spec.id]["a172"]
        features = ["net-restricted", runtime.COREP4X_A172_FEATURE]
        network = {"network": {"mode": "restricted"}}
        self.assertEqual(service._native_session_network(spec, bare, features, {}, False), ({}, False))
        with self.assertRaisesRegex(ServiceError, "runtime_variant=a172"):
            service._native_session_network(spec, bare, features, network, False)
        with self.assertRaisesRegex(ServiceError, "requires the pinned runtime"):
            service._native_session_network(spec, assembled, features[:1], network, False)
        policy, default = service._native_session_network(spec, assembled, features, {}, False)
        self.assertTrue(default)
        self.assertEqual(policy["mode"], "restricted")
        offline, default = service._native_session_network(spec, assembled, features, {"network": None}, False)
        self.assertEqual((offline, default), ({}, False))
        installation = runtime.Installation(Path("/asset/esp32sim"), Path("/asset/roms") / runtime.ROM_NAME,
                                            Path("/asset/runtime.json"))
        flash = Path("/session/flash")
        self.assertNotIn("--coproc", runtime.spawn_command(installation, bare, 12, flash))
        for config in (offline, policy):
            command = runtime.spawn_command(installation, assembled, 12, flash, network=config)
            sidecar = command[command.index("--coproc") + 1]
            self.assertIn(",flash=/asset/corep4x-a172/corep4x-a172-2.12.9.bin", sidecar)
            self.assertNotIn("stub=", sidecar)
            self.assertEqual("--wifi" in command, bool(config))

    def test_native_unit_admission_preflight(self):
        service = DeviceService.__new__(DeviceService)
        service._stop = threading.Event()
        installation = Mock()
        service.specs = {"cores3": SimpleNamespace(
            default_runtime="esp32sim", supported=True, esp32sim_installation=installation,
        )}
        row = {"id": "stick", "unit_id": "joystick2", "port_id": "port-a"}
        request = {"device_id": "cores3", "units": [row]}
        for extra, message in (
            ({"runtime_variant": "dual-kmeter"}, "Dual Kmeter"),
            ({"units": [row | {"unit_id": "pir"}]}, "units"),
        ):
            with self.subTest(extra=extra), self.assertRaisesRegex(ServiceError, message) as caught:
                service.create_session(request | extra)
            self.assertEqual((caught.exception.code, caught.exception.status), ("units_not_supported", 409))
        installation.identity.assert_not_called()
        installation.identity.return_value = {"service_features": []}
        for options in ({}, {"runtime": "esp32sim"}):
            with self.subTest(options=options), self.assertRaisesRegex(ServiceError, "lacks Port A") as caught:
                service.create_session(request | options)
            self.assertEqual((caught.exception.code, caught.exception.status), ("units_not_supported", 409))
        self.assertEqual(installation.identity.call_count, 2)

    def test_native_unit_input_preserves_permission_and_instance_errors(self):
        session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        session._check_cancelled = Mock()
        session.units = [{"id": "attached"}]
        with patch.object(DeviceSession, "_require_runtime_permission") as permission:
            for unit, code, status in (
                ("missing", "unknown_unit_instance", 404),
                ("attached", "unit_input_not_supported", 409),
            ):
                with self.assertRaises(ServiceError) as caught:
                    session.unit_input({"id": unit, "values": {}})
                self.assertEqual((caught.exception.code, caught.exception.status), (code, status))
            permission.assert_called_with(session, "input.write")
            session._check_cancelled.side_effect = ServiceError("cancelled", "Cancelled", 409)
            permission.reset_mock()
            with self.assertRaisesRegex(ServiceError, "Cancelled"):
                session.unit_input({"id": "attached", "values": {}})
            permission.assert_not_called()
            permission.side_effect = ServiceError("forbidden", "Denied", 403)
            session._check_cancelled.side_effect = None
            with self.assertRaisesRegex(ServiceError, "Denied"):
                session.unit_input({"id": "missing", "values": {}})

    def test_launch_serializes_native_unit_fixtures(self):
        cases = (
            ("joystick2", {"x-position": 1234, "y-position": 2345, "button-pressed": True}, "joystick2,1234,2345,true"),
            ("ncir2", {"object-c": -12.25, "chip-c": 31.5}, "ncir2,-1225,3150,false"),
            ("ncir2", {"object-c": 380}, "ncir2,32767,2500,false"),
            ("4relay", {}, "4relay,0,0,false"),
        )
        with tempfile.TemporaryDirectory() as path:
            session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
            session.board = runtime.BOARDS["core2"]
            session.spec = SimpleNamespace(id="core2", esp32sim_installation=Mock())
            session.spec.esp32sim_installation.identity.return_value = {}
            session.virtual_flash = Path(path) / "flash"
            session.stdout_path, session.stderr_path = Path(path) / "out", Path(path) / "err"
            session.flash_info = {}
            session.storage_config = {}
            session.network_config = {}
            session._camera = session._mic = session._capture_speaker = session._ble_config = None
            session._usb_msc_image_artifact_id = None
            session._unix_wifi_peer = session._radio_slot = session.hci_port = session.control = None
            session.program_transport = session.storage_info = False
            session._persist_session = session._check_cancelled = Mock()
            for unit, initial, argument in cases:
                session.units = [{"unit_id": unit, "initial": initial}]
                with (self.subTest(unit=unit, initial=initial),
                      patch.object(runtime, "spawn_command", return_value=["esp32sim"]),
                      patch("device_service.subprocess.Popen", side_effect=OSError("record launch")) as spawn,
                      self.assertRaisesRegex(OSError, "record launch")):
                    session._launch()
                self.assertEqual(spawn.call_args.args[0][:3], ["esp32sim", "--port-a-unit", argument])

    def test_session_state_samples_only_a_supported_live_runtime(self):
        session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        session._lock = threading.RLock()
        session._stop_event = threading.Event()
        session.state = "running"
        session.snapshot = Mock(return_value={"session_id": "lease", "state": "running"})
        session.flash_info = {"runtime_identity": {"service_features": ["guest-progress"]}}
        session.control = Mock()
        sample = {
            "schema_version": 1, "source": "runtime", "kind": "retired_instructions",
            "value": 26, "cores": [{"id": 0, "retired": 17}, {"id": 1, "retired": 9}],
            "virtual_time_ns": 93, "reset_count": 1, "last_reset_reason": 12,
        }
        session.control.request.return_value = {"ok": True, "value": sample}
        self.assertEqual(session.session_state(), {
            "session_id": "lease", "state": "running", "guest_progress": sample,
            "reset_count": 1, "reset_reason": 12,
        })
        session.control.request.assert_called_once_with("guest-progress")

        session.snapshot.return_value = {"session_id": "lease", "state": "running"}
        session.control.request.return_value = {"ok": True, "value": sample | {"value": True}}
        self.assertNotIn("guest_progress", session.session_state())
        session.control.request.side_effect = ServiceError("runtime_control_unavailable", "timed out", 503)
        self.assertNotIn("guest_progress", session.session_state())

        session.control.request.reset_mock()
        session._stop_event.set()
        self.assertNotIn("guest_progress", session.session_state())
        session._stop_event.clear()
        session.flash_info = {"runtime_identity": {"service_features": ["state-snapshot"]}}
        self.assertNotIn("guest_progress", session.session_state())
        session.control.request.assert_not_called()

        qemu = DeviceSession.__new__(DeviceSession)
        qemu.runtime = "qemu"
        qemu.snapshot = Mock(return_value={"session_id": "qemu-lease", "state": "running"})
        self.assertNotIn("guest_progress", qemu.session_state())

    def test_slow_guest_progress_allows_input_and_discards_reply_after_stop(self):
        session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        session._lock = threading.RLock()
        session._stop_event = threading.Event()
        session.state = "running"
        session.snapshot = lambda: {"state": session.state}
        session.flash_info = {"runtime_identity": {"service_features": ["guest-progress"]}}
        session.board = SimpleNamespace(is_tab5=False)
        session.control = Mock()
        session.validate_input = Mock(return_value={"op": "touch", "args": (1, 2), "settle_seconds": 0})
        session._require_runtime_permission = Mock(return_value=None)
        session._record_event = Mock()
        session._stop_request_lock = threading.Lock()
        session._lifecycle_lock = threading.Lock()
        session._stop_complete = threading.Event()
        session._stop_purge = False
        session._stop_retain_flash = None
        session._stop_intent_version = 0
        session._purged_snapshot = None
        session._preview_frames = Mock()

        def finish_stop(**options):
            with session._lock:
                session.state = "stopped"
                return session.snapshot()

        session._finish_stop = finish_stop
        started = threading.Event()
        release = threading.Event()
        result = []

        def request(op, args=()):
            if op == "guest-progress":
                started.set()
                if not release.wait(5):
                    raise AssertionError("test did not release the guest progress request")
                return {"ok": True, "value": {
                    "schema_version": 1, "source": "runtime", "kind": "retired_instructions",
                    "value": 1, "cores": [{"id": 0, "retired": 1}],
                    "virtual_time_ns": 2, "reset_count": 0, "last_reset_reason": None,
                }}

        session.control.request.side_effect = request
        reader = threading.Thread(target=lambda: result.append(session.session_state()))
        reader.start()
        try:
            self.assertTrue(started.wait(2))
            self.assertTrue(session._lock.acquire(timeout=1), "sampling held the session lock")
            try:
                session.inject({})
                session.control.request.assert_any_call("touch", (1, 2))
                self.assertEqual(session.stop(retain_flash=False), {"state": "stopped"})
            finally:
                session._lock.release()
        finally:
            release.set()
            reader.join(timeout=5)
        self.assertEqual(result, [{"state": "stopped"}])

    def test_tab5_camera_fixture_reaches_p4_runtime(self):
        self.assertIn("tab5", runtime.CAMERA_DEVICES)
        installation = runtime.Installation(Path("/asset/esp32sim"), Path("/asset/rom"), Path("/asset/manifest"))
        image = Path("/session/scene.ppm")
        board = runtime.TAB5_PANELS["auto"]
        with patch.object(runtime, "p4_rom_name", return_value=runtime.P4_ROM_NAME):
            command = runtime.spawn_command(installation, board, 12, Path("/session/flash"), cam=image)
        self.assertEqual(command[command.index("--board") + 1], "m5stack-tab5-auto")
        self.assertEqual(command[command.index("--cam-image") + 1], str(image))

    def test_tab5_advertises_programming_only_on_esp32sim(self):
        service = DeviceService.__new__(DeviceService)
        service.specs = load_device_specs()
        service.tab5_dsi_board_overrides = {}
        service.tab5_dsi_board = None
        service.tab5_dsi_emulator = ""
        with patch.object(runtime.Installation, "ready", return_value=True):
            self.assertEqual(service.get_device("tab5")["program_features"]["runtimes"], ["esp32sim"])
            with patch.dict("os.environ", {"M5_SERVICE_LEGACY_REVIEW_CATALOG": "1"}):
                row = service.get_device("tab5")
                self.assertEqual(row["runtime"], "esp32sim")
                self.assertEqual(row["program_modes"], ["uiflow-live"])
                self.assertEqual(set(row["runtimes"]), {"esp32sim"})
                self.assertEqual(service.get_device_capabilities("tab5")["runtime"]["default_mode"], "esp32sim")

    def test_catalog_selects_native_runtime_only_for_the_migrated_boards(self):
        selected = {name: spec.default_runtime for name, spec in load_device_specs().items()}
        self.assertEqual({name for name, value in selected.items() if value == "esp32sim"}, {
            "core2", "cores3", "cardputer", "cardputer-adv", "dial", "m5stick", "stickt2",
            "atomu", "atom-echo", "atom-lite", "atom-matrix", "atom-matrix-v11",
            "atoms3", "atoms3r", "nanoc6", "nesso-n1", "paperdiy", "papermono", "papers3", "stamplc",
            "stickc", "stickc-plus", "stickc-plus2", "stickc-plus-se",
            "atom-echos3r", "atoms3-lite", "atoms3r-cam", "atoms3r-m12", "atoms3u", "basic-v27",
            "papercolor", "stackchan", "tab5", "corep4x", "corematrix", "sticks3", "stopwatch", "tough", "fire-v26", "unit-c6l", "m5go-v26", "m5paper", "chain-captain", "timercamera",
        })
        self.assertEqual(set(runtime.BOARDS), set(selected) - {"cardputer-zero"})
        self.assertEqual(runtime.BOARD_VARIANTS["basic-v27"]["flash-4mb"].flash, 4 << 20)
        self.assertEqual(runtime.BOARD_VARIANTS["core2"]["axp192"].name, "m5stack-core2-axp192")
        self.assertEqual(runtime.BOARDS["stopwatch"].size, (466, 466))

    def test_native_only_defaults_advertise_their_session_capabilities(self):
        service = DeviceService.__new__(DeviceService)
        service.specs = load_device_specs()
        for dev in ("m5stick", "stickt2", "corematrix", "tough"):
            with self.subTest(device=dev), patch.object(runtime.Installation, "ready", return_value=True):
                row = service.get_device(dev)
                self.assertTrue(row["creatable"])
                self.assertIsNone(row["reason"])
                for feature in ("flash", "serial", "screenshot", "input"):
                    self.assertTrue(row["features"][feature], feature)
                caps = service.get_device_capabilities(dev)
                self.assertEqual(caps["model_status"], "supported")
                self.assertEqual(caps["runtime"]["default_mode"], "esp32sim")

    def test_provisioning_requests_reach_native_for_both_boards(self):
        service = DeviceService.__new__(DeviceService)
        service._stop = threading.Event()
        service.specs = load_device_specs()
        for device, profile in (("sticks3", runtime.STICKS3_PROVISION_PROFILE),
                                ("stopwatch", runtime.STOPWATCH_PROVISION_PROFILE)):
            with self.subTest(device=device), patch.object(runtime.Installation, "identity",
                    side_effect=ServiceError("native_selected", "test preflight", 503)) as identity:
                with self.assertRaises(ServiceError) as ordinary:
                    service.create_session({"device_id": device, "network": {"profile": profile}})
                self.assertEqual(ordinary.exception.code, "native_selected")
                identity.assert_called_once_with(runtime.BOARDS[device])

    def test_saved_stopwatch_nvs_admits_its_default_partition_label(self):
        from device_service import STOPWATCH_SAVED_NVS_FIXTURE

        service = DeviceService.__new__(DeviceService)
        service._stop = threading.Event()
        service.specs = load_device_specs()
        with patch.object(runtime.Installation, "identity",
                          side_effect=ServiceError("native_selected", "test preflight", 503)) as identity:
            with self.assertRaises(ServiceError) as ordinary:
                service.create_session({
                    "device_id": "stopwatch",
                    "network": {"profile": "review-sta"},
                    "nvs": {"image_artifact_id": STOPWATCH_SAVED_NVS_FIXTURE["image_artifact_id"]},
                })
            self.assertEqual(ordinary.exception.code, "native_selected")
            identity.assert_called_once_with(runtime.BOARDS["stopwatch"])

    def test_native_c6_ble_is_opt_in_and_bound_to_the_installed_runtime(self):
        board = runtime.BOARDS["nanoc6"]
        installation = runtime.Installation(Path("/asset/esp32sim"), Path("/asset/rom"), Path("/asset/manifest"))
        default = runtime.spawn_command(installation, board, 12, Path("/session/flash"))
        self.assertNotIn("--ble", default)
        for config, flags in [
            ({}, ["--ble", "full", "--ble-observe"]),
            ({"active_scan": True}, ["--ble", "full", "--ble-observe", "--ble-scan"]),
        ]:
            parsed = runtime.parse_ble_execution(config, board=board)
            cmd = runtime.spawn_command(installation, board, 12, Path("/session/flash"), ble=parsed)
            self.assertEqual(cmd, default + flags)
        for bad in (None, [], {"active_scan": 1}, {"hci": True}):
            with self.assertRaises(ServiceError) as invalid:
                runtime.parse_ble_execution(bad, board=board)
            self.assertEqual(invalid.exception.code, "invalid_ble")
        for unsupported in (None, runtime.BOARDS["dial"]):
            with self.assertRaises(ServiceError) as mismatch:
                runtime.parse_ble_execution({}, board=unsupported)
            self.assertEqual(mismatch.exception.code, "not_supported_on_runtime")

    def test_s3_ble_is_opt_in_on_supported_boards(self):
        installation = runtime.Installation(Path("/asset/esp32sim"), Path("/asset/rom"), Path("/asset/manifest"))
        for device in ("cores3", "sticks3", "stopwatch"):
            with self.subTest(device=device):
                board = runtime.BOARDS[device]
                self.assertEqual(runtime.ble_feature(board), runtime.S3_BLE_LINK_FEATURE)
                ble = runtime.parse_ble_execution({"active_scan": True}, board=board)
                flash = Path("/session/flash")
                default = runtime.spawn_command(installation, board, 12, flash)
                self.assertNotIn("--ble", default)
                self.assertEqual(runtime.spawn_command(installation, board, 12, flash, ble=ble),
                                 default + ["--ble", "full", "--ble-observe", "--ble-scan"])

    def test_hid_command_is_only_available_in_s3_ble_sessions(self):
        session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        session._ble_config = {}
        request = {"kind": "ble", "action": "subscribe-hid"}
        for device in ("cores3", "sticks3", "stopwatch"):
            with self.subTest(device=device):
                session.board = runtime.BOARDS[device]
                self.assertEqual(session.validate_input(request)["args"], ["subscribe-hid"])
        with self.assertRaises(ServiceError) as invalid:
            session.validate_input(request | {"extra": True})
        self.assertEqual(invalid.exception.code, "invalid_input")
        with self.assertRaises(ServiceError) as unsupported_encryption:
            session.validate_input({"kind": "ble", "action": "encrypt-test-bond"})
        self.assertEqual(unsupported_encryption.exception.code, "unsupported_input")
        session.board = runtime.BOARDS["nanoc6"]
        with self.assertRaises(ServiceError) as unsupported:
            session.validate_input(request)
        self.assertEqual(unsupported.exception.code, "unsupported_input")

    def test_c6_ble_input_requires_opt_in_and_validates_command_before_runtime(self):
        session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        session.board = runtime.BOARDS["nanoc6"]
        session._ble_config = None
        with self.assertRaises(ServiceError) as disabled:
            session.validate_input({"kind": "ble", "action": "connect"})
        self.assertEqual(disabled.exception.code, "unsupported_input")
        session._ble_config = {"active_scan": True}
        request = {"kind": "ble", "action": "connect"}
        self.assertEqual(session.validate_input(request),
                         {"kind": "ble", "op": "ble-command", "args": ["connect"], "settle_seconds": 0})
        uuid = "4fafc201-1fb5-459e-8fcc-c5c9c331914b"
        read = {"kind": "ble", "action": "read-uuid", "service": uuid, "characteristic": uuid}
        self.assertEqual(session.validate_input(read)["args"], ["read-uuid", uuid, uuid])
        encrypt = {"kind": "ble", "action": "encrypt-test-bond"}
        self.assertEqual(session.validate_input(encrypt)["args"], ["encrypt-test-bond"])
        self.assertEqual(session.validate_input(encrypt | {"mismatch": True})["args"],
                         ["encrypt-test-bond", "mismatch"])
        self.assertEqual(session.validate_input(encrypt | {"mismatch": False})["args"],
                         ["encrypt-test-bond"])
        for request in (request | {"extra": True}, read | {"service": "bad"}, {"kind": "ble", "action": []},
                        encrypt | {"mismatch": 1}, encrypt | {"service": uuid}, read | {"mismatch": True}):
            with self.assertRaises(ServiceError) as invalid:
                session.validate_input(request)
            self.assertEqual(invalid.exception.code, "invalid_input")

    def test_tab5_ble_selects_a_separate_pinned_sidecar(self):
        board = runtime.TAB5_PANELS["auto"]
        flash = Path("/session/flash")
        installation = runtime.Installation(Path("/asset/esp32sim"), Path("/asset/roms") / runtime.ROM_NAME,
                                            Path("/asset/runtime.json"))
        with patch.object(runtime, "p4_rom_name", return_value=runtime.P4_ROM_NAME):
            default = runtime.spawn_command(installation, board, 12, flash)
            config = runtime.parse_ble_execution({"active_scan": True}, board=board)
            enabled = runtime.spawn_command(installation, board, 12, flash, ble=config)
            factory = runtime.parse_ble_execution({"sidecar_version": "1.4.1"}, board=board)
            legacy = runtime.spawn_command(installation, board, 12, flash, ble=factory)
        self.assertNotIn("--ble", default)
        default_sidecar = default[default.index("--coproc") + 1]
        self.assertIn("app=/asset/tab5-c6/network_adapter.bin", default_sidecar)
        enabled_sidecar = enabled[enabled.index("--coproc") + 1]
        self.assertIn(",flash=/asset/tab5-c6-ble/", enabled_sidecar)
        self.assertIn("--ble-scan", enabled)
        self.assertIn(",flash=/asset/tab5-c6-ble-factory/", legacy[legacy.index("--coproc") + 1])
        for candidate in ([], "2.0.13"):
            with self.assertRaises(runtime.ServiceError) as invalid:
                runtime.parse_ble_execution({"sidecar_version": candidate}, board=board)
            self.assertEqual(invalid.exception.code, "invalid_ble")
        self.assertEqual(runtime.ble_feature(board), runtime.TAB5_BLE_FEATURE)
        self.assertIsNone(runtime.ble_feature(runtime.BOARDS["corep4x"]))

    def test_tab5_ble_asset_mismatch_does_not_disable_the_wifi_sidecar(self):
        board = runtime.TAB5_PANELS["auto"]
        pin = json.loads(runtime.LOCK.read_text())
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            installation = runtime.Installation(folder / "esp32sim", folder / "roms" / runtime.ROM_NAME,
                                                folder / "runtime.json")
            binary, *assets = installation.runtime_paths(board, pin)
            binary.write_bytes(b"P4 executable")
            binary.chmod(0o700)
            for asset in assets:
                asset.parent.mkdir(parents=True, exist_ok=True)
                asset.write_bytes(asset.name.encode())
                if asset.suffix == ".elf":
                    pin["roms"][asset.name] = hashlib.sha256(asset.read_bytes()).hexdigest()
            for mode in ("tab5_c6", "tab5_c6_ble", "tab5_c6_ble_factory"):
                for asset in pin[mode]["files"].values():
                    asset["sha256"] = hashlib.sha256(Path(asset["path"]).name.encode()).hexdigest()
            lock = folder / "lock.json"
            lock.write_text(json.dumps(pin))
            installation.manifest.write_text(json.dumps({
                **pin, "p4_binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
            }))
            with patch.object(runtime, "LOCK", lock):
                self.assertTrue(installation.ready(board))
                self.assertFalse(installation.ready(board, ble={}))
                image = installation.tab5_c6_paths(pin, ble={})["flash"]
                image.parent.mkdir()
                image.write_bytes(image.name.encode())
                identity = installation.identity(board, ble={})
                self.assertEqual(identity["coprocessor"]["esp_hosted_version"], pin["tab5_c6_ble"]["version"])
                self.assertEqual(identity["coprocessor"]["image_origin"], "m5stack-official")
                self.assertIs(identity["coprocessor"]["ble_modem_sleep"], True)
                self.assertEqual(identity["coprocessor"]["images_sha256"], {
                    "flash": pin["tab5_c6_ble"]["files"]["flash"]["sha256"],
                })
                image.write_bytes(b"incorrect image")
                self.assertFalse(installation.ready(board, ble={}))
                self.assertTrue(installation.ready(board))
                factory = {"sidecar_version": "1.4.1"}
                image = installation.tab5_c6_paths(pin, ble=factory)["flash"]
                image.parent.mkdir()
                image.write_bytes(image.name.encode())
                coprocessor = installation.identity(board, ble=factory)["coprocessor"]
                self.assertEqual(coprocessor["image_origin"], "m5stack-official")
                self.assertNotIn("ble_modem_sleep", coprocessor)

    def test_usb_cdc_requires_serial_write_before_sending_bytes(self):
        session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        session.spec = SimpleNamespace(id="cores3")
        session.program_transport = None
        session._supports_service_feature = Mock(return_value=True)
        session.control = Mock()
        session._require_runtime_permission = Mock(side_effect=[None, None,
            ServiceError("runtime_acl_denied", "serial write denied", 403)])
        with self.assertRaisesRegex(ServiceError, "serial write denied"):
            session.inject({"kind": "usb-cdc", "action": "transfer", "tx_hex": "03"})
        session.control.request.assert_not_called()
        self.assertEqual([call.args[0] for call in session._require_runtime_permission.call_args_list],
                         ["input.write", "serial.read", "serial.write"])

    def test_usb_cdc_payload_bounds_and_transport(self):
        request = {"kind": "usb-cdc", "action": "transfer"}
        self.assertEqual(runtime.usb_cdc_input_command(request), ("transfer", ("transfer", 150, "-"), 0))
        self.assertEqual(runtime.usb_cdc_input_command(request | {"tx_hex": "000dFF", "read_ms": 500}),
                         ("transfer", ("transfer", 500, "000dFF"), 3))
        for changes in ({"action": "open", "tx_hex": "00"}, {"tx_hex": "ab c"}, {"tx_hex": "0"},
                        {"tx_hex": "ab" * 257}, {"read_ms": True}, {"read_ms": 0}, {"read_ms": 501}):
            with self.subTest(changes=changes), self.assertRaises(ServiceError) as invalid:
                runtime.usb_cdc_input_command(request | changes)
            self.assertEqual(invalid.exception.code, "invalid_input")

    def test_spawn_command_uses_owned_files_and_private_descriptor(self):
        installation = runtime.Installation(Path("/asset/esp32sim"), Path("/asset/rom"), Path("/asset/manifest"))
        board = runtime.BOARDS["cores3"]
        self.assertEqual(
            runtime.spawn_command(installation, board, 12, Path("/session/flash"), sd=Path("/session/sd"),
                                  cam=Path("/asset/cam"), mic=Path("/asset/mic")),
            ["/asset/esp32sim", "--board", "m5stack-cores3", "--rom", "/asset/rom",
             "--boot", "rom", "--flash-image", "/session/flash", "--console", "none", "--service-fd", "12",
             "--sd-rw", "/session/sd", "--cam-image", "/asset/cam", "--mic-wav", "/asset/mic"],
        )

    def test_tab5_stereo_command_uses_the_selected_controller(self):
        installation = runtime.Installation(Path("/asset/esp32sim"), Path("/asset/rom"), Path("/asset/manifest"))
        board = runtime.TAB5_PANELS["auto"]
        for i2s0, flag in ((False, "--service-stereo"), (True, "--service-stereo-i2s0")):
            with self.subTest(i2s0=i2s0), patch.object(runtime, "p4_rom_name", return_value=runtime.P4_ROM_NAME):
                command = runtime.spawn_command(installation, board, 12, Path("/session/flash"),
                                                stereo_capture=True, stereo_capture_i2s0=i2s0)
                self.assertEqual([arg for arg in command if arg.startswith("--service-stereo")], [flag])

    def test_cardputer_adv_fixed_softap_uses_only_the_private_fixture_socket(self):
        service = DeviceService.__new__(DeviceService)
        service.specs = load_device_specs()
        with patch.object(runtime.Installation, "ready", return_value=True):
            advance = service.get_device("cardputer-adv")["runtimes"]["esp32sim"]
            self.assertEqual(advance["fixed_softap_profile"], runtime.CARDPUTER_SOFTAP_PROFILE)
            original = service.get_device("cardputer")["runtimes"]["esp32sim"]
            self.assertNotIn("fixed_softap_profile", original)
        installation = runtime.Installation(Path("/asset/esp32sim"), Path("/asset/rom"), Path("/asset/manifest"))
        network = {"profile": runtime.CARDPUTER_SOFTAP_PROFILE, "mode": "restricted",
                   "ssid": "isolated-transport", "psk": ""}
        options = dict(network=network, fixture_fd=13, fixture_mac="02:00:00:00:00:01",
                       portal_mac="02:00:00:00:00:02")
        board = runtime.BOARDS["cardputer-adv"]
        command = runtime.spawn_command(installation, board, 12, Path("/session/flash"), **options)
        self.assertEqual(command[command.index("--net") + 1], "restricted")
        self.assertEqual(command[command.index("--wifi-fixture-fd") + 1], "13")
        self.assertEqual(command[command.index("--wifi-sta") + 1], "ssid=fixture-ap-test,mac=02:00:00:00:00:02")
        self.assertNotIn("--hostfwd", command)
        with self.assertRaises(ValueError):
            runtime.spawn_command(installation, board, 12, Path("/session/flash"), network=network)

    def test_stopwatch_provisioning_binds_both_roles_to_the_private_relay(self):
        service = DeviceService.__new__(DeviceService)
        service.specs = load_device_specs()
        with patch.object(runtime.Installation, "ready", return_value=True):
            stopwatch = service.get_device("stopwatch")["runtimes"]["esp32sim"]
            self.assertEqual(stopwatch["fixed_softap_profile"], runtime.STOPWATCH_PROVISION_PROFILE)
            cores3 = service.get_device("cores3")["runtimes"]["esp32sim"]
            self.assertNotIn("fixed_softap_profile", cores3)

        installation = runtime.Installation(Path("/asset/esp32sim"), Path("/asset/rom"), Path("/asset/manifest"))
        network = {"profile": runtime.STOPWATCH_PROVISION_PROFILE, "mode": "restricted",
                   "ssid": "fixturetest", "psk": ""}
        flash = Path("/session/flash")
        board = runtime.BOARDS["stopwatch"]
        options = dict(network=network, fixture_fd=13, fixture_mac="02:00:00:00:7e:ff",
                       portal_mac="02:00:00:00:00:02")
        command = runtime.spawn_command(installation, board, 12, flash, **options)
        self.assertEqual(command[command.index("--net") + 1], "restricted")
        self.assertEqual(command[command.index("--wifi") + 1], "ssid=fixturetest")
        self.assertEqual(command[command.index("--wifi-fixture-fd") + 1], "13")
        self.assertEqual(command[command.index("--wifi-sta") + 1], "ssid=M5StopWatch-7E00,mac=02:00:00:00:00:02")
        with self.assertRaises(ValueError):
            runtime.spawn_command(installation, runtime.BOARDS["sticks3"], 12, flash, **options)
        with self.assertRaises(ValueError):
            runtime.spawn_command(installation, board, 12, flash, network=network)

    def test_semantic_button_inputs_drive_the_mapped_edges(self):
        cases = [
            ({"kind": "button", "control": "a", "action": "double_click"},
             [("a", 0), ("a", 1)] * 2, [0.12, 0.12, 0.12, 0], 2),
            ({"kind": "button", "control": "b", "action": "double_click"},
             [("b", 0), ("b", 1)] * 2, [0.12, 0.12, 0.12, 0], 2),
            ({"kind": "chord", "target": "button", "keys": ["a", "b"]},
             [("a", 0), ("b", 0), ("b", 1), ("a", 1)], [0.45, 0], 1),
        ]
        for device in ("stopwatch", "stickc-plus2", "basic-v27", "stackchan"):
            for payload, edges, waits, presses in cases:
                with self.subTest(device=device, payload=payload):
                    session = self._input_session(device)
                    result = session.inject({**payload, "settle_seconds": 0})
                    self.assertTrue(result["accepted"])
                    self.assertEqual(result["timing"]["presses"], presses)
                    self.assertEqual([call.args for call in session.control.request.call_args_list],
                                     [("button", (name, level, 0)) for name, level in edges])
                    self.assertEqual([call.args[0] for call in session._stop_event.wait.call_args_list], waits)

    def test_semantic_buttons_reject_unavailable_or_shared_edges_before_dispatch(self):
        chord = {"kind": "chord", "target": "button", "keys": ["a", "b"]}
        for device, payload in (
            ("papers3", chord),
            ("atoms3", chord),
            ("core2", chord),
            ("stopwatch", {**chord, "keys": ["a", "power"]}),
            ("cores3", {"kind": "button", "control": "power", "action": "double_click"}),
        ):
            with self.subTest(device=device, payload=payload):
                session = self._input_session(device)
                with self.assertRaises(ServiceError) as error:
                    session.inject(payload)
                self.assertEqual((error.exception.code, error.exception.status), ("unsupported_input", 409))
                session.control.request.assert_not_called()

    def _input_session(self, device):
        session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        session.spec = load_device_specs()[device]
        session.board = runtime.BOARDS[device]
        session.runtime = "esp32sim"
        session.state = "running"
        session.control = Mock()
        session._lock = threading.Lock()
        session._stop_event = Mock()
        session._check_cancelled = Mock()
        session._require_runtime_permission = Mock()
        session._record_event = Mock()
        session.snapshot = Mock(return_value={})
        return session

    def test_cardputer_keyboard_chords_use_physical_key_edges(self):
        for device in ("cardputer", "cardputer-adv"):
            with self.subTest(device=device):
                session = self._input_session(device)
                payload = {"kind": "chord", "keys": ["Fn", "shift", "comma"], "settle_seconds": 0.2}
                receipt = session.inject(payload)
                self.assertTrue(receipt["accepted"])
                self.assertEqual(receipt["input"], {
                    "kind": "chord", "target": "keyboard", "names": ["fn", "shift", "comma"],
                    "action": "hold", "seconds": 0.45, "settle_seconds": 0.2,
                })
                for field in ("op", "qcodes"):
                    self.assertNotIn(field, session._record_event.call_args.kwargs)
                self.assertEqual([call.args for call in session.control.request.call_args_list], [
                    ("key-edge", ("fn", 1)), ("key-edge", ("shift", 1)), ("key-edge", (",", 1)),
                    ("key-edge", (",", 0)), ("key-edge", ("shift", 0)), ("key-edge", ("fn", 0)),
                ])
                self.assertEqual([call.args for call in session._stop_event.wait.call_args_list],
                                 [(0.45,), (0.2,)])
                session.control.reset_mock()
                for changes, code in [
                    ({"keys": ["fn"]}, "invalid_input"),
                    ({"keys": ["fn", "1", "2", "3", "4"]}, "invalid_input"),
                    ({"keys": ["fn", "compose" if device == "cardputer-adv" else "menu"]}, "invalid_input"),
                    ({"keys": ["fn", "left"]}, "invalid_input"),
                    ({"keys": ["fn", "unknown"]}, "unsupported_input"),
                    ({"target": "button"}, "unsupported_input"),
                    ({"target": []}, "invalid_input"),
                    ({"seconds": True}, "invalid_input"),
                    ({"action": "hold"}, "invalid_input"),
                ]:
                    with self.subTest(changes=changes), self.assertRaises(ServiceError) as error:
                        session.inject({**payload, **changes})
                    self.assertEqual((error.exception.code, error.exception.status),
                                     (code, 400 if code == "invalid_input" else 409))
                session.control.request.assert_not_called()

    def test_cardputer_direct_navigation_uses_keyboard_matrix_edges(self):
        punctuation = {"esc": "`", "escape": "`", "left": ",", "right": "/",
                       "up": ";", "down": ".", "delete": "del"}
        for device in ("cardputer", "cardputer-adv"):
            for key, physical in punctuation.items():
                with self.subTest(device=device, key=key):
                    session = self._input_session(device)
                    payload = {"kind": "key", "key": key, "action": "tap", "settle_seconds": 1.0}
                    receipt = session.inject(payload)
                    self.assertTrue(receipt["accepted"])
                    self.assertEqual(receipt["action"], "tap")
                    self.assertEqual(receipt["timing"], {
                        "clock": "host", "completion": "events_sent", "hold_seconds": 0.12, "presses": 1,
                    })
                    self.assertEqual([call.args for call in session.control.request.call_args_list], [
                        ("key-edge", ("fn", 1)), ("key-edge", (physical, 1)),
                        ("key-edge", (physical, 0)), ("key-edge", ("fn", 0)),
                    ])
                    self.assertEqual([call.args for call in session._stop_event.wait.call_args_list],
                                     [(0.12,), (1.0,)])
                    self.assertNotIn("qcodes", receipt["input"])

    def test_cardputer_review_setup_uses_direct_navigation_hold(self):
        for device in ("cardputer", "cardputer-adv"):
            with self.subTest(device=device):
                session = self._input_session(device)
                step = {"kind": "keyboard", "key": "Esc", "action": "hold",
                        "seconds": 0.4, "settle_seconds": 0.25}
                receipt = session._inject_review_setup(step)
                self.assertTrue(receipt["accepted"])
                self.assertEqual([call.args for call in session.control.request.call_args_list], [
                    ("key-edge", ("fn", 1)), ("key-edge", ("`", 1)),
                    ("key-edge", ("`", 0)), ("key-edge", ("fn", 0)),
                ])
                self.assertEqual([call.args for call in session._stop_event.wait.call_args_list],
                                 [(0.4,), (0.25,)])

    def test_cardputer_navigation_rejects_unmapped_keys_without_edges(self):
        for device in ("cardputer", "cardputer-adv"):
            with self.subTest(device=device):
                session = self._input_session(device)
                with self.assertRaises(ServiceError) as error:
                    session.inject({"kind": "key", "key": "f24"})
                self.assertEqual((error.exception.code, error.exception.status), ("not_supported_on_runtime", 409))
                self.assertIn("f24", error.exception.message)
                with patch("device_service.board_controls", return_value={"keyboard": []}):
                    with self.assertRaises(ServiceError) as error:
                        session.inject({"kind": "key", "key": "esc"})
                self.assertEqual((error.exception.code, error.exception.status), ("unsupported_input", 409))
                self.assertIn("esc", error.exception.message)
                session.control.request.assert_not_called()
                session.inject({"kind": "key", "key": "delete", "action": "down"})
                session.control.request.assert_called_once_with("key-edge", ("del", 1))

    def test_esp32sim_chords_check_every_qemu_profile_key(self):
        for device in ("cardputer", "cardputer-adv"):
            session = self._input_session(device)
            for key in board_controls(session.spec)["keyboard"]:
                with self.subTest(device=device, key=key):
                    session.control.reset_mock()
                    other = "2" if key == "1" else "1"
                    payload = {"kind": "chord", "keys": [key, other]}
                    if key in NAVIGATION_KEYS:
                        with self.assertRaises(ServiceError) as error:
                            session.inject(payload)
                        self.assertEqual((error.exception.code, error.exception.status), ("invalid_input", 400))
                        session.control.request.assert_not_called()
                    elif (device, key) == ("cardputer", "alt_r"):
                        with self.assertRaises(ServiceError) as error:
                            session.inject(payload)
                        self.assertEqual((error.exception.code, error.exception.status), ("unsupported_input", 409))
                        self.assertIn(key, error.exception.message)
                        session.control.request.assert_not_called()
                    else:
                        self.assertTrue(session.inject(payload)["accepted"])
                        self.assertEqual(session.control.request.call_count, 4)

    def test_keyboard_chord_releases_on_partial_press_failure(self):
        session = self._input_session("cardputer-adv")
        failure = ServiceError("runtime_input_rejected", "second press failed", 409)
        session.control.request.side_effect = [None, failure, None, None]
        with self.assertRaises(ServiceError) as error:
            session.inject({"kind": "chord", "keys": ["fn", "1", "2"]})
        self.assertIs(error.exception, failure)
        self.assertEqual([call.args for call in session.control.request.call_args_list], [
            ("key-edge", ("fn", 1)), ("key-edge", ("1", 1)),
            ("key-edge", ("1", 0)), ("key-edge", ("fn", 0)),
        ])
        session._record_event.assert_not_called()

    def test_chord_on_unmapped_board_returns_conflict(self):
        session = self._input_session("cores3")
        with self.assertRaises(ServiceError) as error:
            session.inject({"kind": "chord", "keys": ["fn", "1"]})
        self.assertEqual((error.exception.code, error.exception.status), ("unsupported_input", 409))
        session.control.request.assert_not_called()

    def test_dual_kmeter_variant_preserves_control_board_and_bounds_fixture(self):
        board = runtime.BOARD_VARIANTS["cores3"]["dual-kmeter"]
        installation = runtime.Installation(Path("/asset/esp32sim"), Path("/asset/rom"), Path("/asset/manifest"))
        command = runtime.spawn_command(installation, board, 12, Path("/session/flash"))
        self.assertEqual(command[command.index("--board") + 1], runtime.DUAL_KMETER_BOARD)
        self.assertEqual(board.control_name, runtime.BOARDS["cores3"].name)

        session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        session.board = board
        session.flash_info = {"runtime_identity": {"service_features": ["dual-kmeter"]}}
        path, prop = "/machine" + runtime.DUAL_KMETER_PATH, "temperature-centi-c"
        with patch.object(session, "_set_state_property") as set_property:
            for value in (True, -20_001, 135_001, 23.5):
                with self.subTest(value=value), self.assertRaises(ServiceError):
                    session.qom_set({"path": path, "property": prop, "value": value})
            set_property.assert_not_called()
            session.qom_set({"path": path, "property": prop, "value": -1234})
            set_property.assert_called_once_with(path, prop, -1234, runtime.DUAL_KMETER_PATH)

    def test_nat_requires_explicit_unrestricted_trusted_host_policy(self):
        self.assertEqual(runtime.parse_network(None), {})
        for policy in (
            None,
            {"isolation": "namespace", "egress": "deny-all", "dns": "deny"},
            {"isolation": "trusted-host", "egress": "allowlist"},
        ):
            with self.subTest(policy=policy), self.assertRaises(ServiceError):
                runtime.parse_network({"ssid": "fixture", "policy": policy})
        valid = runtime.parse_network({"ssid": "fixture", "psk": "testwifi",
                                       "policy": {"isolation": "trusted-host"}})
        self.assertEqual(valid["profile"], "esp32sim-sta")

    def test_restricted_mode_cannot_fall_back_to_nat_or_claim_a_namespace(self):
        request = {"mode": "restricted", "ssid": "fixture"}
        with self.assertRaises(ServiceError):
            runtime.parse_network(request)
        with self.assertRaises(ServiceError):
            runtime.parse_network(request | {
                "policy": {"isolation": "namespace", "egress": "deny-all", "dns": "deny"},
            }, restricted_supported=True)
        network = runtime.parse_network(request, restricted_supported=True)
        installation = runtime.Installation(Path("/asset/esp32sim"), Path("/asset/rom"), Path("/asset/manifest"))
        command = runtime.spawn_command(installation, runtime.BOARDS["cores3"], 12,
                                        Path("/session/flash"), network=network)
        self.assertEqual(command[command.index("--net") + 1], "restricted")
        self.assertEqual(network["policy"]["isolation"], "emulator")

    def test_softap_uses_the_virtual_station_without_host_networking(self):
        request = {"profile": "esp32sim-softap", "mode": "restricted", "ssid": "guest"}
        with self.assertRaises(ServiceError):
            runtime.parse_network(request, restricted_supported=True)
        for overrides in ({"mode": "nat"}, {"policy": {"isolation": "trusted-host"}}):
            with self.subTest(overrides=overrides), self.assertRaises(ServiceError):
                runtime.parse_network(request | overrides, restricted_supported=True, softap_supported=True)
        network = runtime.parse_network(request, restricted_supported=True, softap_supported=True)
        installation = runtime.Installation(Path("/asset/esp32sim"), Path("/asset/rom"), Path("/asset/manifest"))
        command = runtime.spawn_command(installation, runtime.BOARDS["nanoc6"], 12,
                                        Path("/session/flash"), network=network, pcap=Path("/session/net.pcap"))
        self.assertEqual(command[-4:], ["--wifi-sta", "ssid=guest", "--pcap", "/session/net.pcap"])
        self.assertNotIn("--net", command)
        self.assertEqual(network["policy"], {"isolation": "emulator", "egress": "deny-all", "dns": "guest"})

    def test_qom_snapshot_is_bounded_and_uses_one_sample(self):
        session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        session._lock = threading.RLock()
        session.state = "running"
        session.spec = SimpleNamespace(id="cores3")
        session.flash_info = {"runtime_identity": {"service_features": ["state-snapshot"]}}
        session.control = Mock()
        session.control.request.return_value = {"value": {
            "/soc": {"cycle": 42}, "/board": {"name": "fixture"},
            "/soc/gpio/3": {"level": False},
        }}
        session._store_qom_snapshot = lambda snapshot: snapshot
        result = session.qom_snapshot(depth=3, max_nodes=100)
        session.control.request.assert_called_once_with("state-snapshot")
        gpio = result["nodes"]["soc"]["children"]["gpio"]["children"]["3"]["children"]
        self.assertEqual(gpio["level"], {"type": "bool", "value": False})
        self.assertEqual(session.qom_snapshot(max_nodes=1)["nodes"]["__truncated__"], True)
        with self.assertRaisesRegex(ServiceError, "No modeled esp32sim component"):
            session.qom_snapshot(path="/machine/missing")

    def test_legacy_camera_sequence_writes_the_pinned_runtime_control(self):
        session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        session._lock = threading.RLock()
        session.state = "running"
        session.id = "camera-fixture"
        session.spec = SimpleNamespace(id="atoms3r-cam")
        session.flash_info = {"runtime_identity": {
            "service_features": ["state-snapshot", "camera-sequence"]
        }}
        session.control = Mock()
        session._check_cancelled = Mock()
        session._record_event = Mock()
        session._require_runtime_permission = Mock()
        payload = {"path": "/machine/m5-lcd-cam", "property": "auto-increment"}
        with self.assertRaisesRegex(ServiceError, "auto-increment must be a boolean"):
            session.qom_set(payload | {"value": "true"})
        session.qom_set(payload | {"value": True})
        session._require_runtime_permission.assert_called_once_with("input.write")
        session.control.request.assert_called_once_with(
            "state-set", ("/machine/m5-lcd-cam", "auto-increment", "true"))
        session.control.request.return_value = {
            "value": {"/soc": {}, "/board": {}, "/board/camera": {"auto-increment": True, "frames": 5}}
        }
        self.assertIs(session.qom_get(payload["path"], payload["property"])["value"], True)
        self.assertEqual(session.qom_list(payload["path"])["properties"], [
            {"name": "auto-increment", "type": "bool"},
            {"name": "frames", "type": "int"},
        ])
        session.spec = SimpleNamespace(id="cores3")
        with self.assertRaisesRegex(ServiceError, "Operation is unavailable"):
            session.qom_set(payload | {"value": True})

    def test_device_state_projects_legacy_fields_and_retains_the_sample(self):
        session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        session._lock = threading.RLock()
        session.state = "running"
        session.id = "atoms3-board-state"
        session.spec = load_device_specs()["atoms3"]
        session.flash_info = {"runtime_identity": {
            "service_features": ["state-snapshot", "board-device-state"],
        }}
        session.control = Mock()
        session._require_runtime_permission = Mock()
        session.control.request.return_value = {"value": {
            "/soc": {}, "/board": {},
            "/board/imu": {
                "accel-x": -0.5, "accel-y": 0.125, "accel-z": 0.975,
                "gyro-x": 0.0, "gyro-y": 0.0, "gyro-z": 0.0, "initialized": True,
            },
        }}
        with tempfile.TemporaryDirectory() as directory:
            session.device_state_path = Path(directory) / "device-state.json"
            state = session.device_state()
            session.control.request.assert_called_once_with("state-snapshot")
            imu = state["components"]["imu"]
            self.assertEqual(imu["path"], "/machine/mpu6886")
            self.assertEqual(set(imu["properties"]), set(session.spec.state_probes["imu"]["properties"]))
            self.assertEqual(imu["properties"]["accel-x"], -0.5)
            self.assertEqual(state["errors"], {})
            sample = {"schema_version": 1, "source": "runtime", "kind": "retired_instructions",
                      "value": 20, "cores": [{"id": 0, "retired": 20}], "virtual_time_ns": 100,
                      "reset_count": 0, "last_reset_reason": None}
            session._stop_event = threading.Event()
            session.flash_info["runtime_identity"]["service_features"].append("guest-progress")
            session.control.request.side_effect = [session.control.request.return_value, {"value": sample}]
            live = session.device_state()
            self.assertEqual(live["guest_progress"], sample)
            self.assertEqual(live["reset_count"], 0)
            self.assertNotIn("guest_progress", json.loads(session.device_state_path.read_text()))
            state["captured_at"] = live["captured_at"]
            session.state = "stopped"
            session.control = None
            stored = session.device_state()
            self.assertEqual(stored, state | {"source": "persisted", "state": "stopped"})

    def test_partial_state_reports_missing_properties_without_guessing(self):
        probes = load_device_specs()["stopwatch"].state_probes
        components, errors = runtime.legacy_device_state(
            {"/machine/board/pmic": {"vbat-mv": 3912}}, probes,
        )
        self.assertEqual(components, {
            "power": {"path": "/machine/m5pm1", "properties": {"vbat-mv": 3912}},
        })
        self.assertEqual(set(errors), {"power", "expander", "imu"})
        self.assertIn("vinout-mv", errors["power"])

    def test_legacy_imu_axis_write_preserves_existing_qom_receipt(self):
        session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        session._lock = threading.RLock()
        session.state = "running"
        session.id = "imu-fixture"
        session.spec = load_device_specs()["sticks3"]
        session.flash_info = {"runtime_identity": {"service_features": ["board-device-state"]}}
        session.control = Mock()
        session._check_cancelled = Mock()
        session._record_event = Mock()
        session._require_runtime_permission = Mock()
        response = session.qom_set({
            "path": "/machine/bmi270", "property": "gyro-y", "value": -50,
        })
        self.assertEqual(response, {"session_id": "imu-fixture", "qom_set": {"return": {}}})
        session.control.request.assert_called_once_with("state-set", ("/board/imu", "gyro-y", "-50"))

    def test_sticks3_monitor_probe_requires_stock_flash_and_offline_runtime(self):
        session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        session.spec = SimpleNamespace(id="sticks3")
        session.network_config = {}
        session.firmware_sha = runtime.STICKS3_MONITOR_FIRMWARE_SHA256
        session.flash_info = {"runtime_identity": {"service_features": [runtime.STICKS3_MONITOR_FEATURE]}}
        session._set_state_property = Mock()
        payload = {"path": "/machine/soc/wifi", "property": "monitor-probe"}
        with self.assertRaisesRegex(ServiceError, "requires boolean true"):
            session.qom_set(payload | {"value": 1})
        session._set_state_property.assert_not_called()
        session.qom_set(payload | {"value": True})
        session._set_state_property.assert_called_once_with(
            "/machine/soc/wifi", "monitor-probe", True, "/soc/wifi")

        for name, value in (
            ("spec", SimpleNamespace(id="cores3")),
            ("network_config", {"profile": "esp32sim-sta"}),
            ("firmware_sha", "00" * 32),
            ("flash_info", {}),
        ):
            with self.subTest(name=name), patch.object(session, name, value):
                with self.assertRaises(ServiceError) as rejected:
                    session.qom_set(payload | {"value": True})
                self.assertEqual(rejected.exception.status, 409)
        session._set_state_property.assert_called_once()

    def test_live_flash_snapshot_binds_digest_to_exported_bytes(self):
        session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        session._lock = threading.RLock()
        session._stop_event = threading.Event()
        session.state = "running"
        session.id = "fixture"
        session.board = SimpleNamespace(flash=4)
        session.flash_info = {"runtime_identity": {"service_features": ["flash-snapshot"]}}
        session._record_event = Mock()
        session.control = Mock()
        with tempfile.TemporaryDirectory() as directory:
            session.dir = Path(directory)
            session._flash_readback = session.dir / "runtime-readback.bin"

            def export(operation):
                self.assertEqual(operation, "flash-snapshot")
                session._flash_readback.write_bytes(b"abcd")
                return {"value": {"bytes": 4, "cycle": 120}}

            session.control.request.side_effect = export
            try:
                result = session.flash_snapshot()
                stored = session.dir / f"flash-{result['snapshot_id']}.bin"
                self.assertEqual(stored.read_bytes(), b"abcd")
                self.assertEqual(result["sha256"], hashlib.sha256(b"abcd").hexdigest())
                self.assertFalse(session._flash_readback.exists())
            finally:
                session.control.request.side_effect = None
            session.control.request.return_value = {"value": {"bytes": 4, "cycle": 123}}
            with self.assertRaisesRegex(ServiceError, "export is unavailable"):
                session.flash_snapshot()
            self.assertEqual(list(session.dir.glob("flash-*.bin")), [stored])

    def test_inputs_translate_to_board_commands(self):
        cases = [
            ("cores3", {"kind": "touch", "x": 319, "y": 239, "action": "hold", "seconds": .4},
             ("touch", (319, 239, 1, 400), .3)),
            ("cores3", {"kind": "drag", "x1": 15, "y1": 20, "x2": 300, "y2": 30},
             ("drag", (15, 20, 300, 30), .3)),
            ("cores3", {"kind": "button", "control": "power"}, ("pwrkey", (120,), .3)),
            ("stackchan", {"kind": "key", "key": "a", "hold_seconds": .45},
             ("button", ("a", 0, 450), .3)),
            ("stopwatch", {"kind": "key", "key": "p", "hold_seconds": .1}, ("pwrkey", (), .3)),
            ("core2", {"kind": "button", "control": "b", "action": "hold", "seconds": .45},
             ("touch", (160, 260, 1, 450), .3)),
            ("core2", {"kind": "key", "key": "c", "action": "up"}, ("touch", (258, 260, 0, 0), .3)),
            ("nesso-n1", {"kind": "button", "control": "A", "action": "hold", "seconds": 1.2},
             ("key", ("A", "down", 1200), .3)),
            ("nesso-n1", {"kind": "button", "control": "b", "action": "click"},
             ("key", ("B", "down", 120), .3)),
            ("nesso-n1", {"kind": "key", "key": "key2", "action": "up"},
             ("key", ("B", "up"), .3)),
            ("cardputer-adv", {"kind": "button", "control": "G0"}, ("press", (120,), .3)),
            ("cardputer-adv", {"kind": "button", "control": "boot", "action": "up"}, ("gpio", (1,), .3)),
            ("cardputer", {"kind": "key", "key": "f12"}, ("button", ("g0", 0, 120), .3)),
            ("cardputer", {"kind": "key", "key": "f12", "action": "up"}, ("button", ("g0", 1, 0), .3)),
            ("cores3", {"kind": "battery", "mv": 3900, "percent": 70, "charging": False},
             ("battery", (3900, 70, 0), .3)),
            ("cores3", {"kind": "als", "ch0": 1500, "ch1": 300, "proximity": 250},
             ("als", (1500, 300, 250), .3)),
            ("cardputer-adv", {"kind": "imu", "accel": [1, 2, 3], "gyro": [-1, 0, 1]},
             ("imu", (1, 2, 3, -1, 0, 1), .3)),
            ("cardputer-adv", {"kind": "adc", "gpio": 10, "volts": 2.5}, ("adc", (10, 2.5), .3)),
            ("cardputer-adv", {"kind": "keyboard", "key": "fn", "action": "down"}, ("key-edge", ("fn", 1), .3)),
            ("cardputer", {"kind": "keyboard", "key": "fn", "action": "up"}, ("key-edge", ("fn", 0), .3)),
            ("dial", {"kind": "encoder", "delta": -3, "edge_period_ms": 7}, ("encoder", (-3, 7), .3)),
            ("dial", {"kind": "rfid", "uid": "AABBCCDD"}, ("rfid", ("aabbccdd",), .3)),
            ("papermono", {"kind": "nfc-tag", "uid": None}, ("paper-tag", ("none",), .3)),
            ("papercolor", {"kind": "key", "key": "a"}, ("button", ("a", 0, 120), .3)),
            ("papercolor", {"kind": "key", "key": "p"}, ("pwrkey", (), .3)),
            ("papermono", {"kind": "button", "control": "power"}, ("pwrkey", (), .3)),
            ("tab5", {"kind": "touch-contact", "action": "down", "contact_id": 1, "x": 719, "y": 1279},
             ("contact", (1, 719, 1279, 1), .3)),
            ("tab5", {"kind": "battery", "mv": 7980, "ma": -410, "charging": True},
             ("battery", (7980, -410, 1), .3)),
            ("tab5", {"kind": "usb-hid", "action": "report", "report": [0, 127, 1]},
             ("usb-report", ("00", "7f", "01"), .3)),
        ]
        for key in ("fn", "del", "enter", "space"):
            cases.append(("cardputer-adv", {"kind": "keyboard", "key": key}, ("key", (key, 120), .3)))
        for board, payload, expected in cases:
            with self.subTest(board=board, payload=payload):
                self.assertEqual(runtime.input_command(board, payload), expected)
        for board, payload in (("cores3", {"kind": "encoder", "delta": 1}),
                               ("cardputer-adv", {"kind": "touch", "x": 0, "y": 0})):
            with self.assertRaises(ServiceError) as error:
                runtime.input_command(board, payload)
            self.assertEqual((error.exception.code, error.exception.status), ("not_supported_on_runtime", 409))

    def test_memory_uses_declared_psram_and_flash_layout(self):
        core = runtime.BOARDS["cores3"]
        adv = runtime.BOARDS["cardputer-adv"]
        with patch.object(runtime, "find_flash_bootloader", return_value={"flash_size": 16 << 20}),                 patch.object(runtime, "parse_partition_table", return_value={"partitions": []}):
            runtime.validate_memory(core, b"firmware", 8 << 20)
            with self.assertRaisesRegex(ServiceError, "Flash|flash"):
                runtime.validate_memory(adv, b"firmware", 0)
            with self.assertRaisesRegex(ServiceError, "PSRAM"):
                runtime.validate_memory(adv, b"firmware", 1)
        with patch.object(runtime, "find_flash_bootloader", return_value={"flash_size": 4 << 20}),                 patch.object(runtime, "parse_partition_table", return_value={
                    "partitions": [{"offset": 0x10000, "size": 4 << 20}],
                }), self.assertRaisesRegex(ServiceError, "Flash|flash"):
            runtime.validate_memory(core, b"firmware", 0)


    def test_evidence_identity_is_bound_to_pin_and_binary_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            installation = runtime.Installation(root / "esp32sim", root / runtime.ROM_NAME, root / "runtime.json")
            installation.binary.write_bytes(b"test binary")
            installation.binary.chmod(0o700)
            installation.rom.write_bytes(b"test ROM")
            pin = json.loads(runtime.LOCK.read_text())
            binary_sha = hashlib.sha256(b"test binary").hexdigest()
            rom_sha = hashlib.sha256(b"test ROM").hexdigest()
            pin["roms"][runtime.ROM_NAME] = rom_sha
            lock = root / "lock.json"
            lock.write_text(json.dumps(pin))
            installation.manifest.write_text(json.dumps({**pin, "binary_sha256": binary_sha}))
            board = runtime.BOARDS["cores3"]
            with patch.object(runtime, "LOCK", lock):
                self.assertEqual(installation.identity(board), {
                    "runtime": "esp32sim", "commit": pin["commit"], "board": "m5stack-cores3",
                    "binary_sha256": binary_sha, "rom_sha256": rom_sha,
                    "service_patch_sha256": pin["service_patch_sha256"],
                    "control_protocol": 1, "flash_bytes": 16 << 20, "psram_bytes": 8 << 20,
                    **({"service_features": pin["service_features"]} if pin.get("service_features") else {}),
                })
                installation.rom.write_bytes(b"changed ROM")
                self.assertFalse(installation.ready(board))

    def test_corep4x_uses_only_the_p4_binary_and_eco5_rom(self):
        board = runtime.BOARDS["corep4x"]
        folder = Path("/runtime")
        installation = runtime.Installation(folder / "esp32sim", folder / "roms" / runtime.ROM_NAME,
                                            folder / "runtime.json")
        self.assertTrue(board.is_p4)
        self.assertFalse(board.is_tab5)
        self.assertEqual(installation.runtime_paths(board, {}), [
            folder / "esp32sim-p4", folder / "roms" / runtime.P4_REV3_ROM_NAME,
        ])

    def test_tab5_usb_msc_session_preflight(self):
        service = DeviceService.__new__(DeviceService)
        service._stop = threading.Event()
        service._lock = threading.RLock()
        service.specs = load_device_specs()
        service.artifacts = Mock()
        payload = {"device_id": "tab5", "runtime": "esp32sim", "usb_msc_image_artifact_id": "a" * 64}
        cases = (
            ({"usb_msc_image_artifact_id": None}, "invalid_usb_msc_image", 400),
            ({"usb_msc_image_artifact_id": "../disk.img"}, "invalid_usb_msc_image", 400),
            ({"device_id": "corep4x"}, "not_supported_on_runtime", 409),
            ({"runtime": "qemu"}, "retired_runtime", 409),
            ({}, "invalid_usb_msc_image", 400),
        )
        with patch.object(runtime.Installation, "identity", return_value={"service_features": [runtime.USB_MSC_FEATURE]}):
            for overrides, code, status in cases:
                with self.subTest(overrides=overrides):
                    service.artifacts.get.reset_mock()
                    service.artifacts.get.return_value = {"size": 513}
                    with self.assertRaises(ServiceError) as error:
                        service.create_session({**payload, **overrides})
                    self.assertEqual((error.exception.code, error.exception.status), (code, status))
                    if overrides:
                        service.artifacts.get.assert_not_called()
                    else:
                        service.artifacts.get.assert_called_once_with(payload["usb_msc_image_artifact_id"])
            service.artifacts.get.return_value = {"size": runtime.MAX_USB_MSC_BYTES + 512}
            with self.assertRaisesRegex(ServiceError, "64 MiB"):
                service.create_session(payload)
        with patch.object(runtime.Installation, "identity", return_value={}):
            with self.assertRaisesRegex(ServiceError, "lacks Tab5 USB MSC"):
                service.create_session(payload)

    def test_tab5_usb_msc_commands_require_a_session_image(self):
        session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        session.spec = SimpleNamespace(id="tab5")
        session.board = runtime.TAB5_PANELS["auto"]
        session.flash_info = {"runtime_identity": {"service_features": [runtime.USB_MSC_FEATURE]}}
        session._usb_msc_image_artifact_id = None
        attach = {"kind": "usb-msc", "action": "attach"}
        detach = {"kind": "usb-msc", "action": "detach"}
        for payload in (attach, detach):
            with self.assertRaises(ServiceError) as error:
                session.validate_input(payload)
            self.assertEqual((error.exception.code, error.exception.status), ("unsupported_input", 409))
        session._usb_msc_image_artifact_id = "a" * 64
        self.assertEqual(session.validate_input(attach), {
            "kind": "usb-msc", "op": "usb-msc", "args": ("fs",), "settle_seconds": 0.3,
        })
        self.assertEqual(session.validate_input({**detach, "settle_seconds": 0}), {
            "kind": "usb-msc", "op": "usb-unplug", "args": (), "settle_seconds": 0,
        })
        with self.assertRaises(ServiceError) as error:
            session.validate_input({**attach, "artifact_id": "b" * 64})
        self.assertEqual((error.exception.code, error.exception.status), ("invalid_input", 400))
        installation = runtime.Installation(Path("/asset/esp32sim"), Path("/asset/rom"), Path("/asset/manifest"))
        image = Path("/session/disk.img")
        with patch.object(runtime, "p4_rom_name", return_value=runtime.P4_ROM_NAME):
            command = runtime.spawn_command(installation, session.board, 12, Path("/session/flash"), usb_msc_image=image)
        self.assertEqual(command[command.index("--usb-msc-image") + 1], str(image))

    def test_tab5_chooses_revision_rom_from_p4_bootloader(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "flash.bin"
            header = bytearray(24)
            header[0], header[12] = 0xe9, 0x12
            for rev, expected in [(299, runtime.P4_ROM_NAME), (300, runtime.P4_REV3_ROM_NAME)]:
                header[15:17] = rev.to_bytes(2, "little")
                path.write_bytes(bytes(0x2000) + header)
                self.assertEqual(runtime.p4_rom_name(path), expected)

    def test_tab5_default_options_reach_native_installation_check(self):
        service = DeviceService.__new__(DeviceService)
        service._stop = threading.Event()
        service.specs = load_device_specs()
        service.firmware = Mock()
        service.firmware.get.return_value = {"device_id": "tab5"}
        unavailable = ServiceError("backend_not_ready", "missing esp32sim assets", 503)
        cases = (
            {},
            {"firmware_id": "11" * 32},
            {"network": None},
            {"network": {"mode": "restricted"}},
            {"speaker_capture": True},
            {"microphone_wav_artifact_id": "22" * 32},
            {"storage": {"sd_image_artifact_id": "33" * 32}},
            {"units": [{"id": "joy", "unit_id": "joystick2", "port_id": "port-a"}]},
            {"program_mode": "uiflow-live"},
            {"program_transport": "uart-repl"},
        )
        with patch.object(runtime.Installation, "identity", side_effect=unavailable) as identity:
            for options in cases:
                with self.subTest(options=options):
                    identity.reset_mock()
                    with self.assertRaises(ServiceError) as raised:
                        service.create_session({"device_id": "tab5", **options})
                    self.assertIs(raised.exception, unavailable)
                    identity.assert_called_once_with(runtime.TAB5_PANELS["auto"])

    def test_tab5_default_capabilities_report_native_sd_readiness(self):
        service = DeviceService.__new__(DeviceService)
        service.specs = load_device_specs()
        service.tab5_userdemo_codec_part = ""
        for ready in (True, False):
            with self.subTest(ready=ready), patch.object(runtime.Installation, "ready", return_value=ready):
                caps = service.get_device_capabilities("tab5")
                self.assertEqual(caps["runtime"]["default_mode"], "esp32sim")
                self.assertEqual(caps["runtime"]["machine"], "m5stack-tab5-auto")
                self.assertEqual(caps["runtime"]["backend"], "esp32sim-esp32p4")
                self.assertEqual(caps["runtime"]["local_status"], "ready" if ready else "files_missing")
                if ready:
                    self.assertEqual(caps["fixtures"]["sd"], {
                        "admission": "eligible", "interface": "sdmmc", "hotplug": True, "write_stamp": True,
                    })
                else:
                    self.assertEqual(caps["fixtures"]["sd"], {"admission": "backend_unavailable"})

    def test_tab5_default_rejects_unsupported_fields_before_firmware_lookup(self):
        service = DeviceService.__new__(DeviceService)
        service._stop = threading.Event()
        service.specs = load_device_specs()
        service.firmware = Mock()
        cases = {
            "audio_capture": {"audio_capture": True},
            "device_identity": {"device_identity": {"key": "bench"}},
            "runtime_env": {"runtime_env": {"M5SW_CAMERA_TRACE": "1"}},
            "nvs": {"nvs": {"partition_label": "nvs", "image_artifact_id": "11" * 32}},
            "storage.filesystem": {"storage": {"filesystem": {}}},
            "uiflow_startup": {"uiflow_startup": {"mode": "cloud", "reference_sha256": "11" * 32}},
        }
        for field, options in cases.items():
            with self.subTest(field=field), self.assertRaises(ServiceError) as raised:
                service.create_session({"device_id": "tab5", **options})
            self.assertEqual(raised.exception.status, 409)
            self.assertIn(field, raised.exception.message)
        service.firmware.get.assert_not_called()

    def test_tab5_receipt_waits_for_the_guest_release_after_three_seconds(self):
        session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        guest_wall_seconds = 0.0

        def wait(delay):
            nonlocal guest_wall_seconds
            guest_wall_seconds += delay

        def read_state(*_):
            return {"value": {"controller": "gt911", "x": 474, "y": 270,
                              "press_seen": True, "release_seen": guest_wall_seconds >= 4}}

        session.control = SimpleNamespace(request=read_state)
        session._stop_event = SimpleNamespace(wait=wait)
        session._check_cancelled = Mock()
        clock = SimpleNamespace(monotonic=lambda: guest_wall_seconds)
        with patch("device_service.time", clock):
            receipt = session._tab5_tap_receipt(474, 270)
        self.assertEqual(receipt["controller_reports"], {"reports": 2, "acknowledged": 2})

    def test_requested_frame_is_bound_to_its_reply_id(self):
        parent, peer = socket.socketpair()
        self.addCleanup(peer.close)
        consumer = runtime.Control(parent, lambda _: None, lambda *_: None)
        self.addCleanup(consumer.close)
        board = runtime.BOARDS["cardputer-adv"]
        pixels = b"\x00\xf8" * (240 * 135)
        frame = b"\x01" + struct.pack("<HH", *board.size) + pixels

        def simulator():
            with peer.makefile("rb") as request:
                size = struct.unpack(">I", request.read(4))[0]
                message = json.loads(request.read(size))
            # A different request's frame must not turn into a successful capture.
            for request_id in (message["id"] + 1, message["id"]):
                body = b"\x06" + struct.pack("<I", request_id) + frame
                peer.sendall(b"\x82\x7e" + struct.pack(">H", len(body)) + body)

        server = threading.Thread(target=simulator)
        server.start()
        data = consumer.request("frame")
        server.join(timeout=2)
        self.assertEqual(runtime.decode_frame(data, board), (240, 135, pixels))

    def test_poweroff_record_survives_control_eof(self):
        owner, guest = socket.socketpair()
        self.addCleanup(guest.close)
        consumer = runtime.Control(owner, lambda _: None, lambda *_: None)
        self.addCleanup(consumer.close)
        body = b"\x07\x01" + struct.pack("<HH", 80, 160) + b"\x00\x00" * (80 * 160)
        guest.sendall(b"\x82\x7e" + struct.pack(">H", len(body)) + body)
        guest.shutdown(socket.SHUT_WR)
        consumer.reader.join(timeout=2)
        self.assertTrue(consumer.closed)
        self.assertEqual(consumer.poweroff_frame, body[1:])
