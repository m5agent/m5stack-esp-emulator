#!/usr/bin/env python3
import functools
import hashlib
import json
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
DEVICE_IDS = {row["id"] for row in json.loads((ROOT / "devices/catalog.source.json").read_text())["devices"]}
PERIPHERAL_MODELS = json.loads((ROOT / "platform/peripherals/catalog.json").read_text())["models"]
sys.path.insert(0, str(ROOT / "platform/tools"))
from serve import BrowserSite, Handler
from device_service import DeviceService
from device_service_specs import load_device_specs


class ServeWorkbenchRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        web = root / "platform/web"
        web.mkdir(parents=True)
        cls.index = b'<!doctype html><script src="/platform/web/public.js"></script>'
        cls.sessions = b'<!doctype html><main>existing session console</main>'
        (web / "index.html").write_bytes(cls.index)
        (web / "sessions.html").write_bytes(cls.sessions)
        (web / "public.js").write_bytes(b"export const canonical = true;\n")

        state = root / "private-state"
        state.mkdir()
        (state / "session.json").write_text("{}")
        (root / "session-link.json").symlink_to(state / "session.json")
        admin_path = root / "admin-file"
        admin_path.touch()

        class RouteHandler(Handler):
            service = Mock(state_dir=state)
            private_files = (admin_path,)

            def _get_service(self):
                raise AssertionError("static aliases must not allocate or adopt a session")

            def _handle_v1(self, method, path, query):
                self._json({"method": method, "path": path, "query": query})

        cls.server = ThreadingHTTPServer(
            ("127.0.0.1", 0), functools.partial(RouteHandler, directory=str(root))
        )
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        cls.tmp.cleanup()

    def test_static_routes_do_not_serve_session_state_or_credential_files(self):
        for method in ("GET", "HEAD"):
            for path in ("/private-state/", "/private-state/session.json", "/PRIVATE-STATE/session.json",
                         "/session-link.json", "/admin-file"):
                with self.subTest(method=method, path=path), self.assertRaises(HTTPError) as denied:
                    urlopen(Request(self.base + path, method=method), timeout=5)
                self.assertEqual(denied.exception.code, 404)
                denied.exception.close()

    def test_root_and_existing_workbench_urls_serve_one_canonical_page(self):
        for path in ("/", "/index.html", "/platform/web/", "/platform/web/index.html"):
            with self.subTest(path=path), urlopen(self.base + path, timeout=5) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(response.headers.get_content_type(), "text/html")
                self.assertEqual(response.read(), self.index)
                self.assertIsNone(response.headers.get("Location"))

    def test_workbench_query_stays_on_requested_url_without_redirect(self):
        path = "/?device=cores3&mode=service&view=sessions"
        with urlopen(self.base + path, timeout=5) as response:
            self.assertEqual(response.url, self.base + path)
            self.assertEqual(response.read(), self.index)

    def test_legacy_session_urls_preserve_console_and_query_without_adoption(self):
        query = "?state=running&session=existing-session"
        for path in ("/sessions", "/sessions/", "/sessions.html", "/platform/web/sessions.html"):
            with self.subTest(path=path), urlopen(self.base + path + query, timeout=5) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(response.url, self.base + path + query)
                self.assertEqual(response.read(), self.sessions)
                self.assertIsNone(response.headers.get("Location"))

    def test_head_uses_the_same_aliases_without_sending_html_body(self):
        for path, expected in (("/", self.index), ("/index.html", self.index),
                               ("/sessions", self.sessions), ("/sessions.html", self.sessions)):
            request = Request(self.base + path, method="HEAD")
            with self.subTest(path=path), urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(int(response.headers["Content-Length"]), len(expected))
                self.assertEqual(response.read(), b"")

    def test_workbench_assets_and_api_routes_are_not_rewritten(self):
        with urlopen(self.base + "/platform/web/public.js", timeout=5) as response:
            self.assertEqual(response.read(), b"export const canonical = true;\n")
        with urlopen(self.base + "/api/v1/sessions?state=running", timeout=5) as response:
            self.assertEqual(json.load(response), {
                "method": "GET", "path": "/api/v1/sessions", "query": {"state": ["running"]},
            })

    def test_unknown_page_does_not_fall_back_to_workbench(self):
        for path in ("/session", "/index.htm", "/sessions/not-a-route"):
            with self.subTest(path=path), self.assertRaises(HTTPError) as error:
                urlopen(self.base + path, timeout=5)
            self.assertEqual(error.exception.code, 404)


class ServeBrowserSiteTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.source = root / "source"
        self.export = root / "export"
        paths = {
            "coi-serviceworker.js", "platform/web/index.html",
            "platform/web/site-config.json", "platform/web/browser-profiles.json",
            "platform/web/qemu-browser-profiles.json", "platform/web/uiflow-workbench-profiles.json",
            "platform/runtime/littlefs/manifest.json", "platform/runtime/littlefs/littlefs.mjs",
            "platform/runtime/littlefs/littlefs.wasm",
        }
        for directory, target in (("qemu", "xtensa"), ("qemu-c61", "riscv32")):
            prefix = f"platform/runtime/{directory}/"
            paths.add(prefix + "runtime.json")
            paths.update(prefix + f"qemu-system-{target}{suffix}" for suffix in (".js", ".worker.js", ".wasm"))
        config = {
            "browser_board_execution": True,
            "browser_runtime_engine": "qemu-wasm",
            "publication_eligible": True,
            "service_url": "",
        }
        rows = []
        for name in sorted(paths):
            asset = self.export / name
            asset.parent.mkdir(parents=True, exist_ok=True)
            content = json.dumps(config).encode() if name.endswith("site-config.json") else name.encode()
            asset.write_bytes(content)
            rows.append({"path": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()})
        manifest = {
            "kind": "m5stack-public-site",
            "schema_version": 1,
            "base_path": "/",
            "firmware_bundled": False,
            "publication_eligible": True,
            "candidate_profiles": [],
            "assets": rows,
        }
        data = json.dumps(manifest).encode()
        (self.export / "public-site-manifest.json").write_bytes(data)
        self.manifest_sha = hashlib.sha256(data).hexdigest()
        self.wasm = "platform/runtime/qemu-c61/qemu-system-riscv32.wasm"
        for name, content in (
            ("platform/web/sessions.html", b"session console"),
            ("platform/web/index.html", b"source index"),
            (self.wasm, b"stale runtime"),
        ):
            asset = self.source / name
            asset.parent.mkdir(parents=True, exist_ok=True)
            asset.write_bytes(content)

    def test_browser_overlay_and_device_service_share_the_same_origin(self):
        site = BrowserSite(self.export, self.manifest_sha)

        class RouteHandler(Handler):
            browser_site = site

            def _handle_v1(self, method, path, query):
                self._json({"path": path})

        server = ThreadingHTTPServer(
            ("127.0.0.1", 0), functools.partial(RouteHandler, directory=str(self.source))
        )
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        origin = f"http://127.0.0.1:{server.server_port}"
        for name, content in (
            ("/", b"platform/web/index.html"),
            ("/platform/web/", b"platform/web/index.html"),
            ("/sessions", b"session console"),
            ("/" + self.wasm, self.wasm.encode()),
        ):
            with self.subTest(name=name), urlopen(origin + name, timeout=5) as response:
                self.assertEqual(response.read(), content)
        with urlopen(origin + "/platform/web/site-config.json", timeout=5) as response:
            config = json.load(response)
            self.assertEqual(config["service_url"], origin)
            self.assertEqual(config["browser_runtime_engine"], "qemu-wasm")
        with urlopen(origin + "/api/v1/devices", timeout=5) as response:
            self.assertEqual(json.load(response), {"path": "/api/v1/devices"})
        (self.export / self.wasm).unlink()
        with self.assertRaises(HTTPError) as error:
            urlopen(origin + "/" + self.wasm, timeout=5)
        self.assertEqual(error.exception.code, 404)

    def esp32sim_export(self, *, mixed=False, legacy=False):
        manifest_path = self.export / "public-site-manifest.json"
        manifest = json.loads(manifest_path.read_text())
        files = {row["path"]: (self.export / row["path"]).read_bytes() for row in manifest["assets"]
                 if mixed or not row["path"].startswith("platform/runtime/")}
        config_path = "platform/web/site-config.json"
        config = json.loads(files[config_path])
        profiles = ["m5stack-cores3", "m5stack-cardputer-adv"]
        bundles = {"esp32sim": profiles}
        if legacy:
            bundles["esp32sim-legacy"] = ["papers3", "stopwatch"]
        config.update(browser_runtime_engine="esp32sim", browser_qemu_available=mixed,
                      browser_esp32sim_profiles=[profile for items in bundles.values() for profile in items])
        files[config_path] = json.dumps(config).encode()
        for directory, items in bundles.items():
            prefix = f"platform/runtime/{directory}/"
            files[prefix + "runtime.json"] = json.dumps({"profiles": items}).encode()
            for name in ("esp32sim.wasm", "esp32s3_rev0_rom.elf", "LICENSE", "ROM_LICENSE", "NOTICE"):
                files[prefix + name] = name.encode()
        manifest["assets"] = []
        for name, content in files.items():
            path = self.export / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            manifest["assets"].append({"path": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()})
        raw = json.dumps(manifest).encode()
        manifest_path.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def test_admits_mixed_browser_export_with_legacy_profiles(self):
        site = BrowserSite(self.export, self.esp32sim_export(mixed=True, legacy=True))
        self.assertIn(self.wasm, site.assets)
        self.assertIn("platform/runtime/esp32sim/esp32sim.wasm", site.assets)
        self.assertIn("platform/runtime/esp32sim-legacy/esp32sim.wasm", site.assets)

    def test_mixed_export_requires_c61_only_when_declared(self):
        self.esp32sim_export(mixed=True)
        path = self.export / "public-site-manifest.json"
        manifest = json.loads(path.read_text())
        manifest["assets"] = [row for row in manifest["assets"]
                              if not row["path"].startswith("platform/runtime/qemu-c61/")]
        registry_name = "platform/web/qemu-browser-profiles.json"
        for target in ("xtensa-softmmu", "riscv32-softmmu"):
            registry = json.dumps({"profiles": [{"target": target}]}).encode()
            (self.export / registry_name).write_bytes(registry)
            row = next(row for row in manifest["assets"] if row["path"] == registry_name)
            row.update(bytes=len(registry), sha256=hashlib.sha256(registry).hexdigest())
            raw = json.dumps(manifest).encode()
            path.write_bytes(raw)
            digest = hashlib.sha256(raw).hexdigest()
            if target == "xtensa-softmmu":
                BrowserSite(self.export, digest)
            else:
                with self.assertRaisesRegex(ValueError, "missing.*qemu-c61"):
                    BrowserSite(self.export, digest)

    def test_admits_esp32sim_only_without_qemu_assets(self):
        site = BrowserSite(self.export, self.esp32sim_export())
        self.assertIn("platform/runtime/esp32sim/esp32sim.wasm", site.assets)
        self.assertNotIn(self.wasm, site.assets)

    def test_rejects_tampered_esp32sim_asset(self):
        digest = self.esp32sim_export()
        wasm = self.export / "platform/runtime/esp32sim/esp32sim.wasm"
        wasm.write_bytes(b"x" * wasm.stat().st_size)
        with self.assertRaisesRegex(ValueError, "asset SHA-256 mismatch"):
            BrowserSite(self.export, digest)

    def test_activation_rejects_a_changed_or_missing_browser_asset(self):
        asset = self.export / self.wasm
        asset.write_bytes(b"x" * asset.stat().st_size)
        with self.assertRaisesRegex(ValueError, "asset SHA-256 mismatch"):
            BrowserSite(self.export, self.manifest_sha)
        asset.unlink()
        with self.assertRaisesRegex(ValueError, "asset unavailable"):
            BrowserSite(self.export, self.manifest_sha)


class ServeCreateRecoveryApiTests(unittest.TestCase):
    def test_catalog_prepare_and_reconcile_require_the_current_control_credential(self):
        with tempfile.TemporaryDirectory() as state:
            service = DeviceService(state_dir=Path(state), api_token="original")

            class RecoveryHandler(Handler):
                api_token = "original"
                previous_api_token = None

            RecoveryHandler.service = service
            with ThreadingHTTPServer(("127.0.0.1", 0), RecoveryHandler) as server:
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()

                def request(path, token, body=None):
                    headers = {"Content-Type": "application/json"}
                    if token is not None:
                        headers["Authorization"] = f"Bearer {token}"
                    req = Request(f"http://127.0.0.1:{server.server_port}/api/v1" + path,
                                  data=None if body is None else json.dumps(body).encode(),
                                  headers=headers)
                    try:
                        with urlopen(req, timeout=5) as response:
                            return response.status, json.load(response)
                    except HTTPError as response:
                        return response.code, json.load(response)

                try:
                    status, catalog = request("/devices", "original")
                    self.assertEqual(status, 200)
                    self.assertEqual(catalog["workbench_create_recovery"], "workbench-v2")
                    instance = {"instance_id": catalog["workbench_instance_id"]}
                    path = "/sessions/prepare-create"
                    self.assertEqual(request(path, "wrong", instance)[0], 401)
                    status, ticket = request(path, "original", instance)
                    self.assertEqual(status, 201)
                    self.assertEqual(ticket["instance_id"], instance["instance_id"])
                    self.assertEqual(service.worker_status()["active_lease_count"], 0)
                    lookup = {**instance, "idempotency_key": ticket["idempotency_key"]}
                    for malformed in ([], None, "F" * 32, "0" * 31):
                        self.assertEqual(request(path, "original", {"instance_id": malformed})[0], 400)
                        self.assertEqual(request("/sessions/reconcile-create", "original",
                                                 {**lookup, "instance_id": malformed})[0], 400)
                    self.assertEqual(request(path, "original", {"instance_id": "0" * 32})[0], 409)
                    path = "/sessions/reconcile-create"
                    self.assertEqual(request(path, "original", {**lookup, "terminal_only": True})[1]["state"], "pending")
                    self.assertEqual(request(path, "original", lookup)[1]["state"], "not_created")
                    service.set_api_tokens("replacement")
                    RecoveryHandler.api_token = "replacement"
                    self.assertEqual(request(path, "original", lookup)[0], 401)
                    status, receipt = request(path, "replacement", lookup)
                    self.assertEqual((status, receipt["state"], receipt["session_id"]), (200, "not_created", None))
                    self.assertEqual(request(path, "replacement", {**lookup, "instance_id": "0" * 32})[0], 409)
                    service.set_api_tokens(None)
                    RecoveryHandler.api_token = None
                    status, ticket = request("/sessions/prepare-create", None, instance)
                    self.assertEqual(status, 201)
                    status, receipt = request(path, None, {**instance, "idempotency_key": ticket["idempotency_key"]})
                    self.assertEqual((status, receipt["state"]), (200, "not_created"))
                    self.assertEqual(request(path, None, {"key_sha256": "0" * 64})[0], 503)
                finally:
                    server.shutdown()
                    thread.join(timeout=5)
                    service.close_all()


class ServePeripheralApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # A /api/v1 read initializes the service before dispatching the catalog
        # route. Never acquire the user's default worker-state directory or
        # reuse a Handler service left behind by another HTTP test.
        cls.tmp = tempfile.TemporaryDirectory()
        cls.service = DeviceService(state_dir=Path(cls.tmp.name))

        class InventoryHandler(Handler):
            service = cls.service
            api_token = None
            previous_api_token = None

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), InventoryHandler)
        cls.thread = threading.Thread(
            target=cls.server.serve_forever,
            daemon=True,
        )
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        cls.service.close_all()
        cls.tmp.cleanup()

    def get_json(self, path: str):
        with urlopen(self.base + path, timeout=5) as response:
            return json.load(response)

    def test_stackchan_inventory_is_complete(self):
        row = self.get_json("/api/peripherals/stackchan")
        self.assertTrue(row["complete"])
        self.assertEqual(row["peripheral_status"], "simulated")
        self.assertEqual(len(row["components"]), 23)
        self.assertTrue(
            {"port-a-joystick2", "port-a-ncir2", "port-a-4relay"}
            <= {component["id"] for component in row["components"]}
        )
        self.assertIn("stackchan-native-port-a-units", row["runtime_cases"]["external"])
        self.assertIn(
            "stackchan-peripherals",
            row["runtime_cases"]["matrix"],
        )

    def test_radio_pair_advertises_modes_and_rejects_untyped_requests(self):
        device = self.get_json("/api/v1/devices/nanoc6")
        self.assertEqual(device["runtimes"]["esp32sim"]["radio_pair_modes"],
                         ["nanoc6-thread", "nanoc6-zigbee"])
        request = Request(
            self.base + "/api/v1/radio-pairs",
            method="POST",
            data=b'{"mode":"nanoc6-thread","firmware_ids":["id"],"peer_port":8080}',
            headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as rejected:
            urlopen(request, timeout=5)
        self.assertEqual(rejected.exception.code, 400)
        self.assertEqual(json.load(rejected.exception)["error"]["code"], "invalid_radio_pair")

    def test_session_get_returns_live_session_state(self):
        state = {"session_id": "lease", "state": "running",
                 "guest_progress": {"kind": "retired_instructions", "value": 5}}
        session = Mock()
        session.session_state.return_value = state
        session.owner_session_view.side_effect = lambda snapshot, owner: snapshot
        with patch.object(self.service, "get_session", return_value=session) as get_session:
            self.assertEqual(self.get_json("/api/v1/sessions/lease"), state)
        get_session.assert_called_once_with("lease", session_owner="")
        session.session_state.assert_called_once_with()
        session.owner_session_view.assert_called_once_with(state, "")
        session.snapshot.assert_not_called()

    def test_filesystem_source_query_requires_one_explicit_flag(self):
        route = "/api/v1/sessions/lease/storage/filesystem"
        session = Mock()
        with patch.object(self.service, "get_session", return_value=session):
            for query in ("?include_source=", "?include_source=1&include_source=", "?include_source=2"):
                with self.subTest(query=query), self.assertRaises(HTTPError) as rejected:
                    self.get_json(route + query)
                self.assertEqual(rejected.exception.code, 400)
        session.filesystem_storage_inventory.assert_not_called()
        for query in ("", "?include_source=0", "?include_source=1", "?include_source=2"):
            with self.subTest(query=query), self.assertRaises(HTTPError) as missing:
                self.get_json(route + query)
            self.assertEqual(missing.exception.code, 404)

    def test_tab5_inventory_preserves_blockers(self):
        row = self.get_json("/api/peripherals/tab5")
        self.assertFalse(row["complete"])
        self.assertEqual(set(row["blocked_models"]),
                         {"esp32c6-hosted", "ip2326", "rs485"})
        self.assertEqual(
            row["completion_exemption"]["review_by"],
            "2026-12-31",
        )
        self.assertIn(
            "tab5-hosted-peripherals",
            row["runtime_cases"]["external"],
        )
        self.assertIn("tab5-csi-sc2356", row["runtime_cases"]["external"])

    def test_all_peripherals_inventory(self):
        payload = self.get_json("/api/peripherals")
        self.assertEqual({row["id"] for row in payload["devices"]}, DEVICE_IDS)
        self.assertEqual(payload["runtime_coverage"]["covered_models"],
                         sum(model["status"] == "simulated" for model in PERIPHERAL_MODELS.values()))
        self.assertEqual(
            sum(row["complete"] for row in payload["devices"]),
            13,
        )

    def test_runtime_interfaces_api(self):
        payload = self.get_json("/api/peripheral-interfaces")
        self.assertEqual(set(payload["models"]), set(PERIPHERAL_MODELS))
        self.assertEqual(payload["model_count"], len(PERIPHERAL_MODELS))
        self.assertEqual(payload["device_count"], len(DEVICE_IDS))
        bmi270 = payload["models"]["bmi270"]
        self.assertTrue(bmi270["interfaces"])
        self.assertIn("sticks3-peripherals", bmi270["evidence_cases"])

    def test_single_model_runtime_interfaces_api(self):
        payload = self.get_json("/api/peripheral-interfaces/bmi270")
        self.assertEqual(payload["kind"], "imu")
        self.assertTrue(payload["interfaces"])

    def test_external_unit_inventory_is_separate_from_board_models(self):
        payload = self.get_json("/api/v1/units?device_id=cores3")
        self.assertEqual(len(payload["units"]), 164)
        self.assertEqual([host["device_id"] for host in payload["hosts"]], ["cores3"])
        port = next(port for port in payload["hosts"][0]["ports"] if port["id"] == "port-a")
        self.assertEqual(port["pins"], {"yellow": 2, "white": 1})
        self.assertEqual(port["visual_port"], "grove")

    def test_unit_inventory_for_catalog_device_without_unit_host(self):
        payload = self.get_json("/api/v1/units?device_id=chain-captain")
        self.assertEqual((payload["units"], payload["hosts"]), ([], []))
        with self.assertRaises(HTTPError) as missing:
            self.get_json("/api/v1/units?device_id=not-a-catalog-device")
        self.assertEqual(missing.exception.code, 404)
        self.assertEqual(json.load(missing.exception)["error"]["code"], "unknown_device")

    def test_runtime_devices_have_unit_host_discovery_or_an_explicit_exception(self):
        catalog = json.loads((ROOT / "devices/catalog.source.json").read_text())
        qemu_browser = json.loads((ROOT / "platform/web/qemu-browser-profiles.json").read_text())
        native_browser = json.loads((ROOT / "platform/web/esp32sim-browser-boards.json").read_text())
        runtime_ids = (
            {device_id for device_id, spec in load_device_specs().items() if spec.supported}
            | {row["id"] for row in catalog["devices"] if row["runtime"].get("esp32sim")}
            | {row["deviceId"] for row in qemu_browser["profiles"]}
            | {row["deviceId"] for row in native_browser}
        )
        # Existing runtime devices awaiting a separate connector inventory.
        exceptions = {
            "cardputer", "chain-captain", "corematrix", "m5paper",
            "paperdiy", "papers3", "timercamera", "unit-c6l",
        }
        hosts = {row["device_id"] for row in self.get_json("/api/v1/units")["hosts"]}
        self.assertEqual((runtime_ids & DEVICE_IDS) - hosts, exceptions)

    def test_corep4x_unit_inventory_exposes_qualified_port_a_attachment(self):
        payload = self.get_json("/api/v1/units?device_id=corep4x")
        host, = payload["hosts"]
        self.assertEqual(host["device_id"], "corep4x")
        port, = host["ports"]
        self.assertEqual(port["id"], "port-a")
        self.assertEqual(port["visual_port"], "grove")
        self.assertEqual(port["pins"], {"yellow": 18, "white": 16})
        admitted = [row for row in payload["units"] if row["host_admission"]["admitted"]]
        self.assertEqual([row["id"] for row in admitted], ["joystick2"])
        self.assertEqual(admitted[0]["host_admission"]["ports"], [
            {"port_id": "port-a", "admitted": True, "runtime": "esp32sim"},
        ])

    def test_unit_protocol_description_does_not_claim_guest_execution(self):
        payload = self.get_json("/api/v1/units/env-iii")
        self.assertEqual(payload["interface"]["address_7bit"], [0x44, 0x70])
        self.assertIn(payload["runtime"]["status"], {"developing", "implemented", "validated"})
        if payload["runtime"]["status"] != "validated":
            self.assertTrue(payload["runtime"]["blocker"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
