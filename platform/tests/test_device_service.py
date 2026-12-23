#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import io
import json
import os
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import uuid
import zipfile
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
SERVICE_INVENTORY_IDS = [
    row["id"] for row in json.loads(
        (ROOT / "tests/uiflow2/device_matrix.json").read_text()
    )["devices"]
]
sys.path.insert(0, str(ROOT / "platform/tools"))
sys.path.insert(0, str(ROOT / "platform/tests"))

import device_service as device_service_module
from device_service import (
    DEFAULT_MAX_PER_DEVICE,
    DEFAULT_MAX_SESSIONS,
    MAX_ARTIFACT_BYTES,
    MAX_ARTIFACT_CHUNK_BYTES,
    QMP,
    DeviceService,
    DeviceSession,
    Esp32SimDeviceSession,
    ServiceError,
    StoragePolicy,
    default_session_ready_timeout,
    effective_session_ready_timeout,
)
from device_service_namespace_recovery import GatewayColdRecoveryReceipt
from nvs_image import PAGE_SIZE, build_string_nvs_image
from network_egress import EgressEndpoint
from serve import Handler, _wait_for_session, service_origin_from_host
from test_device_service_namespace_recovery import (
    GATEWAY_SESSION_ID,
    SUCCESSOR_BOOT_ID,
    gateway_cold_authority,
    gateway_cold_journal,
)
from test_firmware_analysis import build_flash
from worker_auth import sign_worker_request


NETWORK_LIFECYCLE_FIXTURE = """
import hashlib,os,subprocess
def _write_lifecycle(out_dir):
    def probe(field):
        return subprocess.check_output(
            ['ps','-ww','-p',str(os.getpid()),'-o',field+'='],text=True
        ).strip()
    receipt={'schema_version':1,'kind':'m5stack-network-lane-lifecycle',
        'state':'cleanup-complete','cleanup_complete':True,
        'runner':{'pid':os.getpid(),'start_token':probe('lstart'),
            'command_sha256':hashlib.sha256(probe('command').encode()).hexdigest()},
        'children':{'ble':None,'emulator':None}}
    (out_dir/'lifecycle.json').write_text(json.dumps(receipt))
"""


def hermetic_flash_preparer(
    spec: device_service_module.DeviceSpec,
    image: Path,
    firmware_sha: str,
    work_dir: Path,
) -> dict:
    data = image.read_bytes()
    if len(data) > spec.flash_size:
        raise ValueError("firmware exceeds device flash size")
    target = work_dir / "virtual-flash.bin"
    target.write_bytes(data.ljust(spec.flash_size, b"\xff"))
    return {
        "transport": "test-host-image",
        "verified": True,
        "flash_size": spec.flash_size,
        "firmware_sha256": firmware_sha,
        "virtual_flash": str(target),
    }


def build_flash_with_nvs_partition(*, nvs_size: int = 0x6000) -> bytes:
    base = build_flash()
    image = bytearray(b"\xff" * len(base))
    image[:0x8000] = base[:0x8000]
    image[0x10000:] = base[0x10000:]
    if nvs_size > 0x6000:
        raise ValueError("test NVS partition exceeds space before app")
    entries = []
    for subtype, offset, size, label in (
        (2, 0x9000, nvs_size, b"nvs"),
        (0, 0x10000, 0x2000, b"factory"),
    ):
        entry = bytearray(32)
        struct.pack_into("<H", entry, 0, 0x50AA)
        entry[2] = 1 if subtype == 2 else 0
        entry[3] = subtype
        struct.pack_into("<II", entry, 4, offset, size)
        entry[12 : 12 + len(label)] = label
        entries.append(entry)
    table = b"".join(entries)
    md5_entry = bytearray(32)
    struct.pack_into("<H", md5_entry, 0, 0xEBEB)
    md5_entry[16:32] = hashlib.md5(table).digest()
    image[0x8000 : 0x8000 + len(table)] = table
    image[0x8000 + len(table) : 0x8000 + len(table) + 32] = md5_entry
    return bytes(image)


def build_flash_with_bootloader_flash_size(flash_size_code: int) -> bytes:
    image = bytearray(b"\xff" * (4 << 20))
    base = build_flash()
    image[: len(base)] = base
    image[3] = (image[3] & 0x0F) | (flash_size_code << 4)
    entries = []
    for subtype, offset, size, label in (
        (0x10, 0x10000, 0x330000, b"app0"),
        (0x11, 0x340000, 0x330000, b"app1"),
    ):
        entry = bytearray(32)
        struct.pack_into("<H", entry, 0, 0x50AA)
        entry[2] = 0
        entry[3] = subtype
        struct.pack_into("<II", entry, 4, offset, size)
        entry[12 : 12 + len(label)] = label
        entries.append(entry)
    table = b"".join(entries)
    md5_entry = bytearray(32)
    struct.pack_into("<H", md5_entry, 0, 0xEBEB)
    md5_entry[16:32] = hashlib.md5(table).digest()
    image[0x8000 : 0x8000 + len(table)] = table
    image[0x8000 + len(table) : 0x8000 + len(table) + 32] = md5_entry
    return bytes(image)


def webburner_package(image: bytes) -> bytes:
    parts = {
        "bootloader.bin": image[:0x8000],
        "partition-table.bin": image[0x8000:0x10000],
        "application.bin": image[0x10000:],
    }
    offsets = {
        "bootloader.bin": 0,
        "partition-table.bin": 0x8000,
        "application.bin": 0x10000,
    }
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "manifest.json",
            json.dumps(
                {
                    "name": "Web Probe",
                    "version": "2.0.0",
                    "builds": [
                        {
                            "chipFamily": "ESP32-S3",
                            "parts": [
                                {
                                    "path": name,
                                    "offset": offsets[name],
                                }
                                for name in parts
                            ],
                        }
                    ],
                }
            ),
        )
        for name, data in parts.items():
            archive.writestr(name, data)
    return output.getvalue()


def evidence_zip() -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("manifest.json", '{"status":"PASS"}\n')
    return output.getvalue()


def seal_manifest(manifest: dict) -> dict:
    manifest["manifest_id"] = device_service_module.canonical_json_sha256(
        device_service_module.manifest_identity_payload(manifest)
    )
    return manifest


def review_create_request(*, expires_at=None):
    expires_at = int(time.time()) + 300 if expires_at is None else expires_at
    nonce = uuid.uuid4().hex
    key = f"review-v1:{expires_at}:{nonce}"
    body = {"device_id": "sticks3", "ttl_seconds": 60}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    proof = {"expires_at": expires_at, "nonce": nonce, "key_sha256": hashlib.sha256(key.encode()).hexdigest(),
             "request_sha256": hashlib.sha256(canonical).hexdigest()}
    return {**body, "idempotency_key": key}, proof


def frozen_session_adapter(test):
    """Exercise historical adapter internals with inert executables and no public selector."""
    patcher = mock.patch.object(device_service_module, "session_runtime",
                                side_effect=lambda payload: payload.get("runtime", "qemu"))
    patcher.start()
    test.addCleanup(patcher.stop)


class DeviceServiceUnitTests(unittest.TestCase):
    def setUp(self):
        frozen_session_adapter(self)
        self.tmp = tempfile.TemporaryDirectory()
        runtime = Path(self.tmp.name) / "runtime"
        runtime.mkdir()
        qemu = runtime / "qemu-system-xtensa"
        qemu.write_text(
            "#!/bin/sh\nprintf '%s\\n' 'm5cardputer Original Cardputer' "
            "'m5papers3 PaperS3' 'm5paperdiy PaperDIY'\n"
        )
        qemu.chmod(0o755)
        rom_dir = runtime / "pc-bios"
        rom_dir.mkdir()
        esp_emu = runtime / "esp-emu"
        esp_emu.write_text("#!/bin/sh\nexit 0\n")
        esp_emu.chmod(0o755)
        emulator_rom = runtime / "esp32p4_rev0_rom.elf"
        emulator_rom.write_bytes(b"test rom")
        efuse = runtime / "efuse.bin"
        efuse.write_bytes(b"\0" * 4096)
        c6_firmware = runtime / "c6.bin"
        c6_firmware.write_bytes(b"test c6 firmware")
        qemu_reference = runtime / "qemu-reference.bin"
        qemu_reference.write_bytes(b"\xff" * (4 << 20))
        tab5_reference = runtime / "tab5-reference.bin"
        tab5_reference.write_bytes(b"\xff" * (16 << 20))
        specs = {}
        for device_id, spec in device_service_module.load_device_specs().items():
            if spec.service_kind == "tab5":
                spec = replace(
                    spec,
                    emulator=esp_emu,
                    rom=emulator_rom,
                    efuse=efuse,
                    c6_firmware=c6_firmware,
                    reference_path=tab5_reference,
                )
            else:
                spec = replace(
                    spec,
                    qemu=qemu,
                    rom_dir=rom_dir,
                    flash_emulator=(
                        esp_emu if spec.flash_emulator is not None else None
                    ),
                    reference_path=qemu_reference,
                )
            # This hermetic fixture substitutes the frozen QEMU executables.
            specs[device_id] = replace(spec, default_runtime="qemu")
        self.service = DeviceService(
            state_dir=Path(self.tmp.name),
            max_sessions=2,
            max_per_device=1,
            flash_preparer=hermetic_flash_preparer,
        )
        self.service.specs = specs

    def tearDown(self):
        self.service.close_all()
        self.tmp.cleanup()

    def test_same_origin_service_configuration_uses_validated_host(self):
        self.assertEqual(
            service_origin_from_host("127.0.0.1:8787", secure=False),
            "http://127.0.0.1:8787",
        )
        self.assertEqual(
            service_origin_from_host("[::1]:8787", secure=True),
            "https://[::1]:8787",
        )
        for host in (
            None,
            "",
            " user@example.test",
            "example.test/path",
            "example.test?query=1",
            "example.test#fragment",
            "example.test:invalid",
        ):
            with self.subTest(host=host):
                self.assertIsNone(
                    service_origin_from_host(host, secure=False)
                )

    def test_live_mode_initializes_reference_once_and_preserves_create_idempotency(self):
        source_sha = "a" * 64
        firmware = {"firmware_id": "b" * 64, "sha256": "b" * 64, "device_id": "cores3",
                    "source": {"kind": "uiflow", "artifact_id": source_sha,
                               "metadata": {"source_sha256": source_sha}}}
        request = {"device_id": "cores3", "program_mode": "uiflow-live", "idempotency_key": "live-mode-test"}
        with mock.patch.object(self.service, "create_uiflow_firmware", return_value=firmware) as compose, \
             mock.patch.object(self.service.firmware, "get", return_value=firmware), \
             mock.patch.object(self.service.firmware, "path", return_value=self.service.specs["cores3"].reference_path), \
             mock.patch.object(DeviceSession, "start"):
            result = self.service.create_session(request)
            replay = self.service.create_session(dict(request))
        self.assertEqual(compose.call_count, 1)
        files = compose.call_args.args[0]["files"]
        self.assertIn("os.dupterm", files["boot.py"])
        self.assertIn("_uiflow_run_main = False", files["boot.py"])
        self.assertEqual(files["main.py"], "pass\n")
        session = self.service.get_session(result["session_id"])
        self.assertEqual(session.program_transport, "uart-repl")
        self.assertEqual(session.ready_marker, "M5EMU_UART_REPL_READY")
        self.assertEqual(result["session_id"], replay["session_id"])
        self.assertTrue(replay["idempotent_replay"])
        self.assertNotIn("firmware_id", request, "caller request must remain unchanged")

    def test_live_mode_rejects_conflicts_before_composing_or_reserving_a_lease(self):
        for extra, code in (
            ({"program_mode": []}, "unsupported_program_mode"),
            ({"runtime": "qemu-unified"}, "unsupported_program_mode"),
            ({"firmware_id": "b" * 64}, "program_mode_firmware_conflict"),
            ({"uiflow_source_sha256": "a" * 64}, "program_mode_firmware_conflict"),
            ({"ready_marker": "USER_APPLICATION_READY"}, "program_mode_ready_conflict"),
            ({"ready": {"frame_nonblank": True}}, "program_mode_ready_conflict"),
        ):
            with self.subTest(extra=extra), mock.patch.object(self.service, "create_uiflow_firmware") as compose:
                with self.assertRaises(ServiceError) as error:
                    self.service.create_session({"device_id": "cores3", "program_mode": "uiflow-live", **extra})
                self.assertEqual(error.exception.code, code)
                compose.assert_not_called()
                self.assertEqual(self.service.capacity()["active_sessions"], 0)

    def test_program_modes_require_a_ready_native_runtime(self):
        installation = device_service_module.esp32sim.Installation
        with mock.patch.object(installation, "ready", return_value=False):
            for device_id in ("cores3", "tab5", "nanoc6"):
                self.assertEqual(self.service.get_device(device_id)["program_modes"], [])
        with mock.patch.object(installation, "ready", return_value=True):
            for device_id in ("cores3", "tab5", "nanoc6"):
                row = self.service.get_device(device_id)
                self.assertEqual(row["program_modes"], ["uiflow-live"])
                self.assertEqual(row["program_features"]["runtimes"], ["esp32sim"])
                self.assertEqual(row["program_features"]["entrypoints"], ["main.py"])
                self.assertIs(row["program_features"]["mpy_entrypoint"], False)

    @mock.patch.object(device_service_module.esp32sim.Installation, "ready", return_value=True)
    def test_native_uiflow_profiles_advertise_live_programming(self, _ready):
        for device_id in ("sticks3", "stickc-plus-se", "cardputer", "nanoc6", "corematrix", "m5go-v26"):
            with self.subTest(device_id=device_id):
                features = self.service.get_device(device_id)["program_features"]
                self.assertIn("esp32sim", features["runtimes"])
                self.assertEqual(features["entrypoints"], ["main.py"])

    def test_native_builtin_repl_is_not_reopened_as_a_uart_driver(self):
        for device_id in ("atom-echo", "atomu", "atom-echos3r"):
            with self.subTest(device_id=device_id):
                files = device_service_module.live_bootstrap_files(device_id, native=True)
                self.assertIn("M5EMU_UART_REPL_READY", files["boot.py"])
                self.assertNotIn("from machine import UART", files["boot.py"])

    def test_tab5_live_bootstrap_and_panel_variants_use_uart0(self):
        runtime = device_service_module.esp32sim
        for variant in runtime.TAB5_PANELS.values():
            self.assertEqual(variant.repl_console, "uart0")
        files = device_service_module.live_bootstrap_files("tab5", native=True)
        self.assertIn("UART(0,", files["boot.py"])
        self.assertIn("os.dupterm(_repl_uart, 0)", files["boot.py"])

    def test_unit_creation_uses_one_catalog_snapshot_for_wiring_and_contract(self):
        registry = device_service_module.UnitRegistry()
        with mock.patch.object(device_service_module, "UnitRegistry", side_effect=[registry]) as factory, mock.patch.object(DeviceSession, "start"):
            result = self.service.create_session({
                "device_id": "cores3", "runtime": "qemu",
                "units": [{"id": "button1", "unit_id": "button", "port_id": "port-a"}],
            })
        session = self.service.get_session(result["session_id"])
        self.assertEqual(factory.call_count, 1)
        self.assertEqual(session.unit_contract["source_hashes"], registry.source_hashes)
        self.assertEqual(session.unit_contract["profiles"]["button"]["state"]["pressed"]["property"], "pressed")

    def test_restore_without_unit_contract_does_not_reinterpret_current_catalog(self):
        with mock.patch.object(device_service_module, "UnitRegistry", side_effect=AssertionError("legacy history must not load current catalog")):
            session = DeviceSession(
                self.service, session_id="c" * 32, spec=self.service.specs["cores3"],
                firmware_id="d" * 64, firmware_path=Path(self.tmp.name) / "legacy.bin",
                firmware_sha="d" * 64, firmware_source="uploaded", source_artifacts=[],
                ttl_seconds=60, ready_marker=None, ready_timeout=10, ready_conditions=None,
                units=[{"id": "old1", "unit_id": "removed-product", "port_id": "port-a"}],
                restored=True, initial_state="stopped", events=[], persist=False,
            )
            self.assertIsNone(session.unit_contract)
            self.assertEqual(session.unit_state()["contract_status"], "unrecorded")

    def test_http_companion_persists_requests_and_recovers_by_generation(
        self,
    ):
        log_path = Path(self.tmp.name) / "http-fixture.json"
        port = device_service_module.free_tcp_port()
        first = device_service_module.UnifiedHttpFixture(
            log_path,
            body=b"FIRST\n",
            port=port,
            generation=1,
        )
        try:
            request = Request(
                f"http://127.0.0.1:{port}/unified",
                headers={"Host": "qemu.test"},
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.read(), b"FIRST\n")
            persisted = json.loads(log_path.read_text())
            self.assertEqual(len(persisted), 1)
            self.assertEqual(persisted[0]["fixture_generation"], 1)
        finally:
            first.close()

        seed = json.loads(log_path.read_text())
        second = device_service_module.UnifiedHttpFixture(
            log_path,
            body=b"SECOND\n",
            port=port,
            seed_requests=seed,
            generation=2,
        )
        try:
            request = Request(
                f"http://127.0.0.1:{port}/unified",
                headers={"Host": "qemu.test"},
            )
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.read(), b"SECOND\n")
        finally:
            second.close()

        recovered = json.loads(log_path.read_text())
        self.assertEqual(
            [item["fixture_generation"] for item in recovered],
            [1, 2],
        )
        self.assertEqual(
            [(item["path"], item["host"]) for item in recovered],
            [("/unified", "qemu.test"), ("/unified", "qemu.test")],
        )

    @mock.patch.object(device_service_module.esp32sim.Installation, "ready", return_value=True)
    def test_catalog_enables_tab5_and_excludes_cardputer_zero(self, _ready):
        payload = self.service.list_devices()
        rows = {row["device_id"]: row for row in payload["devices"]}
        self.assertCountEqual(rows, SERVICE_INVENTORY_IDS)
        supported = self.service.list_devices(include_unsupported=False)["devices"]
        native_boards = device_service_module.esp32sim.BOARDS
        self.assertCountEqual([row["device_id"] for row in supported], native_boards)
        self.assertFalse(rows["cardputer-zero"]["supported"])
        self.assertFalse(rows["cardputer-zero"]["creatable"])
        for row in supported:
            self.assertTrue(row["creatable"], row["device_id"])
            self.assertEqual(row["runtime"], "esp32sim")
            self.assertEqual(set(row["runtimes"]), {"esp32sim"})
        self.assertEqual(rows["cardputer"]["sku"], "K132")
        self.assertEqual(rows["cardputer"]["machine"], native_boards["cardputer"].name)
        self.assertEqual(rows["tab5"]["peripheral_status"], "partial")
        self.assertTrue(rows["tab5"]["warnings"])
        self.assertTrue(rows["sticks3"]["features"]["device_state"])
        self.assertIn("sticks3-open-softap-provisioning", rows["sticks3"]["network_profiles"])
        self.assertIn("stopwatch-open-softap-provisioning", rows["stopwatch"]["network_profiles"])
        self.assertIn("esp32sim-softap", rows["nesso-n1"]["network_profiles"])
        self.assertNotIn("nanoc6-hci-ble", rows["nanoc6"]["network_profiles"])
        self.assertIn("uiflow2-papercolor-unified", rows["papercolor"]["network_profiles"])
        self.assertTrue(rows["papermono"]["features"]["storage"])
        self.assertFalse(rows["atoms3r"]["features"]["storage"])
        self.assertEqual(rows["tab5"]["network_review"],
                         {"network": "unsupported", "reason": "no_review_sta_model"})
        self.assertTrue(payload["network_enabled"])

    def test_portable_review_sta_requires_a_modeled_radio(self):
        installation = self.service._device_spec("corematrix").esp32sim_installation
        with mock.patch.object(type(installation), "ready", return_value=True):
            for device_id in ("corematrix", "tab5"):
                with self.subTest(device_id=device_id):
                    capability = self.service.get_network_capabilities(device_id)
                    self.assertEqual(capability["network"], "unsupported")
                    self.assertIsNone(capability["review_sta"])
                    self.assertEqual(capability["reason"], "no_review_sta_model")
            supported = self.service.get_network_capabilities("cardputer-adv")
            self.assertIn("esp32sim", supported["review_sta"]["runtimes"])

    def test_review_create_publish_after_missing_reconcile_is_fenced(self):
        self.service.set_api_tokens("test-auth-value")
        request, proof = review_create_request()
        reached, resume = threading.Event(), threading.Event()
        blocked_errors = []

        def block_capacity(_):
            reached.set()
            if not resume.wait(5):
                raise AssertionError("test did not release admission")

        def blocked_create():
            try:
                self.service.create_session(request)
            except Exception as error:
                blocked_errors.append(error)

        with mock.patch.object(self.service, "_ensure_storage_capacity", side_effect=block_capacity), \
             mock.patch.object(DeviceSession, "start", autospec=True) as start:
            worker = threading.Thread(target=blocked_create)
            worker.start()
            try:
                self.assertTrue(reached.wait(5))
                reply = self.service.reconcile_session_create(proof)
                self.assertEqual(reply, {"session_id": None, "state": "not_created",
                                         "worker_id": self.service.worker.worker_id})
            finally:
                resume.set()
                worker.join(5)
            self.assertFalse(worker.is_alive())
            start.assert_not_called()
        self.assertEqual([error.code for error in blocked_errors], ["session_create_reconciled"])
        self.assertEqual(self.service.worker_status()["active_lease_count"], 0)
        self.assertEqual(self.service.list_sessions()["sessions"], [])

    def test_review_create_bound_reconcile_and_tombstone_survive_restart(self):
        self.service.set_api_tokens("test-auth-value")
        request, proof = review_create_request()
        missing, missing_proof = review_create_request()
        with mock.patch.object(DeviceSession, "start", autospec=True) as start:
            created = self.service.create_session(request)
            replayed = self.service.create_session(request)
            self.assertTrue(replayed["idempotent_replay"])
            self.assertEqual(replayed["session_id"], created["session_id"])
            bound = self.service.reconcile_session_create(proof)
            tombstone = self.service.reconcile_session_create(missing_proof)
            self.assertEqual(bound["state"], "bound")
            self.assertEqual(bound["session_id"], created["session_id"])
            self.assertEqual(tombstone["state"], "not_created")
            self.assertEqual(self.service.worker_status()["active_lease_count"], 1)
            start.assert_called_once()
        with self.assertRaises(ServiceError) as conflict:
            self.service.reconcile_session_create({**proof, "expires_at": proof["expires_at"] + 1})
        self.assertEqual(conflict.exception.code, "session_idempotency_conflict")
        with self.assertRaises(ServiceError) as conflict:
            self.service.reconcile_session_create({**proof, "request_sha256": "0" * 64})
        self.assertEqual(conflict.exception.code, "session_idempotency_conflict")
        journal = self.service.state_dir / "review-session-create.json"
        raw = journal.read_text()
        for value in (request["idempotency_key"], proof["nonce"], missing_proof["nonce"]):
            self.assertNotIn(value, raw)
        self.assertEqual(journal.stat().st_mode & 0o777, 0o600)
        specs = self.service.specs
        self.service.close_all()
        self.service = DeviceService(state_dir=self.service.state_dir, api_token="test-auth-value")
        self.service.specs = specs
        self.assertEqual(self.service.reconcile_session_create(proof), bound)
        self.assertEqual(self.service.reconcile_session_create(missing_proof), tombstone)
        for body in (request, missing):
            with self.assertRaises(ServiceError) as sealed:
                self.service.create_session(body)
            self.assertEqual(sealed.exception.code, "session_create_reconciled")
        self.assertEqual(self.service.worker_status()["active_lease_count"], 0)

    def test_workbench_create_owner_binding_and_seal(self):
        def key():
            return f"workbench-v1:{int(time.time()) + 120}:{uuid.uuid4().hex}"

        create = {"device_id": "sticks3", "ttl_seconds": 60, "idempotency_key": key()}
        lookup = {"idempotency_key": create["idempotency_key"]}
        absent = {"idempotency_key": key()}
        expired = {"idempotency_key": f"workbench-v1:{int(time.time()) - 1}:{uuid.uuid4().hex}"}
        with mock.patch.object(DeviceSession, "start", autospec=True) as start:
            actual = self.service.create_session(create, _session_owner="Bearer first-owner")
            session = self.service.get_session(actual["session_id"])
            deadline = actual["workbench_lease_deadline_ms"]
            self.assertGreater(actual["workbench_lease_remaining_ms"], 0)
            self.assertEqual(session._session_record()["workbench_lease_deadline_ms"], deadline)
            self.assertEqual(session.renew(30)["workbench_lease_deadline_ms"], deadline)
            self.assertLess(session.expires_at, deadline / 1000)
            session.renew(3600)
            self.assertEqual(session.expires_at, deadline / 1000)
            wrong = self.service.reconcile_session_create(lookup, workbench_owner="Bearer second-owner")
            self.assertEqual((wrong["state"], wrong["session_id"]), ("pending", None))
            self.assertEqual(
                self.service.reconcile_session_create({**lookup, "terminal_only": True}, workbench_owner="Bearer first-owner"),
                wrong,
            )
            bound = self.service.reconcile_session_create(lookup, workbench_owner="Bearer first-owner")
            self.assertEqual((bound["state"], bound["session_id"]), ("bound", actual["session_id"]))
            self.assertEqual(self.service.reconcile_session_create(absent, workbench_owner="")["state"], "pending")
            self.assertEqual(self.service.reconcile_session_create(expired, workbench_owner="")["state"], "pending")
            with self.assertRaises(ServiceError) as late:
                self.service.create_session({**create, **expired}, _session_owner="")
            self.assertEqual(late.exception.code, "session_create_expired")
            with self.assertRaises(ServiceError) as sealed:
                self.service.create_session(create, _session_owner="Bearer first-owner")
            self.assertEqual(sealed.exception.code, "session_create_reconciled")
            start.assert_called_once()
        with self.assertRaises(ServiceError) as unauthorized:
            self.service.reconcile_session_create(lookup)
        self.assertEqual(unauthorized.exception.status, 403)
        self.assertEqual(self.service.delete_session(bound["session_id"])["state"], "stopped")
        terminal = self.service.reconcile_session_create(lookup, workbench_owner="Bearer first-owner")
        self.assertEqual((terminal["state"], terminal["session_id"]), ("released", None))
        self.assertEqual(
            self.service.reconcile_session_create({**lookup, "terminal_only": True}, workbench_owner="Bearer first-owner"),
            terminal,
        )
        self.service.delete_session(bound["session_id"], purge=True)
        with self.assertRaises(ServiceError) as reclaimed:
            self.service.get_session(bound["session_id"])
        self.assertEqual(reclaimed.exception.status, 404)
        self.assertEqual(self.service.reconcile_session_create(lookup, workbench_owner="Bearer first-owner"), terminal)
        journal = self.service.state_dir / "workbench-session-create.json"
        self.assertNotIn(create["idempotency_key"], journal.read_text())
        self.assertNotIn("first-owner", journal.read_text())

    def test_workbench_ticket_and_terminal_only_recovery_across_credentials(self):
        service = self.service
        owner, rotated = "Bearer original", "Bearer rotated"
        instance_id = service.list_devices()["workbench_instance_id"]
        with self.assertRaises(ServiceError) as different:
            service.prepare_workbench_create({"instance_id": "0" * 32}, owner=owner)
        self.assertEqual(different.exception.code, "workbench_instance_mismatch")
        reply = service.prepare_workbench_create({"instance_id": instance_id}, owner=owner)
        key = reply["idempotency_key"]
        self.assertRegex(key, r"^workbench-v2:[0-9a-f]{32}$")
        self.assertGreater(reply["expires_at"], time.time())
        lookup = {"idempotency_key": key, "instance_id": instance_id}
        create = {"device_id": "sticks3", "ttl_seconds": 60, "idempotency_key": key}
        with self.assertRaises(ServiceError) as forbidden:
            service.create_session(create, _session_owner=rotated)
        self.assertEqual(forbidden.exception.status, 403)
        with mock.patch.object(DeviceSession, "start", autospec=True):
            session_id = service.create_session(create, _session_owner=owner)["session_id"]
        for bearer, options in ((rotated, {}), (owner, {"terminal_only": True})):
            receipt = service.reconcile_session_create({**lookup, **options}, workbench_owner=bearer)
            self.assertEqual((receipt["instance_id"], receipt["state"], receipt["session_id"]), (instance_id, "pending", None))
        bound = service.reconcile_session_create(lookup, workbench_owner=owner)
        self.assertEqual((bound["state"], bound["session_id"]), ("bound", session_id))
        service.delete_session(session_id, purge=True)
        terminal = service.reconcile_session_create(lookup, workbench_owner=rotated)
        self.assertEqual((terminal["state"], terminal["session_id"]), ("released", None))
        self.assertNotIn(key, (service.state_dir / "workbench-create-tickets.json").read_text())
        state = service.state_dir
        service.close_all()
        self.service = DeviceService(state_dir=state)
        self.assertEqual(self.service.workbench_instance_id, instance_id)
        self.assertEqual(self.service.reconcile_session_create(lookup, workbench_owner=rotated), terminal)
        with tempfile.TemporaryDirectory() as clean:
            fresh = DeviceService(state_dir=Path(clean))
            try:
                self.assertNotEqual(fresh.workbench_instance_id, instance_id)
                with self.assertRaises(ServiceError) as mismatched:
                    fresh.reconcile_session_create(lookup, workbench_owner=rotated)
                self.assertEqual(mismatched.exception.code, "workbench_instance_mismatch")
            finally:
                fresh.close_all()

    def test_workbench_instance_recovers_from_interrupted_publication(self):
        crash_before_publish = """
import os, signal, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from device_service_create_recovery import workbench_instance_id

def crash(source, destination):
    assert len(Path(source).read_text().strip()) == 32
    os.kill(os.getpid(), signal.SIGKILL)

os.replace = crash
workbench_instance_id(Path(sys.argv[2]))
"""
        with tempfile.TemporaryDirectory() as state:
            state = Path(state)
            instance_file = state / "workbench-instance-id"
            child = subprocess.run(
                [sys.executable, "-c", crash_before_publish, str(ROOT / "platform/tools"), str(instance_file)],
                capture_output=True, text=True, timeout=10,
            )
            self.assertEqual(child.returncode, -signal.SIGKILL, child.stderr)
            self.assertFalse(instance_file.exists())
            self.assertEqual(len(list(state.glob(".workbench-instance-id.*"))), 1)
            for incomplete in (None, b"", b"\xff"):
                with self.subTest(incomplete=incomplete):
                    if incomplete is not None:
                        instance_file.write_bytes(incomplete)
                    service = DeviceService(state_dir=state)
                    try:
                        identity = service.workbench_instance_id
                        self.assertRegex(identity, r"^[0-9a-f]{32}$")
                        self.assertEqual(instance_file.read_text(), identity + "\n")
                        self.assertEqual(list(state.glob(".workbench-instance-id.*")), [])
                    finally:
                        service.close_all()
                    restarted = DeviceService(state_dir=state)
                    try:
                        self.assertEqual(restarted.workbench_instance_id, identity)
                    finally:
                        restarted.close_all()

    def test_state_directory_lock_fences_processes_with_distinct_worker_files(self):
        child_code = """
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from device_service import DeviceService

state = Path(sys.argv[2])
service = DeviceService(state_dir=state, worker_state_path=state / "first-worker.json")
(state / "started").touch()
time.sleep(30)
"""
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            with subprocess.Popen(
                [sys.executable, "-c", child_code, str(ROOT / "platform/tools"), directory],
                stderr=subprocess.PIPE, text=True,
            ) as owner:
                try:
                    deadline = time.monotonic() + 10
                    while not (state / "started").exists():
                        if owner.poll() is not None or time.monotonic() >= deadline:
                            self.fail("first Device Service did not start")
                        time.sleep(0.01)
                    identity = (state / "workbench-instance-id").read_text().strip()
                    lock = state / ".device-service.lock"
                    for name in (lock.name, ".device-service"):
                        with self.subTest(worker_name=name), self.assertRaises(ServiceError) as conflict:
                            DeviceService(state_dir=state, worker_state_path=state / name)
                        self.assertEqual(conflict.exception.code, "worker_state_path_conflict")
                    worker_path = state / "second-worker.json"
                    with self.assertRaises(ServiceError) as contender:
                        DeviceService(state_dir=state, worker_state_path=worker_path)
                    self.assertEqual(contender.exception.code, "device_service_state_locked")
                    self.assertFalse(worker_path.exists())
                finally:
                    owner.kill()
                    owner.wait(timeout=5)
            self.assertEqual(owner.returncode, -signal.SIGKILL)
            restarted = DeviceService(state_dir=state, worker_state_path=worker_path)
            try:
                self.assertEqual(restarted.workbench_instance_id, identity)
            finally:
                restarted.close_all()

    def test_worker_state_path_rejects_reserved_files_and_aliases_before_opening_service_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            lock = state / ".device-service.lock"
            other_state = state / "other-state"
            identity = state / "workbench-instance-id"
            identity.write_text("reserved")
            (state / "linked-state").symlink_to(lock)
            (state / "linked-worker.json.lock").symlink_to(lock)
            (state / "hardlinked-worker.json.lock").hardlink_to(identity)
            for worker_path in (
                lock, state / ".device-service", state / ".DEVICE-SERVICE.LOCK",
                state / "linked-state", state / "linked-worker.json", state / "hardlinked-worker.json",
                identity, state / "observations.sqlite-wal", state / "sessions" / "worker.json",
                state / ".workbench-instance-id.abcdefgh",
                other_state / lock.name, other_state / ".device-service",
            ):
                with self.subTest(worker_path=worker_path), self.assertRaises(ServiceError) as conflict:
                    DeviceService(state_dir=state, worker_state_path=worker_path)
                self.assertEqual(conflict.exception.code, "worker_state_path_conflict")
                self.assertIn("choose a different --worker-state", str(conflict.exception))
                self.assertFalse(lock.exists())
                self.assertEqual(identity.read_text(), "reserved")
            with mock.patch.dict(os.environ, {"M5_WORKER_STATE_PATH": str(lock)}):
                with self.assertRaises(ServiceError) as conflict:
                    DeviceService(state_dir=state)
                self.assertEqual(conflict.exception.code, "worker_state_path_conflict")

    def test_workbench_unbound_and_legacy_future_keys_are_fenced(self):
        service = self.service
        ticket = service.prepare_workbench_create({"instance_id": service.workbench_instance_id}, owner="original")
        query = {"idempotency_key": ticket["idempotency_key"]}
        self.assertEqual(service.reconcile_session_create(query, workbench_owner="current")["state"], "pending")
        with mock.patch("device_service.time.time", return_value=ticket["expires_at"] + 1):
            self.assertEqual(service.reconcile_session_create(query, workbench_owner="current")["state"], "not_created")
        legacy_key = f"workbench-v1:{int(time.time()) + 3600}:{uuid.uuid4().hex}"
        for key, owner in ((ticket["idempotency_key"], "original"), (legacy_key, "current")):
            query = {"idempotency_key": key}
            self.assertEqual(service.reconcile_session_create({**query, "terminal_only": True}, workbench_owner="current")["state"], "pending")
            self.assertEqual(service.reconcile_session_create(query, workbench_owner=owner)["state"], "not_created")
            with self.assertRaises(ServiceError) as sealed:
                service.create_session({**query, "device_id": "sticks3"}, _session_owner="original")
            self.assertEqual(sealed.exception.code, "session_create_reconciled")

    def test_review_create_expiry_and_storage_error_fail_closed(self):
        self.service.set_api_tokens("test-auth-value")
        expired, expired_proof = review_create_request(expires_at=int(time.time()) - 1)
        future, future_proof = review_create_request(expires_at=int(time.time()) + 601)
        for request, proof, status in ((expired, expired_proof, 410), (future, future_proof, 400)):
            for operation, body in ((self.service.create_session, request),
                                    (self.service.reconcile_session_create, proof)):
                with self.assertRaises(ServiceError) as rejected:
                    operation(body)
                self.assertEqual(rejected.exception.status, status)
        request, proof = review_create_request()
        with mock.patch("device_service_create_recovery.os.replace", side_effect=OSError("write failed")), \
             mock.patch.object(DeviceSession, "start", autospec=True) as start:
            with self.assertRaises(ServiceError) as rejected:
                self.service.reconcile_session_create(proof)
            self.assertEqual(rejected.exception.code, "session_create_recovery_unavailable")
            start.assert_not_called()
        # A failed write does not get reported as a durable success on retry.
        self.assertEqual(self.service.reconcile_session_create(proof)["state"], "not_created")
        with self.assertRaises(ServiceError) as sealed:
            self.service.create_session(request)
        self.assertEqual(sealed.exception.code, "session_create_reconciled")
        self.assertEqual(self.service.worker_status()["active_lease_count"], 0)

    def test_review_create_expiry_is_checked_again_at_allocation(self):
        self.service.set_api_tokens("test-auth-value")
        now = int(time.time())
        request, _ = review_create_request(expires_at=now + 10)
        with mock.patch("device_service_create_recovery.time") as clock, \
             mock.patch.object(self.service, "_ensure_storage_capacity") as gate, \
             mock.patch.object(DeviceSession, "start", autospec=True) as start:
            clock.time.return_value = now

            def expire(_):
                clock.time.return_value = now + 10

            gate.side_effect = expire
            with self.assertRaises(ServiceError) as rejected:
                self.service.create_session(request)
            self.assertEqual(rejected.exception.code, "session_create_expired")
            gate.assert_called_once()
            start.assert_not_called()
        self.assertEqual(self.service.worker_status()["active_lease_count"], 0)

    def test_review_create_journal_pressure_retains_active_and_unexpired_entries(self):
        self.service.set_api_tokens("test-auth-value")
        now = int(time.time())
        active, active_proof = review_create_request(expires_at=now + 10)
        _, protected = review_create_request(expires_at=now + 300)
        _, proposed = review_create_request(expires_at=now + 300)
        with mock.patch("device_service_create_recovery.MAX_ENTRIES", 2), \
             mock.patch("device_service_create_recovery.time") as clock, \
             mock.patch.object(DeviceSession, "start", autospec=True):
            clock.time.return_value = now
            session = self.service.create_session(active)
            self.service.reconcile_session_create(protected)
            clock.time.return_value = now + 10
            with self.assertRaises(ServiceError) as full:
                self.service.reconcile_session_create(proposed)
            self.assertEqual(full.exception.code, "session_create_recovery_full")
            self.assertEqual(self.service.reconcile_session_create(active_proof)["session_id"], session["session_id"])
            self.assertEqual(self.service.reconcile_session_create(protected)["state"], "not_created")
            self.service.delete_session(session["session_id"], purge=False, retain_flash=False)
            self.assertEqual(self.service.reconcile_session_create(proposed)["state"], "not_created")
            with self.assertRaises(ServiceError) as expired:
                self.service.reconcile_session_create(active_proof)
            self.assertEqual(expired.exception.code, "session_create_expired")
        self.assertEqual(self.service.worker_status()["active_lease_count"], 0)

    def test_review_create_corrupt_journal_does_not_affect_ordinary_keys(self):
        specs = self.service.specs
        state = self.service.state_dir
        self.service.close_all()
        journal = state / "review-session-create.json"
        journal.write_text("{broken")
        self.service = DeviceService(state_dir=state, api_token="test-auth-value")
        self.service.specs = specs
        request, proof = review_create_request()
        self.assertEqual(self.service.worker_status()["session_create_recovery"], "review-v1")
        for operation, body in ((self.service.create_session, request),
                                (self.service.reconcile_session_create, proof)):
            with self.assertRaises(ServiceError) as rejected:
                operation(body)
            self.assertEqual(rejected.exception.code, "session_create_recovery_unavailable")
        with mock.patch.object(DeviceSession, "start", autospec=True) as start:
            self.service.create_session({**request, "idempotency_key": "legacy-ordinary-key"})
            start.assert_called_once()
        self.assertEqual(journal.read_text(), "{broken")

    def test_session_owner_binding_survives_restart_and_legacy_history_is_unassigned(self):
        owner = "Bearer owning-control"
        with mock.patch.object(DeviceSession, "start", autospec=True):
            owned = self.service.create_session({"device_id": "sticks3"}, _session_owner=owner)
            self.service.delete_session(owned["session_id"])
            legacy = self.service.create_session({"device_id": "sticks3"})
        owned_id = owned["session_id"]
        legacy_id = legacy["session_id"]
        state = self.service.state_dir
        self.service.close_all()
        self.service = DeviceService(state_dir=state, api_token="owning-control")
        self.assertEqual([row["session_id"] for row in self.service.list_sessions(session_owner=owner)["sessions"]],
                         [owned_id])
        self.assertEqual([row["session_id"] for row in self.service.list_sessions(session_owner="")["sessions"]],
                         [legacy_id])
        self.assertEqual(self.service.get_session(owned_id, session_owner=owner).id, owned_id)
        for sid in (owned_id, legacy_id):
            self.assertEqual(self.service.get_session(sid).id, sid)
            with self.assertRaises(ServiceError) as hidden:
                self.service.get_session(sid, session_owner="Bearer replacement")
            self.assertEqual((hidden.exception.status, hidden.exception.code), (404, "unknown_session"))
        with self.assertRaises(ServiceError) as hidden:
            self.service.get_session(owned_id, session_owner="")
        self.assertEqual(hidden.exception.status, 404)

    def test_radio_pair_checks_each_session_before_reading_or_stopping(self):
        owner = "Bearer pair-owner"
        other = "Bearer other"
        with mock.patch.object(DeviceSession, "start", autospec=True):
            a = self.service.create_session({"device_id": "sticks3"}, _session_owner=owner)
            b = self.service.create_session({"device_id": "core2"}, _session_owner=other)
        pair_id = a["session_id"]
        member = self.service.get_session(pair_id)
        pair = {"pair_id": pair_id, "mode": "test", "session_ids": [pair_id, b["session_id"]]}
        (member.dir / "radio-pair.json").write_text(json.dumps(pair))
        for operation in (self.service.get_radio_pair, self.service.radio_pair_evidence,
                          self.service.stop_radio_pair):
            for credential in (owner, other):
                with self.assertRaises(ServiceError) as hidden:
                    operation(pair_id, session_owner=credential)
                self.assertEqual((hidden.exception.status, hidden.exception.code), (404, "unknown_radio_pair"))
        self.assertEqual(self.service.worker_status()["active_lease_count"], 2)
        self.assertEqual(self.service.get_radio_pair(pair_id)["session_ids"], pair["session_ids"])
        self.service.stop_radio_pair(pair_id)
        self.assertEqual(self.service.worker_status()["active_lease_count"], 0)

    def test_session_create_idempotency_replays_and_persists(self):
        request = {
            "device_id": "sticks3",
            "ttl_seconds": 60,
            "idempotency_key": "review-session-create-001",
        }
        with mock.patch.object(
            device_service_module.DeviceSession,
            "start",
            autospec=True,
        ):
            first = self.service.create_session(request)
            replay = self.service.create_session(request)
            with self.assertRaises(ServiceError) as conflict:
                self.service.create_session(
                    {**request, "ttl_seconds": 61}
                )

        self.assertEqual(first["session_id"], replay["session_id"])
        self.assertFalse(first["idempotent_replay"])
        self.assertTrue(replay["idempotent_replay"])
        self.assertEqual(conflict.exception.code, "session_idempotency_conflict")
        self.assertEqual(conflict.exception.status, 409)
        self.assertEqual(
            len(self.service.list_sessions(include_stopped=False)["sessions"]),
            1,
        )
        with self.assertRaises(ServiceError) as invalid_key:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "idempotency_key": "bad\x00key",
                }
            )
        self.assertEqual(
            invalid_key.exception.code,
            "invalid_idempotency_key",
        )
        mapping_path = self.service.state_dir / "session-idempotency.json"
        mapping_text = mapping_path.read_text()
        self.assertNotIn(request["idempotency_key"], mapping_text)
        self.assertNotIn(request["idempotency_key"], mapping_path.name)
        self.assertEqual(mapping_path.stat().st_mode & 0o777, 0o600)

        session_id = first["session_id"]
        self.service.close_all()
        reopened = DeviceService(
            state_dir=self.service.state_dir,
            max_sessions=2,
            max_per_device=1,
            flash_preparer=hermetic_flash_preparer,
        )
        reopened.specs = self.service.specs
        try:
            with mock.patch.object(
                device_service_module.DeviceSession,
                "start",
                autospec=True,
            ):
                restored_replay = reopened.create_session(request)
            self.assertEqual(
                restored_replay["session_id"],
                session_id,
            )
            self.assertTrue(restored_replay["idempotent_replay"])
        finally:
            reopened.close_all()

    def test_missing_runtime_files_are_reported(self):
        from device_service_runtime import session_runtime
        runtime = device_service_module.esp32sim
        folder = Path(self.tmp.name) / "missing-native"
        installation = runtime.Installation(folder / "esp32sim", folder / runtime.ROM_NAME,
                                            folder / "runtime.json")
        with mock.patch.object(runtime.Installation, "discover", return_value=installation), \
             mock.patch.object(device_service_module, "session_runtime", session_runtime):
            row = self.service.get_device("sticks3")
            self.assertFalse(row["backend_ready"])
            self.assertFalse(row["creatable"])
            self.assertEqual({Path(path).name for path in row["missing_runtime_files"]},
                             {"runtime.json", "esp32sim", runtime.ROM_NAME})
            with self.assertRaises(ServiceError) as caught:
                self.service.create_session({"device_id": "sticks3"})
        self.assertEqual((caught.exception.status, caught.exception.code), (503, "backend_not_ready"))

    def test_backend_qemu_can_use_architecture_runtime_overrides(self):
        xtensa_override = Path("/opt/m5-qemu/qemu-system-xtensa")
        riscv_override = Path("/opt/m5-qemu/qemu-system-riscv32")
        xtensa_rom_override = Path("/opt/m5-qemu/xtensa-pc-bios")
        riscv_rom_override = Path("/opt/m5-qemu/riscv32-pc-bios")
        with mock.patch.dict(
            os.environ,
            {
                "M5_QEMU_XTENSA": str(xtensa_override),
                "M5_QEMU_RISCV32": str(riscv_override),
                "M5_QEMU_XTENSA_ROM_DIR": str(xtensa_rom_override),
                "M5_QEMU_RISCV32_ROM_DIR": str(riscv_rom_override),
            },
        ):
            specs = device_service_module.load_device_specs()

        self.assertEqual(specs["sticks3"].qemu, xtensa_override)
        self.assertEqual(specs["core2"].qemu, xtensa_override)
        self.assertEqual(specs["nanoc6"].qemu, riscv_override)
        self.assertEqual(specs["sticks3"].rom_dir, xtensa_rom_override)
        self.assertEqual(specs["core2"].rom_dir, xtensa_rom_override)
        self.assertEqual(specs["nanoc6"].rom_dir, riscv_rom_override)

    def test_flash_emulator_override_matches_readiness_and_execution(self):
        with tempfile.TemporaryDirectory() as temporary:
            emulator = Path(temporary) / "esp-emu"
            emulator.write_bytes(b"runtime fixture")
            with mock.patch.dict(os.environ, {"M5_SERVICE_ESP_EMU": str(emulator)}):
                spec = device_service_module.load_device_specs()["cores3"]
            self.assertEqual(spec.flash_emulator, emulator)
            ready_spec = replace(spec, qemu=Path(__file__), rom_dir=Path(temporary))
            self.assertTrue(ready_spec.backend_ready)
            self.assertEqual(ready_spec.missing_backend_files, [])
            # A later process environment change must not substitute a binary
            # different from the one checked for this service configuration.
            with mock.patch.dict(os.environ, {"M5_SERVICE_ESP_EMU": "/missing/later-runtime"}), mock.patch.object(
                device_service_module, "flash_with_esp_emu", return_value={"verified": True}
            ) as prepare:
                device_service_module.default_flash_preparer(
                    ready_spec, Path(temporary) / "image.bin", "f" * 64, Path(temporary) / "flash",
                )
            self.assertEqual(prepare.call_args.kwargs["emulator"], emulator)
            emulator.unlink()
            self.assertFalse(ready_spec.backend_ready)
            self.assertEqual(ready_spec.missing_backend_files, [emulator])

    def test_relative_flash_emulator_override_is_repository_relative_and_missing_fails_closed(self):
        configured = Path("__missing_runtime__/esp-emu")
        with mock.patch.dict(os.environ, {"M5_SERVICE_ESP_EMU": str(configured)}):
            spec = device_service_module.load_device_specs()["cores3"]
        self.assertEqual(spec.flash_emulator, ROOT / configured)
        spec = replace(spec, qemu=Path(__file__), rom_dir=Path(__file__).parent)
        self.assertFalse(spec.backend_ready)
        self.assertEqual(spec.missing_backend_files, [ROOT / configured])
        self.service.specs["cores3"] = spec
        self.assertEqual(set(self.service.get_device("cores3")["runtimes"]), {"esp32sim"})

    def test_merged_firmware_is_padded_to_device_flash(self):
        artifact = self.service.upload_artifact(b"\xe9" + b"X" * 1023)
        firmware = self.service.create_firmware(
            {
                "device_id": "sticks3",
                "kind": "merged",
                "artifact_id": artifact["artifact_id"],
            }
        )
        self.assertEqual(firmware["size"], 8 << 20)
        self.assertEqual(
            self.service.firmware.path(firmware["firmware_id"]).stat().st_size,
            8 << 20,
        )

    def test_esp32sim_rejects_non_string_network_profiles(self):
        device = "cores3"
        artifact = self.service.upload_artifact(build_flash())
        firmware = self.service.create_firmware({
            "device_id": device, "kind": "merged", "artifact_id": artifact["artifact_id"],
        })
        with mock.patch.object(device_service_module.esp32sim.Installation, "identity", return_value={}):
            for profile in ([], {}):
                with self.subTest(profile=profile):
                    with self.assertRaises(ServiceError) as caught:
                        self.service.create_session({
                            "device_id": device, "firmware_id": firmware["firmware_id"],
                            "runtime": "esp32sim", "network": {"profile": profile},
                        })
                    self.assertEqual((caught.exception.code, caught.exception.status),
                                     ("not_supported_on_runtime", 409))

    def test_native_flash_expansion_preserves_uploaded_firmware_identity(self):
        device = "basic-v27"
        image = bytearray(build_flash(chip_id=0))
        image[0x1000:0x1040] = image[:0x40]
        image[:0x40] = b"\xff" * 0x40
        artifact = self.service.upload_artifact(bytes(image))["artifact_id"]
        for kind, source in (
            ("merged", {"artifact_id": artifact}),
            ("segmented", {"segments": [{"offset": 0, "artifact_id": artifact}]}),
        ):
            with self.subTest(kind=kind):
                firmware = self.service.create_firmware({"device_id": device, "kind": kind, **source})
                with (mock.patch.object(device_service_module.esp32sim.Installation, "identity", return_value={}),
                      mock.patch.object(device_service_module.Esp32SimDeviceSession, "start")):
                    snapshot = self.service.create_session({
                        "device_id": device, "firmware_id": firmware["firmware_id"], "runtime": "esp32sim",
                    })
                session = self.service.get_session(snapshot["session_id"])
                try:
                    self.assertEqual(snapshot["firmware_sha256"], firmware["sha256"])
                    self.assertEqual(snapshot["artifact_sha256"], artifact)
                    self.assertNotEqual(firmware["sha256"], artifact)
                    prepared = self.service.prepare_flash(
                        session.spec, session.firmware_path, session.firmware_sha, runtime="esp32sim",
                    )
                    padded = bytes(image).ljust(16 << 20, b"\xff")
                    self.assertEqual(prepared["info"]["firmware_sha256"], hashlib.sha256(padded).hexdigest())
                finally:
                    session.stop()

    def test_same_merged_bytes_keep_independent_board_bindings(self):
        artifact = self.service.upload_artifact(b"\xe9" + b"X" * 1023)
        request = {"kind": "merged", "artifact_id": artifact["artifact_id"]}
        original = self.service.create_firmware(dict(request, device_id="atom-matrix"))
        variant = self.service.create_firmware(dict(request, device_id="atom-matrix-v11"))
        self.assertEqual(original["sha256"], variant["sha256"])
        self.assertNotEqual(original["firmware_id"], variant["firmware_id"])
        for image in original, variant:
            self.assertEqual(self.service.firmware.get(image["firmware_id"])["device_id"], image["device_id"])
        repeated = self.service.create_firmware(dict(request, device_id="atom-matrix-v11"))
        self.assertEqual(repeated["firmware_id"], variant["firmware_id"])

    def test_merged_firmware_rejects_partition_table_beyond_bootloader_declared_flash(self):
        artifact = self.service.upload_artifact(
            build_flash_with_bootloader_flash_size(2)
        )
        with self.assertRaises(ServiceError) as rejected:
            self.service.create_firmware(
                {
                    "device_id": "sticks3",
                    "kind": "merged",
                    "artifact_id": artifact["artifact_id"],
                }
            )
        self.assertEqual(
            rejected.exception.code,
            "bootloader_flash_size_too_small",
        )
        self.assertIn("0x400000", rejected.exception.message)
        self.assertIn("0x670000", rejected.exception.message)
        self.assertIn("8388608-byte", rejected.exception.message)

    def test_flash_capacity_contract_rejects_header_and_sparse_partition_independently(self):
        target = "cardputer-adv"
        for flash_code, last_size, boot_size, partition_end in (
            (4, 0x330000, 16 << 20, 0x670000),
            (3, 0xCC0000, 8 << 20, 16 << 20),
        ):
            with self.subTest(flash_code=flash_code, last_size=last_size):
                image = bytearray(build_flash_with_bootloader_flash_size(flash_code))
                struct.pack_into("<I", image, 0x8000 + 32 + 8, last_size)
                image[0x8000 + 64 + 16:0x8000 + 96] = hashlib.md5(image[0x8000:0x8040]).digest()
                for kind in ("merged", "segmented"):
                    artifact = self.service.upload_artifact(bytes(image))
                    source = {"artifact_id": artifact["artifact_id"]}
                    if kind == "segmented":
                        source = {"segments": [{"offset": 0, **source}]}
                    with self.assertRaises(ServiceError) as rejected:
                        self.service.create_firmware({"kind": kind, "device_id": target, **source})
                    self.assertEqual(rejected.exception.status, 409)
                    self.assertEqual(rejected.exception.code, "firmware_flash_contract_mismatch")
                    self.assertEqual(rejected.exception.extra, {
                        "device_flash_size": 8 << 20,
                        "required_flash_size": 16 << 20,
                        "bootloader_flash_size": boot_size,
                        "partition_end": partition_end,
                    })
        self.assertEqual(self.service.firmware.list(), [])
        self.assertEqual(self.service.list_sessions()["sessions"], [])

    def test_session_rejects_a_firmware_record_admitted_by_an_older_service(self):
        image = build_flash_with_bootloader_flash_size(4)
        artifact = self.service.upload_artifact(image)
        with mock.patch.object(device_service_module, "validate_firmware_flash_capacity"):
            old = self.service.create_firmware({
                "device_id": "cardputer-adv", "artifact_id": artifact["artifact_id"],
            })
        with self.assertRaises(ServiceError) as rejected:
            self.service.create_session({"device_id": "cardputer-adv", "firmware_id": old["firmware_id"]})
        self.assertEqual(rejected.exception.code, "firmware_flash_contract_mismatch")
        self.assertEqual(self.service.worker_status()["active_lease_count"], 0)
        self.assertEqual(self.service.list_sessions()["sessions"], [])

    def test_firmware_rejects_misplaced_classic_bootloader_before_session(self):
        artifact = self.service.upload_artifact(build_flash(chip_id=0), name="misplaced.bin")
        request = {"device_id": "stickc-plus2", "artifact_id": artifact["artifact_id"]}
        with self.assertRaises(ServiceError) as rejected:
            self.service.create_firmware(request)
        self.assertEqual(rejected.exception.code, "bootloader_offset_mismatch")
        self.assertEqual(rejected.exception.status, 422)
        with self.assertRaises(ServiceError) as import_rejected:
            self.service.import_firmware_package(request)
        self.assertEqual(import_rejected.exception.code, "invalid_firmware_package")
        self.assertIn("bootloader_offset_mismatch", import_rejected.exception.message)
        self.assertEqual(self.service.firmware.list(), [])
        self.assertEqual(self.service.list_sessions()["sessions"], [])

    def test_public_uiflow_composer_forwards_explicit_base_binding_without_relabeling_it(self):
        payload = {"device_id": "cores3", "files": {"main.py": "pass\n"},
                   "base_firmware_id": "a" * 64, "expected_base_sha256": "a" * 64}
        result = {"kind": "uiflow", "firmware_id": "b" * 64}
        with mock.patch.object(self.service.firmware, "create", return_value=result) as create:
            self.assertEqual(self.service.create_uiflow_firmware(payload), result)
        create.assert_called_once_with({**payload, "kind": "uiflow"})
        self.assertNotIn("kind", payload)

    def test_manifest_firmware_is_validated_and_recorded(self):
        data = b"\xe9" + b"M" * 1023
        artifact = self.service.upload_artifact(data)
        manifest = {
            "schema_version": 1,
            "kind": "m5stack-firmware-manifest",
            "device_id": "sticks3",
            "artifact": {
                "kind": "merged-flash",
                "file": "firmware.bin",
                "artifact_id": artifact["artifact_id"],
                "size": len(data),
                "sha256": artifact["sha256"],
            },
            "target": {
                "soc": "esp32s3",
                "chip_id": 9,
                "flash_size": 8 << 20,
                "psram_size": 8 << 20,
                "partition_table": {},
                "application": None,
            },
            "security": {
                "secure_boot": "unknown",
                "flash_encryption": "unknown",
                "efuse": "not-included",
                "secure_version": 0,
            },
            "provenance": {
                "importer": "test",
                "source_format": "merged-bin",
            },
            "resources": {},
            "capabilities": {
                "required": ["wifi"],
                "optional": [],
            },
            "validation": {
                "status": "PASS",
                "errors": [],
                "warnings": [],
            },
        }
        seal_manifest(manifest)
        firmware = self.service.create_firmware(
            {
                "device_id": "sticks3",
                "kind": "manifest",
                "manifest": manifest,
            }
        )
        self.assertEqual(firmware["kind"], "manifest")
        self.assertEqual(
            firmware["manifest_id"],
            manifest["manifest_id"],
        )
        self.assertEqual(
            firmware["source"]["artifact_id"],
            artifact["artifact_id"],
        )
        self.assertEqual(firmware["size"], 8 << 20)

        renamed_artifact = json.loads(json.dumps(manifest))
        renamed_artifact["artifact"]["file"] = "renamed-output.bin"
        self.assertEqual(
            renamed_artifact["manifest_id"],
            manifest["manifest_id"],
        )
        renamed_firmware = self.service.create_firmware(
            {
                "device_id": "sticks3",
                "kind": "manifest",
                "manifest": renamed_artifact,
            }
        )
        self.assertEqual(
            renamed_firmware["manifest_id"],
            manifest["manifest_id"],
        )

        rejected = json.loads(json.dumps(manifest))
        rejected["capabilities"]["required"] = ["camera"]
        seal_manifest(rejected)
        with self.assertRaises(ServiceError) as caught:
            self.service.create_firmware(
                {
                    "device_id": "sticks3",
                    "kind": "manifest",
                    "manifest": rejected,
                }
            )
        self.assertEqual(
            caught.exception.code,
            "unsupported_firmware_capability",
        )
        self.assertEqual(
            caught.exception.extra["issues"][0]["code"],
            "unsupported_capability",
        )

        unknown = json.loads(json.dumps(manifest))
        unknown["capabilities"]["required"] = ["vendor-private-sensor"]
        seal_manifest(unknown)
        with self.assertRaises(ServiceError) as unknown_caught:
            self.service.create_firmware(
                {
                    "device_id": "sticks3",
                    "kind": "manifest",
                    "manifest": unknown,
                }
            )
        self.assertEqual(
            unknown_caught.exception.code,
            "unsupported_firmware_capability",
        )
        self.assertEqual(
            unknown_caught.exception.extra["issues"][0]["code"],
            "unknown_required_capability",
        )

        understated_security = json.loads(json.dumps(manifest))
        understated_security["security"]["secure_boot"] = "unknown"
        understated_security["security"]["secure_boot_config"] = "v2"
        seal_manifest(understated_security)
        with self.assertRaises(ServiceError) as security_caught:
            self.service.create_firmware(
                {
                    "device_id": "sticks3",
                    "kind": "manifest",
                    "manifest": understated_security,
                }
            )
        self.assertEqual(
            security_caught.exception.code,
            "unsupported_firmware_capability",
        )
        self.assertIn(
            "secure_boot_config_not_modeled",
            {
                issue["code"]
                for issue in security_caught.exception.extra["issues"]
            },
        )

    def test_qemu_runtime_accepts_eight_mib_board_psram(self):
        data = b"\xe9" + b"C" * 1023
        artifact = self.service.upload_artifact(data)
        manifest = {
            "schema_version": 1,
            "kind": "m5stack-firmware-manifest",
            "device_id": "core2",
            "artifact": {
                "kind": "merged-flash",
                "file": "firmware.bin",
                "artifact_id": artifact["artifact_id"],
                "size": len(data),
                "sha256": artifact["sha256"],
            },
            "target": {
                "soc": "esp32",
                "chip_id": 0,
                "flash_size": 16 << 20,
                "psram_size": 8 << 20,
                "partition_table": {},
                "application": None,
            },
            "security": {
                "secure_boot": "unknown",
                "flash_encryption": "unknown",
                "efuse": "not-included",
                "secure_version": 0,
            },
            "provenance": {
                "importer": "test",
                "source_format": "merged-bin",
            },
            "resources": {},
            "capabilities": {
                "required": ["wifi"],
                "optional": [],
            },
            "validation": {
                "status": "PASS",
                "errors": [],
                "warnings": [],
            },
        }
        seal_manifest(manifest)
        firmware = self.service.create_firmware(
            {
                "device_id": "core2",
                "kind": "manifest",
                "manifest": manifest,
            }
        )
        self.assertEqual(
            firmware["manifest"]["target"]["psram_size"],
            8 << 20,
        )
        self.assertIsNone(
            device_service_module.runtime_psram_mismatch(
                "8",
                "core2-native-hci",
                8 << 20,
                "core2",
            )
        )
        issue = device_service_module.runtime_psram_mismatch(
            "8",
            "core2-native-hci",
            16 << 20,
            "core2",
        )
        self.assertIsNotNone(issue)
        assert issue is not None
        self.assertEqual(issue["code"], "runtime_psram_mismatch")
        self.assertEqual(issue["available"], 8 << 20)

    def test_qemu_wifi_network_result_refreshes_before_stop(self):
        spec = self.service.specs["sticks3"]
        firmware = Path(self.tmp.name) / "sticks3-wifi.bin"
        firmware.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="c" * 32,
            spec=spec,
            firmware_id="d" * 64,
            firmware_path=firmware,
            firmware_sha="d" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker=None,
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-wifi",
            network_config={
                "profile": "uiflow2-sticks3-wifi",
                "nic": "misc.esp32s3.wifi",
                "net_mode": "user",
                "expected_markers": ["APP DNS_OK", "APP HTTP 200"],
                "attempts": 1,
            },
            network_result={
                "status": "PARTIAL",
                "checks": {"marker:1": False, "marker:2": False},
            },
        )
        session.state = "running"
        session.serial0.write_text("APP DNS_OK api.example\nAPP HTTP 200 128\n")

        live = session.snapshot()
        self.assertEqual(live["network"]["status"], "PASS")
        self.assertTrue(all(live["network"]["checks"].values()))

        stopped = session.stop(purge=True)
        self.assertEqual(stopped["state"], "stopped")
        self.assertEqual(stopped["network"]["status"], "PASS")
        self.assertTrue(all(stopped["network"]["checks"].values()))

    def test_core2_and_tab5_use_exact_host_image(self):
        for device_id in ("core2", "tab5"):
            with self.subTest(device_id=device_id):
                spec = self.service.specs[device_id]
                image = b"\xff" * spec.flash_size
                firmware = Path(self.tmp.name) / f"{device_id}.bin"
                firmware.write_bytes(image)
                firmware_sha = device_service_module.hashlib.sha256(
                    image
                ).hexdigest()

                def unexpected_flash_preparer(*args, **kwargs):
                    raise AssertionError(
                        f"{device_id} must not invoke the esptool path"
                    )

                self.service.flash_preparer = unexpected_flash_preparer
                prepared = self.service.prepare_flash(spec, firmware, firmware_sha)

                self.assertEqual(prepared["info"]["transport"], "host-image")
                self.assertTrue(prepared["info"]["verified"])
                self.assertEqual(prepared["path"].stat().st_size, spec.flash_size)

    def test_core2_service_exposes_board_psram(self):
        self.assertEqual(self.service.specs["core2"].memory, "8")
        regular = device_service_module.qemu_runtime_memory(
            "8",
            "core2-unified",
            "core2",
        )
        native = device_service_module.qemu_runtime_memory(
            "8",
            "core2-native-hci",
            "core2",
        )
        self.assertEqual(regular["effective_psram_mib"], 8)
        self.assertEqual(regular["policy"], "qemu-emulated-psram")
        self.assertEqual(native["cli_requested_psram_mib"], 0)
        self.assertEqual(native["effective_psram_mib"], 8)
        self.assertEqual(
            native["effective_source"],
            "validated-m5core2-qom",
        )
        self.assertEqual(
            native["policy"],
            "native-controller-machine-default-psram",
        )
        self.assertEqual(
            native["physical_cache_psram_timing"],
            "NOT RUN",
        )
        issue = device_service_module.runtime_psram_mismatch(
            "8",
            "core2-native-hci",
            16 << 20,
            "core2",
        )
        self.assertEqual(issue["code"], "runtime_psram_mismatch")
        self.assertEqual(issue["available"], 8 << 20)
        self.assertEqual(
            issue["memory_policy"],
            "native-controller-machine-default-psram",
        )
        self.assertIsNone(
            device_service_module.runtime_psram_mismatch(
                "8",
                "core2-unified",
                8 << 20,
                "core2",
            )
        )

    def test_tab5_service_models_board_i2c_devices(self):
        devices = device_service_module.TAB5_I2C_DEVICES
        by_address = {
            value.split("0x", 1)[1].split(",", 1)[0]: value
            for value in devices
        }

        self.assertEqual(
            set(by_address),
            {"32", "41", "43", "44", "68"},
        )
        self.assertIn("reg=0x01=0xA2", by_address["43"])
        self.assertIn("reg=0x01=0xA2", by_address["44"])
        self.assertIn("reg=0x0F=0x00", by_address["44"])
        self.assertIn("reg=0x00=0x24", by_address["68"])

    def test_segmented_firmware_rejects_overlap(self):
        artifact = self.service.upload_artifact(b"APP")
        with self.assertRaises(Exception) as context:
            self.service.create_firmware(
                {
                    "device_id": "sticks3",
                    "kind": "segmented",
                    "segments": [
                        {"offset": "0x10000", "artifact_id": artifact["artifact_id"]},
                        {"offset": "0x10001", "artifact_id": artifact["artifact_id"]},
                    ],
                }
            )
        self.assertEqual(getattr(context.exception, "code", None), "overlapping_segments")

    def test_capacity_reports_isolated_leases(self):
        capacity = self.service.capacity()
        self.assertEqual(capacity["max_sessions"], 2)
        self.assertEqual(capacity["max_per_device"], 1)
        self.assertEqual(set(capacity["modes"]), {"esp32sim", "tab5", "flash"})
        self.assertEqual(capacity["modes"]["tab5"], "enabled-partial")

    def test_worker_drain_blocks_admission_until_resume(self):
        worker = self.service.worker_status()
        self.assertEqual(worker["state"], "ready")
        self.assertTrue(worker["accepting_leases"])

        draining = self.service.drain_worker()
        self.assertEqual(draining["worker"]["state"], "drained")
        self.assertEqual(
            self.service.capacity()["worker"]["state"],
            "drained",
        )
        self.assertEqual(
            self.service.capacity()["available_sessions"],
            0,
        )
        with self.assertRaises(ServiceError) as caught:
            self.service.create_session(
                {"device_id": "sticks3", "ttl_seconds": 60}
            )
        self.assertEqual(caught.exception.code, "worker_not_accepting")
        self.assertEqual(caught.exception.status, 503)

        resumed = self.service.resume_worker()
        self.assertEqual(resumed["worker"]["state"], "ready")
        self.assertTrue(
            self.service.capacity()["worker"]["accepting_leases"]
        )

    def test_default_capacity_matches_measured_workstation_profile(self):
        self.assertEqual(DEFAULT_MAX_SESSIONS, 12)
        self.assertEqual(DEFAULT_MAX_PER_DEVICE, 8)
        self.assertEqual(MAX_ARTIFACT_BYTES, 96 * 1024 * 1024)
        self.assertEqual(MAX_ARTIFACT_CHUNK_BYTES, 8 * 1024 * 1024)

    def test_core2_tcg_cache_is_bounded(self):
        self.assertEqual(
            device_service_module.core2_accel_args(),
            [
                "-accel",
                "tcg,thread=single,tb-size=128",
                "-icount",
                "shift=5,align=off,sleep=off",
            ],
        )

    def test_core2_launch_uses_deterministic_clock_with_or_without_radio(self):
        # Capture the executable command, rather than only the argument helper:
        # plain Core2 sessions used to omit the radio lane's clock settings.
        class LaunchCaptured(Exception):
            pass

        for device_id, runtime in (
            ("core2", "qemu"),
            ("core2", "qemu-wifi"),
            ("cores3", "qemu"),
        ):
            with self.subTest(device=device_id, runtime=runtime):
                session = self._stopped_session(session_id=uuid.uuid4().hex)
                session.spec = self.service.specs[device_id]
                session.runtime = runtime
                session.state = "booting"
                if runtime == "qemu-wifi":
                    session.network_config = {
                        "profile": "core2-openmac", "nic": "misc.esp32_wifi",
                    }
                with mock.patch.object(
                    session, "_prepare_microphone_tone"
                ), mock.patch.object(
                    device_service_module, "core2_radio_qemu_path",
                    return_value=session.spec.qemu,
                ), mock.patch.object(
                    device_service_module.subprocess, "Popen",
                    side_effect=LaunchCaptured,
                ) as launch:
                    with self.assertRaises(LaunchCaptured):
                        session._launch()
                command = launch.call_args.args[0]
                if device_id == "core2":
                    self.assertEqual(command.count("-accel"), 1)
                    self.assertEqual(command.count("-icount"), 1)
                    clock_args = device_service_module.core2_accel_args()
                    index = command.index("-accel")
                    self.assertEqual(command[index:index + len(clock_args)], clock_args)
                else:
                    self.assertNotIn("-icount", command)
                    self.assertNotIn("-accel", command)

    def test_ble_profiles_use_longer_default_ready_timeout(self):
        for profile in (
            "core2-unified",
            "core2-native-vhci",
            "core2-native-hci",
        ):
            with self.subTest(profile=profile):
                self.assertEqual(
                    default_session_ready_timeout(
                        {"profile": profile}
                    ),
                    180.0,
                )
        for profile in (
            "core2-hci-gatt",
            "nanoc6-hci-ble",
            "nesso-unified",
            "uiflow2-sticks3-unified",
        ):
            with self.subTest(profile=profile):
                self.assertEqual(
                    default_session_ready_timeout(
                        {"profile": profile}
                    ),
                    90.0,
                )
        self.assertEqual(
            default_session_ready_timeout(
                {"profile": "uiflow2-sticks3-wifi"}
            ),
            30.0,
        )

    def test_reconnect_workload_extends_ready_timeout_budget(self):
        requested = 180.0
        effective = effective_session_ready_timeout(
            {
                "profile": "core2-native-hci",
                "ble_reconnect_cycles": 121,
                "ble_reconnect_delay_seconds": 2,
            },
            requested,
        )

        self.assertGreater(effective, 900)
        self.assertEqual(
            effective_session_ready_timeout(
                {
                    "profile": "uiflow2-sticks3-wifi",
                    "ble_reconnect_cycles": 121,
                    "ble_reconnect_delay_seconds": 2,
                },
                requested,
            ),
            requested,
        )

    def test_profile_qom_injection_uses_session_ready_timeout(self):
        session = self._stopped_session(session_id=uuid.uuid4().hex)
        session.ready_timeout = 3.0
        session.serial0.write_text("")
        session._stop_event = mock.Mock()
        session._proc = mock.Mock()
        session._proc.poll.return_value = None

        with mock.patch.object(
            session,
            "_check_cancelled",
        ), mock.patch.object(
            device_service_module.time,
            "time",
            side_effect=range(30),
        ):
            with self.assertRaises(ServiceError) as caught:
                session._apply_profile_qom(
                    "PROFILE_READY",
                    "test-profile",
                    (),
                )

        self.assertEqual(caught.exception.code, "qom_timeout")
        self.assertEqual(session._stop_event.wait.call_count, 2)

    def test_catalog_exposes_sku_and_coverage(self):
        row = self.service.get_device("cores3")
        self.assertEqual(row["sku"], "K128")
        self.assertIn("generic-flash", row["firmware_families"])
        self.assertIn("peripheral_status", row["coverage"])

    def test_artifact_list_and_delete(self):
        artifact = self.service.upload_artifact(b"probe")
        self.assertEqual(
            self.service.artifacts.list()[0]["artifact_id"],
            artifact["artifact_id"],
        )
        self.service.artifacts.delete(artifact["artifact_id"])
        self.assertEqual(self.service.artifacts.list(), [])

    def test_streamed_artifact_upload_is_content_checked_and_resumable(self):
        payload = b"streamed-firmware" * 4096
        first = payload[:20000]
        second = payload[20000:]
        upload = self.service.begin_artifact_upload(
            expected_size=len(payload),
            expected_sha256=hashlib.sha256(payload).hexdigest(),
            name="streamed.bin",
            content_type="application/octet-stream",
        )
        progress = self.service.append_artifact_upload(
            upload["upload_id"],
            offset=0,
            data=first,
            sha256=hashlib.sha256(first).hexdigest(),
        )
        self.assertEqual(progress["next_offset"], len(first))
        resumed = self.service.artifacts.get_upload(upload["upload_id"])
        self.assertEqual(resumed["received_bytes"], len(first))
        with self.assertRaises(ServiceError) as caught:
            self.service.append_artifact_upload(
                upload["upload_id"],
                offset=0,
                data=second,
                sha256=hashlib.sha256(second).hexdigest(),
            )
        self.assertEqual(caught.exception.code, "invalid_chunk_offset")
        self.service.append_artifact_upload(
            upload["upload_id"],
            offset=len(first),
            data=second,
            sha256=hashlib.sha256(second).hexdigest(),
        )
        artifact = self.service.complete_artifact_upload(upload["upload_id"])
        self.assertEqual(
            artifact["artifact_id"], hashlib.sha256(payload).hexdigest()
        )
        self.assertEqual(
            self.service.artifacts.read(artifact["artifact_id"]), payload
        )
        completed = self.service.artifacts.get_upload(upload["upload_id"])
        self.assertEqual(completed["status"], "completed")

        aborted = self.service.begin_artifact_upload(
            expected_size=4,
            expected_sha256=hashlib.sha256(b"stop").hexdigest(),
        )
        self.assertTrue(
            self.service.artifacts.abort_upload(aborted["upload_id"])["aborted"]
        )

    def test_streamed_artifact_upload_rejects_bad_hash_and_incomplete_state(self):
        payload = b"verified-prefix"
        upload = self.service.begin_artifact_upload(
            expected_size=len(payload),
            expected_sha256=hashlib.sha256(payload).hexdigest(),
        )
        with self.assertRaises(ServiceError) as caught:
            self.service.append_artifact_upload(
                upload["upload_id"],
                offset=0,
                data=payload,
                sha256="0" * 64,
            )
        self.assertEqual(caught.exception.code, "chunk_hash_mismatch")
        self.assertEqual(
            self.service.get_artifact_upload(upload["upload_id"])[
                "received_bytes"
            ],
            0,
        )

        first = payload[:4]
        self.service.append_artifact_upload(
            upload["upload_id"],
            offset=0,
            data=first,
            sha256=hashlib.sha256(first).hexdigest(),
        )
        with self.assertRaises(ServiceError) as caught:
            self.service.complete_artifact_upload(upload["upload_id"])
        self.assertEqual(caught.exception.code, "incomplete_upload")

        bad_final = self.service.begin_artifact_upload(
            expected_size=len(payload),
            expected_sha256="1" * 64,
        )
        self.service.append_artifact_upload(
            bad_final["upload_id"],
            offset=0,
            data=payload,
            sha256=hashlib.sha256(payload).hexdigest(),
        )
        with self.assertRaises(ServiceError) as caught:
            self.service.complete_artifact_upload(bad_final["upload_id"])
        self.assertEqual(caught.exception.code, "artifact_hash_mismatch")
        self.service.abort_artifact_upload(bad_final["upload_id"])

    def test_streamed_artifact_upload_rejects_oversized_chunk(self):
        upload = self.service.begin_artifact_upload(
            expected_size=8,
            expected_sha256=hashlib.sha256(b"12345678").hexdigest(),
        )
        with mock.patch.object(
            device_service_module,
            "MAX_ARTIFACT_CHUNK_BYTES",
            4,
        ):
            with self.assertRaises(ServiceError) as caught:
                self.service.append_artifact_upload(
                    upload["upload_id"],
                    offset=0,
                    data=b"12345",
                    sha256=hashlib.sha256(b"12345").hexdigest(),
                )
        self.assertEqual(caught.exception.code, "chunk_too_large")
        self.assertEqual(caught.exception.status, 413)

    def test_streamed_artifact_upload_rolls_back_failed_append(self):
        upload = self.service.begin_artifact_upload(
            expected_size=5,
            expected_sha256=hashlib.sha256(b"chunk").hexdigest(),
        )
        part = self.service.artifacts._upload_part(upload["upload_id"])
        fsync_calls = 0

        def fail_once_then_succeed(_fd):
            nonlocal fsync_calls
            fsync_calls += 1
            if fsync_calls == 1:
                raise OSError("simulated disk failure")

        with mock.patch.object(
            device_service_module.os,
            "fsync",
            side_effect=fail_once_then_succeed,
        ):
            with self.assertRaises(ServiceError) as caught:
                self.service.append_artifact_upload(
                    upload["upload_id"],
                    offset=0,
                    data=b"chunk",
                    sha256=hashlib.sha256(b"chunk").hexdigest(),
                )
        self.assertEqual(caught.exception.code, "upload_write_failed")
        self.assertEqual(part.read_bytes(), b"")
        self.assertEqual(
            self.service.get_artifact_upload(upload["upload_id"])[
                "received_bytes"
            ],
            0,
        )
        self.service.abort_artifact_upload(upload["upload_id"])

    def test_storage_gc_removes_abandoned_upload_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = DeviceService(
                state_dir=Path(tmp),
                storage_policy=StoragePolicy(
                    history_ttl_seconds=0,
                    max_history_sessions=100,
                    max_history_bytes=0,
                    max_cache_bytes=0,
                    cache_grace_seconds=60,
                    min_free_bytes=0,
                    prune_interval_seconds=3600,
                ),
            )
            try:
                payload = b"abandoned staging"
                upload = service.begin_artifact_upload(
                    expected_size=len(payload),
                    expected_sha256=hashlib.sha256(payload).hexdigest(),
                )
                service.append_artifact_upload(
                    upload["upload_id"],
                    offset=0,
                    data=payload,
                    sha256=hashlib.sha256(payload).hexdigest(),
                )
                upload_dir = service.artifacts._upload_dir()
                old = time.time() - 120
                for path in upload_dir.glob(f"{upload['upload_id']}.*"):
                    os.utime(path, (old, old))

                result = service.prune_storage(
                    include_cache=True,
                    now=time.time(),
                )

                self.assertEqual(result["cache"]["uploads_removed"], 2)
                self.assertFalse(
                    service.artifacts._upload_part(upload["upload_id"]).exists()
                )
                self.assertFalse(
                    service.artifacts._upload_meta(upload["upload_id"]).exists()
                )
                with self.assertRaises(ServiceError) as caught:
                    service.get_artifact_upload(upload["upload_id"])
                self.assertEqual(caught.exception.code, "unknown_upload")
            finally:
                service.close_all()

    def test_imports_webburner_package_as_normalized_firmware(self):
        package = webburner_package(build_flash())
        artifact = self.service.upload_artifact(
            package,
            name="web-probe.zip",
            content_type="application/zip",
        )

        firmware = self.service.import_firmware_package(
            {
                "device_id": "sticks3",
                "artifact_id": artifact["artifact_id"],
            }
        )

        self.assertEqual(firmware["device_id"], "sticks3")
        self.assertEqual(firmware["kind"], "manifest")
        self.assertEqual(firmware["size"], 8 << 20)
        manifest = firmware["manifest"]
        self.assertEqual(
            manifest["provenance"]["source_format"],
            "web-manifest",
        )
        self.assertEqual(
            manifest["artifact"]["kind"],
            "merged-flash",
        )
        self.assertEqual(
            manifest["artifact"]["normalized_from"],
            "segmented-flash",
        )
        self.assertEqual(len(manifest["artifact"]["source_segments"]), 3)
        self.assertEqual(
            firmware["source"]["compatibility"]["status"],
            "PASS",
        )
        self.assertTrue(self.service.firmware.path(firmware["firmware_id"]).is_file())
        self.assertFalse((self.service.state_dir / "firmware-imports").exists())

    def test_firmware_package_import_rejects_unknown_extension(self):
        artifact = self.service.upload_artifact(
            b"not a firmware package",
            name="firmware.txt",
        )
        with self.assertRaises(ServiceError) as caught:
            self.service.import_firmware_package(
                {
                    "device_id": "sticks3",
                    "artifact_id": artifact["artifact_id"],
                }
            )
        self.assertEqual(
            caught.exception.code,
            "unsupported_firmware_package",
        )

    def test_runtime_env_is_narrowly_allowlisted(self):
        with self.assertRaises(ServiceError) as caught:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {"PATH": "/tmp"},
                }
            )
        self.assertEqual(caught.exception.code, "invalid_runtime_env")
        with self.assertRaises(ServiceError) as wrong_device:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {"M5SW_CORE2_PMIC": "axp192"},
                }
            )
        self.assertEqual(
            wrong_device.exception.code,
            "invalid_runtime_env",
        )
        with self.assertRaises(ServiceError) as bad_variant:
            self.service.create_session(
                {
                    "device_id": "core2",
                    "runtime_env": {"M5SW_CORE2_PMIC": "axp999"},
                }
            )
        self.assertEqual(
            bad_variant.exception.code,
            "invalid_runtime_env",
        )
        with self.assertRaises(ServiceError) as atoms3_wrong_device:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {"M5SW_ATOMS3_GC9107": "1"},
                }
            )
        self.assertEqual(
            atoms3_wrong_device.exception.code,
            "invalid_runtime_env",
        )
        with self.assertRaises(ServiceError) as atoms3_bad_value:
            self.service.create_session(
                {
                    "device_id": "atoms3",
                    "runtime_env": {"M5SW_ATOMS3_GC9107": "true"},
                }
            )
        self.assertEqual(
            atoms3_bad_value.exception.code,
            "invalid_runtime_env",
        )
        with self.assertRaises(ServiceError) as partial_peer:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {"M5SW_ESPNOW_PEER_LOCAL_PORT": "18801"},
                }
            )
        self.assertEqual(partial_peer.exception.code, "invalid_runtime_env")
        with self.assertRaises(ServiceError) as orphan_fabric:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {"M5SW_ESPNOW_PEER_FABRIC": "1"},
                }
            )
        self.assertEqual(orphan_fabric.exception.code, "invalid_runtime_env")
        with self.assertRaises(ServiceError) as orphan_tx_pn_start:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {
                        "M5SW_ESPNOW_PEER_TX_PN_START": "42",
                    },
                }
            )
        self.assertEqual(
            orphan_tx_pn_start.exception.code,
            "invalid_runtime_env",
        )
        with self.assertRaises(ServiceError) as orphan_peer_channel:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {
                        "M5SW_ESPNOW_PEER_CHANNEL": "6",
                    },
                }
            )
        self.assertEqual(
            orphan_peer_channel.exception.code,
            "invalid_runtime_env",
        )
        with self.assertRaises(ServiceError) as orphan_peer_rate:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {
                        "M5SW_ESPNOW_PEER_TX_RATE": "24",
                    },
                }
            )
        self.assertEqual(
            orphan_peer_rate.exception.code,
            "invalid_runtime_env",
        )
        with self.assertRaises(ServiceError) as same_ports:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {
                        "M5SW_ESPNOW_PEER_LOCAL_PORT": "18801",
                        "M5SW_ESPNOW_PEER_REMOTE_PORT": "18801",
                    },
                }
            )
        self.assertEqual(same_ports.exception.code, "invalid_runtime_env")
        with self.assertRaises(ServiceError) as invalid_peer_channel:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {
                        "M5SW_ESPNOW_PEER_LOCAL_PORT": "18801",
                        "M5SW_ESPNOW_PEER_REMOTE_PORT": "18802",
                        "M5SW_ESPNOW_PEER_CHANNEL": "15",
                    },
                }
            )
        self.assertEqual(
            invalid_peer_channel.exception.code,
            "invalid_runtime_env",
        )
        with self.assertRaises(ServiceError) as invalid_peer_rate:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {
                        "M5SW_ESPNOW_PEER_LOCAL_PORT": "18801",
                        "M5SW_ESPNOW_PEER_REMOTE_PORT": "18802",
                        "M5SW_ESPNOW_PEER_TX_RATE": "7",
                    },
                }
            )
        self.assertEqual(
            invalid_peer_rate.exception.code,
            "invalid_runtime_env",
        )
        with self.assertRaises(ServiceError) as mixed_gate:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {
                        "M5SW_ESPNOW_LOOPBACK": "1",
                        "M5SW_ESPNOW_PEER_LOCAL_PORT": "18801",
                        "M5SW_ESPNOW_PEER_REMOTE_PORT": "18802",
                    },
                }
            )
        self.assertEqual(mixed_gate.exception.code, "invalid_runtime_env")
        with self.assertRaises(ServiceError) as partial_keys:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {
                        "M5SW_ESPNOW_PEER_LOCAL_PORT": "18801",
                        "M5SW_ESPNOW_PEER_REMOTE_PORT": "18802",
                        "M5SW_ESPNOW_PEER_PMK": "0123456789abcdef" * 2,
                    },
                }
            )
        self.assertEqual(partial_keys.exception.code, "invalid_runtime_env")
        with self.assertRaises(ServiceError) as invalid_key:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {
                        "M5SW_ESPNOW_PEER_LOCAL_PORT": "18801",
                        "M5SW_ESPNOW_PEER_REMOTE_PORT": "18802",
                        "M5SW_ESPNOW_PEER_PMK": "z" * 32,
                        "M5SW_ESPNOW_PEER_LMK": "fedcba9876543210" * 2,
                    },
                }
            )
        self.assertEqual(invalid_key.exception.code, "invalid_runtime_env")
        with self.assertRaises(ServiceError) as orphan_keys:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {
                        "M5SW_ESPNOW_PEER_PMK": "0123456789abcdef" * 2,
                        "M5SW_ESPNOW_PEER_LMK": "fedcba9876543210" * 2,
                    },
                }
            )
        self.assertEqual(orphan_keys.exception.code, "invalid_runtime_env")
        with self.assertRaises(ServiceError) as fabric_keys:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {
                        "M5SW_ESPNOW_PEER_FABRIC": "1",
                        "M5SW_ESPNOW_PEER_LOCAL_PORT": "18801",
                        "M5SW_ESPNOW_PEER_REMOTE_PORT": "18802",
                        "M5SW_ESPNOW_PEER_PMK": "0123456789abcdef" * 2,
                        "M5SW_ESPNOW_PEER_LMK": "fedcba9876543210" * 2,
                    },
                }
            )
        self.assertEqual(fabric_keys.exception.code, "invalid_runtime_env")
        with self.assertRaises(ServiceError) as orphan_public_mac:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {
                        "M5SW_ESPNOW_PEER_PUBLIC_MAC": "02000000010a",
                    },
                }
            )
        self.assertEqual(
            orphan_public_mac.exception.code,
            "invalid_runtime_env",
        )
        with self.assertRaises(ServiceError) as invalid_public_mac:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {
                        "M5SW_ESPNOW_PEER_FABRIC": "1",
                        "M5SW_ESPNOW_PEER_LOCAL_PORT": "18801",
                        "M5SW_ESPNOW_PEER_REMOTE_PORT": "18802",
                        "M5SW_ESPNOW_PEER_PUBLIC_MAC": "z" * 12,
                    },
                }
            )
        self.assertEqual(
            invalid_public_mac.exception.code,
            "invalid_runtime_env",
        )
        with self.assertRaises(ServiceError) as invalid_pn_start:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "runtime_env": {
                        "M5SW_ESPNOW_PEER_FABRIC": "1",
                        "M5SW_ESPNOW_PEER_LOCAL_PORT": "18801",
                        "M5SW_ESPNOW_PEER_REMOTE_PORT": "18802",
                        "M5SW_ESPNOW_PEER_TX_PN_START": "281474976710656",
                    },
                }
            )
        self.assertEqual(
            invalid_pn_start.exception.code,
            "invalid_runtime_env",
        )

    def test_external_espnow_peer_ports_are_trusted_local_fixtures(self):
        runtime_env = {
            "M5SW_ESPNOW_PEER_CHANNEL": "6",
            "M5SW_ESPNOW_PEER_LOCAL_PORT": "18801",
            "M5SW_ESPNOW_PEER_PMK": "0123456789abcdef" * 2,
            "M5SW_ESPNOW_PEER_LMK": "fedcba9876543210" * 2,
            "M5SW_ESPNOW_PEER_REMOTE_PORT": "18802",
            "M5SW_ESPNOW_PEER_TRACE": "1",
            "M5SW_ESPNOW_PEER_TX_RATE": "24",
        }
        with mock.patch.object(DeviceSession, "start"):
            result = self.service.create_session(
                {"device_id": "sticks3", "runtime_env": runtime_env}
            )
        session = self.service.get_session(result["session_id"])
        self.assertEqual(session.runtime_env, runtime_env)
        self.assertEqual(
            result["runtime_env"]["M5SW_ESPNOW_PEER_PMK"],
            "<redacted>",
        )
        self.assertEqual(
            session.snapshot()["runtime_env"]["M5SW_ESPNOW_PEER_LMK"],
            "<redacted>",
        )
        persisted = json.loads(
            session.session_record_path.read_text(encoding="utf-8")
        )
        self.assertEqual(
            persisted["runtime_env"]["M5SW_ESPNOW_PEER_PMK"],
            "<redacted>",
        )

    def test_cardputer_adv_cap_is_explicit_and_session_local(self):
        key = "M5SW_CARDPUTER_ADV_CAP_CC1101"
        for device_id, value in (("sticks3", "1"), ("cardputer-adv", "0")):
            with self.subTest(device=device_id, value=value):
                with self.assertRaises(ServiceError) as error:
                    self.service.create_session(
                        {"device_id": device_id, "runtime_env": {key: value}}
                    )
                self.assertEqual(error.exception.code, "invalid_runtime_env")

        with mock.patch.object(DeviceSession, "start"):
            result = self.service.create_session(
                {"device_id": "cardputer-adv", "runtime_env": {key: "1"}}
            )
        self.assertEqual(result["runtime_env"], {key: "1"})

        class LaunchCaptured(Exception):
            pass

        session = self._stopped_session(session_id=uuid.uuid4().hex)
        session.spec = self.service.specs["cardputer-adv"]
        session.state = "booting"
        for setting in ({}, result["runtime_env"]):
            with self.subTest(runtime_env=setting):
                session.runtime_env = setting
                with mock.patch.dict(
                    os.environ, {key: "1"}
                ), mock.patch.object(
                    session, "_prepare_microphone_tone"
                ), mock.patch.object(
                    device_service_module.subprocess, "Popen",
                    side_effect=LaunchCaptured,
                ) as launch:
                    with self.assertRaises(LaunchCaptured):
                        session._launch()
                self.assertEqual(
                    launch.call_args.kwargs["env"].get(key), setting.get(key)
                )

    def test_controller_trace_accept_only_explicit_boolean_enable(self):
        traces = {key: "1" for key in (
            "M5SW_CAMERA_TRACE",
            "M5SW_GDMA_TRACE",
            "M5SW_GPSPI_TRACE",
            "M5SW_LCD_TRACE",
            "M5SW_RMT_TRACE",
            "M5SW_SPI_XFER_TRACE",
        )}
        for key in traces:
            for value in ("0", "true", "/tmp/trace", "1\x00", True):
                with self.subTest(key=key, value=value), self.assertRaises(ServiceError) as caught:
                    self.service.create_session({"device_id": "cores3", "runtime_env": {key: value}})
                self.assertEqual(caught.exception.code, "invalid_runtime_env")
        with self.assertRaises(ServiceError) as caught:
            self.service.create_session({"device_id": "cores3", "runtime_env": {"M5SW_CAMERA_FRAME": "/tmp/frame"}})
        self.assertEqual(caught.exception.code, "invalid_runtime_env")
        with mock.patch.object(DeviceSession, "start"):
            result = self.service.create_session({"device_id": "cores3", "runtime_env": traces})
        session = self.service.get_session(result["session_id"])
        self.assertEqual(session.runtime_env, traces)

    def test_plain_c6_usb_capture_preserves_both_uart_channels(self):
        class LaunchCaptured(Exception):
            pass

        for device_id in ("nanoc6", "nesso-n1", "cores3"):
            session = self._stopped_session(session_id=uuid.uuid4().hex)
            session.spec = self.service.specs[device_id]
            session.state = "booting"
            with mock.patch.object(session, "_prepare_microphone_tone"), mock.patch.object(
                device_service_module.subprocess, "Popen", side_effect=LaunchCaptured
            ) as launch:
                with self.assertRaises(LaunchCaptured):
                    session._launch()
            command = launch.call_args.args[0]
            serials = [command[index + 1] for index, value in enumerate(command) if value == "-serial"]
            expected = [f"file:{session.serial0}", f"file:{session.serial1}"]
            if device_id != "cores3":
                expected.append(f"file:{session.dir / 'usb-serial-jtag.log'}")
            self.assertEqual(serials, expected)

    def test_plain_nanoc6_usb_capture_uses_shared_guest_clock_only_on_its_serial_path(self):
        class LaunchCaptured(Exception):
            pass

        # Capture the actual launch argv, including the upper HCI branches:
        # backend/console-index checks alone must not change those profiles.
        for device_id, runtime, profile, console_index, expected_clock in (
            ("nanoc6", "qemu", None, 0, True),
            ("nanoc6", "qemu", None, 2, False),
            ("nanoc6", "qemu-wifi", None, 0, False),
            ("nanoc6", "qemu-ble", "nanoc6-hci-ble", 0, False),
            ("nanoc6", "qemu", "nanoc6-hci-ble", 0, False),
            ("nesso-n1", "qemu", None, 0, False),
            ("nesso-n1", "qemu", None, 2, False),
            ("nesso-n1", "qemu-unified", "nesso-unified", 0, False),
            ("cores3", "qemu", None, 0, False),
        ):
            with self.subTest(device=device_id, runtime=runtime, profile=profile,
                              console_index=console_index):
                session = self._stopped_session(session_id=uuid.uuid4().hex)
                session.spec = replace(self.service.specs[device_id],
                                       qemu_console_index=console_index)
                session.runtime = runtime
                session.network_config = {"nic": "misc.esp32c6.wifi"}
                if profile:
                    session.network_config["profile"] = profile
                session.hci_port = 12345
                session.state = "booting"
                with (
                    mock.patch.object(session, "_prepare_microphone_tone"),
                    mock.patch.object(session, "_launch_hci_probe"),
                    mock.patch.object(session, "_launch_http_fixture"),
                    mock.patch.object(device_service_module.subprocess, "Popen",
                                      side_effect=LaunchCaptured) as launch,
                ):
                    with self.assertRaises(LaunchCaptured):
                        session._launch()
                command = launch.call_args.args[0]
                self.assertEqual(command.count("-accel"), int(expected_clock))
                self.assertEqual(command.count("-icount"), int(expected_clock))
                if expected_clock:
                    index = command.index("-accel")
                    self.assertEqual(command[index:index + 4], [
                        "-accel", "tcg,thread=single",
                        "-icount", "shift=5,align=off,sleep=off",
                    ])
                    serials = [command[index + 1] for index, value in enumerate(command)
                               if value == "-serial"]
                    self.assertEqual(serials, [
                        f"file:{session.serial0}", f"file:{session.serial1}",
                        f"file:{session.dir / 'usb-serial-jtag.log'}",
                    ])

    def test_sticks3_usb_serial_jtag_capture_is_opt_in_and_separate(self):
        key = "M5SW_USB_SERIAL_JTAG_CAPTURE"
        for device_id, value in (("cores3", "1"), ("sticks3", "0")):
            with self.subTest(device=device_id, value=value):
                with self.assertRaises(ServiceError) as error:
                    self.service.create_session(
                        {"device_id": device_id, "runtime_env": {key: value}}
                    )
                self.assertEqual(error.exception.code, "invalid_runtime_env")

        class LaunchCaptured(Exception):
            pass

        session = self._stopped_session(session_id=uuid.uuid4().hex)
        session.spec = self.service.specs["sticks3"]
        session.state = "booting"
        log_path = session.dir / "usb-serial-jtag.log"
        chardev = f"file,id=usb-serial-jtag,path={log_path}"
        for setting in ({}, {key: "1"}):
            with self.subTest(runtime_env=setting):
                session.runtime_env = setting
                with mock.patch.dict(
                    os.environ, {key: "1"}
                ), mock.patch.object(
                    session, "_prepare_microphone_tone"
                ), mock.patch.object(
                    device_service_module.subprocess, "Popen",
                    side_effect=LaunchCaptured,
                ) as launch:
                    with self.assertRaises(LaunchCaptured):
                        session._launch()
                command = launch.call_args.args[0]
                self.assertEqual(chardev in command, bool(setting))
                self.assertIn(f"file:{session.serial0}", command)
                if setting:
                    self.assertEqual(command.count("-accel"), 1)
                    self.assertEqual(command.count("-icount"), 1)
                    # Preserve the pre-existing capture argv, including order.
                    index = command.index("-accel")
                    self.assertEqual(command[index:index + 6], [
                        "-accel", "tcg,thread=single",
                        "-icount", "shift=5,align=off,sleep=off",
                        "-chardev", chardev,
                    ])
                    self.assertEqual(
                        command[command.index("-accel") + 1], "tcg,thread=single"
                    )
                    self.assertEqual(
                        command[command.index("-icount") + 1],
                        "shift=5,align=off,sleep=off",
                    )
                    self.assertNotIn("-smp", command)
                else:
                    self.assertNotIn("-icount", command)

    def test_sticks3_taps_are_timed_by_the_guest_clock_with_or_without_capture(self):
        session = self._stopped_session(session_id=uuid.uuid4().hex)
        session.spec = self.service.specs["sticks3"]
        session.state = "running"
        tap = {"kind": "key", "key": "a", "action": "tap", "settle_seconds": 0}
        with (
            mock.patch.object(session, "_qmp_call") as qmp,
            mock.patch.object(device_service_module, "send_input") as send_input,
        ):
            for runtime_env in ({}, {"M5SW_USB_SERIAL_JTAG_CAPTURE": "1"}):
                session.runtime_env = runtime_env
                self.assertTrue(session.inject(tap)["accepted"])
                qmp.assert_called_once_with(
                    "send-key", keys=[{"type": "qcode", "data": "a"}],
                    **{"hold-time": 450},
                )
                send_input.assert_not_called()
                qmp.reset_mock()

    def test_rmt_file_fixtures_are_allowlisted_for_trusted_local_runs(self):
        runtime_env = {
            "M5SW_RMT_TX_FILE": "/private/tmp/owned-ir-capture.rmt",
            "M5SW_RMT_RX_FILE": "/private/tmp/owned-ir-source.rmt",
            "M5SW_RMT_TRACE": "1",
        }
        with mock.patch.object(DeviceSession, "start"):
            result = self.service.create_session({
                "device_id": "sticks3",
                "runtime_env": runtime_env,
            })
        session = self.service.get_session(result["session_id"])
        self.assertEqual(session.runtime_env, runtime_env)

    def test_storage_fixture_is_bound_to_a_modeled_sd_card(self):
        artifact = self.service.upload_artifact(b"\x00" * 512)
        with self.assertRaises(ServiceError) as wrong_device:
            self.service.create_session(
                {
                    "device_id": "atoms3r",
                    "storage": {
                        "sd_image_artifact_id": artifact["artifact_id"],
                    },
                }
            )
        self.assertEqual(wrong_device.exception.code, "storage_not_supported")

        invalid_size = self.service.upload_artifact(b"\x00" * 513)
        with self.assertRaises(ServiceError) as bad_image:
            self.service.create_session(
                {
                    "device_id": "papermono",
                    "storage": {
                        "sd_image_artifact_id": invalid_size["artifact_id"],
                    },
                }
            )
        self.assertEqual(bad_image.exception.code, "invalid_storage_image")

        aligned_non_power_of_two = self.service.upload_artifact(b"\x00" * 1536)
        with self.assertRaises(ServiceError) as bad_sdmmc_capacity:
            self.service.create_session({
                "device_id": "papermono",
                "storage": {"sd_image_artifact_id": aligned_non_power_of_two["artifact_id"]},
            })
        self.assertEqual(bad_sdmmc_capacity.exception.code, "invalid_storage_image")
        self.assertIn("power-of-two", str(bad_sdmmc_capacity.exception))

        with self.assertRaises(ServiceError) as unknown_field:
            self.service.create_session(
                {
                    "device_id": "papermono",
                    "storage": {
                        "sd_image_artifact_id": artifact["artifact_id"],
                        "path": "/tmp/untrusted",
                    },
                }
            )
        self.assertEqual(unknown_field.exception.code, "invalid_storage")

    def test_sd_fixture_is_rejected_by_the_diagnostic_network_lane(self):
        artifact = self.service.upload_artifact(b"\x00" * 512)
        with self.assertRaises(ServiceError) as wrong_runtime:
            self.service.create_session({
                "device_id": "cardputer-adv",
                "runtime": "network",
                "network": {"profile": "generic-observe"},
                "storage": {"sd_image_artifact_id": artifact["artifact_id"]},
            })
        self.assertEqual(wrong_runtime.exception.code, "storage_not_supported")
        self.assertEqual(wrong_runtime.exception.status, 409)

    def test_stopped_sd_export_keeps_source_and_result_as_distinct_artifacts(self):
        session = self._stopped_session()
        initial, written = b"\x00" * 512, b"S" * 512
        source = self.service.upload_artifact(initial, name="input.img")
        source_id = source["artifact_id"]
        session.storage_info = {"artifact_id": source_id, "interface": "spi", "bytes": len(initial)}
        session.sd_card_image.write_bytes(initial)
        self.assertEqual(session.sd_storage_export()["artifact_id"], source_id)
        self.assertEqual(self.service.artifacts.get(source_id), source)
        session.sd_card_image.write_bytes(written)
        receipt = session.sd_storage_export()
        self.assertNotEqual(receipt["artifact_id"], source_id)
        self.assertEqual(receipt["source_artifact_id"], source_id)
        self.assertEqual(self.service.artifacts.read(receipt["artifact_id"]), written)
        self.assertEqual(self.service.artifacts.read(source_id), initial)
        self.assertEqual(session.sd_storage_export(), receipt)

    def test_native_cardputer_sd_write_stamp_identifies_same_media(self):
        session = self._stopped_session()
        session.spec = self.service.specs["cardputer-adv"]
        session.state = "running"
        session.storage_info = {
            "artifact_id": "e" * 64, "interface": "spi", "bytes": 512,
            "session_isolated_copy": True, "writable": True,
        }
        session.sd_card_image.write_bytes(b"A" * 512)
        with mock.patch.object(session, "_process_identity_matches", return_value=True):
            before = session.sd_write_stamp()
            self.assertEqual(session.sd_write_stamp(), before)
            self.assertEqual(before["session_id"], session.id)
            self.assertEqual(before["firmware_sha256"], session.firmware_sha)
            self.assertEqual(before["source_artifact_id"], "e" * 64)
            session.sd_card_image.write_bytes(b"B" * 512)
            t = int(before["modified_ns"]) + 1_000_000_000
            os.utime(session.sd_card_image, ns=(t, t))
            after = session.sd_write_stamp()
            self.assertEqual(after["media_id"], before["media_id"])
            self.assertEqual(after["modified_ns"], str(t))

            different = session.sd_card_image.with_suffix(".new")
            different.write_bytes(b"C" * 512)
            different.replace(session.sd_card_image)
            self.assertNotEqual(session.sd_write_stamp()["media_id"], before["media_id"])
            session.sd_card_image.unlink()
            session.sd_card_image.symlink_to(session.firmware_path)
            with self.assertRaises(ServiceError) as symlink:
                session.sd_write_stamp()
            self.assertEqual(symlink.exception.code, "invalid_storage_image")

        with self.assertRaises(ServiceError) as dead:
            session.sd_write_stamp()
        self.assertEqual(dead.exception.code, "sd_session_not_running")
        session.spec = self.service.specs["core2"]
        with self.assertRaises(ServiceError) as unsupported:
            session.sd_write_stamp()
        self.assertEqual(unsupported.exception.code, "sd_write_stamp_unsupported")

    def _native_sd_counter_session(self, *, attached=True):
        session = self._stopped_session()
        session.spec = self.service.specs["cardputer-adv"]
        session.state = "running"
        if attached:
            source = "e" * 64
            session.storage_config = {"sd_image_artifact_id": source, "interface": "spi"}
            session.storage_info = {
                "artifact_id": source, "sha256": source, "interface": "spi",
                "bytes": 512, "session_isolated_copy": True, "writable": True,
            }
            session.sd_card_image.write_bytes(b"A" * 512)
            info = session.sd_card_image.stat()
            session._sd_read_media_inode = (info.st_dev, info.st_ino)
        fields = {"return": [{"name": "spi-sd-read-stats", "type": "any"}]}
        counters = {
            "schema_version": 1, "media_present": attached, "reset_generation": 2,
            "accepted_cmd17": 4 if attached else 0, "accepted_cmd18": 1 if attached else 0,
            "completed_blocks": 9 if attached else 0,
        }
        return session, fields, counters

    def test_native_sd_read_stats_are_bound_to_process_and_admitted_media(self):
        session, fields, counters = self._native_sd_counter_session()
        with (
            mock.patch.object(session, "_process_identity_matches", return_value=True),
            mock.patch.object(session, "_qmp_call", side_effect=[fields, {"return": counters}] * 4) as qmp,
        ):
            initial = session.sd_read_stats()
            qmp.assert_has_calls([
                mock.call("qom-list", path="/machine"),
                mock.call("qom-get", path="/machine", property="spi-sd-read-stats"),
            ])
            self.assertEqual(qmp.call_count, 2)
            session.sd_card_image.write_bytes(b"B" * 512)
            self.assertEqual(session.sd_read_stats(), initial)
            session._sd_attachment_generation += 1
            next_attachment = session.sd_read_stats()
            self.assertNotEqual(next_attachment["media_id"], initial["media_id"])
            self.assertEqual(next_attachment["runtime_generation"], initial["runtime_generation"])
            self.assertEqual(next_attachment["attachment_generation"], 1)
            session.worker_generation += 1
            session.spec = self.service.specs["cardputer"]
            next_runtime = session.sd_read_stats()
            self.assertNotEqual(next_runtime["runtime_generation"], next_attachment["runtime_generation"])
            self.assertEqual(next_runtime["device_id"], "cardputer")

        self.assertEqual(initial, {
            **counters,
            "session_id": session.id, "firmware_sha256": session.firmware_sha,
            "device_id": "cardputer-adv", "runtime": "qemu", "source_artifact_id": "e" * 64,
            "runtime_generation": initial["runtime_generation"], "media_id": initial["media_id"],
            "attachment_generation": 0,
        })
        for key in ("runtime_generation", "media_id"):
            self.assertRegex(initial[key], r"^[a-f0-9]{64}$")

    def test_native_sd_read_stats_separates_empty_slot_from_missing_runtime_property(self):
        session, fields, counters = self._native_sd_counter_session(attached=False)
        with mock.patch.object(session, "_process_identity_matches", return_value=True):
            with mock.patch.object(session, "_qmp_call", return_value={"return": []}) as qmp:
                with self.assertRaises(ServiceError) as unsupported:
                    session.sd_read_stats()
                self.assertEqual((unsupported.exception.status, unsupported.exception.code), (409, "sd_read_stats_unsupported"))
                qmp.assert_called_once_with("qom-list", path="/machine")
            with mock.patch.object(session, "_qmp_call", side_effect=[fields, {"return": counters}]):
                empty = session.sd_read_stats()
                self.assertIsNone(empty["source_artifact_id"])
                self.assertIsNone(empty["media_id"])
                self.assertEqual({key: empty[key] for key in counters}, counters)
            with mock.patch.object(session, "_qmp_call", side_effect=[fields, OSError]):
                with self.assertRaises(ServiceError) as unavailable:
                    session.sd_read_stats()
                self.assertEqual(unavailable.exception.code, "sd_read_stats_unavailable")
            for malformed in ([{"return": [{}]}], [fields, []]):
                with self.subTest(malformed=malformed):
                    with mock.patch.object(session, "_qmp_call", side_effect=malformed):
                        with self.assertRaises(ServiceError) as invalid:
                            session.sd_read_stats()
                    self.assertEqual(invalid.exception.code, "sd_read_stats_invalid")
            for changes in ({"media_present": True}, {"completed_blocks": 1}):
                with self.subTest(changes=changes):
                    with mock.patch.object(session, "_qmp_call", side_effect=[fields, {"return": {**counters, **changes}}]):
                        with self.assertRaises(ServiceError) as invalid:
                            session.sd_read_stats()
                    self.assertEqual(invalid.exception.code, "sd_read_stats_invalid")

    def test_native_sd_read_stats_rejects_malformed_state_and_changed_ownership(self):
        session, fields, counters = self._native_sd_counter_session()
        with mock.patch.object(session, "_process_identity_matches", return_value=True):
            for changes in (
                {"schema_version": True}, {"schema_version": 2}, {"media_present": False},
                {"completed_blocks": True}, {"accepted_cmd18": -1}, {"accepted_cmd17": 2**64},
                {"reset_generation": "2"}, {"data": "unexpected"},
            ):
                with self.subTest(changes=changes):
                    with mock.patch.object(session, "_qmp_call", side_effect=[fields, {"return": {**counters, **changes}}]):
                        with self.assertRaises(ServiceError) as invalid:
                            session.sd_read_stats()
                    self.assertEqual(invalid.exception.code, "sd_read_stats_invalid")

            def replace_process(command, **_arguments):
                if command == "qom-list":
                    return fields
                session.process_start_token = "different process"
                return {"return": counters}

            with mock.patch.object(session, "_qmp_call", side_effect=replace_process):
                with self.assertRaises(ServiceError) as changed:
                    session.sd_read_stats()
            self.assertEqual(changed.exception.code, "sd_read_stats_unavailable")

            session.sd_card_image.rename(session.dir / "old-sd.img")
            session.sd_card_image.write_bytes(b"A" * 512)
            with mock.patch.object(session, "_qmp_call") as qmp:
                with self.assertRaises(ServiceError) as replaced:
                    session.sd_read_stats()
                self.assertEqual(replaced.exception.code, "sd_read_stats_invalid")
                session._sd_read_media_inode = None
                with self.assertRaises(ServiceError) as unknown_attachment:
                    session.sd_read_stats()
                self.assertEqual(unknown_attachment.exception.code, "sd_read_stats_unavailable")
                qmp.assert_not_called()

    def test_native_sd_read_stats_scopes_boards_and_disables_generic_qom_read(self):
        session, fields, _ = self._native_sd_counter_session(attached=False)
        with mock.patch.object(session, "_qmp_call", return_value=fields) as qmp:
            session.runtime = "qemu-unified"
            with self.assertRaises(ServiceError) as wrong_runtime:
                session.sd_read_stats()
            self.assertEqual(wrong_runtime.exception.code, "sd_read_stats_unsupported")
            session.runtime = "qemu"
            session.spec = self.service.specs["paperdiy"]
            with self.assertRaises(ServiceError) as wrong_board:
                session.sd_read_stats()
            self.assertEqual(wrong_board.exception.code, "sd_read_stats_unsupported")
            with self.assertRaises(ServiceError) as generic_qom:
                session.qom_get("/machine", "spi-sd-read-stats")
            self.assertEqual((generic_qom.exception.status, generic_qom.exception.code), (403, "qom_property_restricted"))
            qmp.assert_not_called()
            self.assertEqual(session.qom_snapshot()["nodes"], {})
            qmp.assert_called_once_with("qom-list", path="/machine")

    def test_paperdiy_sd_write_stamp_is_bound_to_the_inserted_attachment(self):
        session = self._stopped_session()
        session.spec = self.service.specs["paperdiy"]
        session.state = "running"
        session.storage_config = {"sd_image_artifact_id": "e" * 64}
        session.storage_info = {
            "artifact_id": "e" * 64, "interface": "spi", "bytes": 512,
            "session_isolated_copy": True, "writable": True,
        }
        session.sd_card_image.write_bytes(b"A" * 512)
        present = True

        def qmp(name, *, path, property, **arguments):
            nonlocal present
            self.assertEqual((path, property), ("/machine/et047tc1", "sd-card-present"))
            if name == "qom-get":
                return {"return": present}
            self.assertEqual(name, "qom-set")
            present = arguments["value"]
            return {"return": {}}

        with (
            mock.patch("device_service_specs.qemu_has_qom_property", return_value=True),
            mock.patch.object(session, "_process_identity_matches", return_value=True),
            mock.patch.object(session, "_qmp_call", side_effect=qmp),
        ):
            qom_input = {"path": "/machine/et047tc1", "property": "sd-card-present"}
            first = session.sd_write_stamp()
            self.assertEqual(session.sd_write_stamp(), first)
            session.qom_set({**qom_input, "value": False})
            with self.assertRaises(ServiceError) as ejected:
                session.sd_write_stamp()
            self.assertEqual(ejected.exception.code, "sd_media_ejected")
            session.qom_set({**qom_input, "value": True})
            second = session.sd_write_stamp()
            self.assertEqual(second["modified_ns"], first["modified_ns"])
            self.assertNotEqual(second["media_id"], first["media_id"])
            self.assertEqual(session.sd_write_stamp(), second)

            prior_frame_generation = session._frame_generation()
            session.worker_generation += 1
            session._sd_attachment_generation = 0
            self.assertEqual(session._frame_generation(), prior_frame_generation)
            restored = session.sd_write_stamp()
            self.assertEqual(restored["modified_ns"], first["modified_ns"])
            self.assertNotIn(restored["media_id"], {first["media_id"], second["media_id"]})

        with mock.patch("device_service_specs.qemu_has_qom_property", return_value=False):
            with self.assertRaises(ServiceError) as unsupported:
                session.sd_write_stamp()
            self.assertEqual(unsupported.exception.code, "sd_write_stamp_unsupported")

    def test_sd_storage_rejects_active_or_unretained_session_media(self):
        session = self._stopped_session()
        self.assertIsNone(session.storage_info)
        with self.assertRaises(ServiceError) as empty:
            session.sd_storage_inventory()
        self.assertEqual(empty.exception.code, "sd_media_unavailable")
        for state, lease_active in (("running", False), ("stopped", True)):
            with self.subTest(state=state, lease_active=lease_active):
                session.state = state
                session._worker_lease_active = lease_active
                with self.assertRaises(ServiceError) as active:
                    session.sd_storage_export()
                self.assertEqual(active.exception.code, "sd_session_active")
        session._worker_lease_active = False
        session.storage_info = {"artifact_id": "f" * 64, "interface": "spi", "bytes": 512}
        session.sd_card_image.write_bytes(b"S" * 1024)
        with self.assertRaises(ServiceError) as resized:
            session.sd_storage_export()
        self.assertEqual(resized.exception.code, "invalid_storage_image")
        session.sd_card_image.write_bytes(b"S" * 512)
        session._stop_purge = True
        with self.assertRaises(ServiceError) as purge:
            session.sd_storage_inventory()
        self.assertEqual(purge.exception.code, "sd_media_unavailable")

    def test_stopped_filesystem_inventory_and_export_bind_only_the_fixture_partition(self):
        try:
            from littlefs import LittleFS, UserContext
        except ImportError:
            self.skipTest("LittleFS unavailable")
        session = self._stopped_session()
        context = UserContext(buffsize=4 * 4096)
        volume = LittleFS(context=context, block_size=4096, block_count=4)
        with volume.open("seed.txt", "wb") as file:
            file.write(b"seed file")
        seed = bytes(context.buffer)
        source = self.service.upload_artifact(seed, name="original.littlefs.bin")
        with volume.open("proof.txt", "wb") as file:
            file.write(b"proof file")
        saved = bytes(context.buffer)
        start = 0x110000
        session.virtual_flash.write_bytes((b"\xff" * start + saved).ljust(session.spec.flash_size, b"\xff"))
        session.filesystem_info = {
            "status": "PREPARED", "session_isolated_overlay": True, "offset": start, "size": len(saved),
            "partition_label": "storage", "format": "littlefs", "subtype": 0x83,
            "fixture_sha256": source["artifact_id"], "geometry": {"block_size": 4096, "block_count": 4},
        }
        receipt = session.filesystem_storage_inventory()
        self.assertEqual(receipt["offset"], start)
        self.assertEqual(receipt["source_artifact_id"], source["artifact_id"])
        self.assertEqual(receipt["filesystem"]["file_count"], 2)
        self.assertNotIn("source_filesystem", receipt)
        comparison = session.filesystem_storage_inventory(include_source=True)
        self.assertEqual(comparison["sha256"], hashlib.sha256(saved).hexdigest())
        self.assertEqual(comparison["filesystem"], receipt["filesystem"])
        self.assertEqual(comparison["source_filesystem"]["file_count"], 1)
        self.assertEqual(
            [row["sha256"] for row in comparison["source_filesystem"]["files"]],
            [hashlib.sha256(b"seed file").hexdigest()],
        )
        source_path = self.service.artifacts.path(source["artifact_id"])
        source_path.write_bytes(saved)
        with self.assertRaises(ServiceError) as mismatch:
            session.filesystem_storage_inventory(include_source=True)
        self.assertEqual(mismatch.exception.code, "filesystem_source_mismatch")
        source_path.unlink()
        with self.assertRaises(ServiceError) as absent:
            session.filesystem_storage_inventory(include_source=True)
        self.assertEqual(absent.exception.code, "filesystem_source_unavailable")
        self.assertEqual(session.filesystem_storage_inventory(), receipt)
        source_path.write_bytes(seed)
        exported = session.filesystem_storage_export()
        self.assertEqual(self.service.artifacts.read(exported["artifact_id"]), saved)
        self.assertEqual(self.service.artifacts.read(source["artifact_id"]), seed)
        self.assertEqual(session.filesystem_storage_export(), exported)
        session.filesystem_info["geometry"] = {"block_size": 4096, "block_count": 5}
        with self.assertRaises(ServiceError) as invalid:
            session.filesystem_storage_export()
        self.assertEqual(invalid.exception.code, "fs_fixture_geometry_mismatch")

    def test_filesystem_snapshot_requires_stopped_lease_retained_flash_and_both_permissions(self):
        session = self._stopped_session()
        session._worker_lease_active = True
        with self.assertRaises(ServiceError) as running:
            session.filesystem_storage_inventory()
        self.assertEqual(running.exception.code, "filesystem_session_active")
        session._worker_lease_active = False
        with self.assertRaises(ServiceError) as missing:
            session.filesystem_storage_export()
        self.assertEqual(missing.exception.code, "filesystem_snapshot_unavailable")
        for allowed, denied in (("storage.read", "flash.read"), ("flash.read", "storage.read")):
            with self.subTest(allowed=allowed):
                self.service.runtime_acl = device_service_module.RuntimeACL.from_document({
                    "schema_version": 1, "devices": {session.spec.id: {"allow": [allowed]}},
                })
                with self.assertRaises(ServiceError) as blocked:
                    session.filesystem_storage_export()
                self.assertEqual(blocked.exception.status, 403)
                self.assertEqual(blocked.exception.extra["operation"], denied)

    def test_nvs_fixture_is_partition_bound_and_session_isolated(self):
        image = build_flash_with_nvs_partition()
        firmware_artifact = self.service.upload_artifact(image)
        firmware = self.service.create_firmware(
            {
                "device_id": "sticks3",
                "kind": "merged",
                "artifact_id": firmware_artifact["artifact_id"],
            }
        )
        nvs_data = build_string_nvs_image(
            0x6000,
            {
                "config": {
                    "wifi_ssid": "myssid",
                    "wifi_password": "",
                    "openaikey": "test-openai-key-not-secret",
                }
            },
        )
        nvs_artifact = self.service.upload_artifact(nvs_data)

        with mock.patch.object(
            device_service_module.DeviceSession,
            "start",
            autospec=True,
        ):
            created = self.service.create_session(
                {
                    "device_id": "sticks3",
                    "firmware_id": firmware["firmware_id"],
                    "nvs": {
                        "partition_label": "nvs",
                        "image_artifact_id": nvs_artifact["artifact_id"],
                    },
                }
            )
        session = self.service.get_session(created["session_id"])
        self.assertEqual(session.nvs_config["offset"], 0x9000)
        self.assertEqual(session.nvs_config["size"], 0x6000)
        self.assertIn(
            nvs_artifact["artifact_id"],
            session.source_artifacts,
        )

        session.virtual_flash = session.dir / "virtual-flash.bin"
        session.virtual_flash.write_bytes(
            image.ljust(session.spec.flash_size, b"\xff")
        )
        session.flash_info = {"transport": "test-host-image"}
        session._apply_nvs_fixture()

        effective = session.virtual_flash.read_bytes()
        self.assertEqual(effective[0x9000:0xF000], nvs_data)
        self.assertEqual(
            self.service.firmware.path(firmware["firmware_id"]).read_bytes()[
                0x9000:0xF000
            ],
            b"\xff" * 0x6000,
        )
        self.assertEqual(
            self.service.artifacts.path(
                nvs_artifact["artifact_id"]
            ).read_bytes(),
            nvs_data,
        )
        self.assertTrue(session.nvs_summary_path.is_file())
        self.assertEqual(
            session.nvs_info["source_artifact_modified"],
            False,
        )
        self.assertEqual(
            session.nvs_info["effective_flash_sha256"],
            hashlib.sha256(effective).hexdigest(),
        )
        with zipfile.ZipFile(io.BytesIO(session.evidence_bundle(
            include={"manifest", "serial"}
        ))) as archive:
            self.assertIn("nvs/summary.json", archive.namelist())
            manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(
                manifest["nvs"]["partition_label"],
                "nvs",
            )

    def test_nvs_fixture_rejects_wrong_size_and_partition(self):
        image = build_flash_with_nvs_partition()
        firmware_artifact = self.service.upload_artifact(image)
        firmware = self.service.create_firmware(
            {
                "device_id": "sticks3",
                "kind": "merged",
                "artifact_id": firmware_artifact["artifact_id"],
            }
        )
        small = self.service.upload_artifact(b"\xff" * PAGE_SIZE)
        with self.assertRaises(ServiceError) as wrong_size:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "firmware_id": firmware["firmware_id"],
                    "nvs": {
                        "image_artifact_id": small["artifact_id"],
                    },
                }
            )
        self.assertEqual(wrong_size.exception.code, "invalid_nvs_image")

        exact = self.service.upload_artifact(b"\xff" * 0x6000)
        with self.assertRaises(ServiceError) as missing_partition:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "firmware_id": firmware["firmware_id"],
                    "nvs": {
                        "partition_label": "settings",
                        "image_artifact_id": exact["artifact_id"],
                    },
                }
            )
        self.assertEqual(
            missing_partition.exception.code,
            "nvs_partition_not_found",
        )
        with self.assertRaises(ServiceError) as unknown_field:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "firmware_id": firmware["firmware_id"],
                    "nvs": {
                        "image_artifact_id": exact["artifact_id"],
                        "path": "/tmp/untrusted",
                    },
                }
            )
        self.assertEqual(unknown_field.exception.code, "invalid_nvs")

        with self.assertRaises(ServiceError) as network_runtime:
            self.service.create_session(
                {
                    "device_id": "sticks3",
                    "firmware_id": firmware["firmware_id"],
                    "runtime": "network",
                    "network": {"profile": "esp-idf-http"},
                    "nvs": {
                        "image_artifact_id": exact["artifact_id"],
                    },
                }
            )
        self.assertEqual(
            network_runtime.exception.code,
            "nvs_not_supported",
        )
        self.assertIn(
            "nvs",
            network_runtime.exception.message,
        )

    def test_ble_peer_role_admission_is_explicit_and_bounded(self):
        for device in ("cores3", "cardputer-adv"):
            spec = self.service.specs[device]
            normal = device_service_module.parse_qemu_ble_execution(spec, {})
            self.assertEqual(normal["ble_peer_role"], "central")
            peer = device_service_module.parse_qemu_ble_execution(spec, {"ble_peer_role": "peripheral"})
            self.assertEqual(peer["ble_peer_role"], "peripheral")
            session = object.__new__(DeviceSession)
            session.spec = spec
            session.network_config = peer
            session.ready_timeout = 60
            command, _environment = session._hci_probe_command()
            self.assertEqual(command[command.index("--role") + 1], "peripheral")
            for value in (None, True, [], {}, "PERIPHERAL", "unknown"):
                with self.subTest(device=device, role=value), self.assertRaises(ServiceError) as caught:
                    device_service_module.parse_qemu_ble_execution(spec, {"ble_peer_role": value})
                self.assertEqual(caught.exception.code, "invalid_network")
                self.assertEqual(caught.exception.status, 400)
            for options in ({"ble_reconnect_cycles": 2}, {"ble_post_pass_continuity": True}):
                with self.assertRaises(ServiceError) as caught:
                    device_service_module.parse_qemu_ble_execution(spec, {"ble_peer_role": "peripheral", **options})
                self.assertEqual(caught.exception.code, "invalid_network")
        with self.assertRaises(ServiceError):
            device_service_module.parse_qemu_ble_execution(self.service.specs["sticks3"], {"ble_peer_role": "peripheral"})

    def test_ble_peer_completion_cannot_inherit_the_other_role_pass(self):
        session = object.__new__(DeviceSession)
        session._stop_event = threading.Event()
        session.state = "running"
        session.hci_probe_log = Path(self.tmp.name) / "role-peer.log"
        session._record_event = mock.Mock()
        session._hci_probe_running = lambda: False
        for role, expected, opposite in (
            ("central", "BLE_BUMBLE_PASS", "BLE_PERIPHERAL_PASS"),
            ("peripheral", "BLE_PERIPHERAL_PASS", "BLE_BUMBLE_PASS"),
        ):
            with self.subTest(role=role):
                session.network_config = {"ble_peer_role": role}
                session.hci_probe_log.write_text(opposite + "\n")
                with self.assertRaises(ServiceError) as caught:
                    session._wait_hci_probe_result(1)
                self.assertEqual(caught.exception.code, "ble_peer_failed")
                session.hci_probe_log.write_text(expected + "\n")
                session._wait_hci_probe_result(1)

    def test_qemu_unified_runtime_selects_single_guest_profiles(self):
        unified = device_service_module.parse_qemu_ble_execution(
            self.service.specs["sticks3"],
            {"profile": "uiflow2-sticks3-unified"},
            runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
        )
        self.assertEqual(unified["profile"], "uiflow2-sticks3-unified")
        self.assertTrue(unified["http_fixture"])
        self.assertEqual(unified["ble_linger_seconds"], 20)
        self.assertEqual(unified["ble_reconnect_cycles"], 1)
        no_fixture = device_service_module.parse_qemu_ble_execution(
            self.service.specs["sticks3"],
            {
                "profile": "uiflow2-sticks3-unified",
                "http_fixture": False,
            },
            runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
        )
        self.assertFalse(no_fixture["http_fixture"])
        session = object.__new__(DeviceSession)
        session.network_config = no_fixture
        self.assertFalse(session._requires_http_fixture())
        with self.assertRaises(ServiceError) as invalid_fixture:
            device_service_module.parse_qemu_ble_execution(
                self.service.specs["sticks3"],
                {
                    "profile": "uiflow2-sticks3-unified",
                    "http_fixture": "no",
                },
                runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
            )
        self.assertEqual(invalid_fixture.exception.code, "invalid_network")
        long_link = device_service_module.parse_qemu_ble_execution(
            self.service.specs["sticks3"],
            {
                "profile": "uiflow2-sticks3-unified",
                "ble_linger_seconds": 7260,
                "ble_reconnect_cycles": 3,
                "ble_reconnect_delay_seconds": 1.5,
            },
            runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
        )
        self.assertEqual(long_link["ble_linger_seconds"], 7260)
        self.assertEqual(long_link["ble_reconnect_cycles"], 3)
        self.assertEqual(long_link["ble_reconnect_delay_seconds"], 1.5)
        with self.assertRaises(ServiceError) as invalid_linger:
            device_service_module.parse_qemu_ble_execution(
                self.service.specs["sticks3"],
                {
                    "profile": "uiflow2-sticks3-unified",
                    "ble_linger_seconds": 7261,
                },
                runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
            )
        self.assertEqual(invalid_linger.exception.code, "invalid_network")
        twenty_cycles = device_service_module.parse_qemu_ble_execution(
            self.service.specs["sticks3"],
            {
                "profile": "uiflow2-sticks3-unified",
                "ble_reconnect_cycles": 20,
            },
            runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
        )
        self.assertEqual(twenty_cycles["ble_reconnect_cycles"], 20)
        one_hundred_twenty_one_cycles = (
            device_service_module.parse_qemu_ble_execution(
                self.service.specs["sticks3"],
                {
                    "profile": "uiflow2-sticks3-unified",
                    "ble_reconnect_cycles": 121,
                },
                runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
            )
        )
        self.assertEqual(
            one_hundred_twenty_one_cycles["ble_reconnect_cycles"],
            121,
        )
        with self.assertRaises(ServiceError) as invalid_cycles:
            device_service_module.parse_qemu_ble_execution(
                self.service.specs["sticks3"],
                {
                    "profile": "uiflow2-sticks3-unified",
                    "ble_reconnect_cycles": 122,
                },
                runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
            )
        self.assertEqual(invalid_cycles.exception.code, "invalid_network")
        legacy = device_service_module.parse_qemu_ble_execution(
            self.service.specs["sticks3"],
            {"profile": "uiflow2-sticks3-unified"},
            runtime=device_service_module.QEMU_BLE_RUNTIME,
        )
        self.assertEqual(legacy["profile"], "uiflow2-sticks3-unified")
        nesso = device_service_module.parse_qemu_ble_execution(
            self.service.specs["nesso-n1"],
            {"profile": "nesso-unified"},
            runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
        )
        self.assertEqual(nesso["profile"], "nesso-unified")
        with self.assertRaises(ServiceError) as radio_only:
            device_service_module.parse_qemu_ble_execution(
                self.service.specs["sticks3"],
                {"profile": "uiflow2-sticks3-wifi"},
                runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
            )
        self.assertEqual(
            radio_only.exception.code,
            "qemu_unified_profile_required",
        )
        with self.assertRaises(ServiceError) as unsupported_device:
            device_service_module.parse_qemu_ble_execution(
                self.service.specs["tab5"],
                {"profile": "uiflow2-sticks3-unified"},
                runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
            )
        self.assertEqual(
            unsupported_device.exception.code,
            "qemu_unified_not_supported",
        )

    def test_qemu_wifi_environment_covers_classic_and_s3_models(self):
        classic = {}
        device_service_module.apply_qemu_wifi_environment(
            classic,
            "misc.esp32_wifi",
            {
                "wifi_ssid": "legacy-test",
                "wifi_password": "",
                "wifi_auth": "open",
            },
        )
        self.assertEqual(classic["M5SW_WIFI_SSID"], "legacy-test")
        self.assertEqual(classic["M5SW_WIFI_PASSWORD"], "")
        self.assertEqual(classic["M5SW_WIFI_AUTH"], "open")
        self.assertNotIn("M5SW_S3_WIFI_TRACE", classic)

        s3 = {}
        device_service_module.apply_qemu_wifi_environment(
            s3,
            "misc.esp32s3.wifi",
            {
                "wifi_ssid": "s3-test",
                "wifi_password": "test-password",
                "wifi_auth": "wpa2-psk",
            },
        )
        self.assertEqual(s3["M5SW_WIFI_SSID"], "s3-test")
        self.assertEqual(s3["M5SW_WIFI_PASSWORD"], "test-password")
        self.assertEqual(s3["M5SW_WIFI_AUTH"], "wpa2-psk")
        self.assertEqual(s3["M5SW_S3_WIFI_TRACE"], "1")

        ignored = {}
        device_service_module.apply_qemu_wifi_environment(
            ignored,
            "misc.esp32c6.wifi",
            {"wifi_ssid": "c6-test"},
        )
        self.assertEqual(ignored, {})

    def test_qemu_wifi_supports_generic_s3_observe_profile(self):
        parsed = device_service_module.parse_qemu_wifi_execution(
            self.service.specs["atoms3r"],
            {
                "profile": "generic-observe",
                "expected_markers": ["got ip:"],
                "capture_pcap": True,
            },
        )
        self.assertEqual(parsed["profile"], "generic-observe")
        self.assertEqual(parsed["nic"], "misc.esp32s3.wifi")
        self.assertEqual(parsed["wifi_auth"], "open")
        self.assertTrue(parsed["capture_pcap"])
        self.assertEqual(parsed["expected_markers"], ["got ip:"])

        secured = device_service_module.parse_qemu_wifi_execution(
            self.service.specs["atoms3r"],
            {
                "profile": "generic-observe",
                "wifi_ssid": "myssid",
                "wifi_password": "mypassword",
                "wifi_auth": "wpa2-psk",
            },
        )
        self.assertEqual(secured["wifi_auth"], "wpa2-psk")
        self.assertEqual(secured["wifi_password"], "mypassword")

        no_fixture = device_service_module.parse_qemu_wifi_execution(
            self.service.specs["sticks3"],
            {
                "profile": "uiflow2-sticks3-wifi",
                "http_fixture": False,
            },
        )
        self.assertFalse(no_fixture["http_fixture"])
        session = object.__new__(DeviceSession)
        session.network_config = no_fixture
        self.assertFalse(session._requires_http_fixture())
        session.network_config = {
            **no_fixture,
            "http_fixture": True,
        }
        self.assertTrue(session._requires_http_fixture())

        with self.assertRaises(ServiceError) as invalid_fixture:
            device_service_module.parse_qemu_wifi_execution(
                self.service.specs["sticks3"],
                {
                    "profile": "uiflow2-sticks3-wifi",
                    "http_fixture": "no",
                },
            )
        self.assertEqual(
            invalid_fixture.exception.code,
            "invalid_network",
        )

        with self.assertRaises(ServiceError) as unsupported:
            device_service_module.parse_qemu_wifi_execution(
                self.service.specs["atoms3r"],
                {"profile": "uiflow2-sticks3-wifi"},
            )
        self.assertEqual(
            unsupported.exception.code,
            "unsupported_network_profile",
        )
        with self.assertRaises(ServiceError) as wpa3:
            device_service_module.parse_qemu_wifi_execution(
                self.service.specs["atoms3r"],
                {
                    "profile": "generic-observe",
                    "wifi_password": "mypassword",
                    "wifi_auth": "wpa3-sae",
                },
            )
        self.assertEqual(
            wpa3.exception.code,
            "unsupported_wifi_security",
        )

    def test_native_network_fixtures_require_namespace_and_pin_allowlist_ports(self):
        spec = self.service.specs["cardputer-adv"]
        parse = device_service_module.parse_qemu_wifi_execution
        self.assertFalse(parse(spec, {})["http_fixture"])
        fixture = {"port": 19192, "request_hex": "00ABFF", "response_hex": "0102"}
        for policy in (
            {},
            {"isolation": "namespace", "egress": "deny-all", "dns": "deny"},
        ):
            with self.subTest(policy=policy):
                with self.assertRaises(ServiceError) as invalid:
                    parse(spec, {"http_fixture": True, "udp_fixture": fixture, "policy": policy})
                self.assertEqual(invalid.exception.code, "invalid_network")
        with mock.patch.object(device_service_module, "require_network_capabilities") as admission:
            options = parse(spec, {
                "http_fixture": True,
                "udp_fixture": fixture,
                "policy": {"isolation": "namespace", "egress": "allowlist",
                           "dns": "controlled", "allowed_hosts": ["lab.test"]},
            })
        admission.assert_called_once()
        self.assertTrue(options["generic_http_fixture"])
        self.assertEqual(options["udp_fixture"], {**fixture, "request_hex": "00abff"})
        self.assertCountEqual(options["policy"]["allowed_endpoints"], [
            {"protocol": "tcp", "address": "10.0.2.2", "port": 18192},
            {"protocol": "udp", "address": "10.0.2.2", "port": 19192},
        ])

    @mock.patch.object(device_service_module, "require_network_capabilities")
    def test_cardputer_native_sta_stream_fixture_scope(self, admission):
        spec = self.service.specs["cardputer-adv"]
        parse = device_service_module.parse_qemu_wifi_execution
        fixture = {"request_hex": "00ABFF", "response_hex": "0102"}
        policy = {"isolation": "namespace", "egress": "allowlist", "dns": "controlled",
                  "allowed_hosts": ["lab.test", "native-sta.test", "post.native-sta.test"]}
        options = parse(spec, {"http_fixture": True, "http_post_fixture": fixture,
                               "tcp_fixture": fixture, "policy": policy})
        self.assertEqual(options["http_post_fixture"], {**fixture, "request_hex": "00abff"})
        self.assertEqual(options["tcp_fixture"], options["http_post_fixture"])
        self.assertCountEqual(options["policy"]["allowed_endpoints"], [
            {"protocol": "tcp", "address": "10.0.2.2", "port": port} for port in (18192, 18193, 19193)
        ])
        redacted = device_service_module.redacted_network_config(options)
        self.assertNotIn("request_hex", redacted["http_post_fixture"])
        self.assertNotIn("response_hex", redacted["tcp_fixture"])
        self.assertEqual(redacted["tcp_fixture"]["request_bytes"], 3)
        for unsupported in (
            {"tcp_fixture": {**fixture, "port": 19193}},
            {"tcp_fixture": {**fixture, "response_hex": "00" * 513}},
            {"tcp_fixture": {**fixture, "response_hex": "a"}},
            {"tcp_fixture": None},
            {"hostfwd": [{"host_port": 12345, "guest_port": 80}]},
            {"capture_pcap": False},
            {"policy": {}},
            {"policy": {**policy, "allowed_endpoints": [{"protocol": "tcp", "address": "10.0.2.2", "port": 8000}]}},
        ):
            with self.subTest(unsupported=unsupported), self.assertRaises(ServiceError):
                parse(spec, {"tcp_fixture": fixture, "policy": policy} | unsupported)
        with self.assertRaises(ServiceError):
            parse(self.service.specs["atoms3r"], {"http_post_fixture": fixture, "policy": policy})
        admission.assert_called_once()

    @mock.patch.object(device_service_module, "core2_radio_qemu_path")
    @mock.patch.object(device_service_module, "require_network_capabilities")
    def test_core2_http_is_explicit_and_contained(self, capabilities, radio):
        parse = device_service_module.parse_qemu_wifi_execution
        spec = self.service.specs["core2"]
        core2 = "core2-openmac"
        policy = {"isolation": "namespace", "egress": "allowlist", "dns": "controlled",
                  "allowed_hosts": ["lab.test"]}
        config = {"profile": core2, "http_fixture": True, "policy": policy}
        self.assertFalse(parse(spec, {})["http_fixture"])
        options = parse(spec, config)
        self.assertTrue(options["core2_http_fixture"])
        self.assertEqual(options["policy"]["allowed_endpoints"], [
            {"protocol": "tcp", "address": "10.0.2.2", "port": 18192},
        ])
        session = mock.Mock(network_config=options)
        self.assertTrue(device_service_module.DeviceSession._requires_http_fixture(session))
        session.network_config = {"profile": core2, "http_fixture": True}
        self.assertFalse(device_service_module.DeviceSession._requires_http_fixture(session))
        for overrides in (
            {"policy": {}},
            {"policy": {"isolation": "namespace", "egress": "deny-all", "dns": "deny"}},
            {"policy": {**policy, "allowed_endpoints": [{"protocol": "tcp", "address": "192.0.2.1", "port": 443}]}},
            {"policy": {**policy, "allowed_domains": ["lab.test"]}},
            {"hostfwd": ["unexpected"]},
            {"cname_records": {"alias.test": "lab.test"}},
            {"wifi_auth": "wpa2-psk", "wifi_password": "example-local-only"},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ServiceError) as refused:
                parse(spec, {**config, **overrides})
            self.assertEqual(refused.exception.code, "invalid_network")

    def test_qemu_wifi_binds_s3_efuse_mac_to_station_address(self):
        session_id = "a" * 32
        mac = device_service_module.qemu_station_mac(session_id)
        self.assertEqual(mac, device_service_module.qemu_station_mac(session_id))
        self.assertTrue(mac.startswith("02:"))
        self.assertEqual(len(mac.split(":")), 6)

        efuse = bytearray(64)
        device_service_module.set_s3_efuse_mac(efuse, mac)
        self.assertEqual(
            bytes(efuse[24:30]),
            bytes.fromhex(mac.replace(":", ""))[::-1],
        )
        with self.assertRaises(ValueError):
            device_service_module.set_s3_efuse_mac(bytearray(29), mac)

    def test_classic_efuse_mac_byte_order_and_crc(self):
        # Fixed vector also checked through ESP-IDF's guest APIs; unrelated
        # eFuses (including the adjacent package/security bits) stay intact.
        efuse = bytearray(b"\xa5" * 64)
        device_service_module.set_esp32_efuse_mac(efuse, "02:12:34:56:78:9a")
        self.assertEqual(efuse[4:10], bytes.fromhex("9a7856341202"))
        self.assertEqual(efuse[10], 0xD2)
        self.assertEqual(efuse[:4] + efuse[11:], b"\xa5" * 57)
        with self.assertRaises(ValueError):
            device_service_module.set_esp32_efuse_mac(bytearray(10), "02:12:34:56:78:9a")
        with self.assertRaises(ValueError):
            device_service_module.set_esp32_efuse_mac(efuse, "02:12:34")

    def test_c6_efuse_identity_and_extended_address_bytes(self):
        efuse = bytearray(b"\xa5" * 64)
        device_service_module.set_c6_efuse_mac(efuse, "02:12:34:56:78:9a")
        self.assertEqual(efuse[24:32], bytes.fromhex("9a7856341202feff"))
        self.assertEqual(efuse[:24] + efuse[32:], b"\xa5" * 56)
        for invalid in (bytearray(31), bytearray()):
            with self.assertRaises(ValueError):
                device_service_module.set_c6_efuse_mac(invalid, "02:12:34:56:78:9a")
        with self.assertRaises(ValueError):
            device_service_module.set_c6_efuse_mac(efuse, "02:12:34")

    def test_efuse_identity_only_provisions_attached_supported_drivers(self):
        for device_id in ("atom-lite", "atom-matrix", "sticks3", "core2", "nesso-n1", "nanoc6"):
            with self.subTest(device=device_id):
                spec = self.service.specs[device_id]
                fixture = bytearray(4096)
                identity = device_service_module.prepare_qemu_efuse_identity(fixture, spec, "a" * 32)
                if device_id == "nesso-n1":
                    self.assertEqual(identity, {"status": "unprovisioned", "driver": None,
                                               "reason": "efuse_drive_not_attached"})
                    self.assertFalse(any(fixture))
                else:
                    self.assertEqual(identity["status"], "provisioned")
                    self.assertEqual(identity["source"], "session-fixture")
                    self.assertEqual(identity["driver"], spec.efuse_driver)
                    self.assertEqual(identity["mac"], device_service_module.qemu_station_mac("a" * 32))
                    self.assertTrue(any(fixture))
        spec = replace(self.service.specs["atom-lite"], efuse_driver="unknown.efuse")
        identity = device_service_module.prepare_qemu_efuse_identity(bytearray(64), spec, "a" * 32)
        self.assertEqual(identity["reason"], "identity_fixture_not_supported")

    def test_efuse_identity_persists_and_old_history_stays_unknown(self):
        session = self._stopped_session(session_id="c" * 32)
        session.efuse_identity = device_service_module.prepare_qemu_efuse_identity(
            bytearray(4096), session.spec, session.id)
        session._persist_session()
        old = self._stopped_session(session_id="d" * 32)
        record = json.loads(old.session_record_path.read_text())
        record.pop("efuse_identity")
        self.service.close_all()
        old.session_record_path.write_text(json.dumps(record))
        restarted = DeviceService(state_dir=self.service.state_dir, max_sessions=2, max_per_device=1)
        try:
            self.assertEqual(restarted.get_session(session.id).snapshot()["efuse_identity"], session.efuse_identity)
            self.assertEqual(restarted.get_session(old.id).snapshot()["efuse_identity"],
                             {"status": "unknown", "reason": "not_recorded"})
        finally:
            restarted.close_all()

    def test_qemu_radio_capture_defaults_on_and_can_be_disabled(self):
        captured = device_service_module.parse_qemu_ble_execution(
            self.service.specs["sticks3"],
            {"profile": "uiflow2-sticks3-unified"},
            runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
        )
        self.assertTrue(captured["capture_pcap"])
        disabled = device_service_module.parse_qemu_ble_execution(
            self.service.specs["sticks3"],
            {
                "profile": "uiflow2-sticks3-unified",
                "capture_pcap": False,
            },
            runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
        )
        self.assertFalse(disabled["capture_pcap"])
        with self.assertRaises(ServiceError) as invalid:
            device_service_module.parse_qemu_ble_execution(
                self.service.specs["sticks3"],
                {"capture_pcap": "yes"},
                runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
            )
        self.assertEqual(invalid.exception.code, "invalid_network")

        options = device_service_module.qemu_pcap_options(
            Path("/tmp/session/network.pcap")
        )
        self.assertEqual(options[0], "-object")
        self.assertIn("filter-dump", options[1])
        self.assertIn("netdev=wifi0", options[1])
        self.assertIn("file=/tmp/session/network.pcap", options[1])

    def test_network_namespace_policy_requires_linux_and_is_recorded(self):
        request = {
            "profile": "uiflow2-sticks3-unified",
            "policy": {
                "isolation": "namespace",
                "egress": "lab-only",
                "dns": "deny",
            },
        }
        with (
            mock.patch.object(
                device_service_module,
                "namespace_capability",
                return_value={
                    "status": "UNAVAILABLE",
                    "checks": {},
                    "errors": ["requires Linux"],
                },
            ),
            self.assertRaises(ServiceError) as unavailable,
        ):
            device_service_module.parse_qemu_ble_execution(
                self.service.specs["sticks3"],
                request,
                runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
            )
        self.assertEqual(
            unavailable.exception.code,
            "network_isolation_unavailable",
        )
        with mock.patch.object(
            device_service_module,
            "namespace_capability",
            return_value={"status": "PASS", "checks": {}, "errors": []},
        ), mock.patch.object(
            device_service_module,
            "egress_capability",
            return_value={"status": "PASS", "checks": {}, "errors": []},
        ):
            parsed = device_service_module.parse_qemu_ble_execution(
                self.service.specs["sticks3"],
                request,
                runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
            )
        self.assertEqual(parsed["policy"]["isolation"], "namespace")
        self.assertEqual(parsed["policy"]["egress"], "lab-only")
        self.assertEqual(parsed["policy"]["dns"], "deny")
        self.assertTrue(parsed["capture_pcap"])
        allowlist = dict(request)
        allowlist["policy"] = {
            "isolation": "namespace",
            "egress": "allowlist",
            "dns": "controlled",
            "allowed_hosts": ["qemu.test"],
            "allowed_domains": ["fixture.test"],
        }
        with mock.patch.object(
            device_service_module,
            "namespace_capability",
            return_value={"status": "PASS", "checks": {}, "errors": []},
        ), mock.patch.object(
            device_service_module,
            "egress_capability",
            return_value={
                "status": "UNAVAILABLE",
                "checks": {},
                "errors": ["nft unavailable"],
            },
        ):
            with self.assertRaises(ServiceError) as egress_unavailable:
                device_service_module.parse_qemu_ble_execution(
                    self.service.specs["sticks3"],
                    allowlist,
                    runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
                )
        self.assertEqual(
            egress_unavailable.exception.code,
            "egress_policy_unavailable",
        )
        with mock.patch.object(
            device_service_module,
            "namespace_capability",
            return_value={"status": "PASS", "checks": {}, "errors": []},
        ), mock.patch.object(
            device_service_module,
            "egress_capability",
            return_value={"status": "PASS", "checks": {}, "errors": []},
        ):
            parsed = device_service_module.parse_qemu_ble_execution(
                self.service.specs["sticks3"],
                allowlist,
                runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
            )
        self.assertEqual(
            parsed["policy"]["allowed_hosts"],
            ["qemu.test"],
        )
        self.assertEqual(
            parsed["policy"]["allowed_domains"],
            ["fixture.test"],
        )
        self.assertEqual(
            parsed["policy"]["allowed_endpoints"],
            [
                {
                    "protocol": "tcp",
                    "address": "10.0.2.2",
                    "port": device_service_module.UNIFIED_HTTP_PORTS[
                        device_service_module.STICKS3_UNIFIED_PROFILE
                    ],
                }
            ],
        )
        self.assertTrue(parsed["policy"]["controlled_resolver"])

    def test_controlled_dns_requires_resolved_allowed_endpoint(self):
        with self.assertRaises(ServiceError) as no_endpoint:
            device_service_module.parse_network_policy(
                {
                    "isolation": "namespace",
                    "egress": "allowlist",
                    "dns": "controlled",
                    "allowed_hosts": ["allowed.lab.test"],
                }
            )
        self.assertEqual(
            no_endpoint.exception.code,
            "invalid_network_policy",
        )
        parsed = device_service_module.parse_network_policy(
            {
                "isolation": "namespace",
                "egress": "allowlist",
                "dns": "controlled",
                "allowed_hosts": ["allowed.lab.test"],
            },
            implicit_endpoints=(
                EgressEndpoint("tcp", "10.0.2.2", 18443),
            ),
        )
        self.assertEqual(
            parsed.allowed_endpoints,
            (EgressEndpoint("tcp", "10.0.2.2", 18443),),
        )

    def test_controlled_dns_cname_records_require_bounded_policy(self):
        request = {
            "profile": "uiflow2-sticks3-unified",
            "policy": {
                "isolation": "namespace",
                "egress": "allowlist",
                "dns": "controlled",
                "allowed_hosts": [
                    "api.fixture.test",
                    "origin.fixture.test",
                ],
                "allowed_domains": ["service.fixture.test"],
            },
            "cname_records": {
                "api.fixture.test": "edge.service.fixture.test",
                "edge.service.fixture.test": "origin.fixture.test",
            },
        }
        passed = {
            "status": "PASS",
            "checks": {},
            "errors": [],
        }
        with mock.patch.object(
            device_service_module,
            "namespace_capability",
            return_value=passed,
        ), mock.patch.object(
            device_service_module,
            "egress_capability",
            return_value=passed,
        ):
            parsed = device_service_module.parse_qemu_ble_execution(
                self.service.specs["sticks3"],
                request,
                runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
            )
        self.assertEqual(
            parsed["cname_records"],
            request["cname_records"],
        )
        self.assertEqual(
            parsed["policy"]["allowed_hosts"],
            ["api.fixture.test", "origin.fixture.test"],
        )

        invalid_requests = [
            {
                **request,
                "cname_records": {
                    "escape.other.test": "origin.fixture.test",
                },
            },
            {
                **request,
                "cname_records": {
                    "api.fixture.test": "outside.test",
                },
            },
            {
                "profile": "uiflow2-sticks3-unified",
                "cname_records": {
                    "api.fixture.test": "origin.fixture.test",
                },
            },
        ]
        for invalid_request in invalid_requests:
            with self.subTest(cname=invalid_request["cname_records"]):
                with self.assertRaises(ServiceError) as invalid:
                    device_service_module.parse_qemu_ble_execution(
                        self.service.specs["sticks3"],
                        invalid_request,
                        runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
                    )
                self.assertEqual(invalid.exception.code, "invalid_network")

    def test_controlled_domain_policy_requires_a_bound_slirp_endpoint(self):
        external = device_service_module.NetworkPolicy.from_mapping(
            {
                "isolation": "namespace",
                "egress": "allowlist",
                "dns": "controlled",
                "allowed_domains": ["fixture.test"],
                "allowed_endpoints": [
                    {
                        "protocol": "tcp",
                        "address": "1.1.1.1",
                        "port": 443,
                    }
                ],
            }
        )
        with self.assertRaises(ServiceError) as missing:
            device_service_module.require_allowlist_http_fixture(
                "core2-ble-advertise",
                external,
            )
        self.assertEqual(missing.exception.code, "allowlist_not_supported")
        bound = device_service_module.NetworkPolicy.from_mapping(
            {
                "isolation": "namespace",
                "egress": "allowlist",
                "dns": "controlled",
                "allowed_domains": ["fixture.test"],
                "allowed_endpoints": [
                    {
                        "protocol": "tcp",
                        "address": "10.0.2.2",
                        "port": 18443,
                    }
                ],
            }
        )
        device_service_module.require_allowlist_http_fixture(
            "core2-ble-advertise",
            bound,
        )

    def test_network_namespace_ipv6_endpoint_requires_ipv6_capability(self):
        request = {
            "profile": "uiflow2-sticks3-unified",
            "policy": {
                "isolation": "namespace",
                "egress": "allowlist",
                "dns": "deny",
                "allowed_endpoints": [
                    {
                        "protocol": "tcp",
                        "address": "2001:db8:6d35::443",
                        "port": 443,
                    }
                ],
            },
        }
        capability = mock.Mock(
            return_value={"status": "PASS", "checks": {}, "errors": []}
        )
        with (
            mock.patch.object(
                device_service_module,
                "namespace_capability",
                return_value={"status": "PASS", "checks": {}, "errors": []},
            ),
            mock.patch.object(
                device_service_module,
                "egress_capability",
                capability,
            ),
        ):
            parsed = device_service_module.parse_qemu_ble_execution(
                self.service.specs["sticks3"],
                request,
                runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
            )
        capability.assert_called_once_with(
            require_gateway=True,
            require_ipv6=True,
        )
        self.assertIn(
            {
                "protocol": "tcp",
                "address": "2001:db8:6d35::443",
                "port": 443,
            },
            parsed["policy"]["allowed_endpoints"],
        )

    def test_capture_summary_is_written_after_qemu_stops(self):
        spec = self.service.specs["sticks3"]
        firmware = Path(self.tmp.name) / "capture-firmware.bin"
        firmware.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="7" * 32,
            spec=spec,
            firmware_id="8" * 64,
            firmware_path=firmware,
            firmware_sha="8" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker=None,
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-wifi",
            network_config={
                "profile": "uiflow2-sticks3-wifi",
                "nic": "misc.esp32s3.wifi",
                "net_mode": "user",
                "capture_pcap": True,
                "expected_markers": [],
                "attempts": 1,
            },
        )
        session.network_pcap.write_bytes(
            b"\xd4\xc3\xb2\xa1"
            + struct.pack("<HHiIII", 2, 4, 0, 0, 262144, 1)
        )
        summary = session._finalize_network_capture()
        self.assertEqual(summary["status"], "PASS")
        self.assertEqual(summary["packets"], 0)
        self.assertTrue(session.network_pcap_summary.is_file())
        self.assertEqual(
            session._network_capture_evidence()["format"],
            "pcap",
        )

    def test_qemu_network_fault_uses_set_link_action(self):
        spec = self.service.specs["sticks3"]
        firmware = Path(self.tmp.name) / "fault-firmware.bin"
        firmware.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="9" * 32,
            spec=spec,
            firmware_id="a" * 64,
            firmware_path=firmware,
            firmware_sha="a" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker=None,
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-wifi",
            network_config={
                "profile": "uiflow2-sticks3-wifi",
                "nic": "misc.esp32s3.wifi",
                "net_mode": "user",
            },
        )
        with mock.patch.object(
            session,
            "_qmp_execute",
            return_value={"return": {}},
        ) as execute:
            down = session.network_fault({"action": "down"})
            up = session.network_fault({"action": "up"})
        self.assertFalse(down["network_fault"]["up"])
        self.assertTrue(up["network_fault"]["up"])
        self.assertEqual(
            execute.call_args_list,
            [
                mock.call(
                    "set_link",
                    {"name": "wifi0", "up": False},
                ),
                mock.call(
                    "set_link",
                    {"name": "wifi0", "up": True},
                ),
            ],
        )
        with self.assertRaises(ServiceError) as invalid:
            session.network_fault({"action": "cycle"})
        self.assertEqual(
            invalid.exception.code,
            "invalid_network_fault",
        )

    def test_qemu_network_fault_can_remove_and_restore_radio(self):
        spec = self.service.specs["sticks3"]
        firmware = Path(self.tmp.name) / "radio-fault-firmware.bin"
        firmware.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="a" * 32,
            spec=spec,
            firmware_id="b" * 64,
            firmware_path=firmware,
            firmware_sha="b" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker=None,
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-wifi",
            network_config={
                "profile": "uiflow2-sticks3-wifi",
                "nic": "misc.esp32s3.wifi",
                "net_mode": "user",
            },
        )
        listing = {
            "return": [
                {
                    "name": "device[0]",
                    "type": "child<misc.esp32s3.wifi>",
                },
                {
                    "name": "device[1]",
                    "type": "child<gd25q64>",
                },
            ]
        }
        properties = {
            "return": [
                {"name": "radio-enabled", "type": "bool"},
                {"name": "netdev", "type": "str"},
            ]
        }
        with (
            mock.patch.object(
                session,
                "_qmp_call",
                side_effect=[listing, properties, listing, properties],
            ) as qom_list,
            mock.patch.object(
                session,
                "_qmp_execute",
                return_value={"return": {}},
            ) as execute,
        ):
            down = session.network_fault(
                {"action": "down", "target": "radio"}
            )
            up = session.network_fault(
                {"action": "up", "target": "radio"}
            )
        self.assertEqual(
            down["network_fault"]["qom_path"],
            "/machine/unattached/device[0]",
        )
        self.assertEqual(up["network_fault"]["target"], "radio")
        self.assertEqual(qom_list.call_count, 4)
        self.assertEqual(
            execute.call_args_list,
            [
                mock.call(
                    "qom-set",
                    {
                        "path": "/machine/unattached/device[0]",
                        "property": "radio-enabled",
                        "value": False,
                    },
                ),
                mock.call(
                    "qom-set",
                    {
                        "path": "/machine/unattached/device[0]",
                        "property": "radio-enabled",
                        "value": True,
                    },
                ),
            ],
        )

    def test_network_profile_requires_supported_chip_and_elf(self):
        with self.assertRaises(ServiceError) as core2:
            device_service_module.parse_network_execution(
                self.service.specs["core2"],
                {"profile": "esp-idf-http"},
            )
        self.assertEqual(core2.exception.code, "network_not_supported")
        with self.assertRaises(ServiceError) as elf_required:
            device_service_module.parse_network_execution(
                self.service.specs["sticks3"],
                {"profile": "uiflow2-sticks3"},
            )
        self.assertEqual(elf_required.exception.code, "elf_required")
        coex = device_service_module.parse_network_execution(
            self.service.specs["nanoc6"],
            {
                "profile": "esp-idf-coex",
                "elf_artifact_id": "a" * 64,
            },
        )
        self.assertTrue(coex["ble"])
        c6 = device_service_module.parse_network_execution(
            self.service.specs["nanoc6"],
            {"profile": "esp-idf-http"},
        )
        self.assertEqual(c6["psram_size"], "0")
        wrong_password = device_service_module.parse_network_execution(
            self.service.specs["sticks3"],
            {"profile": "esp-idf-wrong-password"},
        )
        self.assertTrue(wrong_password["wifi"])
        self.assertFalse(wrong_password["ble"])
        self.assertFalse(wrong_password["tcp"])
        generic = device_service_module.parse_network_execution(
            self.service.specs["sticks3"],
            {
                "profile": "generic-observe",
                "expected_markers": ["APP_READY"],
            },
        )
        with self.assertRaises(ServiceError) as pcap_unsupported:
            device_service_module.parse_network_execution(
                self.service.specs["sticks3"],
                {
                    "profile": "generic-observe",
                    "capture_pcap": True,
                },
            )
        self.assertEqual(
            pcap_unsupported.exception.code,
            "pcap_not_supported",
        )
        self.assertEqual(generic["expected_markers"], ["APP_READY"])
        self.assertEqual(generic["net_mode"], "user,restrict=yes")
        self.assertEqual(generic["console_mode"], "auto")
        provisioning = device_service_module.parse_network_execution(
            self.service.specs["sticks3"],
            {
                "profile": "generic-observe",
                "firmware_ap_password": "captive123",
                "hostfwd": [
                    {
                        "protocol": "tcp",
                        "host_port": 18080,
                        "guest_port": 80,
                    }
                ],
            },
        )
        self.assertEqual(
            provisioning["hostfwd"],
            ["tcp:127.0.0.1:18080-:80"],
        )
        self.assertEqual(
            provisioning["firmware_ap_password"],
            "captive123",
        )
        open_ap = device_service_module.parse_network_execution(
            self.service.specs["sticks3"],
            {
                "profile": "generic-observe",
                "firmware_ap_password": "",
            },
        )
        self.assertEqual(open_ap["firmware_ap_password"], "")
        for invalid in (
            {
                "firmware_ap_password": "short",
            },
            {
                "hostfwd": [
                    {
                        "protocol": "tcp",
                        "host_port": 80,
                        "guest_port": 80,
                    }
                ],
            },
            {
                "hostfwd": [
                    {
                        "protocol": "tcp",
                        "host_port": 18080,
                        "guest_port": 80,
                    },
                    {
                        "protocol": "tcp",
                        "host_port": 18080,
                        "guest_port": 81,
                    },
                ],
            },
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ServiceError) as bad_provisioning:
                    device_service_module.parse_network_execution(
                        self.service.specs["sticks3"],
                        {
                            "profile": "generic-observe",
                            **invalid,
                        },
                    )
                self.assertEqual(
                    bad_provisioning.exception.code,
                    "invalid_network",
                )
        bootstrapped = device_service_module.parse_network_execution(
            self.service.specs["cardputer-adv"],
            {
                "profile": "generic-observe",
                "i2c_devices": ["0:0x34,fill=0,reg=0x03=0x4a"],
            },
        )
        self.assertEqual(
            bootstrapped["i2c_devices"],
            ["0:0x34,fill=0x00,reg=0x03=0x4A"],
        )
        with self.assertRaises(ServiceError) as invalid_i2c:
            device_service_module.parse_network_execution(
                self.service.specs["cardputer-adv"],
                {
                    "profile": "generic-observe",
                    "i2c_devices": ["0:0x34,width=9"],
                },
            )
        self.assertEqual(invalid_i2c.exception.code, "invalid_network")
        with self.assertRaises(ServiceError) as generic_ble_elf:
            device_service_module.parse_network_execution(
                self.service.specs["nanoc6"],
                {
                    "profile": "generic-observe",
                    "wifi": True,
                    "ble": True,
                },
            )
        self.assertEqual(generic_ble_elf.exception.code, "elf_required")
        generic_c6 = device_service_module.parse_network_execution(
            self.service.specs["nanoc6"],
            {
                "profile": "generic-observe",
                "expected_markers": ["APP_READY"],
            },
        )
        self.assertEqual(generic_c6["console_mode"], "usb-jtag")
        dns_udp = device_service_module.parse_network_execution(
            self.service.specs["sticks3"],
            {"profile": "idf-dns-udp"},
        )
        self.assertFalse(dns_udp["tcp"])
        self.assertEqual(dns_udp["net_mode"], "user")
        self.assertEqual(dns_udp["console_mode"], "uart0")
        generic_open = device_service_module.parse_network_execution(
            self.service.specs["sticks3"],
            {
                "profile": "generic-observe",
                "net_mode": "user",
            },
        )
        self.assertEqual(generic_open["net_mode"], "user")
        with self.assertRaises(ServiceError) as invalid_mode:
            device_service_module.parse_network_execution(
                self.service.specs["sticks3"],
                {
                    "profile": "generic-observe",
                    "net_mode": "tap,ifname=bridge0",
                },
            )
        self.assertEqual(invalid_mode.exception.code, "invalid_network")
        with self.assertRaises(ServiceError) as invalid_console:
            device_service_module.parse_network_execution(
                self.service.specs["sticks3"],
                {
                    "profile": "generic-observe",
                    "console_mode": "vga",
                },
            )
        self.assertEqual(invalid_console.exception.code, "invalid_network")

    def test_experimental_qemu_wifi_core2_gate_and_sticks3_lane(self):
        with self.assertRaises(ServiceError) as unavailable:
            device_service_module.parse_qemu_wifi_execution(
                self.service.specs["core2"],
                {},
            )
        self.assertEqual(
            unavailable.exception.code,
            "qemu_wifi_backend_unavailable",
        )
        fake_qemu = Path(self.tmp.name) / "qemu-core2-wifi"
        fake_qemu.write_bytes(b"fake")
        fake_qemu.chmod(0o755)
        old = os.environ.get("M5_CORE2_WIFI_QEMU")
        os.environ["M5_CORE2_WIFI_QEMU"] = str(fake_qemu)
        try:
            parsed = device_service_module.parse_qemu_wifi_execution(
                self.service.specs["core2"],
                {
                    "profile": "core2-openmac",
                    "expected_markers": ["CORE2_WIFI_RESULT: PASSED"],
                },
            )
            self.assertEqual(parsed["net_mode"], "user")
            self.assertEqual(parsed["nic"], "misc.esp32_wifi")
            sticks3 = device_service_module.parse_qemu_wifi_execution(
                self.service.specs["sticks3"],
                {
                    "profile": "uiflow2-sticks3-wifi",
                    "expected_markers": ["WEATHER_READY"],
                },
            )
            self.assertEqual(sticks3["nic"], "misc.esp32s3.wifi")
            self.assertEqual(sticks3["expected_markers"], ["WEATHER_READY"])
            atoms3r = device_service_module.parse_qemu_wifi_execution(
                self.service.specs["atoms3r"],
                {"expected_markers": ["got ip:"]},
            )
            self.assertEqual(atoms3r["profile"], "generic-observe")
            self.assertEqual(atoms3r["nic"], "misc.esp32s3.wifi")
            for device_id in ("atom-matrix", "atom-matrix-v11", "atom-lite", "stickc-plus2"):
                with self.subTest(classic_device=device_id):
                    classic = device_service_module.parse_qemu_wifi_execution(
                        self.service.specs[device_id],
                        {"profile": "generic-observe", "http_fixture": False},
                    )
                    self.assertEqual(classic["nic"], "misc.esp32_wifi")
                    self.assertEqual(classic["profile"], "generic-observe")
                    with self.assertRaises(ServiceError) as wrong_profile:
                        device_service_module.parse_qemu_wifi_execution(
                            self.service.specs[device_id], {"profile": "core2-openmac"},
                        )
                    self.assertEqual(wrong_profile.exception.code, "unsupported_network_profile")
            with self.assertRaises(ServiceError) as wrong_device:
                device_service_module.parse_qemu_wifi_execution(
                    self.service.specs["nanoc6"],
                    {},
                )
            self.assertEqual(
                wrong_device.exception.code,
                "qemu_wifi_not_supported",
            )
            with self.assertRaises(ServiceError) as restricted:
                device_service_module.parse_qemu_wifi_execution(
                    self.service.specs["core2"],
                    {"net_mode": "user,restrict=on"},
                )
            self.assertEqual(restricted.exception.code, "invalid_network")
            with self.assertRaises(ServiceError) as no_http_allowlist:
                device_service_module.parse_qemu_wifi_execution(
                    self.service.specs["core2"],
                    {
                        "policy": {
                            "isolation": "namespace",
                            "egress": "allowlist",
                            "dns": "deny",
                            "allowed_hosts": ["allowed.lab.test"],
                        }
                    },
                )
            self.assertEqual(
                no_http_allowlist.exception.code,
                "allowlist_not_supported",
            )
        finally:
            if old is None:
                os.environ.pop("M5_CORE2_WIFI_QEMU", None)
            else:
                os.environ["M5_CORE2_WIFI_QEMU"] = old

    def test_qemu_ble_profiles_and_core2_environment_gate(self):
        fake_qemu = Path(self.tmp.name) / "qemu-core2-radio"
        fake_qemu.write_bytes(b"fake")
        fake_qemu.chmod(0o755)
        fake_gdb = Path(self.tmp.name) / "xtensa-gdb"
        fake_gdb.write_bytes(b"fake")
        fake_gdb.chmod(0o755)
        old_radio = os.environ.get("M5_CORE2_RADIO_QEMU")
        old_wifi = os.environ.get("M5_CORE2_WIFI_QEMU")
        old_gdb = os.environ.get("M5_XTENSA_GDB")
        os.environ.pop("M5_CORE2_WIFI_QEMU", None)
        os.environ["M5_CORE2_RADIO_QEMU"] = str(fake_qemu)
        os.environ["M5_XTENSA_GDB"] = str(fake_gdb)
        try:
            parsed = device_service_module.parse_qemu_ble_execution(
                self.service.specs["core2"],
                {
                    "profile": "core2-ble-advertise",
                    "expected_markers": ["CORE2_BLE_RESULT: PASSED"],
                },
            )
            self.assertEqual(parsed["profile"], "core2-ble-advertise")
            with self.assertRaises(ServiceError) as no_http_allowlist:
                device_service_module.parse_qemu_ble_execution(
                    self.service.specs["core2"],
                    {
                        "profile": "core2-ble-advertise",
                        "policy": {
                            "isolation": "namespace",
                            "egress": "allowlist",
                            "dns": "deny",
                            "allowed_hosts": ["allowed.lab.test"],
                        },
                    },
                )
            self.assertEqual(
                no_http_allowlist.exception.code,
                "allowlist_not_supported",
            )
            hci_gatt = device_service_module.parse_qemu_ble_execution(
                self.service.specs["core2"],
                {"profile": "core2-hci-gatt"},
            )
            self.assertEqual(hci_gatt["profile"], "core2-hci-gatt")
            self.assertEqual(
                hci_gatt["expected_markers"],
                list(device_service_module.CORE2_HCI_GATT_MARKERS),
            )
            core2_unified = device_service_module.parse_qemu_ble_execution(
                self.service.specs["core2"],
                {"profile": "core2-unified"},
            )
            self.assertEqual(core2_unified["profile"], "core2-unified")
            self.assertEqual(
                core2_unified["expected_markers"],
                list(device_service_module.CORE2_UNIFIED_MARKERS),
            )
            elf_artifact_id = "a" * 64
            native_vhci = device_service_module.parse_qemu_ble_execution(
                self.service.specs["core2"],
                {
                    "profile": "core2-native-vhci",
                    "elf_artifact_id": elf_artifact_id,
                },
                runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
            )
            self.assertEqual(
                native_vhci["profile"],
                "core2-native-vhci",
            )
            self.assertEqual(
                native_vhci["expected_markers"],
                list(device_service_module.CORE2_UNIFIED_MARKERS),
            )
            self.assertEqual(
                native_vhci["elf_artifact_id"],
                elf_artifact_id,
            )
            native_hci = device_service_module.parse_qemu_ble_execution(
                self.service.specs["core2"],
                {
                    "profile": "core2-native-hci",
                    "elf_artifact_id": elf_artifact_id,
                },
                runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
            )
            self.assertEqual(
                native_hci["profile"],
                "core2-native-hci",
            )
            self.assertEqual(
                native_hci["expected_markers"],
                list(device_service_module.CORE2_UNIFIED_MARKERS),
            )
            self.assertEqual(
                native_hci["elf_artifact_id"],
                elf_artifact_id,
            )
            self.assertEqual(
                device_service_module.UNIFIED_HTTP_PORTS[
                    device_service_module.CORE2_UNIFIED_PROFILE
                ],
                18089,
            )
            nanoc6 = device_service_module.parse_qemu_ble_execution(
                self.service.specs["nanoc6"],
                {},
            )
            self.assertEqual(nanoc6["profile"], "nanoc6-hci-ble")
            self.assertEqual(nanoc6["nic"], "misc.esp32c6.wifi")
            self.assertEqual(
                nanoc6["expected_markers"],
                list(device_service_module.NANOC6_HCI_BLE_MARKERS),
            )
            self.assertEqual(
                nanoc6["ble_name"],
                "M5-NANOC6-HCI",
            )
            nesso = device_service_module.parse_qemu_ble_execution(
                self.service.specs["nesso-n1"],
                {},
            )
            self.assertEqual(nesso["profile"], "nesso-unified")
            self.assertEqual(nesso["nic"], "misc.esp32c6.wifi")
            self.assertEqual(
                nesso["expected_markers"],
                list(device_service_module.NESSO_UNIFIED_MARKERS),
            )
            self.assertEqual(
                nesso["ble_name"],
                "M5-NESSO-UNIFIED",
            )
            unified = device_service_module.parse_qemu_ble_execution(
                self.service.specs["sticks3"],
                {},
            )
            self.assertEqual(
                unified["profile"],
                "uiflow2-sticks3-unified",
            )
            self.assertEqual(unified["nic"], "misc.esp32s3.wifi")
            self.assertEqual(
                unified["expected_markers"],
                list(device_service_module.STICKS3_UNIFIED_MARKERS),
            )
            cores3 = device_service_module.parse_qemu_ble_execution(
                self.service.specs["cores3"],
                {},
            )
            self.assertEqual(
                cores3["profile"],
                "uiflow2-cores3-unified",
            )
            self.assertEqual(cores3["nic"], "misc.esp32s3.wifi")
            self.assertEqual(
                cores3["expected_markers"],
                list(device_service_module.CORES3_UNIFIED_MARKERS),
            )
            self.assertEqual(
                device_service_module.UNIFIED_HTTP_PORTS[
                    device_service_module.CORES3_UNIFIED_PROFILE
                ],
                18081,
            )
            cardputer = device_service_module.parse_qemu_ble_execution(
                self.service.specs["cardputer-adv"],
                {},
            )
            self.assertEqual(
                cardputer["profile"],
                "uiflow2-cardputer-adv-unified",
            )
            self.assertEqual(cardputer["nic"], "misc.esp32s3.wifi")
            self.assertEqual(
                cardputer["expected_markers"],
                list(device_service_module.CARDPUTER_ADV_UNIFIED_MARKERS),
            )
            self.assertEqual(
                device_service_module.UNIFIED_HTTP_PORTS[
                    device_service_module.CARDPUTER_ADV_UNIFIED_PROFILE
                ],
                18082,
            )
            stopwatch = device_service_module.parse_qemu_ble_execution(
                self.service.specs["stopwatch"],
                {},
            )
            self.assertEqual(
                stopwatch["profile"],
                "uiflow2-stopwatch-unified",
            )
            self.assertEqual(stopwatch["nic"], "misc.esp32s3.wifi")
            self.assertEqual(
                stopwatch["expected_markers"],
                list(device_service_module.STOPWATCH_UNIFIED_MARKERS),
            )
            self.assertEqual(
                device_service_module.UNIFIED_HTTP_PORTS[
                    device_service_module.STOPWATCH_UNIFIED_PROFILE
                ],
                18083,
            )
            atoms3r = device_service_module.parse_qemu_ble_execution(
                self.service.specs["atoms3r"],
                {},
            )
            self.assertEqual(
                atoms3r["profile"],
                "uiflow2-atoms3r-unified",
            )
            self.assertEqual(atoms3r["nic"], "misc.esp32s3.wifi")
            self.assertEqual(
                atoms3r["expected_markers"],
                list(device_service_module.ATOMS3R_UNIFIED_MARKERS),
            )
            self.assertEqual(
                device_service_module.UNIFIED_HTTP_PORTS[
                    device_service_module.ATOMS3R_UNIFIED_PROFILE
                ],
                18084,
            )
            papercolor = device_service_module.parse_qemu_ble_execution(
                self.service.specs["papercolor"],
                {},
            )
            self.assertEqual(
                papercolor["profile"],
                "uiflow2-papercolor-unified",
            )
            self.assertEqual(papercolor["nic"], "misc.esp32s3.wifi")
            self.assertEqual(
                papercolor["expected_markers"],
                list(device_service_module.PAPERCOLOR_UNIFIED_MARKERS),
            )
            self.assertEqual(
                device_service_module.UNIFIED_HTTP_PORTS[
                    device_service_module.PAPERCOLOR_UNIFIED_PROFILE
                ],
                18085,
            )
            papermono = device_service_module.parse_qemu_ble_execution(
                self.service.specs["papermono"],
                {},
            )
            self.assertEqual(
                papermono["profile"],
                "uiflow2-papermono-unified",
            )
            self.assertEqual(papermono["nic"], "misc.esp32s3.wifi")
            self.assertEqual(
                papermono["expected_markers"],
                list(device_service_module.PAPERMONO_UNIFIED_MARKERS),
            )
            self.assertEqual(
                device_service_module.UNIFIED_HTTP_PORTS[
                    device_service_module.PAPERMONO_UNIFIED_PROFILE
                ],
                18086,
            )
            stackchan = device_service_module.parse_qemu_ble_execution(
                self.service.specs["stackchan"],
                {},
            )
            self.assertEqual(
                stackchan["profile"],
                "uiflow2-stackchan-unified",
            )
            self.assertEqual(stackchan["nic"], "misc.esp32s3.wifi")
            self.assertEqual(
                stackchan["expected_markers"],
                list(device_service_module.STACKCHAN_UNIFIED_MARKERS),
            )
            self.assertEqual(
                device_service_module.UNIFIED_HTTP_PORTS[
                    device_service_module.STACKCHAN_UNIFIED_PROFILE
                ],
                18087,
            )
            stamplc = device_service_module.parse_qemu_ble_execution(
                self.service.specs["stamplc"],
                {},
            )
            self.assertEqual(
                stamplc["profile"],
                "uiflow2-stamplc-unified",
            )
            self.assertEqual(stamplc["nic"], "misc.esp32s3.wifi")
            self.assertEqual(
                stamplc["expected_markers"],
                list(device_service_module.STAMPLC_UNIFIED_MARKERS),
            )
            self.assertEqual(
                device_service_module.UNIFIED_HTTP_PORTS[
                    device_service_module.STAMPLC_UNIFIED_PROFILE
                ],
                18088,
            )
            with self.assertRaises(ServiceError) as wrong_device:
                device_service_module.parse_qemu_ble_execution(
                    self.service.specs["tab5"],
                    {},
                )
            self.assertEqual(
                wrong_device.exception.code,
                "qemu_ble_not_supported",
            )
            with self.assertRaises(ServiceError) as wrong_profile:
                device_service_module.parse_qemu_ble_execution(
                    self.service.specs["core2"],
                    {"profile": "core2-openmac"},
                )
            self.assertEqual(
                wrong_profile.exception.code,
                "unsupported_network_profile",
            )
            with self.assertRaises(ServiceError) as missing_elf:
                device_service_module.parse_qemu_ble_execution(
                    self.service.specs["core2"],
                    {"profile": "core2-native-vhci"},
                    runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
                )
            self.assertEqual(missing_elf.exception.code, "elf_required")
            with self.assertRaises(ServiceError) as native_hci_missing_elf:
                device_service_module.parse_qemu_ble_execution(
                    self.service.specs["core2"],
                    {"profile": "core2-native-hci"},
                    runtime=device_service_module.QEMU_UNIFIED_RUNTIME,
                )
            self.assertEqual(
                native_hci_missing_elf.exception.code,
                "elf_required",
            )
        finally:
            if old_radio is None:
                os.environ.pop("M5_CORE2_RADIO_QEMU", None)
            else:
                os.environ["M5_CORE2_RADIO_QEMU"] = old_radio
            if old_wifi is None:
                os.environ.pop("M5_CORE2_WIFI_QEMU", None)
            else:
                os.environ["M5_CORE2_WIFI_QEMU"] = old_wifi
            if old_gdb is None:
                os.environ.pop("M5_XTENSA_GDB", None)
            else:
                os.environ["M5_XTENSA_GDB"] = old_gdb

    def test_network_session_runs_isolated_lane_and_retains_evidence(self):
        fake_lane = Path(self.tmp.name) / "fake-network-lane.py"
        fake_lane.write_text(
            NETWORK_LIFECYCLE_FIXTURE + "#!/usr/bin/env python3\n"
            "import argparse,json,pathlib,sys\n"
            "p=argparse.ArgumentParser()\n"
            "p.add_argument('--out-dir',type=pathlib.Path,required=True)\n"
            "a,_=p.parse_known_args()\n"
            "a.out_dir.mkdir(parents=True,exist_ok=True)\n"
            "(a.out_dir/'argv.json').write_text(json.dumps(sys.argv[1:]))\n"
            "(a.out_dir/'serial.log').write_text('LANE_DONE\\n')\n"
            "e={'status':'PASS','checks':{'wifi_dhcp':True}}\n"
            "(a.out_dir/'evidence.json').write_text(json.dumps(e))\n"
            '_write_lifecycle(a.out_dir)\n'
            "print(json.dumps(e))\n"
        )
        fake_lane.chmod(0o755)
        fake_emulator = Path(self.tmp.name) / "esp-emu"
        fake_emulator.write_bytes(b"fake")
        old_lane = device_service_module.NETWORK_LANE
        device_service_module.NETWORK_LANE = fake_lane
        old_emulator = os.environ.get("M5_NETWORK_EMULATOR")
        os.environ["M5_NETWORK_EMULATOR"] = str(fake_emulator)
        try:
            artifact = self.service.upload_artifact(b"\xe9" + b"X" * 1023)
            firmware = self.service.create_firmware(
                {
                    "device_id": "sticks3",
                    "kind": "merged",
                    "artifact_id": artifact["artifact_id"],
                }
            )
            created = self.service.create_session(
                {
                    "device_id": "sticks3",
                    "firmware_id": firmware["firmware_id"],
                    "runtime": "network",
                    "network": {
                        "profile": "esp-idf-http",
                        "timeout_seconds": 10,
                    },
                }
            )
            session = self.service.get_session(created["session_id"])
            sid = session.id
            deadline = time.time() + 5
            while time.time() < deadline and session.state in {
                "provisioning",
                "flashing",
                "booting",
                "running",
            }:
                time.sleep(0.02)
            snapshot = session.snapshot()
            self.assertEqual(snapshot["runtime"], "network")
            self.assertEqual(snapshot["state"], "stopped")
            self.assertEqual(snapshot["network"]["status"], "PASS")
            self.assertEqual(
                session.network_evidence()["checks"]["wifi_dhcp"],
                True,
            )
            argv = json.loads((session.network_dir / "argv.json").read_text())
            net_mode_index = argv.index("--net-mode")
            self.assertEqual(argv[net_mode_index + 1], "user")
            console_mode_index = argv.index("--console-mode")
            self.assertEqual(argv[console_mode_index + 1], "uart0")
            bundle = session.evidence_bundle(
                {"manifest", "network", "serial", "logs"}
            )
            with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
                self.assertIn("network/evidence.json", archive.namelist())
                self.assertIn("network-runner.stdout", archive.namelist())
            self.service.close_all()
            restored_service = DeviceService(
                state_dir=Path(self.tmp.name),
                max_sessions=1,
                max_per_device=1,
            )
            try:
                restored = restored_service.get_session(sid).snapshot()
                self.assertEqual(restored["runtime"], "network")
                self.assertEqual(restored["network"]["status"], "PASS")
            finally:
                restored_service.close_all()
        finally:
            device_service_module.NETWORK_LANE = old_lane
            if old_emulator is None:
                os.environ.pop("M5_NETWORK_EMULATOR", None)
            else:
                os.environ["M5_NETWORK_EMULATOR"] = old_emulator

    def test_generic_network_session_passes_restricted_backend(self):
        fake_lane = Path(self.tmp.name) / "fake-network-lane.py"
        fake_lane.write_text(
            NETWORK_LIFECYCLE_FIXTURE + "#!/usr/bin/env python3\n"
            "import argparse,json,pathlib,sys\n"
            "p=argparse.ArgumentParser()\n"
            "p.add_argument('--out-dir',type=pathlib.Path,required=True)\n"
            "a,_=p.parse_known_args()\n"
            "a.out_dir.mkdir(parents=True,exist_ok=True)\n"
            "(a.out_dir/'argv.json').write_text(json.dumps(sys.argv[1:]))\n"
            "e={'status':'PARTIAL','checks':{}}\n"
            "(a.out_dir/'evidence.json').write_text(json.dumps(e))\n"
            '_write_lifecycle(a.out_dir)\n'
            "print(json.dumps(e))\n"
        )
        fake_lane.chmod(0o755)
        fake_emulator = Path(self.tmp.name) / "esp-emu"
        fake_emulator.write_bytes(b"fake")
        old_lane = device_service_module.NETWORK_LANE
        device_service_module.NETWORK_LANE = fake_lane
        old_emulator = os.environ.get("M5_NETWORK_EMULATOR")
        os.environ["M5_NETWORK_EMULATOR"] = str(fake_emulator)
        try:
            artifact = self.service.upload_artifact(b"\xe9" + b"X" * 1023)
            firmware = self.service.create_firmware(
                {
                    "device_id": "sticks3",
                    "kind": "merged",
                    "artifact_id": artifact["artifact_id"],
                }
            )
            created = self.service.create_session(
                {
                    "device_id": "sticks3",
                    "firmware_id": firmware["firmware_id"],
                    "runtime": "network",
                    "network": {
                        "profile": "generic-observe",
                        "timeout_seconds": 10,
                        "expected_markers": ["APP_READY"],
                        "firmware_ap_password": "captive123",
                        "hostfwd": [
                            {
                                "protocol": "tcp",
                                "host_port": 18080,
                                "guest_port": 80,
                            }
                        ],
                        "i2c_devices": [
                            "0:0x34,fill=0,reg=0x03=0x4a"
                        ],
                    },
                }
            )
            session = self.service.get_session(created["session_id"])
            deadline = time.time() + 5
            while (
                time.time() < deadline
                and session.state in {
                    "provisioning",
                    "flashing",
                    "booting",
                    "running",
                    "stopping",
                }
            ):
                time.sleep(0.02)
            self.assertEqual(session.snapshot()["state"], "stopped")
            argv = json.loads((session.network_dir / "argv.json").read_text())
            net_mode_index = argv.index("--net-mode")
            self.assertEqual(
                argv[net_mode_index + 1],
                "user,restrict=yes",
            )
            console_mode_index = argv.index("--console-mode")
            self.assertEqual(argv[console_mode_index + 1], "auto")
            i2c_index = argv.index("--i2c-dev")
            self.assertEqual(
                argv[i2c_index + 1],
                "0:0x34,fill=0x00,reg=0x03=0x4A",
            )
            firmware_ap_index = argv.index("--firmware-ap-password")
            self.assertEqual(
                argv[firmware_ap_index + 1],
                "captive123",
            )
            hostfwd_index = argv.index("--hostfwd")
            self.assertEqual(
                argv[hostfwd_index + 1],
                "tcp:127.0.0.1:18080-:80",
            )
            persisted = json.loads(
                (session.dir / "session.json").read_text()
            )
            self.assertEqual(
                persisted["network"]["wifi_password"],
                "<redacted>",
            )
            self.assertEqual(
                persisted["network"]["firmware_ap_password"],
                "<redacted>",
            )
            self.assertNotIn(
                "mypassword",
                (session.dir / "session.json").read_text(),
            )
            self.assertNotIn(
                "captive123",
                (session.dir / "session.json").read_text(),
            )
        finally:
            device_service_module.NETWORK_LANE = old_lane
            if old_emulator is None:
                os.environ.pop("M5_NETWORK_EMULATOR", None)
            else:
                os.environ["M5_NETWORK_EMULATOR"] = old_emulator

    def test_network_session_stop_collects_runner_evidence(self):
        fake_lane = Path(self.tmp.name) / "graceful-network-lane.py"
        fake_lane.write_text(
            NETWORK_LIFECYCLE_FIXTURE + "#!/usr/bin/env python3\n"
            "import argparse,json,pathlib,signal,sys,time\n"
            "p=argparse.ArgumentParser()\n"
            "p.add_argument('--out-dir',type=pathlib.Path,required=True)\n"
            "a,_=p.parse_known_args()\n"
            "a.out_dir.mkdir(parents=True,exist_ok=True)\n"
            "def stop(_signum,_frame):\n"
            "    e={'status':'PARTIAL','checks':{},'stop_requested':True}\n"
            "    (a.out_dir/'evidence.json').write_text(json.dumps(e))\n"
            '    _write_lifecycle(a.out_dir)\n'
            "    sys.exit(0)\n"
            "signal.signal(signal.SIGTERM,stop)\n"
            "while True: time.sleep(0.1)\n"
        )
        fake_lane.chmod(0o755)
        fake_emulator = Path(self.tmp.name) / "esp-emu"
        fake_emulator.write_bytes(b"fake")
        old_lane = device_service_module.NETWORK_LANE
        device_service_module.NETWORK_LANE = fake_lane
        old_emulator = os.environ.get("M5_NETWORK_EMULATOR")
        os.environ["M5_NETWORK_EMULATOR"] = str(fake_emulator)
        try:
            artifact = self.service.upload_artifact(b"\xe9" + b"X" * 1023)
            firmware = self.service.create_firmware(
                {
                    "device_id": "sticks3",
                    "kind": "merged",
                    "artifact_id": artifact["artifact_id"],
                }
            )
            created = self.service.create_session(
                {
                    "device_id": "sticks3",
                    "firmware_id": firmware["firmware_id"],
                    "runtime": "network",
                    "network": {
                        "profile": "generic-observe",
                        "timeout_seconds": 60,
                    },
                }
            )
            session = self.service.get_session(created["session_id"])
            deadline = time.time() + 5
            while time.time() < deadline:
                if session.state == "running":
                    break
                time.sleep(0.02)
            self.assertEqual(session.state, "running")
            time.sleep(0.1)
            stopped = session.stop(purge=False)
            self.assertEqual(stopped["state"], "stopped")
            self.assertEqual(stopped["network"]["status"], "PARTIAL")
            evidence = json.loads(
                (session.network_dir / "evidence.json").read_text()
            )
            self.assertTrue(evidence["stop_requested"])
        finally:
            device_service_module.NETWORK_LANE = old_lane
            if old_emulator is None:
                os.environ.pop("M5_NETWORK_EMULATOR", None)
            else:
                os.environ["M5_NETWORK_EMULATOR"] = old_emulator

    def test_network_wait_does_not_return_on_running_state(self):
        class FakeSession:
            def __init__(self):
                self.calls = 0

            def snapshot(self):
                self.calls += 1
                if self.calls < 3:
                    return {"state": "running", "network": {"status": "RUNNING"}}
                return {"state": "stopped", "network": {"status": "PASS"}}

        session = FakeSession()
        result = _wait_for_session(
            session,
            {"wait_for_completion": True, "timeout_seconds": 1},
        )
        self.assertEqual(result["state"], "stopped")
        self.assertGreaterEqual(session.calls, 3)

    def test_qemu_wifi_network_evidence_and_bundle(self):
        spec = self.service.specs["core2"]
        firmware_path = Path(self.tmp.name) / "core2-firmware.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="b" * 32,
            spec=spec,
            firmware_id="c" * 64,
            firmware_path=firmware_path,
            firmware_sha="c" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="CORE2_WIFI_RESULT: PASSED",
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-wifi",
            network_config={
                "profile": "core2-openmac",
                "net_mode": "user",
                "nic": "misc.esp32_wifi",
                "expected_markers": [
                    "CORE2_WIFI_SCAN_OK 3",
                    "CORE2_WIFI_RESULT: PASSED",
                ],
                "attempts": 5,
            },
        )
        session.state = "running"
        session.serial0.write_text(
            "CORE2_WIFI_SCAN_OK 3\n"
            "CORE2_WIFI_RESULT: PASSED\n"
        )
        evidence = session.network_evidence()
        self.assertEqual(evidence["status"], "PASS")
        self.assertTrue(all(evidence["checks"].values()))
        self.assertTrue(session.snapshot()["display_available"])
        bundle = session.evidence_bundle({"manifest", "serial", "network"})
        with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
            self.assertIn("network/evidence.json", archive.namelist())
            self.assertIn("serial.log", archive.namelist())
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_controlled_cname_network_evidence_and_archive(self):
        spec = self.service.specs["sticks3"]
        firmware_path = Path(self.tmp.name) / "sticks3-cname.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="f" * 32,
            spec=spec,
            firmware_id="e" * 64,
            firmware_path=firmware_path,
            firmware_sha="e" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="CNAME_GUEST_RESULT PASS",
            ready_timeout=30,
            ready_conditions=None,
            runtime="qemu-wifi",
            network_config={
                "profile": "uiflow2-sticks3-wifi",
                "net_mode": "user",
                "nic": "misc.esp32s3.wifi",
                "capture_pcap": False,
                "expected_markers": [
                    "CNAME_HTTP PASS",
                    "CNAME_GUEST_RESULT PASS",
                ],
                "attempts": 1,
                "policy": {
                    "isolation": "namespace",
                    "egress": "allowlist",
                    "dns": "controlled",
                    "allowed_hosts": [
                        "alias.cname.test",
                        "origin.cname.test",
                    ],
                },
                "cname_records": {
                    "alias.cname.test": "origin.cname.test",
                },
            },
        )
        session.state = "running"
        session.serial0.write_text(
            "CNAME_WIFI_READY\n"
            "CNAME_RESOLVED 10.0.2.2\n"
            "CNAME_HTTP PASS\n"
            "CNAME_GUEST_RESULT PASS\n"
        )
        session.dns_fixture_log.write_text(
            json.dumps(
                [
                    {
                        "name": "alias.cname.test",
                        "qtype": "1",
                        "decision": "allow",
                        "status": "A",
                        "rule": "exact:origin.cname.test",
                        "cname_chain": [
                            {
                                "owner": "alias.cname.test",
                                "target": "origin.cname.test",
                            }
                        ],
                        "cname_terminal": "origin.cname.test",
                    }
                ]
            )
            + "\n"
        )
        session.http_fixture_log.write_text(
            json.dumps(
                [
                    {
                        "path": "/cname",
                        "host": "alias.cname.test",
                        "decision": "allow",
                        "status": "200",
                    }
                ]
            )
            + "\n"
        )
        session.network_isolation_path.write_text(
            json.dumps(
                {
                    "private_network_namespace": True,
                    "controlled_dns": True,
                    "dns_cname_records": {
                        "alias.cname.test": "origin.cname.test",
                    },
                    "cleanup_completed": True,
                    "qemu_process_reaped": True,
                    "dns_closed": True,
                    "http_closed": True,
                }
            )
            + "\n"
        )
        sandbox_process = mock.Mock()
        sandbox_process.poll.return_value = None
        sandbox_process.wait.return_value = 0
        session._proc = sandbox_process
        session._terminate_process()
        sandbox_process.wait.assert_called_once_with(timeout=20)
        session._proc = None
        evidence = session.network_evidence()
        self.assertEqual(evidence["status"], "PASS")
        self.assertTrue(evidence["checks"]["dns:cname_chain"])
        self.assertTrue(evidence["checks"]["http:controlled_request"])
        self.assertEqual(evidence["isolation"]["status"], "PASS")
        self.assertEqual(len(evidence["dns_requests"]), 1)
        self.assertEqual(len(evidence["http_fixture_requests"]), 1)
        bundle = session.evidence_bundle({"manifest", "serial", "network"})
        with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
            for name in (
                "network/evidence.json",
                "network/dns-requests.json",
                "network/http-fixture.json",
                "network/isolation.json",
            ):
                self.assertIn(name, archive.namelist())
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_qemu_ble_network_evidence_scope(self):
        spec = self.service.specs["core2"]
        firmware_path = Path(self.tmp.name) / "core2-ble.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="d" * 32,
            spec=spec,
            firmware_id="e" * 64,
            firmware_path=firmware_path,
            firmware_sha="e" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="CORE2_BLE_RESULT: PASSED",
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-ble",
            network_config={
                "profile": "core2-ble-advertise",
                "expected_markers": [
                    "CORE2_BLE_ACTIVE True",
                    "CORE2_BLE_RESULT: PASSED",
                ],
                "attempts": 5,
            },
        )
        session.state = "running"
        session.serial0.write_text(
            "CORE2_BLE_ACTIVE True\n"
            "CORE2_BLE_RESULT: PASSED\n"
        )
        evidence = session.network_evidence()
        self.assertEqual(evidence["kind"], "m5stack-qemu-ble-proof")
        self.assertEqual(evidence["status"], "PASS")
        self.assertIn("WiFi", evidence["not_claimed"])
        self.assertIn("external BLE peer/GATT", evidence["not_claimed"])
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_qemu_ble_hci_gatt_evidence_and_bundle(self):
        spec = self.service.specs["core2"]
        firmware_path = Path(self.tmp.name) / "core2-hci-gatt.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="1" * 32,
            spec=spec,
            firmware_id="2" * 64,
            firmware_path=firmware_path,
            firmware_sha="2" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="CORE2_HCI_BLE_ACK_SENT",
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-ble",
            network_config={
                "profile": "core2-hci-gatt",
                "expected_markers": list(
                    device_service_module.CORE2_HCI_GATT_MARKERS
                ),
                "attempts": 5,
            },
        )
        session.state = "running"
        session.serial0.write_text(
            "CORE2_HCI_BLE_READY\n"
            "CORE2_HCI_BLE_RX b'M5_CORE2_HCI'\n"
            "CORE2_HCI_BLE_ACK_SENT\n"
        )
        session.hci_probe_log.write_text(
            "BLE_PROBE_READY\n"
            "BLE_BUMBLE_FOUND\n"
            "BLE_BUMBLE_CONNECTED\n"
            "BLE_BUMBLE_GATT_DISCOVERED\n"
            "BLE_BUMBLE_SUBSCRIBED\n"
            "BLE_BUMBLE_WRITE M5_CORE2_HCI\n"
            "BLE_BUMBLE_NOTIFICATION_OK ACK:M5_CORE2_HCI\n"
            "BLE_BUMBLE_PASS\n"
        )
        evidence = session.network_evidence()
        self.assertEqual(
            evidence["kind"],
            "m5stack-qemu-ble-hci-gatt-proof",
        )
        self.assertEqual(evidence["status"], "PASS")
        self.assertTrue(all(evidence["checks"].values()))
        self.assertIn(
            "native ESP32 Bluetooth radio/controller model",
            evidence["not_claimed"],
        )
        bundle = session.evidence_bundle({"manifest", "serial", "logs", "network"})
        with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
            self.assertIn("network/evidence.json", archive.namelist())
            self.assertIn("ble-probe.log", archive.namelist())
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_hci_probe_wait_allows_multi_cycle_completion_after_30_seconds(
        self,
    ):
        spec = self.service.specs["core2"]
        firmware_path = Path(self.tmp.name) / "core2-reconnect-timeout.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="9" * 32,
            spec=spec,
            firmware_id="8" * 64,
            firmware_path=firmware_path,
            firmware_sha="8" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="UNIFIED_CORE2_READY",
            ready_timeout=120,
            ready_conditions=None,
            runtime="qemu-unified",
            network_config={
                "profile": "core2-native-hci",
                "expected_markers": [],
                "attempts": 1,
                "ble_reconnect_cycles": 10,
            },
        )
        session.hci_probe_log.write_text("BLE_PROBE_READY\n")
        session._hci_probe = mock.Mock()
        session._hci_probe.poll.return_value = None
        clock = {"now": 0.0}

        def sleep_and_complete(_: float) -> None:
            clock["now"] += 5.0
            if clock["now"] >= 45.0:
                session.hci_probe_log.write_text(
                    "BLE_PROBE_READY\n"
                    "BLE_BUMBLE_CYCLE_PASS 10\n"
                    "BLE_BUMBLE_PASS cycles=10\n"
                )

        with (
            mock.patch.object(
                device_service_module.time,
                "time",
                side_effect=lambda: clock["now"],
            ),
            mock.patch.object(
                session._stop_event,
                "wait",
                side_effect=sleep_and_complete,
            ),
        ):
            session._wait_hci_probe_result(120)

        self.assertGreaterEqual(clock["now"], 45.0)
        session._hci_probe = None
        session.state = "stopped"

    def test_hci_probe_dependency_directory_matches_selected_python_runtime(self):
        session = object.__new__(DeviceSession)
        session.spec = self.service.specs["cores3"]
        session.network_config = {"profile": device_service_module.CORES3_UNIFIED_PROFILE}
        session.ready_timeout = 60
        for selected in (None, "", "/tmp/api sweep/python312-deps"):
            with self.subTest(selected=selected), mock.patch.dict(os.environ, {"PYTHONPATH": "/tmp/inherited-deps"}):
                if selected is None:
                    os.environ.pop("M5_PYTHON_DEPS", None)
                else:
                    os.environ["M5_PYTHON_DEPS"] = selected
                command, environment = session._hci_probe_command()
                expected = selected or str(ROOT / ".work/py")
                self.assertEqual(environment["PYTHONPATH"], expected + os.pathsep + "/tmp/inherited-deps")
                self.assertEqual(command[:2], [sys.executable, str(device_service_module.BLE_PROBE)])
                self.assertEqual(command[command.index("--name-prefix") + 1], "M5-CORES3-UNIFIED")

    def test_hci_probe_post_pass_continuity_trigger_is_explicit(self):
        spec = self.service.specs["sticks3"]
        firmware_path = Path(self.tmp.name) / "sticks3-continuity.bin"
        firmware_path.write_bytes(b"\xff" * spec.flash_size)
        session = DeviceSession(
            self.service,
            session_id="c" * 32,
            spec=spec,
            firmware_id="d" * 64,
            firmware_path=firmware_path,
            firmware_sha="d" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="UNIFIED_STICKS3_READY",
            ready_timeout=123,
            ready_conditions=None,
            runtime="qemu-unified",
            network_config={
                "profile": device_service_module.STICKS3_UNIFIED_PROFILE,
                "attempts": 1,
                "ble_post_pass_continuity": True,
            },
            persist=False,
        )
        command, _ = session._hci_probe_command()
        self.assertEqual(command[command.index("--role") + 1], "central")
        self.assertIn("--post-pass-trigger", command)
        gatt_timeout_index = command.index("--gatt-request-timeout") + 1
        self.assertEqual(command[gatt_timeout_index], "45")
        notification_timeout_index = (
            command.index("--notification-timeout") + 1
        )
        self.assertEqual(command[notification_timeout_index], "45")
        write_delay_index = command.index("--write-delay") + 1
        self.assertEqual(
            command[write_delay_index],
            str(
                int(
                    device_service_module
                    .BLE_UNIFIED_WRITE_DELAY_SECONDS
                )
            ),
        )
        scan_timeout_index = command.index("--timeout") + 1
        self.assertEqual(command[scan_timeout_index], "113")
        trigger_index = command.index("--post-pass-trigger") + 1
        self.assertEqual(
            command[trigger_index],
            str(session.dir / "ble-continuity.trigger"),
        )
        timeout_index = command.index("--post-pass-trigger-timeout") + 1
        self.assertEqual(command[timeout_index], "123")

    def test_sticks3_unified_qemu_evidence_and_bundle(self):
        spec = self.service.specs["sticks3"]
        firmware_path = Path(self.tmp.name) / "sticks3-unified.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="3" * 32,
            spec=spec,
            firmware_id="4" * 64,
            firmware_path=firmware_path,
            firmware_sha="4" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="UNIFIED_STICKS3_READY",
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-unified",
            network_config={
                "profile": "uiflow2-sticks3-unified",
                "nic": "misc.esp32s3.wifi",
                "expected_markers": list(
                    device_service_module.STICKS3_UNIFIED_MARKERS
                ),
                "attempts": 5,
            },
        )
        session.state = "running"
        session.serial0.write_text(
            "UNIFIED_STICKS3_WIFI_CONNECTED 10.0.2.15\n"
            "UNIFIED_STICKS3_HTTP_PASS\n"
            "UNIFIED_STICKS3_BLE_RX b'M5_STICKS3_UNIFIED'\n"
            "UNIFIED_STICKS3_BLE_ACK_SENT\n"
            "UNIFIED_STICKS3_READY\n"
        )
        session.hci_probe_log.write_text(
            "BLE_PROBE_READY\n"
            "BLE_BUMBLE_FOUND name='M5-STICKS3-UNIFIED'\n"
            "BLE_BUMBLE_CONNECTED\n"
            "BLE_BUMBLE_GATT_DISCOVERED\n"
            "BLE_BUMBLE_SUBSCRIBED\n"
            "BLE_BUMBLE_WRITE M5_STICKS3_UNIFIED\n"
            "BLE_BUMBLE_NOTIFICATION_OK ACK:M5_STICKS3_UNIFIED\n"
            "BLE_BUMBLE_PASS\n"
        )
        session.http_fixture_log.write_text(
            json.dumps([{"path": "/unified", "host": "qemu.test"}])
        )
        evidence = session.network_evidence()
        self.assertEqual(
            evidence["kind"],
            "m5stack-sticks3-unified-qemu-proof",
        )
        self.assertEqual(evidence["status"], "PASS")
        self.assertTrue(all(evidence["checks"].values()))
        self.assertEqual(
            evidence["runtime"]["guest_process_count"],
            1,
        )
        bundle = session.evidence_bundle(
            {"manifest", "serial", "logs", "network"}
        )
        with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
            self.assertIn("network/evidence.json", archive.namelist())
            self.assertIn("ble-probe.log", archive.namelist())
            self.assertIn("http-fixture.json", archive.namelist())
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_cores3_unified_qemu_evidence(self):
        spec = self.service.specs["cores3"]
        firmware_path = Path(self.tmp.name) / "cores3-unified.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="5" * 32,
            spec=spec,
            firmware_id="6" * 64,
            firmware_path=firmware_path,
            firmware_sha="6" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="UNIFIED_CORES3_READY",
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-ble",
            network_config={
                "profile": "uiflow2-cores3-unified",
                "nic": "misc.esp32s3.wifi",
                "expected_markers": list(
                    device_service_module.CORES3_UNIFIED_MARKERS
                ),
                "attempts": 5,
            },
        )
        session.state = "running"
        session.serial0.write_text(
            "UNIFIED_CORES3_WIFI_CONNECTED 10.0.2.15\n"
            "UNIFIED_CORES3_HTTP_PASS\n"
            "UNIFIED_CORES3_BLE_RX b'M5_CORES3_UNIFIED'\n"
            "UNIFIED_CORES3_BLE_ACK_SENT\n"
            "UNIFIED_CORES3_READY\n"
        )
        session.hci_probe_log.write_text(
            "BLE_PROBE_READY\n"
            "BLE_BUMBLE_FOUND name='M5-CORES3-UNIFIED'\n"
            "BLE_BUMBLE_CONNECTED\n"
            "BLE_BUMBLE_GATT_DISCOVERED\n"
            "BLE_BUMBLE_SUBSCRIBED\n"
            "BLE_BUMBLE_WRITE M5_CORES3_UNIFIED\n"
            "BLE_BUMBLE_NOTIFICATION_OK ACK:M5_CORES3_UNIFIED\n"
            "BLE_BUMBLE_PASS\n"
        )
        session.http_fixture_log.write_text(
            json.dumps([{"path": "/unified", "host": "qemu.test"}])
        )
        evidence = session.network_evidence()
        self.assertEqual(
            evidence["kind"],
            "m5stack-cores3-unified-qemu-proof",
        )
        self.assertEqual(evidence["status"], "PASS")
        self.assertTrue(all(evidence["checks"].values()))
        self.assertEqual(
            evidence["gatt"]["payload"],
            "M5_CORES3_UNIFIED",
        )
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_stop_failed_session_releases_unified_fixture(self):
        spec = self.service.specs["cores3"]
        firmware_path = Path(self.tmp.name) / "failed-cores3.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="7" * 32,
            spec=spec,
            firmware_id="8" * 64,
            firmware_path=firmware_path,
            firmware_sha="8" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="UNIFIED_CORES3_READY",
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-ble",
            network_config={"profile": "uiflow2-cores3-unified"},
        )

        class FakeFixture:
            closed = False

            def close(self):
                self.closed = True

        fixture = FakeFixture()
        session.state = "failed"
        session._http_fixture = fixture
        result = session.stop(purge=False)
        self.assertEqual(result["state"], "failed")
        self.assertTrue(fixture.closed)
        self.assertIsNone(session._http_fixture)

    def test_core2_guestfwd_http_companion_needs_no_host_port(self):
        spec = self.service.specs["core2"]
        firmware_path = Path(self.tmp.name) / "guestfwd-core2.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="6" * 32,
            spec=spec,
            firmware_id="7" * 64,
            firmware_path=firmware_path,
            firmware_sha="7" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="UNIFIED_CORE2_READY",
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-unified",
            network_config={
                "profile": "core2-native-hci",
                "nic": "misc.esp32_wifi",
                "expected_markers": list(
                    device_service_module.CORE2_UNIFIED_MARKERS
                ),
                "attempts": 1,
            },
        )
        session._companions["http"] = {
            "kind": "qemu-guestfwd-command",
            "state": "running",
            "port": 18089,
            "generation": 1,
        }
        recovered = session._recover_http_fixture()
        self.assertEqual(recovered["state"], "adopted")
        self.assertTrue(recovered["ownership_verified"])
        self.assertIsNone(session._http_fixture)

        session._close_http_fixture()
        self.assertEqual(session._companions["http"]["state"], "terminated")

    def test_cardputer_unified_qemu_evidence(self):
        spec = self.service.specs["cardputer-adv"]
        firmware_path = Path(self.tmp.name) / "cardputer-unified.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="9" * 32,
            spec=spec,
            firmware_id="a" * 64,
            firmware_path=firmware_path,
            firmware_sha="a" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="UNIFIED_CARDPUTER_READY",
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-ble",
            network_config={
                "profile": "uiflow2-cardputer-adv-unified",
                "nic": "misc.esp32s3.wifi",
                "expected_markers": list(
                    device_service_module.CARDPUTER_ADV_UNIFIED_MARKERS
                ),
                "attempts": 5,
            },
        )
        session.state = "running"
        session.serial0.write_text(
            "UNIFIED_CARDPUTER_WIFI_CONNECTED 10.0.2.15\n"
            "UNIFIED_CARDPUTER_HTTP_PASS\n"
            "UNIFIED_CARDPUTER_BLE_RX b'M5_CPTR_ADV'\n"
            "UNIFIED_CARDPUTER_BLE_ACK_SENT\n"
            "UNIFIED_CARDPUTER_READY\n"
        )
        session.hci_probe_log.write_text(
            "BLE_PROBE_READY\n"
            "BLE_BUMBLE_FOUND name='M5-CPTR-ADV-UNIFIED'\n"
            "BLE_BUMBLE_CONNECTED\n"
            "BLE_BUMBLE_GATT_DISCOVERED\n"
            "BLE_BUMBLE_SUBSCRIBED\n"
            "BLE_BUMBLE_WRITE M5_CPTR_ADV\n"
            "BLE_BUMBLE_NOTIFICATION_OK ACK:M5_CPTR_ADV\n"
            "BLE_BUMBLE_PASS\n"
        )
        session.http_fixture_log.write_text(
            json.dumps([{"path": "/unified", "host": "qemu.test"}])
        )
        evidence = session.network_evidence()
        self.assertEqual(
            evidence["kind"],
            "m5stack-cardputer-adv-unified-qemu-proof",
        )
        self.assertEqual(evidence["status"], "PASS")
        self.assertTrue(all(evidence["checks"].values()))
        self.assertEqual(evidence["gatt"]["name"], "M5-CPTR-ADV-UNIFIED")
        self.assertEqual(evidence["gatt"]["payload"], "M5_CPTR_ADV")
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_stopwatch_unified_qemu_evidence(self):
        spec = self.service.specs["stopwatch"]
        firmware_path = Path(self.tmp.name) / "stopwatch-unified.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="b" * 32,
            spec=spec,
            firmware_id="c" * 64,
            firmware_path=firmware_path,
            firmware_sha="c" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="UNIFIED_STOPWATCH_READY",
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-ble",
            network_config={
                "profile": "uiflow2-stopwatch-unified",
                "nic": "misc.esp32s3.wifi",
                "expected_markers": list(
                    device_service_module.STOPWATCH_UNIFIED_MARKERS
                ),
                "attempts": 5,
            },
        )
        session.state = "running"
        session.serial0.write_text(
            "UNIFIED_STOPWATCH_WIFI_CONNECTED 10.0.2.15\n"
            "UNIFIED_STOPWATCH_HTTP_PASS\n"
            "UNIFIED_STOPWATCH_BLE_RX b'M5_STOPWATCH_U'\n"
            "UNIFIED_STOPWATCH_BLE_ACK_SENT\n"
            "UNIFIED_STOPWATCH_READY\n"
        )
        session.hci_probe_log.write_text(
            "BLE_PROBE_READY\n"
            "BLE_BUMBLE_FOUND name='M5-STOPWATCH-UNIFIED'\n"
            "BLE_BUMBLE_CONNECTED\n"
            "BLE_BUMBLE_GATT_DISCOVERED\n"
            "BLE_BUMBLE_SUBSCRIBED\n"
            "BLE_BUMBLE_WRITE M5_STOPWATCH_U\n"
            "BLE_BUMBLE_NOTIFICATION_OK ACK:M5_STOPWATCH_U\n"
            "BLE_BUMBLE_PASS\n"
        )
        session.http_fixture_log.write_text(
            json.dumps([{"path": "/unified", "host": "qemu.test"}])
        )
        evidence = session.network_evidence()
        self.assertEqual(
            evidence["kind"],
            "m5stack-stopwatch-unified-qemu-proof",
        )
        self.assertEqual(evidence["status"], "PASS")
        self.assertTrue(all(evidence["checks"].values()))
        self.assertEqual(evidence["gatt"]["name"], "M5-STOPWATCH-UNIFIED")
        self.assertEqual(evidence["gatt"]["payload"], "M5_STOPWATCH_U")
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_atoms3r_unified_qemu_evidence(self):
        spec = self.service.specs["atoms3r"]
        firmware_path = Path(self.tmp.name) / "atoms3r-unified.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="d" * 32,
            spec=spec,
            firmware_id="e" * 64,
            firmware_path=firmware_path,
            firmware_sha="e" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="UNIFIED_ATOMS3R_READY",
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-ble",
            network_config={
                "profile": "uiflow2-atoms3r-unified",
                "nic": "misc.esp32s3.wifi",
                "expected_markers": list(
                    device_service_module.ATOMS3R_UNIFIED_MARKERS
                ),
                "attempts": 5,
            },
        )
        session.state = "running"
        session.serial0.write_text(
            "UNIFIED_ATOMS3R_WIFI_CONNECTED 10.0.2.15\n"
            "UNIFIED_ATOMS3R_HTTP_PASS\n"
            "UNIFIED_ATOMS3R_BLE_RX b'M5_ATOMS3R_U'\n"
            "UNIFIED_ATOMS3R_BLE_ACK_SENT\n"
            "UNIFIED_ATOMS3R_READY\n"
        )
        session.hci_probe_log.write_text(
            "BLE_PROBE_READY\n"
            "BLE_BUMBLE_FOUND name='M5-ATOMS3R-UNIFIED'\n"
            "BLE_BUMBLE_CONNECTED\n"
            "BLE_BUMBLE_GATT_DISCOVERED\n"
            "BLE_BUMBLE_SUBSCRIBED\n"
            "BLE_BUMBLE_WRITE M5_ATOMS3R_U\n"
            "BLE_BUMBLE_NOTIFICATION_OK ACK:M5_ATOMS3R_U\n"
            "BLE_BUMBLE_PASS\n"
        )
        session.http_fixture_log.write_text(
            json.dumps([{"path": "/unified", "host": "qemu.test"}])
        )
        evidence = session.network_evidence()
        self.assertEqual(
            evidence["kind"],
            "m5stack-atoms3r-unified-qemu-proof",
        )
        self.assertEqual(evidence["status"], "PASS")
        self.assertTrue(all(evidence["checks"].values()))
        self.assertEqual(evidence["gatt"]["name"], "M5-ATOMS3R-UNIFIED")
        self.assertEqual(evidence["gatt"]["payload"], "M5_ATOMS3R_U")
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_papercolor_unified_qemu_evidence(self):
        spec = self.service.specs["papercolor"]
        firmware_path = Path(self.tmp.name) / "papercolor-unified.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="f" * 32,
            spec=spec,
            firmware_id="1" * 64,
            firmware_path=firmware_path,
            firmware_sha="1" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="UNIFIED_PAPERCOLOR_READY",
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-ble",
            network_config={
                "profile": "uiflow2-papercolor-unified",
                "nic": "misc.esp32s3.wifi",
                "expected_markers": list(
                    device_service_module.PAPERCOLOR_UNIFIED_MARKERS
                ),
                "attempts": 5,
            },
        )
        session.state = "running"
        session.serial0.write_text(
            "UNIFIED_PAPERCOLOR_WIFI_CONNECTED 10.0.2.15\n"
            "UNIFIED_PAPERCOLOR_HTTP_PASS\n"
            "UNIFIED_PAPERCOLOR_BLE_RX b'M5_PAPERCOLOR_U'\n"
            "UNIFIED_PAPERCOLOR_BLE_ACK_SENT\n"
            "UNIFIED_PAPERCOLOR_READY\n"
        )
        session.hci_probe_log.write_text(
            "BLE_PROBE_READY\n"
            "BLE_BUMBLE_FOUND name='M5-PAPERCOLOR-UNIFIED'\n"
            "BLE_BUMBLE_CONNECTED\n"
            "BLE_BUMBLE_GATT_DISCOVERED\n"
            "BLE_BUMBLE_SUBSCRIBED\n"
            "BLE_BUMBLE_WRITE M5_PAPERCOLOR_U\n"
            "BLE_BUMBLE_NOTIFICATION_OK ACK:M5_PAPERCOLOR_U\n"
            "BLE_BUMBLE_PASS\n"
        )
        session.http_fixture_log.write_text(
            json.dumps([{"path": "/unified", "host": "qemu.test"}])
        )
        evidence = session.network_evidence()
        self.assertEqual(
            evidence["kind"],
            "m5stack-papercolor-unified-qemu-proof",
        )
        self.assertEqual(evidence["status"], "PASS")
        self.assertTrue(all(evidence["checks"].values()))
        self.assertEqual(evidence["gatt"]["name"], "M5-PAPERCOLOR-UNIFIED")
        self.assertEqual(evidence["gatt"]["payload"], "M5_PAPERCOLOR_U")
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_papermono_unified_qemu_evidence(self):
        spec = self.service.specs["papermono"]
        firmware_path = Path(self.tmp.name) / "papermono-unified.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="e" * 32,
            spec=spec,
            firmware_id="2" * 64,
            firmware_path=firmware_path,
            firmware_sha="2" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="UNIFIED_PAPERMONO_READY",
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-ble",
            network_config={
                "profile": "uiflow2-papermono-unified",
                "nic": "misc.esp32s3.wifi",
                "expected_markers": list(
                    device_service_module.PAPERMONO_UNIFIED_MARKERS
                ),
                "attempts": 5,
            },
        )
        session.state = "running"
        session.serial0.write_text(
            "UNIFIED_PAPERMONO_WIFI_CONNECTED 10.0.2.15\n"
            "UNIFIED_PAPERMONO_HTTP_PASS\n"
            "UNIFIED_PAPERMONO_BLE_RX b'M5_PAPERMONO_U'\n"
            "UNIFIED_PAPERMONO_BLE_ACK_SENT\n"
            "UNIFIED_PAPERMONO_READY\n"
        )
        session.hci_probe_log.write_text(
            "BLE_PROBE_READY\n"
            "BLE_BUMBLE_FOUND name='M5-PAPERMONO-UNIFIED'\n"
            "BLE_BUMBLE_CONNECTED\n"
            "BLE_BUMBLE_GATT_DISCOVERED\n"
            "BLE_BUMBLE_SUBSCRIBED\n"
            "BLE_BUMBLE_WRITE M5_PAPERMONO_U\n"
            "BLE_BUMBLE_NOTIFICATION_OK ACK:M5_PAPERMONO_U\n"
            "BLE_BUMBLE_PASS\n"
        )
        session.http_fixture_log.write_text(
            json.dumps([{"path": "/unified", "host": "qemu.test"}])
        )
        evidence = session.network_evidence()
        self.assertEqual(
            evidence["kind"],
            "m5stack-papermono-unified-qemu-proof",
        )
        self.assertEqual(evidence["status"], "PASS")
        self.assertTrue(all(evidence["checks"].values()))
        self.assertEqual(evidence["gatt"]["name"], "M5-PAPERMONO-UNIFIED")
        self.assertEqual(evidence["gatt"]["payload"], "M5_PAPERMONO_U")
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_stackchan_unified_qemu_evidence(self):
        spec = self.service.specs["stackchan"]
        firmware_path = Path(self.tmp.name) / "stackchan-unified.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="d" * 32,
            spec=spec,
            firmware_id="3" * 64,
            firmware_path=firmware_path,
            firmware_sha="3" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="UNIFIED_STACKCHAN_READY",
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-ble",
            network_config={
                "profile": "uiflow2-stackchan-unified",
                "nic": "misc.esp32s3.wifi",
                "expected_markers": list(
                    device_service_module.STACKCHAN_UNIFIED_MARKERS
                ),
                "attempts": 5,
            },
        )
        session.state = "running"
        session.serial0.write_text(
            "UNIFIED_STACKCHAN_WIFI_CONNECTED 10.0.2.15\n"
            "UNIFIED_STACKCHAN_HTTP_PASS\n"
            "UNIFIED_STACKCHAN_BLE_RX b'M5_STACKCHAN_U'\n"
            "UNIFIED_STACKCHAN_BLE_ACK_SENT\n"
            "UNIFIED_STACKCHAN_READY\n"
        )
        session.hci_probe_log.write_text(
            "BLE_PROBE_READY\n"
            "BLE_BUMBLE_FOUND name='M5-STACKCHAN-UNIFIED'\n"
            "BLE_BUMBLE_CONNECTED\n"
            "BLE_BUMBLE_GATT_DISCOVERED\n"
            "BLE_BUMBLE_SUBSCRIBED\n"
            "BLE_BUMBLE_WRITE M5_STACKCHAN_U\n"
            "BLE_BUMBLE_NOTIFICATION_OK ACK:M5_STACKCHAN_U\n"
            "BLE_BUMBLE_PASS\n"
        )
        session.http_fixture_log.write_text(
            json.dumps([{"path": "/unified", "host": "qemu.test"}])
        )
        evidence = session.network_evidence()
        self.assertEqual(
            evidence["kind"],
            "m5stack-stackchan-unified-qemu-proof",
        )
        self.assertEqual(evidence["status"], "PASS")
        self.assertTrue(all(evidence["checks"].values()))
        self.assertEqual(evidence["runtime"]["hci_transport"], "UART2 H4")
        self.assertEqual(evidence["gatt"]["name"], "M5-STACKCHAN-UNIFIED")
        self.assertEqual(evidence["gatt"]["payload"], "M5_STACKCHAN_U")
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_stamplc_unified_qemu_evidence(self):
        spec = self.service.specs["stamplc"]
        firmware_path = Path(self.tmp.name) / "stamplc-unified.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="c" * 32,
            spec=spec,
            firmware_id="4" * 64,
            firmware_path=firmware_path,
            firmware_sha="4" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="UNIFIED_STAMPLC_READY",
            ready_timeout=10,
            ready_conditions=None,
            runtime="qemu-ble",
            network_config={
                "profile": "uiflow2-stamplc-unified",
                "nic": "misc.esp32s3.wifi",
                "expected_markers": list(
                    device_service_module.STAMPLC_UNIFIED_MARKERS
                ),
                "attempts": 5,
            },
        )
        session.state = "running"
        session.serial0.write_text(
            "UNIFIED_STAMPLC_WIFI_CONNECTED 10.0.2.15\n"
            "UNIFIED_STAMPLC_HTTP_PASS\n"
            "UNIFIED_STAMPLC_BLE_RX b'M5_STAMPLC_U'\n"
            "UNIFIED_STAMPLC_BLE_ACK_SENT\n"
            "UNIFIED_STAMPLC_READY\n"
        )
        session.hci_probe_log.write_text(
            "BLE_PROBE_READY\n"
            "BLE_BUMBLE_FOUND name='M5-STAMPLC-UNIFIED'\n"
            "BLE_BUMBLE_CONNECTED\n"
            "BLE_BUMBLE_GATT_DISCOVERED\n"
            "BLE_BUMBLE_SUBSCRIBED\n"
            "BLE_BUMBLE_WRITE M5_STAMPLC_U\n"
            "BLE_BUMBLE_NOTIFICATION_OK ACK:M5_STAMPLC_U\n"
            "BLE_BUMBLE_PASS\n"
        )
        session.http_fixture_log.write_text(
            json.dumps([{"path": "/unified", "host": "qemu.test"}])
        )
        evidence = session.network_evidence()
        self.assertEqual(
            evidence["kind"],
            "m5stack-stamplc-unified-qemu-proof",
        )
        self.assertEqual(evidence["status"], "PASS")
        self.assertTrue(all(evidence["checks"].values()))
        self.assertEqual(evidence["runtime"]["hci_transport"], "UART1 H4")
        self.assertEqual(evidence["gatt"]["name"], "M5-STAMPLC-UNIFIED")
        self.assertEqual(evidence["gatt"]["payload"], "M5_STAMPLC_U")
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_core2_unified_qemu_evidence(self):
        spec = self.service.specs["core2"]
        firmware_path = Path(self.tmp.name) / "core2-unified.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="b" * 32,
            spec=spec,
            firmware_id="5" * 64,
            firmware_path=firmware_path,
            firmware_sha="5" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="UNIFIED_CORE2_READY",
            ready_timeout=20,
            ready_conditions=None,
            runtime="qemu-ble",
            network_config={
                "profile": "core2-unified",
                "nic": "misc.esp32_wifi",
                "expected_markers": list(
                    device_service_module.CORE2_UNIFIED_MARKERS
                ),
                "attempts": 3,
            },
        )
        session.state = "running"
        session.serial0.write_text(
            "UNIFIED_CORE2_WIFI_CONNECTED 10.0.2.15\n"
            "UNIFIED_CORE2_HTTP_PASS\n"
            "UNIFIED_CORE2_PUBLIC_DNS 198.18.0.86\n"
            "UNIFIED_CORE2_PUBLIC_HTTP_PASS\n"
            "UNIFIED_CORE2_BLE_RX b'M5_CORE2_UNIFIED'\n"
            "UNIFIED_CORE2_BLE_ACK_SENT\n"
            "UNIFIED_CORE2_READY\n"
        )
        session.hci_probe_log.write_text(
            "BLE_PROBE_READY\n"
            "BLE_BUMBLE_FOUND name='M5-CORE2-UNIFIED'\n"
            "BLE_BUMBLE_CONNECTED\n"
            "BLE_BUMBLE_GATT_DISCOVERED\n"
            "BLE_BUMBLE_SUBSCRIBED\n"
            "BLE_BUMBLE_WRITE M5_CORE2_UNIFIED\n"
            "BLE_BUMBLE_NOTIFICATION_OK ACK:M5_CORE2_UNIFIED\n"
            "BLE_BUMBLE_PASS\n"
        )
        session.http_fixture_log.write_text(
            json.dumps([{"path": "/unified", "host": "qemu.test"}])
        )
        evidence = session.network_evidence()
        self.assertEqual(
            evidence["kind"],
            "m5stack-core2-unified-qemu-proof",
        )
        self.assertEqual(evidence["status"], "PASS")
        self.assertTrue(all(evidence["checks"].values()))
        self.assertEqual(evidence["runtime"]["hci_transport"], "UART1 H4")
        self.assertEqual(evidence["runtime"]["wifi_nic"], "misc.esp32_wifi")
        self.assertEqual(
            evidence["runtime"]["memory"]["effective_psram_mib"],
            8,
        )
        self.assertEqual(evidence["gatt"]["name"], "M5-CORE2-UNIFIED")
        self.assertEqual(evidence["gatt"]["payload"], "M5_CORE2_UNIFIED")
        self.assertEqual(
            session.snapshot()["runtime_memory"]["effective_psram_mib"],
            8,
        )
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_nanoc6_hci_ble_qemu_evidence(self):
        spec = self.service.specs["nanoc6"]
        firmware_path = Path(self.tmp.name) / "nanoc6-hci-ble.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="6" * 32,
            spec=spec,
            firmware_id="7" * 64,
            firmware_path=firmware_path,
            firmware_sha="7" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="NANOC6_HCI_BLE_ACK_SENT",
            ready_timeout=20,
            ready_conditions=None,
            runtime="qemu-ble",
            network_config={
                "profile": "nanoc6-hci-ble",
                "nic": "misc.esp32c6.wifi",
                "expected_markers": list(
                    device_service_module.NANOC6_HCI_BLE_MARKERS
                ),
                "attempts": 3,
            },
        )
        session.state = "running"
        session.serial0.write_text(
            "NANOC6_HCI_BOARD 140\n"
            "NANOC6_HCI_RGB 1 00FF00\n"
            "NANOC6_HCI_BLUE 1\n"
            "NANOC6_HCI_IR 0x56 0xA3\n"
            "NANOC6_HCI_WIFI_SCAN []\n"
            "NANOC6_HCI_WIFI_CONNECTED 10.0.2.15\n"
            "NANOC6_HCI_HTTP_PASS\n"
            "NANOC6_HCI_BUTTON_PRESS\n"
            "NANOC6_HCI_BUTTON_RELEASE\n"
            "NANOC6_HCI_BLE_RX b'M5_NANOC6_HCI'\n"
            "NANOC6_HCI_BLE_ACK_SENT\n"
            "NANOC6_HCI_READY\n"
        )
        session.hci_probe_log.write_text(
            "BLE_PROBE_READY\n"
            "BLE_BUMBLE_FOUND name='M5-NANOC6-HCI'\n"
            "BLE_BUMBLE_CONNECTED\n"
            "BLE_BUMBLE_GATT_DISCOVERED\n"
            "BLE_BUMBLE_SUBSCRIBED\n"
            "BLE_BUMBLE_WRITE M5_NANOC6_HCI\n"
            "BLE_BUMBLE_NOTIFICATION_OK ACK:M5_NANOC6_HCI\n"
            "BLE_BUMBLE_PASS\n"
        )
        session.http_fixture_log.write_text(
            json.dumps([{"path": "/unified", "host": "qemu.test"}]) + "\n"
        )

        green = 0x00FF00
        ws2812_words = [
            0x2000 if green & (1 << (23 - index)) else 0x1000
            for index in range(24)
        ]
        payload = 0x56 | ((0x56 ^ 0xFF) << 8)
        payload |= 0xA3 << 16
        payload |= (0xA3 ^ 0xFF) << 24
        nec_words = [9000 | (4500 << 16)]
        for index in range(32):
            nec_words.append(
                560 | ((1690 if payload & (1 << index) else 560) << 16)
            )
        nec_words.append(560)
        session.rmt_capture.write_bytes(
            b"".join(word.to_bytes(4, "little") for word in ws2812_words + nec_words)
        )

        evidence = session.network_evidence()
        self.assertEqual(
            evidence["kind"],
            "m5stack-nanoc6-board-hci-ble-qemu-proof",
        )
        self.assertEqual(evidence["status"], "PASS")
        self.assertTrue(all(evidence["checks"].values()))
        self.assertEqual(evidence["runtime"]["hci_transport"], "UART1 H4")
        self.assertEqual(
            evidence["runtime"]["wifi"],
            "PASS via QEMU ESP32-C6 MAC/DMA and SLiRP",
        )
        self.assertEqual(evidence["http_requests"], [
            {"path": "/unified", "host": "qemu.test"}
        ])
        self.assertEqual(evidence["rmt"]["ws2812"]["status"], "PASS")
        self.assertEqual(evidence["rmt"]["nec"]["status"], "PASS")
        self.assertEqual(evidence["gatt"]["name"], "M5-NANOC6-HCI")
        self.assertEqual(evidence["gatt"]["payload"], "M5_NANOC6_HCI")
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_nesso_unified_qemu_evidence(self):
        spec = self.service.specs["nesso-n1"]
        firmware_path = Path(self.tmp.name) / "nesso-unified.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="8" * 32,
            spec=spec,
            firmware_id="9" * 64,
            firmware_path=firmware_path,
            firmware_sha="9" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker="UNIFIED_NESSO_BLE_ACK_SENT",
            ready_timeout=30,
            ready_conditions=None,
            runtime="qemu-ble",
            network_config={
                "profile": "nesso-unified",
                "nic": "misc.esp32c6.wifi",
                "expected_markers": list(
                    device_service_module.NESSO_UNIFIED_MARKERS
                ),
                "attempts": 3,
            },
        )
        session.state = "running"
        session.serial0.write_text(
            "\n".join(device_service_module.NESSO_UNIFIED_MARKERS) + "\n"
        )
        session.hci_probe_log.write_text(
            "BLE_PROBE_READY\n"
            "BLE_BUMBLE_FOUND name='M5-NESSO-UNIFIED'\n"
            "BLE_BUMBLE_CONNECTED\n"
            "BLE_BUMBLE_GATT_DISCOVERED\n"
            "BLE_BUMBLE_SUBSCRIBED\n"
            "BLE_BUMBLE_WRITE M5_NESSO_UNIFIED\n"
            "BLE_BUMBLE_NOTIFICATION_OK ACK:M5_NESSO_UNIFIED\n"
            "BLE_BUMBLE_PASS\n"
        )
        payload = 0x56 | ((0x56 ^ 0xFF) << 8)
        payload |= 0xA3 << 16
        payload |= (0xA3 ^ 0xFF) << 24
        nec_words = [9000 | (4500 << 16)]
        for index in range(32):
            nec_words.append(
                560 | ((1690 if payload & (1 << index) else 560) << 16)
            )
        nec_words.append(560)
        session.rmt_capture.write_bytes(
            b"".join(word.to_bytes(4, "little") for word in nec_words)
        )
        session.speaker_pcm.write_bytes(b"\x00\x00\xff\x7f" * 2048)
        session.http_fixture_log.write_text(
            json.dumps([{"path": "/unified", "host": "qemu.test"}]) + "\n"
        )
        session.unified_frame_changed = True
        session.frame_metrics = lambda **_kwargs: {  # type: ignore[method-assign]
            "png": b"png",
            "png_bytes": 3,
            "width": 135,
            "height": 240,
            "nonblack_pixels": 7000,
            "unique_colors": 17,
        }

        evidence = session.network_evidence()
        self.assertEqual(
            evidence["kind"],
            "m5stack-nesso-board-hci-ble-qemu-proof",
        )
        self.assertEqual(evidence["status"], "PASS")
        self.assertTrue(all(evidence["checks"].values()))
        self.assertEqual(evidence["runtime"]["hci_transport"], "UART1 H4")
        self.assertEqual(
            evidence["runtime"]["wifi"],
            "PASS via QEMU ESP32-C6 MAC/DMA and SLiRP",
        )
        self.assertEqual(evidence["http_requests"], [
            {"path": "/unified", "host": "qemu.test"}
        ])
        self.assertEqual(evidence["rmt"]["nec"]["status"], "PASS")
        self.assertEqual(evidence["pcm"]["check"]["status"], "PASS")
        self.assertEqual(evidence["gatt"]["name"], "M5-NESSO-UNIFIED")
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_qemu_wifi_requires_and_directly_uses_complete_flash_image(self):
        spec = self.service.specs["core2"]
        image = bytearray(b"\xff" * spec.flash_size)

        def write_test_esp_image(offset: int) -> None:
            image[offset] = 0xE9
            image[offset + 1] = 0
            struct.pack_into("<I", image, offset + 4, 0x40000000)
            struct.pack_into("<H", image, offset + 12, 0)

        write_test_esp_image(0x1000)
        write_test_esp_image(0x10000)
        struct.pack_into(
            "<HBBII16sI",
            image,
            0x8000,
            0x50AA,
            0,
            0x10,
            0x10000,
            0x1000,
            b"factory",
            0,
        )
        firmware = Path(self.tmp.name) / "core2-complete.bin"
        firmware.write_bytes(image)
        firmware_sha = device_service_module.hashlib.sha256(image).hexdigest()

        def unexpected_flash_preparer(*args, **kwargs):
            raise AssertionError("qemu-wifi must not invoke esptool")

        self.service.flash_preparer = unexpected_flash_preparer
        prepared = self.service.prepare_flash(
            spec,
            firmware,
            firmware_sha,
            runtime="qemu-wifi",
        )
        self.assertEqual(prepared["path"], firmware)
        self.assertEqual(
            prepared["info"]["transport"],
            "direct-complete-flash-image",
        )
        self.assertEqual(prepared["info"]["bootloader_offset"], 0x1000)
        self.assertEqual(prepared["info"]["app_partitions"][0]["label"], "factory")

        partial = Path(self.tmp.name) / "core2-partial.bin"
        partial.write_bytes(image[:0x11000])
        with self.assertRaises(ServiceError) as incomplete:
            self.service.prepare_flash(
                spec,
                partial,
                device_service_module.hashlib.sha256(
                    partial.read_bytes()
                ).hexdigest(),
                runtime="qemu-wifi",
            )
        self.assertEqual(
            incomplete.exception.code,
            "complete_flash_image_required",
        )

    def test_qemu_wifi_allows_erased_inactive_ota_slot(self):
        spec = self.service.specs["sticks3"]
        image = bytearray(b"\xff" * spec.flash_size)

        def write_test_esp_image(offset: int) -> None:
            image[offset] = 0xE9
            image[offset + 1] = 0
            struct.pack_into("<I", image, offset + 4, 0x40000000)
            struct.pack_into("<H", image, offset + 12, 9)

        write_test_esp_image(0)
        write_test_esp_image(0x10000)
        for index, (subtype, offset, label) in enumerate(
            (
                (0x10, 0x10000, b"app0"),
                (0x11, 0x200000, b"app1"),
            )
        ):
            struct.pack_into(
                "<HBBII16sI",
                image,
                0x8000 + index * 32,
                0x50AA,
                0,
                subtype,
                offset,
                0x1000,
                label,
                0,
            )

        firmware = Path(self.tmp.name) / "sticks3-sparse-ota.bin"
        firmware.write_bytes(image)
        firmware_sha = device_service_module.hashlib.sha256(image).hexdigest()
        prepared = self.service.prepare_flash(
            spec,
            firmware,
            firmware_sha,
            runtime="qemu-wifi",
        )
        self.assertEqual(
            [row["label"] for row in prepared["info"]["app_partitions"]],
            ["app0"],
        )
        self.assertEqual(
            [
                row["label"]
                for row in prepared["info"]["erased_app_partitions"]
            ],
            ["app1"],
        )

        image[0x200000] = 0
        corrupted = Path(self.tmp.name) / "sticks3-corrupt-ota.bin"
        corrupted.write_bytes(image)
        with self.assertRaises(ServiceError) as invalid:
            self.service.prepare_flash(
                spec,
                corrupted,
                device_service_module.hashlib.sha256(image).hexdigest(),
                runtime="qemu-wifi",
            )
        self.assertEqual(
            invalid.exception.code,
            "direct_flash_layout_invalid",
        )

    def _stopped_session(
        self,
        firmware: bytes = b"\xff" * 1024,
        *,
        service: DeviceService | None = None,
        session_id: str = "a" * 32,
        created_at: str | None = None,
        completed_at: str | None = None,
    ):
        service = service or self.service
        spec = service.specs["sticks3"]
        firmware_path = service.state_dir / f"firmware-{session_id}.bin"
        firmware_path.write_bytes(firmware)
        session = DeviceSession(
            service,
            session_id=session_id,
            spec=spec,
            firmware_id="f" * 64,
            firmware_path=firmware_path,
            firmware_sha="f" * 64,
            firmware_source="uploaded",
            source_artifacts=["e" * 64],
            ttl_seconds=60,
            ready_marker=None,
            ready_timeout=10,
            ready_conditions=None,
            created_at=created_at,
            completed_at=completed_at,
        )
        session.serial0.write_text("ready\n")
        session.virtual_flash = session.dir / "virtual-flash.bin"
        session.virtual_flash.write_bytes(firmware)
        session.state = "stopped"
        session._persist_session()
        service._sessions[session.id] = session
        return session

    def test_session_history_filter_and_clear(self):
        session = self._stopped_session()
        self.assertEqual(self.service.list_sessions(include_stopped=False)["sessions"], [])
        cleared = self.service.clear_stopped(purge=True)
        self.assertEqual(cleared["cleared"], 1)
        self.assertNotIn(session.id, self.service._sessions)

    def test_stop_releases_virtual_flash_by_default(self):
        session = self._stopped_session(session_id="b" * 32)
        flash_path = session.dir / "virtual-flash.bin"
        self.assertTrue(flash_path.is_file())

        result = session.stop(purge=False)

        self.assertFalse(flash_path.exists())
        self.assertFalse(result["flash_retained"])
        self.assertTrue((session.dir / "serial.log").is_file())
        self.assertTrue(session.session_record_path.is_file())

    def test_stop_can_retain_virtual_flash(self):
        session = self._stopped_session(session_id="c" * 32)
        flash_path = session.dir / "virtual-flash.bin"

        result = session.stop(purge=False, retain_flash=True)

        self.assertTrue(flash_path.is_file())
        self.assertTrue(result["flash_retained"])

    def test_service_close_does_not_rewrite_stopped_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = DeviceService(
                state_dir=Path(tmp),
                storage_policy=StoragePolicy(
                    min_free_bytes=0,
                    prune_interval_seconds=3600,
                ),
            )
            session = self._stopped_session(
                service=service,
                session_id="e" * 32,
            )
            flash_path = session.dir / "virtual-flash.bin"
            self.assertTrue(flash_path.is_file())

            service.close_all()

            self.assertTrue(flash_path.is_file())

    def test_history_retention_prunes_oldest_sessions(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = DeviceService(
                state_dir=Path(tmp),
                storage_policy=StoragePolicy(
                    history_ttl_seconds=0,
                    max_history_sessions=2,
                    max_history_bytes=0,
                    cache_grace_seconds=3600,
                    min_free_bytes=0,
                    prune_interval_seconds=3600,
                ),
            )
            try:
                sessions = [
                    self._stopped_session(
                        service=service,
                        session_id=f"{index:032x}",
                        created_at=f"2026-10-23T00:0{index}:00+00:00",
                        completed_at=f"2026-10-23T00:0{index}:30+00:00",
                    )
                    for index in range(1, 4)
                ]

                result = service.prune_storage(include_cache=False)

                self.assertEqual(result["pruned_sessions"], 1)
                self.assertNotIn(sessions[0].id, service._sessions)
                self.assertIn(sessions[1].id, service._sessions)
                self.assertIn(sessions[2].id, service._sessions)
            finally:
                service.close_all()

    def test_cache_gc_keeps_firmware_referenced_by_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = DeviceService(
                state_dir=Path(tmp),
                storage_policy=StoragePolicy(
                    history_ttl_seconds=0,
                    max_history_sessions=100,
                    max_history_bytes=0,
                    max_cache_bytes=0,
                    cache_grace_seconds=0,
                    min_free_bytes=0,
                    prune_interval_seconds=3600,
                ),
            )
            try:
                artifact_a = service.upload_artifact(b"A" * 1024)
                firmware_a = service.create_firmware(
                    {
                        "device_id": "sticks3",
                        "kind": "merged",
                        "artifact_id": artifact_a["artifact_id"],
                    }
                )
                artifact_b = service.upload_artifact(b"B" * 2048)
                firmware_b = service.create_firmware(
                    {
                        "device_id": "sticks3",
                        "kind": "merged",
                        "artifact_id": artifact_b["artifact_id"],
                    }
                )
                session = self._stopped_session(
                    service=service,
                    session_id="d" * 32,
                )
                session.firmware_id = firmware_b["firmware_id"]
                session.firmware_sha = firmware_b["sha256"]
                session.source_artifacts = [artifact_b["artifact_id"]]
                session._persist_session()

                cache_root = service.state_dir / "flash-cache" / "sticks3"
                cache_root.mkdir(parents=True)
                cache_a = cache_root / f"{firmware_a['firmware_id']}.bin"
                cache_b = cache_root / f"{firmware_b['firmware_id']}.bin"
                cache_a.write_bytes(b"A")
                cache_b.write_bytes(b"B")

                result = service.prune_storage(include_cache=True)

                self.assertEqual(result["cache"]["firmware_removed"], 1)
                self.assertEqual(result["cache"]["artifacts_removed"], 1)
                self.assertFalse(service.firmware._meta(firmware_a["firmware_id"]).exists())
                self.assertFalse(service.artifacts._meta(artifact_a["artifact_id"]).exists())
                self.assertFalse(cache_a.exists())
                self.assertTrue(service.firmware._meta(firmware_b["firmware_id"]).is_file())
                self.assertTrue(service.artifacts._meta(artifact_b["artifact_id"]).is_file())
                self.assertTrue(cache_b.is_file())
            finally:
                service.close_all()

    def test_cache_gc_enforces_total_cache_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = DeviceService(
                state_dir=Path(tmp),
                storage_policy=StoragePolicy(
                    history_ttl_seconds=0,
                    max_history_sessions=100,
                    max_history_bytes=0,
                    max_cache_bytes=9 * 1024 * 1024,
                    cache_grace_seconds=3600,
                    min_free_bytes=0,
                    prune_interval_seconds=3600,
                ),
            )
            try:
                firmware = []
                for index in range(2):
                    artifact = service.upload_artifact(bytes([index]) * 1024)
                    record = service.create_firmware(
                        {
                            "device_id": "sticks3",
                            "kind": "merged",
                            "artifact_id": artifact["artifact_id"],
                        }
                    )
                    firmware.append(record)
                    meta_path = service.firmware._meta(record["firmware_id"])
                    meta = json.loads(meta_path.read_text())
                    meta["created_at"] = (
                        datetime.now(timezone.utc)
                        - timedelta(seconds=120 - index)
                    ).isoformat()
                    meta_path.write_text(json.dumps(meta))

                result = service.prune_storage(include_cache=True)

                self.assertGreaterEqual(result["cache"]["firmware_removed"], 1)
                self.assertLessEqual(
                    service.storage_stats()["firmware"]["bytes"],
                    9 * 1024 * 1024,
                )
            finally:
                service.close_all()

    def test_storage_reserve_rejects_low_disk(self):
        service = DeviceService(
            state_dir=Path(self.tmp.name) / "storage-reserve",
            storage_policy=StoragePolicy(min_free_bytes=50),
        )
        try:
            usage = mock.Mock(total=100, used=99, free=1)
            with mock.patch.object(
                device_service_module.shutil,
                "disk_usage",
                return_value=usage,
            ):
                with self.assertRaises(ServiceError) as caught:
                    service._ensure_storage_capacity(10)
            self.assertEqual(caught.exception.code, "storage_exhausted")
            self.assertEqual(caught.exception.status, 507)
            self.assertEqual(caught.exception.extra["required_bytes"], 60)
        finally:
            service.close_all()

    def test_list_sessions_does_not_block_capacity_during_snapshot(self):
        session = self._stopped_session()
        snapshot_started = threading.Event()
        release_snapshot = threading.Event()
        capacity_done = threading.Event()
        original_snapshot = session.snapshot

        def slow_snapshot():
            snapshot_started.set()
            release_snapshot.wait(timeout=2)
            return original_snapshot()

        session.snapshot = slow_snapshot
        list_thread = threading.Thread(target=self.service.list_sessions)
        list_thread.start()
        self.assertTrue(snapshot_started.wait(timeout=1))

        def query_capacity():
            self.service.capacity()
            capacity_done.set()

        capacity_thread = threading.Thread(target=query_capacity)
        capacity_thread.start()
        try:
            self.assertTrue(capacity_done.wait(timeout=0.5))
        finally:
            release_snapshot.set()
            list_thread.join(timeout=2)
            capacity_thread.join(timeout=2)
        self.assertFalse(list_thread.is_alive())
        self.assertFalse(capacity_thread.is_alive())

    def test_qmp_timeout_is_bounded_and_closes_connection(self):
        session = self._stopped_session()
        session.state = "running"

        class FakeProcess:
            def poll(self):
                return None

        class FakeSocket:
            def settimeout(self, timeout):
                self.timeout = timeout

        class TimedOutQMP:
            def __init__(self):
                self.sock = FakeSocket()
                self.closed = False

            def cmd(self, name, **arguments):
                raise TimeoutError("timed out")

            def close(self):
                self.closed = True

        qmp = TimedOutQMP()
        session._proc = FakeProcess()
        session._qmp = qmp
        with self.assertRaises(ServiceError) as context:
            session._qmp_call("query-status")
        self.assertEqual(context.exception.code, "qmp_timeout")
        self.assertEqual(context.exception.status, 504)
        self.assertTrue(qmp.closed)
        self.assertIsNone(session._qmp)
        session.state = "stopped"
        session._proc = None

    def test_input_reconnects_after_qom_error_and_preserves_pointer_sequence(self):
        session = self._stopped_session()
        session.state = "running"
        session._proc = mock.Mock()
        session._proc.poll.return_value = None
        failed = mock.Mock()
        failed.cmd.side_effect = RuntimeError("unsupported QOM property")
        session._qmp = failed
        with self.assertRaises(ServiceError) as error:
            session._qmp_call("qom-get", path="/machine", property="missing")
        self.assertEqual(error.exception.code, "qmp_error")
        self.assertIsNone(session._qmp)
        recovered = mock.Mock()
        recovered.cmd.return_value = {"return": {}}
        try:
            with mock.patch.object(device_service_module, "wait_qmp", return_value=recovered) as connect, mock.patch("run_profile_ui_test.time.sleep"):
                result = session.inject({"kind": "touch", "x": 85, "y": 100, "settle_seconds": 0})
            self.assertTrue(result["accepted"])
            connect.assert_called_once_with(session.qmp_path, timeout=5)
            events = [call.kwargs["events"] for call in recovered.cmd.call_args_list]
            self.assertEqual([call.args[0] for call in recovered.cmd.call_args_list], ["input-send-event"] * 2)
            self.assertEqual([event[-1]["data"]["down"] for event in events], [True, False])
            self.assertEqual(events[0][0:2], events[1][0:2])
            self.assertEqual(session.events[-1]["spec"], "touch:85,100")
        finally:
            session.state = "stopped"
            session._proc = None
            session._qmp = None

    def test_input_transport_failure_is_not_recorded_as_accepted(self):
        session = self._stopped_session()
        session.state = "running"
        session._proc = mock.Mock()
        session._proc.poll.return_value = None
        connection = mock.Mock()
        connection.cmd.side_effect = TimeoutError("input timed out")
        session._qmp = connection
        before = len(session.events)
        try:
            with self.assertRaises(ServiceError) as error:
                session.inject({"kind": "key", "key": "a", "action": "down", "settle_seconds": 0})
            self.assertEqual((error.exception.code, error.exception.status), ("qmp_timeout", 504))
            self.assertEqual(len(session.events), before)
            self.assertIsNone(session._qmp)
            connection.close.assert_called_once()
        finally:
            session.state = "stopped"
            session._proc = None
            session._qmp = None

    def test_internal_filesystem_overlay_targets_the_session_copy_only(self):
        session = self._stopped_session()
        session.state = "provisioning"
        base = b"\xff" * session.spec.flash_size
        session.virtual_flash.write_bytes(base)
        source = session.firmware_path.read_bytes()
        fixture = b"data" * 1024
        artifact = self.service.upload_artifact(fixture, name="storage.bin")
        start = 0x10000
        digest = lambda value: device_service_module.hashlib.sha256(value).hexdigest()
        session.filesystem_config = {
            "image_artifact_id": artifact["artifact_id"],
            "fixture_sha256": digest(fixture),
            "base_flash_sha256": digest(base),
            "base_partition_sha256": digest(base[start:start + len(fixture)]),
            "offset": start,
            "size": len(fixture),
            "partition_label": "storage",
        }
        session._apply_filesystem_fixture()
        expected = base[:start] + fixture + base[start + len(fixture):]
        self.assertEqual(session.virtual_flash.read_bytes(), expected)
        self.assertEqual(session.firmware_path.read_bytes(), source)
        self.assertEqual(self.service.artifacts.read(artifact["artifact_id"]), fixture)
        receipt = session.snapshot()["storage"]["filesystem"]
        self.assertEqual((receipt["status"], receipt["effective_flash_sha256"]),
                         ("PREPARED", digest(expected)))
        with self.assertRaises(ServiceError) as second:
            session._apply_filesystem_fixture()
        self.assertEqual(second.exception.code, "filesystem_fixture_flash_mismatch")
        self.assertEqual(session.virtual_flash.read_bytes(), expected)

    def test_semantic_buttons_queue_virtual_hold_and_two_presses(self):
        session = self._stopped_session()
        session.state = "running"
        with mock.patch.object(session, "_qmp_call", return_value={"return": {"status": "running"}}) as qmp:
            held = session.inject({"kind": "button", "control": "b", "action": "hold",
                                   "seconds": 5, "settle_seconds": 0})
            double = session.inject({"kind": "button", "control": "a", "action": "double_click",
                                     "settle_seconds": 0})
        self.assertEqual(qmp.call_args_list, [
            mock.call("query-status"),
            mock.call("send-key", keys=[{"type": "qcode", "data": "b"}], **{"hold-time": 5000}),
            mock.call("query-status"),
            *[mock.call("send-key", keys=[{"type": "qcode", "data": "a"}], **{"hold-time": 120})] * 2,
        ])
        self.assertEqual((held["timing"]["clock"], held["timing"]["hold_time_ms"]), ("virtual", 5000))
        self.assertEqual(double["timing"]["presses"], 2)
        self.assertEqual(session.events[-1]["action"], "double_click")

    def test_longer_semantic_button_is_bounded_and_queues_virtual_time(self):
        session = self._stopped_session()
        session.state = "running"
        with mock.patch.object(session, "_qmp_call", return_value={"return": {"status": "running"}}) as qmp:
            payload = {"kind": "button", "control": "b", "action": "hold",
                       "seconds": 6.2, "settle_seconds": 0}
            self.assertEqual(session.inject(payload)["timing"]["hold_time_ms"], 6200)
            self.assertEqual(qmp.call_args_list, [
                mock.call("query-status"),
                mock.call("send-key", keys=[{"type": "qcode", "data": "b"}], **{"hold-time": 6200}),
            ])
            with self.assertRaises(ServiceError):
                session.inject({**payload, "seconds": 10.001})

    def test_suspended_sticks3_button_uses_direct_host_edges_and_releases_on_cancel(self):
        session = self._stopped_session()
        session.state = "running"
        suspended = {"return": {"status": "suspended"}}
        command = {"kind": "button", "control": "a", "action": "hold",
                   "seconds": 0.001, "settle_seconds": 0}
        key = {"type": "qcode", "data": "a"}
        press = mock.call("input-send-event", events=[
            {"type": "key", "data": {"down": True, "key": key}},
        ])
        release = mock.call("input-send-event", events=[
            {"type": "key", "data": {"down": False, "key": key}},
        ])
        with mock.patch.object(session, "_qmp_call", side_effect=[suspended, {}, {}]) as qmp:
            receipt = session.inject(command)
        self.assertEqual(qmp.call_args_list, [mock.call("query-status"), press, release])
        self.assertEqual(receipt["timing"], {
            "clock": "host", "hold_seconds": 0.001, "presses": 1, "completion": "events_sent",
        })
        self.assertEqual(session.events[-1]["timing"], receipt["timing"])

        def stop_after_down(name, **arguments):
            if name == "query-status":
                return suspended
            if arguments["events"][0]["data"]["down"]:
                session._stop_event.set()
            return {}

        before = len(session.events)
        with mock.patch.object(session, "_qmp_call", side_effect=stop_after_down) as qmp:
            with self.assertRaises(device_service_module.SessionCancelled):
                session.inject(command)
        self.assertEqual(qmp.call_args_list, [mock.call("query-status"), press, release])
        self.assertEqual(len(session.events), before)

    def test_other_native_board_single_button_keeps_virtual_queue_without_status_poll(self):
        session = self._stopped_session()
        session.state = "running"
        session.spec = self.service.specs["core2"]
        with mock.patch.object(session, "_qmp_call") as qmp:
            receipt = session.inject({"kind": "button", "control": "a", "settle_seconds": 0})
        qmp.assert_called_once_with("send-key", keys=[{"type": "qcode", "data": "a"}],
                                    **{"hold-time": 120})
        self.assertEqual(receipt["timing"]["completion"], "queued")

    def test_suspended_reset_waits_for_host_reset_before_deciding_to_continue(self):
        session = self._stopped_session()
        session.state = "running"
        for after in ("prelaunch", "running", "paused"):
            with self.subTest(post_reset_state=after):
                connection = session._qmp = mock.Mock(host_reset_events=10)
                statuses = iter((("suspended", 10), ("running", 10), (after, 11)))

                def qmp(command):
                    if command == "query-status":
                        status, connection.host_reset_events = next(statuses)
                        return {"return": {"status": status}}
                    return {"return": {}}

                with mock.patch.object(session, "_qmp_call", side_effect=qmp) as call:
                    self.assertTrue(session.reset()["reset"])
                expected = [
                    mock.call("query-status"), mock.call("system_reset"),
                    mock.call("query-status"), mock.call("query-status"),
                ]
                if after == "prelaunch":
                    expected.append(mock.call("cont"))
                self.assertEqual(call.call_args_list, expected)
                self.assertEqual(session.events[-1]["event"], "reset")

    def test_awake_and_operator_paused_qemu_reset_preserve_the_existing_path(self):
        session = self._stopped_session()
        session.state = "running"
        for status in ("running", "paused"):
            with self.subTest(status=status):
                replies = [{"return": {"status": status}}, {"return": {}}]
                with mock.patch.object(session, "_qmp_call", side_effect=replies) as call:
                    self.assertTrue(session.reset()["reset"])
                self.assertEqual(call.call_args_list, [
                    mock.call("query-status"), mock.call("system_reset"),
                ])

    def test_suspended_reset_neither_continues_nor_reports_success_without_ack(self):
        session = self._stopped_session()
        session.state = "running"
        session._qmp = mock.Mock(host_reset_events=10)
        before = len(session.events)
        replies = [{"return": {"status": "suspended"}}, {"return": {}}]
        with (
            mock.patch.object(session, "_qmp_call", side_effect=replies) as call,
            mock.patch.object(device_service_module, "QMP_COMMAND_TIMEOUT", 0),
        ):
            with self.assertRaises(ServiceError) as caught:
                session.reset()
        self.assertEqual((caught.exception.code, caught.exception.status), ("qmp_timeout", 504))
        self.assertEqual(call.call_args_list, [
            mock.call("query-status"), mock.call("system_reset"),
        ])
        self.assertEqual(len(session.events), before)

    def test_qmp_parser_counts_only_host_system_reset_events(self):
        connection = object.__new__(device_service_module.QMP)
        connection.sock = mock.Mock()
        connection.host_reset_events = 2
        connection.readline = mock.Mock(side_effect=[
            b'{"event":"RESET","data":{"guest":true,"reason":"guest-reset"}}',
            b'{"event":"RESET","data":{"guest":false,"reason":"host-qmp-system-reset"}}',
            b'{"return":{"status":"prelaunch"}}',
        ])
        self.assertEqual(connection.cmd("query-status"), {"return": {"status": "prelaunch"}})
        self.assertEqual(connection.host_reset_events, 3)

    def test_semantic_button_chord_groups_edges_and_releases_on_cancel(self):
        session = self._stopped_session()
        session.state = "running"
        qmp_events = []
        def qmp(name, *, events):
            self.assertEqual(name, "input-send-event")
            qmp_events.append([(e["data"]["key"]["data"], e["data"]["down"]) for e in events])
            if len(qmp_events) == 1:
                session._stop_event.set()
        before = len(session.events)
        with mock.patch.object(session, "_qmp_call", side_effect=qmp):
            with self.assertRaises(device_service_module.SessionCancelled):
                session.inject({"kind": "chord", "keys": ["a", "b"]})
        self.assertEqual(qmp_events, [[("a", True), ("b", True)], [("b", False), ("a", False)]])
        self.assertEqual(len(session.events), before)

    def test_semantic_keyboard_maps_fn_to_the_board_and_rejects_stale_adv(self):
        session = self._stopped_session()
        session.state = "running"
        session.spec = self.service.specs["cardputer"]
        request = {"kind": "chord", "keys": ["fn", "semicolon"], "seconds": 0.001, "settle_seconds": 0}
        with mock.patch.object(session, "_qmp_call") as qmp:
            session.inject(request)
            keys = [e["data"]["key"]["data"] for e in qmp.call_args_list[0].kwargs["events"]]
            self.assertEqual(keys, ["menu", "semicolon"])
        session.spec = self.service.specs["cardputer-adv"]
        with mock.patch.object(session, "_qmp_call", return_value={"return": []}) as qmp:
            with self.assertRaises(ServiceError) as unsupported:
                session.inject(request)
            self.assertEqual(unsupported.exception.code, "unsupported_input")
            qmp.assert_called_once_with("qom-list", path="/machine")
        with mock.patch.object(session, "_qmp_call",
                               side_effect=[{"return": [{"name": "keyboard-full-map"}]}, {"return": True}, {}, {}]) as qmp:
            session.inject(request)
            keys = [e["data"]["key"]["data"] for e in qmp.call_args_list[2].kwargs["events"]]
            self.assertEqual(keys, ["compose", "semicolon"])

    def test_semantic_rejects_alias_collisions_and_unavailable_model_controls(self):
        session = self._stopped_session()
        session.state = "running"
        for model, payload, code in (
            ("core2", {"kind": "chord", "keys": ["a", "b"]}, "unsupported_input"),
            ("cardputer-adv", {"kind": "chord", "keys": ["shift", "shift_r"]}, "invalid_input"),
            ("cardputer-adv", {"kind": "button", "control": "boot"}, "unsupported_input"),
            ("sticks3", {"kind": "touch", "action": "hold", "seconds": 1}, "unsupported_input"),
            ("sticks3", {"kind": "encoder", "delta": 1}, "unsupported_input"),
        ):
            session.spec = self.service.specs[model]
            with self.subTest(model=model, payload=payload), mock.patch.object(session, "_qmp_call") as qmp:
                with self.assertRaises(ServiceError) as error:
                    session.inject(payload)
                self.assertEqual(error.exception.code, code)
                qmp.assert_not_called()

    def test_semantic_encoder_forwards_pace_and_rejects_explicit_null(self):
        session = self._stopped_session()
        session.state = "running"
        session.spec = self.service.specs["dial"]
        with mock.patch.object(device_service_module, "rotate_encoder",
                               return_value={"delta": 3, "edge_period_ms": 50}) as rotate:
            request = {"kind": "encoder", "delta": 3, "edge_period_ms": 50, "settle_seconds": 0}
            result = session.inject(request)
            self.assertEqual(result["controller"], {"delta": 3, "edge_period_ms": 50})
            rotate.assert_called_once_with(session, 3, edge_period_ms=50)
            with self.assertRaises(ServiceError) as error:
                session.inject({**request, "edge_period_ms": None})
            self.assertEqual(error.exception.code, "invalid_input")
            self.assertEqual(rotate.call_count, 1)

    def test_semantic_touch_double_click_sends_two_pointer_press_release_pairs(self):
        session = self._stopped_session()
        session.state = "running"
        session.spec = self.service.specs["core2"]
        with mock.patch.object(session._stop_event, "wait"), mock.patch.object(session, "_qmp_call") as qmp:
            result = session.inject({"kind": "touch", "action": "double_click", "x": 50, "y": 60})
        self.assertEqual([row.kwargs["events"][-1]["data"]["down"] for row in qmp.call_args_list],
                         [True, False, True, False])
        self.assertEqual((result["timing"]["clock"], result["timing"]["presses"]), ("host", 2))

    def test_physical_key_down_and_up_are_distinct_qmp_events(self):
        session = self._stopped_session()
        session.state = "running"

        class FakeProcess:
            def poll(self):
                return None

        class RecordingQMP:
            def __init__(self):
                self.calls = []
                self.sock = mock.Mock()

            def cmd(self, name, **arguments):
                self.calls.append((name, arguments))
                return {"return": {}}

        qmp = RecordingQMP()
        session._proc = FakeProcess()
        session._qmp = qmp
        session.inject({"kind": "key", "key": "a", "action": "down"})
        session.inject({"kind": "key", "key": "a", "action": "up"})

        key_events = [
            call[1]["events"][0]["data"]["down"]
            for call in qmp.calls
            if call[0] == "input-send-event"
        ]
        self.assertEqual(key_events, [True, False])
        input_events = [
            event["spec"] for event in session.events if event["event"] == "input"
        ]
        self.assertEqual(input_events, ["keydown:a", "keyup:a"])
        session.state = "stopped"
        session._proc = None
        session._qmp = None

    def test_qmp_command_read_honors_socket_timeout(self):
        socket_path = Path(self.tmp.name) / "qmp-timeout.sock"
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(str(socket_path))
        server.listen(1)

        def serve():
            connection, _ = server.accept()
            try:
                connection.sendall(b'{"QMP":{"version":{}}}\n')
                connection.recv(4096)
                connection.sendall(b'{"return":{}}\n')
                connection.recv(4096)
                threading.Event().wait(0.5)
            finally:
                connection.close()

        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        qmp = QMP(socket_path, timeout=0.1)
        try:
            with self.assertRaises(TimeoutError):
                qmp.cmd("screendump", filename="never-created.ppm")
        finally:
            qmp.close()
            server.close()
            thread.join(timeout=1)

    def test_sticks3_device_state_probe_and_persisted_fallback(self):
        session = self._stopped_session()
        session.state = "running"

        class FakeProcess:
            def poll(self):
                return None

        class FakeSocket:
            def settimeout(self, timeout):
                self.timeout = timeout

        class StateQMP:
            def __init__(self):
                self.sock = FakeSocket()
                self.values = {
                    ("/machine/m5pm1", "vbat-mv"): 4000,
                    ("/machine/m5pm1", "vin-mv"): 5000,
                    ("/machine/m5pm1", "vinout-mv"): 5000,
                    ("/machine/m5pm1", "charging"): False,
                    ("/machine/m5pm1", "temperature-c"): 25,
                    ("/machine/m5pm1", "pa-enabled"): True,
                    ("/machine/m5pm1", "gpio-input-bits"): 31,
                    ("/machine/bmi270", "accel-x"): 0,
                    ("/machine/bmi270", "accel-y"): 0,
                    ("/machine/bmi270", "accel-z"): 1,
                    ("/machine/bmi270", "gyro-x"): 0,
                    ("/machine/bmi270", "gyro-y"): 0,
                    ("/machine/bmi270", "gyro-z"): 0,
                }

            def cmd(self, name, **arguments):
                self.assert_name = name
                return {
                    "return": self.values[
                        (arguments["path"], arguments["property"])
                    ]
                }

            def close(self):
                pass

        session._proc = FakeProcess()
        session._qmp = StateQMP()
        live = session.device_state()
        self.assertTrue(live["available"])
        self.assertEqual(live["source"], "live")
        self.assertEqual(
            live["components"]["power"]["properties"]["vbat-mv"], 4000
        )
        self.assertEqual(
            live["components"]["imu"]["properties"]["accel-z"], 1
        )
        self.assertTrue(session.snapshot()["last_device_state_available"])

        session.state = "stopped"
        session._qmp = None
        session._proc = None
        persisted = session.device_state()
        self.assertTrue(persisted["available"])
        self.assertEqual(persisted["source"], "persisted")
        self.assertEqual(
            persisted["components"]["power"]["properties"]["pa-enabled"], True
        )

    def test_serial_read_is_bounded_to_requested_window(self):
        session = self._stopped_session()
        prefix_size = 16 * 1024 * 1024
        tail = "中文尾\n".encode() + b"\xff"
        with session.serial0.open("wb") as stream:
            stream.seek(prefix_size)
            stream.write(tail)
        original_open = Path.open
        reads = []

        class BoundedStream:
            def __init__(self, stream):
                self.stream = stream

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return self.stream.__exit__(*args)

            def __getattr__(self, name):
                return getattr(self.stream, name)

            def read(self, size=-1):
                if not 0 <= size <= 5:
                    raise AssertionError("serial polling must not read the whole log")
                reads.append(size)
                return self.stream.read(size)

        def opened(path, *args, **kwargs):
            stream = original_open(path, *args, **kwargs)
            return BoundedStream(stream) if path == session.serial0 else stream

        # An arbitrary byte offset still has the documented replacement decode;
        # bounded I/O does not silently introduce a different text cursor.
        with mock.patch.object(Path, "open", autospec=True, side_effect=opened):
            result = session.serial_read(prefix_size + 2, 5)
        self.assertEqual(reads, [5])
        self.assertEqual(result, {"session_id": session.id, "channel": "console",
                         "offset": prefix_size + 2, "next_offset": prefix_size + 7,
                         "data": tail[2:7].decode("utf-8", errors="replace"), "bytes": 5,
                         "serial_epoch": 0})

    def test_serial_read_keeps_empty_clamping_and_stopped_history_contract(self):
        session = self._stopped_session()
        session.serial0.write_bytes(b"abc")
        self.assertEqual(session.state, "stopped")
        self.assertEqual(session.serial_read(-10, 0), {
            "session_id": session.id, "channel": "console", "offset": 0, "next_offset": 1,
            "data": "a", "bytes": 1, "serial_epoch": 0})
        self.assertEqual(session.serial_read(100, 5), {
            "session_id": session.id, "channel": "console", "offset": 3, "next_offset": 3,
            "data": "", "bytes": 0, "serial_epoch": 0})
        session.serial0.write_bytes(b"")
        self.assertEqual(session.serial_read(100)["next_offset"], 0)
        session.serial0.unlink()
        self.assertEqual(session.serial_read(37), {
            "session_id": session.id, "channel": "console", "offset": 37, "next_offset": 37,
            "data": "", "bytes": 0, "serial_epoch": 0})

    def test_serial_readiness_and_evidence_bundle(self):
        session = self._stopped_session()
        session.state = "running"
        result = session.wait_ready(
            {
                "timeout_seconds": 1,
                "ready": {
                    "serial_markers": ["ready"],
                    "require_all": True,
                },
            }
        )
        self.assertTrue(result["ready"])
        bundle = session.evidence_bundle({"manifest", "serial", "flash"})
        with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
            self.assertIn("manifest.json", archive.namelist())
            self.assertIn("serial.log", archive.namelist())
            self.assertIn("flash/virtual-flash.bin", archive.namelist())
            crash = json.loads(archive.read("diagnostics/crash.json"))
            self.assertEqual(crash["status"], "no_evidence")
            self.assertEqual(crash["firmware_sha256"], session.firmware_sha)

    def test_crash_uart_dump_admission_is_bound_to_qualified_native_routes(self):
        session = self._stopped_session()
        elf = self.service.upload_artifact(b"unmatched receipt test", name="test.elf")
        for board, runtime, chip, capture in (
            ("cardputer-adv", "qemu", 0x0009, True),
            ("cardputer-adv", "qemu-wifi", None, False),
            ("sticks3", "qemu", None, False),
            ("core2", "qemu", 0x0000, True),
            ("nesso-n1", "qemu", 0x000D, True),
            ("nesso-n1", "qemu-wifi", None, False),
            ("nanoc6", "qemu", 0x000D, False),
        ):
            with self.subTest(board=board, runtime=runtime), mock.patch.object(
                device_service_module, "crash_console_observations",
                wraps=device_service_module.crash_console_observations,
            ) as collect:
                session.spec = self.service.specs[board]
                session.runtime = runtime
                session.crash_diagnostics(elf["artifact_id"])
                self.assertEqual(collect.call_args.kwargs["core_dump_chip_id"], chip)
                self.assertEqual(callable(collect.call_args.kwargs["capture_task_core"]), capture)

    def test_crash_diagnostics_retains_independent_backend_evidence(self):
        session = self._stopped_session()
        session.serial0.unlink()
        session.stderr_path.write_text("backend loader started\n")
        crash = session.crash_diagnostics()
        self.assertEqual(crash["status"], "observation_unavailable")
        self.assertEqual(crash["elf"]["status"], "not_uploaded")
        session.stderr_path.write_text(
            "[WARN cpu::execute] Illegal instruction 0x00000000 at PC=0x4FF10F12 hart=1 priv=Machine\n"
        )
        crash = session.crash_diagnostics()
        self.assertEqual(crash["status"], "observed")
        self.assertIsNone(crash["panic"])
        self.assertEqual(crash["backend_observations"][0]["pc"], "0x4ff10f12")

    BOOT_MIRROR = (
        b"ESP-ROM:esp32s3-20210327\n"
        b"Build:Mar 27 2021\n"
        b"rst:0x1 (POWERON),boot:0x8 (SPI_FAST_FLASH_BOOT)\n"
        b"entry 0x403c98d4\n"
    )

    def _mirrored_session(self):
        session = self._stopped_session()
        session.board = self.service._esp32sim_board("atoms3r")
        # serial0 keeps the merged console stream; the per-source logs are what
        # crash analysis deduplicates.
        session.serial0.write_bytes(self.BOOT_MIRROR + self.BOOT_MIRROR)
        (session.dir / "uart0.log").write_bytes(self.BOOT_MIRROR)
        (session.dir / "usb-serial-jtag.log").write_bytes(self.BOOT_MIRROR)
        return session

    def test_mirrored_boot_on_two_consoles_counts_once_and_is_not_a_crash(self):
        session = self._mirrored_session()
        crash = session.crash_diagnostics()
        self.assertEqual(crash["status"], "no_evidence")
        self.assertIsNone(crash["panic"])
        self.assertEqual(crash["boot"]["rom_banners"], 1)
        self.assertEqual(crash["boot"]["reset_reports"],
                         [{"code": "0x1", "reason": "POWERON"}])
        self.assertEqual(crash["boot_by_source"], {
            "uart0": {"rom_banners": 1, "idf_banners": 0, "reboot_requests": 0, "reset_reports": 1},
            "usb_serial_jtag": {"rom_banners": 1, "idf_banners": 0, "reboot_requests": 0, "reset_reports": 1},
        })
        self.assertEqual(crash["sources"]["console"]["bytes"], 2 * len(self.BOOT_MIRROR))
        self.assertEqual(crash["sources"]["uart0"]["bytes"], len(self.BOOT_MIRROR))
        self.assertEqual(crash["sources"]["usb_serial_jtag"]["status"], "available")
        with zipfile.ZipFile(io.BytesIO(session.evidence_bundle({"serial"}))) as archive:
            self.assertEqual(json.loads(archive.read("diagnostics/crash.json")), crash)
            self.assertIn("uart0.log", archive.namelist())
            self.assertIn("usb-serial-jtag.log", archive.namelist())

    def test_real_second_reset_on_one_console_is_still_a_boot_loop(self):
        session = self._mirrored_session()
        session.serial0.write_bytes(self.BOOT_MIRROR * 3)
        (session.dir / "uart0.log").write_bytes(self.BOOT_MIRROR + self.BOOT_MIRROR)
        crash = session.crash_diagnostics()
        self.assertEqual(crash["status"], "observed")
        self.assertEqual(crash["boot"]["rom_banners"], 2)
        self.assertEqual(len(crash["boot"]["reset_reports"]), 2)
        self.assertEqual(crash["boot_by_source"]["uart0"]["rom_banners"], 2)
        self.assertEqual(crash["boot_by_source"]["usb_serial_jtag"]["rom_banners"], 1)

    def test_panic_followed_by_reboot_is_detected_across_mirrored_streams(self):
        session = self._mirrored_session()
        panic = (
            b"Guru Meditation Error: Core 0 panic'ed (LoadProhibited). Exception was unhandled.\n"
            b"Core  0 register dump:\n"
            b"PC      : 0x42001234\n"
            b"ELF file SHA256: 1916d0ba9\n"
            b"Rebooting...\n"
        )
        session.serial0.write_bytes(panic + self.BOOT_MIRROR + self.BOOT_MIRROR)
        (session.dir / "uart0.log").write_bytes(panic + self.BOOT_MIRROR)
        crash = session.crash_diagnostics()
        self.assertEqual(crash["status"], "observed")
        self.assertEqual(crash["panic"]["kind"], "panic")
        self.assertEqual(crash["panic"]["core"], 0)
        self.assertEqual(crash["boot"]["rom_banners"], 1)
        self.assertEqual(crash["panic_count"], 1)
        self.assertEqual(crash["cpus"][0]["pc"], "0x42001234")

    def test_native_tcp_egress_metadata_is_bounded_and_kept_in_session_evidence(self):
        firmware = self.service.state_dir / "egress-test.bin"
        firmware.write_bytes(b"\xff" * 1024)
        session = Esp32SimDeviceSession(
            self.service, session_id="c" * 32, spec=self.service.specs["chain-captain"],
            firmware_id="f" * 64, firmware_path=firmware, firmware_sha="f" * 64,
            firmware_source="uploaded", source_artifacts=[], ttl_seconds=60,
            ready_marker=None, ready_timeout=10, ready_conditions=None,
            runtime="esp32sim", initial_state="stopped",
            network_config={"profile": "esp32sim-sta", "mode": "allowlist", "policy": {}},
        )
        session.flash_info = {"runtime_identity": {"service_features": ["tcp-egress-audit"]}}
        self.service._sessions[session.id] = session
        sample = {
            "guest_us": 1234, "dest_ip": "192.0.2.3", "dest_port": 443,
            "dns_names": ["download.example", "other.example"], "decision": "denied",
            "reason": "tuple_not_allowlisted", "payload": "must not be retained",
        }
        session._receive_text({"t": "tcp-egress", "allowed": 0, "denied": 35, "attempts": [sample] * 32})
        session._receive_text({"t": "tcp-egress", "allowed": 0, "denied": 36, "attempts": [sample]})
        session._receive_text({"t": "tcp-egress", "allowed": 0, "denied": 41, "attempts": []})
        session._receive_text({"t": "tcp-egress", "allowed": 0, "denied": 40, "attempts": []})
        events = self.service.session_events(session.id)["events"]
        attempts = [event for event in events if event["event"] == "tcp_egress"]
        self.assertEqual(len(attempts), 32)
        self.assertEqual(attempts[0]["dns_names"], sample["dns_names"])
        self.assertNotIn("payload", attempts[0])
        self.assertEqual(events[-1]["event"], "tcp_egress_summary")
        self.assertEqual(events[-1]["omitted"], {"allowed": 0, "denied": 9})
        self.assertEqual(len(session.events), 1)
        bundle = session.evidence_bundle({"manifest", "network"})
        with zipfile.ZipFile(io.BytesIO(bundle)) as evidence:
            self.assertEqual(json.loads(evidence.read("network/tcp-egress.json"))["events"], events[1:])
            self.assertNotIn("network/capture.pcap", evidence.namelist())
        with mock.patch.object(DeviceSession, "_runtime_permission_allowed",
                               lambda _, operation: operation != "serial.read"):
            self.assertEqual(session.visible_events(), session.events)
            with zipfile.ZipFile(io.BytesIO(session.evidence_bundle({"manifest", "network"}))) as evidence:
                self.assertNotIn("network/tcp-egress.json", evidence.namelist())

    def test_native_push_download_hint_requires_exact_audit_and_serial_permission(self):
        runtime = device_service_module.esp32sim
        firmware = self.service.state_dir / "egress-hint-test.bin"
        firmware.write_bytes(b"\xff" * 1024)
        cloud = {"state": "granted"}
        endpoints = [{"name": "uiflow2.m5stack.com", "protocol": "tcp", "port": 1883}]
        session = Esp32SimDeviceSession(
            self.service, session_id="c" * 32, spec=self.service.specs["chain-captain"],
            firmware_id="f" * 64, firmware_path=firmware, firmware_sha="f" * 64,
            firmware_source="uploaded", source_artifacts=[], ttl_seconds=60,
            ready_marker=None, ready_timeout=10, ready_conditions=None,
            runtime="esp32sim", initial_state="stopped",
            network_config={"profile": "esp32sim-sta", "mode": "allowlist", "cloud_egress": cloud,
                            "policy": {"endpoints": endpoints}},
        )
        session.flash_info = {"runtime_identity": {"service_features": [runtime.TCP_EGRESS_AUDIT_FEATURE]}}
        host = runtime.UIFLOW_PUSH_DOWNLOAD_HOST
        field = "uiflow_push_download_blocked"
        denied = {"guest_us": 1, "dest_ip": "192.0.2.3", "dest_port": 443, "dns_names": [host],
                  "decision": "denied", "reason": "tuple_not_allowlisted"}
        other = "other.example"
        negatives = [denied | {"dns_names": [other]}, denied | {"dns_names": [other, host]},
                     denied | {"dest_port": 444}, denied | {"reason": "sni_mismatch"}]
        for count, row in enumerate(negatives, start=1):
            with self.subTest(row=row):
                session._receive_text({"t": "tcp-egress", "allowed": 0, "denied": count, "attempts": [row]})
                self.assertNotIn(field, session.snapshot())

        recent = denied | {"dns_names": [host, other]}
        session._receive_text({"t": "tcp-egress", "allowed": 0, "denied": len(negatives) + 1, "attempts": [recent]})
        self.assertIs(session.snapshot()[field], True)
        with mock.patch.object(DeviceSession, "_runtime_permission_allowed",
                               lambda _, operation: operation != "serial.read"):
            self.assertNotIn(field, session.snapshot())
        session.network_config["policy"]["endpoints"] = [*endpoints, {"name": host, "protocol": "tcp", "port": 443}]
        self.assertNotIn(field, session.snapshot())
        session.network_config["policy"]["endpoints"] = endpoints
        session.network_config["cloud_egress"] = {"state": "denied", "reason": "unrecognized_image"}
        self.assertNotIn(field, session.snapshot())

    def test_native_push_download_requires_owner_and_official_cloud_grant(self):
        runtime = device_service_module.esp32sim
        firmware = self.service.state_dir / "push-download-control.bin"
        firmware.write_bytes(b"\xff" * 1024)
        broker = {"name": "uiflow2.m5stack.com", "protocol": "tcp", "port": 1883, "address": "93.184.215.14"}
        session_args = dict(
            spec=self.service.specs["chain-captain"], runtime="esp32sim",
            firmware_id="f" * 64, firmware_path=firmware, firmware_sha="f" * 64,
            firmware_source="uploaded", source_artifacts=[], ttl_seconds=60,
            ready_marker=None, ready_timeout=10, ready_conditions=None,
            initial_state="running", session_owner_digest=device_service_module.workbench_digest("Bearer creator"),
        )
        session = Esp32SimDeviceSession(
            self.service, session_id="c" * 32, **session_args,
            network_config={"profile": "esp32sim-sta", "mode": "allowlist", "cloud_egress": {"state": "granted"},
                            "policy": {"grants": [broker], "unresolved_names": ["unresolved.example"]}},
        )
        session.flash_info = {"runtime_identity": {"service_features": [
            runtime.TCP_EGRESS_AUDIT_FEATURE, runtime.UIFLOW_PUSH_DOWNLOAD_FEATURE,
        ]}}
        control = session.control = mock.Mock()
        def observation(reset_count, enabled, active=True):
            session._receive_text({"t": "cloud-egress", "active": active,
                                   "reset_count": reset_count, "push_download": enabled})

        def command(_, args):
            generation, action, *_ = args
            enabled = action == "on"
            if generation == 0:
                # The guest reset before the runtime received this command. Retrying
                # with the scheduler's new generation must be explicit.
                observation(1, False)
                return {"value": {"reset_count": 1, "applied": False, "enabled": False}}
            observation(generation, enabled)
            if generation == 1:
                # The reader delivered the next reboot before the HTTP thread resumed
                # from the old acknowledgement. The old reply must not rewrite state.
                observation(2, enabled)
            return {"value": {"reset_count": generation, "applied": True, "enabled": enabled}}

        control.request.side_effect = command
        toggle = lambda enabled: session.set_uiflow_push_download({"enabled": enabled}, owner="Bearer creator")
        owner_view = lambda s: s.owner_session_view(s.snapshot(), "Bearer creator")
        self.assertIs(owner_view(session)["uiflow_push_download"], False)
        for owner in ("Bearer another", ""):
            with self.assertRaises(ServiceError) as failure:
                session.set_uiflow_push_download({"enabled": True}, owner=owner)
            self.assertEqual((failure.exception.status, failure.exception.code), (403, "session_owner_required"))
        with self.assertRaises(ServiceError) as failure:
            toggle("true")
        self.assertEqual(failure.exception.status, 400)
        session.network_config["cloud_egress"] = {"state": "denied", "reason": "unrecognized_image"}
        with self.assertRaises(ServiceError) as failure:
            toggle(True)
        self.assertEqual((failure.exception.status, failure.exception.code), (409, "uiflow_push_download_unavailable"))
        control.request.assert_not_called()

        session.network_config["cloud_egress"] = {"state": "granted"}
        policy = session.network_config["policy"]
        policy["grants"] = [broker] * 31
        with self.assertRaises(ServiceError) as failure:
            toggle(True)
        self.assertEqual(failure.exception.code, "grant_budget_exhausted")
        control.request.assert_not_called()
        policy["grants"] = [broker]
        with mock.patch.object(runtime, "pin_cloud_egress", return_value=(
            {"grants": [{"address": "93.184.215.14"}]}, {},
        )) as bind:
            self.assertIs(toggle(True)["uiflow_push_download"], True)
            self.assertIs(toggle(True)["uiflow_push_download"], True)
        bind.assert_called_once_with([runtime.cloud_push_download_endpoint()], max_grants=30)
        self.assertEqual(policy["grants"], [broker])
        self.assertIs(owner_view(session)["uiflow_push_download"], True)
        self.assertNotIn("uiflow_push_download", session._session_record())
        self.assertEqual(session._session_record()["session_owner_digest"], session_args["session_owner_digest"])
        self.assertNotIn("session_owner_digest", session.snapshot())
        fresh = Esp32SimDeviceSession(
            self.service, session_id="b" * 32, network_config=session.network_config, **session_args,
        )
        fresh.flash_info = session.flash_info
        self.assertIs(owner_view(fresh)["uiflow_push_download"], False)
        fresh.network_config = dict(session.network_config)
        fresh._receive_text({"t": "cloud-egress", "active": True, "reset_count": 1, "push_download": True})
        fresh._receive_text({"t": "cloud-egress", "active": False, "reset_count": 1, "push_download": False})
        fresh._receive_text({"t": "cloud-egress", "active": False, "reset_count": 2, "push_download": False})
        self.assertEqual(fresh._uiflow_push_download_state, (2, False))
        self.assertNotIn("uiflow_push_download", owner_view(fresh))
        self.assertIn("uiflow_push_download_revoked", [row["event"] for row in fresh.visible_events()])
        self.assertIs(toggle(False)["uiflow_push_download"], False)
        self.assertEqual(control.request.call_args_list, [
            mock.call(runtime.UIFLOW_PUSH_DOWNLOAD_FEATURE, (0, "on", "93.184.215.14")),
            mock.call(runtime.UIFLOW_PUSH_DOWNLOAD_FEATURE, (1, "on", "93.184.215.14")),
            mock.call(runtime.UIFLOW_PUSH_DOWNLOAD_FEATURE, (2, "off")),
        ])
        changes = [row for row in session.visible_events() if row["event"] == "uiflow_push_download_changed"]
        reboots = [row for row in session.visible_events() if row["event"] == "uiflow_push_download_reboot"]
        self.assertEqual([(row["reset_count"], row["enabled"]) for row in reboots], [(1, False), (2, True)])
        self.assertEqual([row["enabled"] for row in changes], [True, False])
        self.assertTrue(all(row["at"] and row["risk"] == "oss_http_host_bucket_routing" for row in changes))
        with zipfile.ZipFile(io.BytesIO(session.evidence_bundle({"manifest", "network"}))) as evidence:
            self.assertEqual(json.loads(evidence.read("network/tcp-egress.json"))["events"],
                             [reboots[0], changes[0], reboots[1], changes[1]])
        control.request.side_effect = ServiceError("runtime_control_unavailable", "ack lost", 503)
        with mock.patch.object(runtime, "pin_cloud_egress", return_value=(
            {"grants": [{"address": "93.184.215.14"}]}, {},
        )), mock.patch.object(session, "stop") as stop, self.assertRaises(ServiceError) as failure:
            toggle(True)
        self.assertEqual(failure.exception.code, "runtime_control_unavailable")
        self.assertTrue(session._stop_event.is_set())
        stop.assert_called_once()
        self.assertEqual([row for row in session.visible_events() if row["event"] == "uiflow_push_download_changed"], changes)

    def test_native_tcp_egress_flushes_pending_counts_before_export_and_stop(self):
        firmware = self.service.state_dir / "egress-flush.bin"
        firmware.write_bytes(b"\xff" * 1024)
        for export_first in (True, False):
            with self.subTest(export_first=export_first):
                session = Esp32SimDeviceSession(
                    self.service, session_id=("d" if export_first else "e") * 32,
                    spec=self.service.specs["chain-captain"], firmware_id="f" * 64,
                    firmware_path=firmware, firmware_sha="f" * 64, firmware_source="uploaded",
                    source_artifacts=[], ttl_seconds=60, ready_marker=None, ready_timeout=10,
                    ready_conditions=None, runtime="esp32sim", initial_state="running",
                    network_config={"profile": "esp32sim-sta", "mode": "restricted", "policy": {}},
                )
                session.flash_info = {"runtime_identity": {"service_features": [
                    "tcp-egress-audit", "tcp-egress-flush",
                ]}}
                sample = {
                    "guest_us": 1234, "dest_ip": "192.0.2.3", "dest_port": 443,
                    "dns_names": [], "decision": "denied", "reason": "restricted_network",
                }
                session._receive_text({"t": "tcp-egress", "allowed": 0, "denied": 32, "attempts": [sample] * 32})

                def flush(op):
                    self.assertEqual(op, "tcp-egress-flush")
                    session._receive_text({"t": "tcp-egress", "allowed": 0, "denied": 36, "attempts": []})
                    return {"ok": True}

                control = mock.Mock(closed=False, poweroff_frame=None)
                control.request.side_effect = flush
                session.control = control
                self.assertEqual(session.visible_events()[-1]["denied"], 32)
                if export_first:
                    with zipfile.ZipFile(io.BytesIO(session.evidence_bundle({"manifest", "network"}))) as bundle:
                        audit = json.loads(bundle.read("network/tcp-egress.json"))["events"][-1]
                        self.assertEqual(audit["denied"], 36)
                        self.assertEqual(audit["omitted"], {"allowed": 0, "denied": 4})
                with mock.patch.object(session, "frame_metrics"), mock.patch.object(session, "device_state"):
                    self.assertEqual(session.stop()["state"], "stopped")
                self.assertEqual(control.method_calls, [mock.call.request("tcp-egress-flush")] *
                                 (2 if export_first else 1) + [mock.call.close()])
                summary = next(event for event in session.visible_events() if event["event"] == "tcp_egress_summary")
                self.assertEqual(summary["denied"], 36)
                self.assertEqual(summary["omitted"], {"allowed": 0, "denied": 4})

    def test_native_tcp_egress_records_incomplete_history_without_a_flush_ack(self):
        firmware = self.service.state_dir / "egress-interrupted.bin"
        firmware.write_bytes(b"\xff" * 1024)
        cases = [
            ("missing", "runtime_control_closed"),
            ("closed", "runtime_control_closed"),
            ("timeout", "runtime_control_timeout"),
            ("exited", "runtime_control_closed"),
        ]
        for index, (case, reason) in enumerate(cases):
            with self.subTest(case=case):
                session = Esp32SimDeviceSession(
                    self.service, session_id=str(index) * 32, spec=self.service.specs["chain-captain"],
                    firmware_id="f" * 64, firmware_path=firmware, firmware_sha="f" * 64,
                    firmware_source="uploaded", source_artifacts=[], ttl_seconds=60,
                    ready_marker=None, ready_timeout=10, ready_conditions=None,
                    runtime="esp32sim", initial_state="running",
                    network_config={"profile": "esp32sim-sta", "mode": "restricted", "policy": {}},
                )
                session.flash_info = {"runtime_identity": {"service_features": [
                    "tcp-egress-audit", "tcp-egress-flush",
                ]}}
                if case != "missing":
                    session.control = mock.Mock(closed=case != "timeout", poweroff_frame=None)
                    session.control.request.side_effect = ServiceError(reason, "No flush ACK", 503)
                    session._receive_text({"t": "tcp-egress", "allowed": 0, "denied": 32, "attempts": []})
                if case == "exited":
                    session._handle_process_exit(-9)
                    self.assertEqual(session.state, "failed")
                with mock.patch.object(session, "frame_metrics"), mock.patch.object(session, "device_state"):
                    session.stop()
                    session.stop()
                events = session.visible_events()
                failures = [row for row in events if row["event"] == "tcp_egress_flush_failed"]
                self.assertEqual(len(failures), 1)
                self.assertEqual(failures[0]["reason"], reason)
                summary = next(row for row in events if row["event"] == "tcp_egress_summary")
                self.assertIs(summary["complete"], False)
                self.assertEqual(summary.get("denied"), None if case == "missing" else 32)
                with zipfile.ZipFile(io.BytesIO(session.evidence_bundle({"manifest", "network"}))) as bundle:
                    self.assertEqual(json.loads(bundle.read("network/tcp-egress.json"))["events"],
                                     [failures[0], summary])

    def test_esp32sim_console_keeps_serial0_merged_and_retains_each_source(self):
        def session_for(device, session_id):
            firmware = self.service.state_dir / f"firmware-{session_id}.bin"
            firmware.write_bytes(b"\xff" * 1024)
            session = Esp32SimDeviceSession(
                self.service, session_id=session_id, spec=self.service.specs[device],
                firmware_id="f" * 64, firmware_path=firmware, firmware_sha="f" * 64,
                firmware_source="uploaded", source_artifacts=["e" * 64], ttl_seconds=60,
                ready_marker=None, ready_timeout=10, ready_conditions=None,
            )
            self.service._sessions[session.id] = session
            return session

        session = session_for("atoms3r", "c" * 32)
        session._receive_text({"t": "serial", "src": "uart0", "data": "uart\n"})
        session._receive_text({"t": "serial", "src": "usb", "data": "usb\n"})
        self.assertEqual(session.serial0.read_bytes(), b"uart\nusb\n")
        self.assertEqual((session.dir / "uart0.log").read_bytes(), b"uart\n")
        self.assertEqual((session.dir / "usb-serial-jtag.log").read_bytes(), b"usb\n")
        classic = session_for("core2", "d" * 32)
        classic._receive_text({"t": "serial", "src": "uart0", "data": "uart\n"})
        self.assertEqual(classic.serial0.read_bytes(), b"uart\n")
        self.assertFalse((classic.dir / "uart0.log").exists())

    def test_application_load_observation_is_not_crash_or_readiness_and_survives_zip(self):
        session = self._stopped_session()
        session.serial0.write_bytes(
            b"ESP-ROM:esp32p4-test\nrst:0x1 (POWERON)\n"
            b"I (610) boot: Loaded app from partition at offset 0x10000\n"
        )
        crash = session.crash_diagnostics()
        self.assertEqual(crash["status"], "no_evidence")
        self.assertIsNone(crash["panic"])
        self.assertEqual(crash["boot"]["application_load_count"], 1)
        self.assertEqual(crash["boot"]["application_loads"][0]["offset"], 65536)
        self.assertNotIn("ready", crash)
        self.assertEqual(session.state, "stopped")
        with zipfile.ZipFile(io.BytesIO(session.evidence_bundle({"serial"}))) as archive:
            self.assertEqual(json.loads(archive.read("diagnostics/crash.json")), crash)
            raw = archive.read("serial.log")
            self.assertEqual(crash["sources"]["console"]["sha256"], hashlib.sha256(raw).hexdigest())

    def test_conflicting_write_receipt_preserves_failure_and_same_zip_reports(self):
        session = self._stopped_session()
        session.serial0.write_bytes(
            b"ESP-ROM:esp32p4-test\n"
            b"I (39) esp_core_dump_flash: Save core dump to flash...\n"
            b"E (39) esp_core_dump_common: Core dump write failed with error=-1\n"
            b"I (39) esp_core_dump_flash: Core dump has been saved to flash.\n"
            b"ESP-ROM:esp32p4-next\n"
        )
        crash = session.crash_diagnostics()
        self.assertEqual(crash["status"], "observed")
        self.assertIsNone(crash["panic"])
        dump = crash["core_dump"]
        self.assertEqual(dump["status"], "write_failed")
        self.assertTrue(dump["last_terminal_write_attempt"]["saved_reported"])
        self.assertTrue(dump["last_terminal_write_attempt"]["conflicting_reports"])
        with zipfile.ZipFile(io.BytesIO(session.evidence_bundle({"serial"}))) as archive:
            self.assertEqual(json.loads(archive.read("diagnostics/crash.json")), crash)

    def test_crash_prefix_observation_preserves_latest_status_in_same_evidence_zip(self):
        session = self._stopped_session()
        session.serial0.write_bytes(
            b"assert failed: synthetic earlier panic\n"
            b"ELF file SHA256: 1916d0ba9\n"
            + (b"synthetic console text " * 24 + b"\n") * 1200
        )
        crash = session.crash_diagnostics()
        self.assertEqual(crash["status"], "no_evidence")
        self.assertIsNone(crash["panic"])
        self.assertEqual(crash["cpus"], [])
        self.assertIsNone(crash["elf"]["reported_sha256_prefix"])
        self.assertEqual(crash["symbols"]["status"], "not_decoded")
        earlier = crash["earlier_console"]
        self.assertEqual(earlier["panic"]["reason"], "synthetic earlier panic")
        self.assertEqual(earlier["panic"]["elf_sha256_prefix"], "1916d0ba9")
        with zipfile.ZipFile(io.BytesIO(session.evidence_bundle({"serial"}))) as archive:
            self.assertEqual(json.loads(archive.read("diagnostics/crash.json")), crash)
            raw = archive.read("serial.log")
            span = earlier["source"]
            self.assertEqual(span["sha256"], hashlib.sha256(raw[:span["bytes"]]).hexdigest())

    def test_qom_diff_uses_stored_snapshots(self):
        session = self._stopped_session()
        before = "1" * 32
        after = "2" * 32
        (session.dir / f"qom-{before}.json").write_text(
            json.dumps({"nodes": {"a": {"value": 1}}})
        )
        (session.dir / f"qom-{after}.json").write_text(
            json.dumps({"nodes": {"a": {"value": 2}, "b": {"value": 3}}})
        )
        diff = session.qom_diff(before, after)
        self.assertIn("b/value", diff["added"])
        self.assertIn("a/value", diff["changed"])

    def test_stopped_session_returns_persisted_last_frame(self):
        session = self._stopped_session()
        session.last_frame_path.write_bytes(b"\x89PNG\r\n\x1a\nlast-frame")
        session.last_frame_meta_path.write_text(
            json.dumps(
                {
                    "width": 135,
                    "height": 240,
                    "nonblack_pixels": 10,
                    "unique_colors": 2,
                    "captured_at": "2026-10-22T00:00:00+00:00",
                }
            )
        )
        metrics = session.frame_metrics()
        self.assertEqual(metrics["source"], "persisted")
        self.assertEqual(metrics["width"], 135)
        self.assertEqual(metrics["png_bytes"], len(b"\x89PNG\r\n\x1a\nlast-frame"))

    def test_stopped_history_and_last_frame_survive_service_restart(self):
        session = self._stopped_session()
        session.completed_at = "2026-10-22T08:00:00+00:00"
        session.last_frame_path.write_bytes(b"\x89PNG\r\n\x1a\nlast-frame")
        session.last_frame_meta_path.write_text(
            json.dumps(
                {
                    "width": 135,
                    "height": 240,
                    "nonblack_pixels": 10,
                    "unique_colors": 2,
                    "captured_at": "2026-10-22T07:59:59+00:00",
                }
            )
        )
        session._record_event("stopped")
        session._persist_session()

        self.service.close_all()
        restarted = DeviceService(
            state_dir=self.service.state_dir,
            max_sessions=2,
            max_per_device=1,
        )
        try:
            rows = restarted.list_sessions()["sessions"]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["session_id"], session.id)
            self.assertEqual(rows[0]["state"], "stopped")
            self.assertTrue(rows[0]["restored"])
            self.assertFalse(rows[0]["interrupted"])
            self.assertTrue(rows[0]["last_frame_available"])
            self.assertEqual(
                rows[0]["last_frame_captured_at"],
                "2026-10-22T07:59:59+00:00",
            )
            self.assertEqual(restarted.capacity()["active_sessions"], 0)
            restored = restarted.get_session(session.id)
            self.assertEqual(restored.frame_metrics()["width"], 135)
            events = restarted.session_events(session.id)["events"]
            self.assertEqual(events[-1]["event"], "stopped")
        finally:
            restarted.close_all()

    def test_namespace_restart_retains_lease_and_flash_until_launch_cleanup_is_confirmed(self):
        session = self._stopped_session()
        session.runtime = "qemu-wifi"
        session.virtual_flash = session.dir / "virtual-flash.bin"
        session.virtual_flash.write_bytes(b"old virtual flash")
        launch_id = "e" * 32
        supervisor = {
            "launch_id": launch_id, "supervisor_pid": 12345,
            "supervisor_start_token": "linux:boot:123",
            "private_network_namespace": True, "external_route": False,
            "gateway": None, "cleanup_completed": False,
        }
        session.network_sandbox_config_path.write_text(json.dumps({"launch_id": launch_id}))
        session.network_isolation_path.write_text(json.dumps(supervisor))
        with (
            mock.patch("device_service.stop_namespace_supervisor") as stop_supervisor,
            mock.patch("device_service.wait_qmp") as qmp,
        ):
            self.service._restore_namespace_stop(session, "running")
            self.assertEqual(session.snapshot()["state"], "stopping")
            self.assertTrue(session.virtual_flash.exists())
            self.assertIn(session.id, self.service.worker_status()["active_lease_ids"])
            stop_supervisor.assert_called_once()

            session.network_isolation_path.write_text(json.dumps({
                **supervisor, "cleanup_completed": True, "qemu_process_reaped": True,
            }))
            restored = session.stop(retain_flash=False)
            self.assertTrue(restored["interrupted"])
            self.assertEqual(restored["state"], "failed")
            self.assertFalse(restored["flash_retained"])
            self.assertNotIn(session.id, self.service.worker_status()["active_lease_ids"])
            qmp.assert_not_called()

    def test_named_gateway_recovery_requires_all_kernel_cleanup_observations(self):
        session = self._stopped_session()
        session.runtime = "qemu-wifi"
        session.virtual_flash = session.dir / "virtual-flash.bin"
        session.virtual_flash.write_bytes(b"old virtual flash")
        launch_id = "e" * 32
        receipt = {
            "schema_version": 1, "launch_id": launch_id, "supervisor_pid": 12345,
            "supervisor_start_token": "linux:boot:123", "inner_exited": True,
            "inner_cleanup_completed": True, "gateway_cleanup_completed": True,
            "gateway_cleanup": {
                "namespace_removed": True, "host_link_removed": False, "nat_table_removed": True,
            },
        }
        session.network_sandbox_config_path.write_text(json.dumps({"launch_id": launch_id}))
        session.network_gateway_recovery_path.write_text(json.dumps(receipt))
        with mock.patch("device_service.stop_namespace_supervisor") as stop_supervisor:
            self.service._restore_namespace_stop(session, "running")
            self.assertEqual(session.snapshot()["state"], "stopping")
            self.assertTrue(session.virtual_flash.exists())
            self.assertIn(session.id, self.service.worker_status()["active_lease_ids"])
            self.assertEqual(stop_supervisor.call_args.kwargs["start_token"], receipt["supervisor_start_token"])

            receipt["gateway_cleanup"]["host_link_removed"] = True
            session.network_gateway_recovery_path.write_text(json.dumps(receipt))
            restored = session.stop(retain_flash=False)
            self.assertTrue(restored["interrupted"])
            self.assertEqual(restored["state"], "failed")
            self.assertFalse(restored["flash_retained"])
            self.assertNotIn(session.id, self.service.worker_status()["active_lease_ids"])

    def _cold_named_gateway_fixture(self):
        session = self._stopped_session(session_id=GATEWAY_SESSION_ID)
        journal = gateway_cold_journal()
        session.runtime = "qemu-wifi"
        session.network_config = {
            "policy": {"isolation": "namespace", "egress": "allowlist"},
            "capture_pcap": True,
        }
        session.state = "running"
        session.completed_at = None
        session.pid = journal["supervisor_pid"]
        session.process_start_token = journal["supervisor_start_token"]
        session._worker_lease_active = True
        self.service.worker.reserve_lease(session.id)
        session._persist_session()
        config = {"launch_id": journal["launch_id"], "isolation_evidence": str(session.network_isolation_path)}
        session.network_sandbox_config_path.write_text(json.dumps(config, indent=2) + "\n")
        session.network_gateway_recovery_path.write_text(json.dumps(journal, indent=2) + "\n")
        gateway = device_service_module.EgressGateway.from_ownership(journal["ownership"])
        session.network_isolation_path.write_text(json.dumps({
            "launch_id": journal["launch_id"],
            "supervisor_pid": journal["handoff_inner_pid"],
            "supervisor_start_token": journal["handoff_inner_start_token"],
            "private_network_namespace": True,
            "external_route": True,
            "gateway": gateway.metadata(),
            "cleanup_completed": False,
        }, indent=2) + "\n")
        session.network_pcap.write_bytes(b"\xd4\xc3\xb2\xa1" + struct.pack("<HHiIII", 2, 4, 0, 0, 262144, 1))
        unchanged = (session.serial0, session.network_pcap, session.network_sandbox_config_path,
                     session.network_gateway_recovery_path, session.network_isolation_path)
        authority = gateway_cold_authority(self.service.worker.worker_id, journal)
        control_dir = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        authority_path = control_dir / "cold-recovery.json"
        authority_path.write_text(json.dumps(authority) + "\n")
        authority_path.chmod(0o600)
        live_scope = {**journal["worker_scope"], "boot_id": SUCCESSOR_BOOT_ID}
        return session, authority_path, authority, live_scope, {path: path.read_bytes() for path in unchanged}

    def _assert_cold_recovery_pending(self, session):
        snapshot = session.snapshot()
        self.assertEqual(snapshot["state"], "stopping")
        self.assertTrue(snapshot["stop_pending"])
        self.assertTrue(session.virtual_flash.is_file())
        self.assertIn(session.id, self.service.worker_status()["active_lease_ids"])

    def test_startup_cold_gateway_recovery_finalizes_interrupted_session_with_original_evidence(self):
        old, path, authority, live_scope, unchanged = self._cold_named_gateway_fixture()
        old_service = self.service
        old_generation = old_service.worker.generation
        old_service._stop.set()
        old_service._janitor.join(timeout=5)
        self.assertFalse(old_service._janitor.is_alive())
        old_service._close_state()
        with (
            mock.patch("device_service.namespace_runtime_scope", return_value=live_scope),
            mock.patch("device_service.stop_namespace_supervisor") as stop_supervisor,
            mock.patch("device_service.EgressGateway.cleanup") as cleanup_gateway,
        ):
            self.service = DeviceService(
                state_dir=old_service.state_dir, max_sessions=2, max_per_device=1,
                namespace_cold_recovery_receipt=path,
            )
            restored = self.service.get_session(old.id)
            snapshot = restored.snapshot()
            self.assertEqual(snapshot["state"], "failed")
            self.assertTrue(snapshot["restored"])
            self.assertTrue(snapshot["interrupted"])
            self.assertFalse(snapshot.get("stop_pending", False))
            self.assertFalse(snapshot["flash_retained"])
            self.assertIsNone(snapshot["pid"])
            self.assertEqual(self.service.worker.generation, old_generation + 1)
            self.assertEqual(self.service.worker_status()["active_lease_count"], 0)
            self.assertEqual(self.service.capacity()["active_sessions"], 0)
            self.assertFalse((restored.dir / "virtual-flash.bin").exists())
            proof_path = restored.dir / "network-gateway-cold-recovery.json"
            proof_bytes = proof_path.read_bytes()
            proof = json.loads(proof_bytes)
            self.assertEqual(proof["status"], "prior_vm_terminated")
            self.assertEqual(proof["launch_id"], authority["launches"][0]["launch_id"])
            self.assertEqual(proof["gateway_receipt_sha256"], authority["launches"][0]["gateway_receipt_sha256"])
            self.assertEqual(proof["controller_receipt_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
            events = self.service.session_events(old.id)["events"]
            self.assertEqual(sum(event["event"] == "namespace_gateway_cold_recovered" for event in events), 1)
            self.assertEqual({item: item.read_bytes() for item in unchanged}, unchanged)
            with zipfile.ZipFile(io.BytesIO(restored.evidence_bundle({"manifest", "serial"}))) as capture:
                self.assertIsNone(capture.testzip())
                self.assertEqual(capture.read("serial.log"), unchanged[old.serial0])
                self.assertEqual(capture.read("network/capture.pcap"), unchanged[old.network_pcap])
                self.assertEqual(json.loads(capture.read("manifest.json"))["session"]["state"], "failed")
            self.assertEqual(restored.stop()["state"], "failed")
            self.assertEqual(proof_path.read_bytes(), proof_bytes)
            after = self.service.session_events(old.id)["events"]
            for name in ("namespace_gateway_cold_recovered", "worker_lease_released"):
                self.assertEqual(sum(event["event"] == name for event in after), 1)
            stop_supervisor.assert_not_called()
            cleanup_gateway.assert_not_called()

    def test_wrong_cold_gateway_binding_holds_lease_and_ignores_mutable_sidecar(self):
        session, path, authority, live_scope, unchanged = self._cold_named_gateway_fixture()
        wrong_launch = {**authority["launches"][0], "gateway_receipt_sha256": "0" * 64}
        denied = path.with_name("wrong-binding.json")
        denied.write_text(json.dumps({**authority, "launches": [wrong_launch]}))
        self.service.gateway_cold_recovery = GatewayColdRecoveryReceipt.from_file(denied, self.service.state_dir)
        sidecar = session.dir / "network-gateway-cold-recovery.json"
        untrusted = b'{"schema_version":1,"status":"prior_vm_terminated"}\n'
        sidecar.write_bytes(untrusted)
        with (
            mock.patch("device_service.namespace_runtime_scope", return_value=live_scope),
            mock.patch("device_service.stop_namespace_supervisor") as stop_supervisor,
            mock.patch("device_service.EgressGateway.cleanup") as cleanup_gateway,
        ):
            try:
                self.service._restore_namespace_stop(session, "running")
                self._assert_cold_recovery_pending(session)
                stop_supervisor.assert_not_called()
                self.service.gateway_cold_recovery = None
                with self.assertRaises(ServiceError) as pending:
                    session.stop()
                self.assertEqual(pending.exception.code, "session_cleanup_pending")
                self._assert_cold_recovery_pending(session)
                self.assertEqual(sidecar.read_bytes(), untrusted)
                self.assertEqual({item: item.read_bytes() for item in unchanged}, unchanged)
                events = self.service.session_events(session.id)["events"]
                self.assertNotIn("namespace_gateway_cold_recovered", [event["event"] for event in events])
                cleanup_gateway.assert_not_called()
            finally:
                self.service.gateway_cold_recovery = GatewayColdRecoveryReceipt.from_file(path, self.service.state_dir)
                session.stop()

    def test_cold_gateway_sidecar_failure_retains_lease_and_flash_until_retry(self):
        session, path, _, live_scope, unchanged = self._cold_named_gateway_fixture()
        self.service.gateway_cold_recovery = GatewayColdRecoveryReceipt.from_file(path, self.service.state_dir)
        sidecar = session.dir / "network-gateway-cold-recovery.json"
        write_json = device_service_module.atomic_write_json

        def fail_sidecar(target, payload):
            if target == sidecar:
                raise OSError("unit test sidecar write failure")
            write_json(target, payload)

        with (
            mock.patch("device_service.namespace_runtime_scope", return_value=live_scope),
            mock.patch("device_service.stop_namespace_supervisor") as stop_supervisor,
            mock.patch("device_service.EgressGateway.cleanup") as cleanup_gateway,
        ):
            try:
                with mock.patch("device_service.atomic_write_json", side_effect=fail_sidecar):
                    self.service._restore_namespace_stop(session, "running")
                    self._assert_cold_recovery_pending(session)
                    self.assertFalse(sidecar.exists())
            finally:
                terminal = session.stop()
            self.assertEqual(terminal["state"], "failed")
            self.assertFalse(terminal["flash_retained"])
            self.assertEqual(self.service.worker_status()["active_lease_count"], 0)
            self.assertTrue(sidecar.is_file())
            self.assertEqual({item: item.read_bytes() for item in unchanged}, unchanged)
            stop_supervisor.assert_not_called()
            cleanup_gateway.assert_not_called()

    def test_orphaned_gateway_checks_worker_context_and_inner_namespace_before_deleting(self):
        session = self._stopped_session()
        launch_id = "a" * 32
        scope = {"boot_id": "boot", "net": [1, 2], "mnt": [1, 3], "pid": [1, 4]}
        receipt = {"schema_version": 2, "launch_id": launch_id, "supervisor_pid": 43,
                   "worker_scope": scope, "ownership": {"token": "test"}}
        names = {"namespace": "netns", "host_interface": "veth0",
                 "guest_interface": "veth1", "nat_table": "nat"}
        inner = {
            "launch_id": launch_id, "private_network_namespace": True, "external_route": True,
            "gateway": names, "supervisor_pid": 44, "supervisor_start_token": "linux:boot:22",
            "cleanup_completed": True, "qemu_process_reaped": True, "ble_process_reaped": True,
        }
        session.network_isolation_path.write_text(json.dumps(inner))
        with (
            mock.patch("device_service.namespace_runtime_scope", return_value=scope) as context,
            mock.patch("device_service.EgressGateway.from_ownership") as reconstruct,
            mock.patch("device_service.stop_namespace_supervisor") as stop_supervisor,
        ):
            gateway = reconstruct.return_value
            gateway.ownership.return_value = {"namespace": {}, "host_link": {}, "nat_table": {}}
            gateway.namespace_identity = (1, 8)
            gateway.metadata.return_value = names
            gateway.verified_namespace_empty.return_value = False
            gateway.cleanup.return_value = dict.fromkeys(
                ("namespace_removed", "host_link_removed", "nat_table_removed"), True,
            )
            with self.assertRaisesRegex(ServiceError, "process cleanup has not been confirmed"):
                session._cleanup_orphaned_gateway(receipt)
            gateway.cleanup.assert_not_called()
            stop_supervisor.assert_called_once()
            self.assertEqual(stop_supervisor.call_args.kwargs["inner_namespace"], (1, 8))

            gateway.verified_namespace_empty.return_value = True
            context.return_value = {**scope, "mnt": [1, 9]}
            with self.assertRaisesRegex(ServiceError, "different kernel or worker namespace"):
                session._cleanup_orphaned_gateway(receipt)
            gateway.cleanup.assert_not_called()

            context.return_value = scope
            session._cleanup_orphaned_gateway(receipt)
            gateway.cleanup.assert_called_once()
            final = json.loads(session.network_gateway_recovery_path.read_text())
            self.assertEqual(final["cleanup_owner"], "device-service")
            self.assertTrue(session._gateway_receipt_complete(final))

    def test_orphaned_gateway_missing_inner_evidence_requires_guard_drain(self):
        from device_service_namespace_recovery import open_gateway_handoff_guard

        session = self._stopped_session()
        guard, identity = open_gateway_handoff_guard(session.network_gateway_handoff_path)
        scope = {"boot_id": "boot", "net": [1, 2], "mnt": [1, 3], "pid": [1, 4]}
        receipt = {"schema_version": 3, "launch_id": "a" * 32, "supervisor_pid": 43,
                   "worker_scope": scope, "ownership": {"token": "test"},
                   "handoff_guard": identity, "handoff_committed": False}
        with (
            mock.patch("device_service.namespace_runtime_scope", return_value=scope),
            mock.patch("device_service.EgressGateway.from_ownership") as reconstruct,
            mock.patch("device_service.stop_namespace_supervisor") as stop_supervisor,
        ):
            gateway = reconstruct.return_value
            gateway.ownership.return_value = {"namespace": {}, "host_link": {}, "nat_table": {}}
            gateway.verified_namespace_empty.return_value = True
            gateway.cleanup.return_value = dict.fromkeys(
                ("namespace_removed", "host_link_removed", "nat_table_removed"), True,
            )
            try:
                with self.assertRaisesRegex(ServiceError, "handoff has not drained"):
                    session._cleanup_orphaned_gateway(receipt)
                gateway.cleanup.assert_not_called()
            finally:
                os.close(guard)
            session._cleanup_orphaned_gateway(receipt)
            gateway.cleanup.assert_called_once()
            stop_supervisor.assert_not_called()
            final = json.loads(session.network_gateway_recovery_path.read_text())
            self.assertTrue(final["handoff_drained_before_inner_evidence"])
            self.assertTrue(session._gateway_receipt_complete(final))

    def test_qmp_startup_probe_can_abort_before_waiting_for_socket(self):
        from run_profile_ui_test import wait_qmp

        session = self._stopped_session()
        stopped = ServiceError("gateway_supervisor_exited", "named gateway supervisor exited", 503)
        check_owner = mock.Mock(side_effect=stopped)
        with mock.patch("run_profile_ui_test.time.sleep") as wait:
            with self.assertRaises(ServiceError) as error:
                wait_qmp(session.qmp_path, timeout=60, before_attempt=check_owner)
        self.assertIs(error.exception, stopped)
        check_owner.assert_called_once()
        wait.assert_not_called()

    def test_running_orphan_is_rejected_and_verified_suspended_process_reattaches(
        self,
    ):
        orphan = self._stopped_session(session_id="a" * 32)
        orphan.state = "running"
        orphan.completed_at = None
        orphan.pid = 12345
        orphan._persist_session()
        self.service.worker.reserve_lease(orphan.id)

        reattached = self._stopped_session(session_id="d" * 32)
        process = subprocess.Popen(
            [
                sys.executable,
                "-c",
                "import time; time.sleep(60)",
                str(reattached.qmp_path),
            ]
        )
        identity = device_service_module.inspect_process(process.pid)
        self.assertTrue(identity["exists"])
        reattached.state = "running"
        reattached.completed_at = None
        reattached.pid = process.pid
        reattached.process_start_token = identity["start_token"]
        reattached._worker_lease_active = True
        reattached._persist_session()
        self.service.worker.reserve_lease(reattached.id)

        stale = self._stopped_session(session_id="e" * 32)
        stale.state = "running"
        stale.completed_at = None
        stale.pid = process.pid
        stale.process_start_token = "stale-start-token"
        stale._persist_session()
        self.service.worker.reserve_lease(stale.id)

        self.service._stop.set()
        self.service._janitor.join(timeout=5)
        self.assertFalse(self.service._janitor.is_alive())
        self.service._close_state()
        fake_qmp = mock.MagicMock()
        fake_qmp.cmd.side_effect = lambda command, **arguments: (
            {"return": {"status": "suspended"}}
            if command == "query-status"
            else {"return": {}}
        )
        try:
            with mock.patch.object(
                device_service_module,
                "wait_qmp",
                return_value=fake_qmp,
            ):
                restarted = DeviceService(
                    state_dir=self.service.state_dir,
                    max_sessions=3,
                    max_per_device=3,
                )
            try:
                orphan_row = restarted.get_session(orphan.id).snapshot()
                self.assertEqual(orphan_row["state"], "failed")
                self.assertTrue(orphan_row["restored"])
                self.assertTrue(orphan_row["interrupted"])
                self.assertFalse(orphan_row["reattached_process"])
                self.assertIn("service restarted", orphan_row["error"])

                stale_row = restarted.get_session(stale.id).snapshot()
                self.assertEqual(stale_row["state"], "failed")
                self.assertTrue(stale_row["interrupted"])
                self.assertFalse(stale_row["reattached_process"])
                self.assertIn("safe re-attach rejected", stale_row["error"])

                live_row = restarted.get_session(reattached.id).snapshot()
                self.assertEqual(live_row["state"], "running")
                self.assertTrue(live_row["restored"])
                self.assertFalse(live_row["interrupted"])
                self.assertTrue(live_row["reattached_process"])
                self.assertEqual(
                    live_row["recovery_scope"],
                    "qemu-control-plane",
                )
                self.assertEqual(restarted.capacity()["active_sessions"], 1)
                worker = restarted.worker_status()
                self.assertEqual(worker["generation"], 2)
                self.assertEqual(worker["active_lease_count"], 1)
                self.assertEqual(
                    worker["active_lease_ids"],
                    [reattached.id],
                )
                abandoned_ids = {
                    lease["lease_id"]
                    for lease in worker["abandoned_leases"]
                }
                self.assertIn(orphan.id, abandoned_ids)
                self.assertIn(stale.id, abandoned_ids)
                self.assertIn(reattached.id, abandoned_ids)

                orphan_events = restarted.session_events(orphan.id)["events"]
                self.assertEqual(orphan_events[-1]["event"], "interrupted")
                self.assertEqual(
                    orphan_events[-1]["previous_state"],
                    "running",
                )
                live_events = restarted.session_events(
                    reattached.id
                )["events"]
                self.assertEqual(live_events[-1]["event"], "reattached")
                self.assertEqual(live_events[-1]["qmp_status"], "suspended")
                self.assertEqual(
                    live_events[-1]["recovery_scope"],
                    "qemu-control-plane",
                )
                live = restarted.get_session(reattached.id)
                receipt = live.inject({"kind": "button", "control": "a", "action": "hold",
                                       "seconds": 0.001, "settle_seconds": 0})
                self.assertEqual((receipt["timing"]["clock"], receipt["timing"]["completion"]),
                                 ("host", "events_sent"))
                press, release = fake_qmp.cmd.call_args_list[-2:]
                self.assertEqual([press.args[0], release.args[0]], ["input-send-event"] * 2)
                self.assertEqual([edge.kwargs["events"][0]["data"]["down"] for edge in (press, release)],
                                 [True, False])
                with mock.patch.object(live, "process_start_token", "stale-start-token"):
                    commands = fake_qmp.cmd.call_count
                    with self.assertRaises(ServiceError) as stale_input:
                        live.inject({"kind": "button", "control": "a", "settle_seconds": 0})
                    self.assertEqual(stale_input.exception.code, "session_not_running")
                    self.assertEqual(fake_qmp.cmd.call_count, commands)
            finally:
                restarted.close_all()
                if restarted._shutdown_thread is not None:
                    restarted._shutdown_thread.join(timeout=5)
                    self.assertFalse(restarted._shutdown_thread.is_alive())
            process.wait(timeout=5)
            self.assertIsNotNone(process.poll())
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=5)

    def test_reattach_rejects_verified_process_in_paused_or_shutdown_state(self):
        session = self._stopped_session()
        session.state = "running"
        for status in ("paused", "shutdown"):
            with self.subTest(status=status):
                qmp = mock.MagicMock()
                qmp.cmd.return_value = {"return": {"status": status}}
                with (
                    mock.patch.object(session, "_process_identity_matches", return_value=True),
                    mock.patch.object(device_service_module, "wait_qmp", return_value=qmp),
                    mock.patch.object(self.service.worker, "reserve_lease") as reserve,
                ):
                    with self.assertRaises(ServiceError) as rejected:
                        session._reattach_runtime()
                self.assertEqual(rejected.exception.code, "reattach_not_running")
                self.assertFalse(session._reattached_process)
                qmp.cmd.assert_called_once_with("query-status")
                qmp.close.assert_called_once_with()
                reserve.assert_not_called()

    def test_unified_reattach_recovers_http_and_adopts_live_ble_peer(self):
        spec = self.service.specs["sticks3"]
        profile = device_service_module.STICKS3_UNIFIED_PROFILE
        session_id = "f" * 32
        firmware_path = Path(self.tmp.name) / "sticks3-unified.bin"
        firmware_path.write_bytes(b"\xff" * spec.flash_size)
        qemu = subprocess.Popen(
            [
                sys.executable,
                "-c",
                "import time; time.sleep(60)",
                str(Path("/tmp") / f"m5-service-{session_id}.sock"),
            ]
        )
        qemu_identity = device_service_module.inspect_process(qemu.pid)
        ble_port = device_service_module.free_tcp_port()
        ble = subprocess.Popen(
            [
                sys.executable,
                "-c",
                "import time; time.sleep(60)",
                str(device_service_module.BLE_PROBE),
                "--port",
                str(ble_port),
                "--name-prefix",
                "M5-STICKS3-UNIFIED",
            ]
        )
        ble_identity = device_service_module.inspect_process(ble.pid)
        self.assertTrue(qemu_identity["exists"])
        self.assertTrue(ble_identity["exists"])
        command_sha256 = hashlib.sha256(
            str(ble_identity["command"]).encode()
        ).hexdigest()
        http_port = device_service_module.free_tcp_port()
        session = DeviceSession(
            self.service,
            session_id=session_id,
            spec=spec,
            firmware_id="a" * 64,
            firmware_path=firmware_path,
            firmware_sha="a" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=120,
            ready_marker="UNIFIED_STICKS3_READY",
            ready_timeout=120,
            ready_conditions=None,
            runtime="qemu-unified",
            network_config={
                "profile": profile,
                "nic": "misc.esp32s3.wifi",
                "attempts": 1,
                "policy": {
                    "isolation": "trusted-host",
                    "egress": "native",
                    "dns": "slirp",
                },
                "ble_reconnect_cycles": 2,
            },
            initial_state="running",
            process_start_token=qemu_identity["start_token"],
            companions={
                "ble": {
                    "state": "running",
                    "pid": ble.pid,
                    "start_token": ble_identity["start_token"],
                    "command_sha256": command_sha256,
                    "port": ble_port,
                },
                "http": {
                    "state": "running",
                    "port": http_port,
                    "generation": 1,
                },
            },
        )
        session.pid = qemu.pid
        session.http_fixture_log.write_text(
            json.dumps(
                [
                    {
                        "path": "/unified",
                        "host": "qemu.test",
                        "fixture_generation": 1,
                    }
                ]
            )
        )
        fake_qmp = mock.MagicMock()
        fake_qmp.cmd.return_value = {"return": {"status": "running"}}
        try:
            with (
                mock.patch.object(
                    device_service_module,
                    "wait_qmp",
                    return_value=fake_qmp,
                ),
                mock.patch.dict(
                    device_service_module.UNIFIED_HTTP_PORTS,
                    {profile: http_port},
                ),
            ):
                recovered = session.reattach()
                request = Request(
                    f"http://127.0.0.1:{http_port}/unified",
                    headers={"Host": "qemu.test"},
                )
                with urlopen(request, timeout=5) as response:
                    self.assertEqual(
                        response.read(),
                        device_service_module.UNIFIED_HTTP_BODIES[profile],
                    )
            self.assertEqual(
                recovered["recovery_scope"],
                "qemu-control-plane+companions",
            )
            self.assertEqual(
                recovered["companion_recovery"]["ble_probe"]["state"],
                "adopted",
            )
            self.assertEqual(
                recovered["companion_recovery"]["http_fixture"][
                    "generation"
                ],
                2,
            )
            requests = json.loads(session.http_fixture_log.read_text())
            self.assertEqual(
                [item["fixture_generation"] for item in requests],
                [1, 2],
            )
            snapshot = session.snapshot()
            self.assertEqual(
                snapshot["recovery_scope"],
                "qemu-control-plane+companions",
            )
            self.assertTrue(
                snapshot["companions"]["ble_probe"]["adopted"]
            )
            self.assertNotIn("start_token", snapshot["companions"]["ble_probe"])
        finally:
            session._terminate_process()
            for process in (qemu, ble):
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=5)

    def test_companion_recovery_fails_closed_without_ownership(self):
        spec = self.service.specs["sticks3"]
        firmware_path = Path(self.tmp.name) / "sticks3-unified.bin"
        firmware_path.write_bytes(b"\xff" * spec.flash_size)
        for isolation, expected_code in (
            ("trusted-host", "companion_recovery_failed"),
            ("namespace", "companion_recovery_unsupported"),
        ):
            with self.subTest(isolation=isolation):
                session = DeviceSession(
                    self.service,
                    session_id=uuid.uuid4().hex,
                    spec=spec,
                    firmware_id="b" * 64,
                    firmware_path=firmware_path,
                    firmware_sha="b" * 64,
                    firmware_source="uploaded",
                    source_artifacts=[],
                    ttl_seconds=120,
                    ready_marker="UNIFIED_STICKS3_READY",
                    ready_timeout=120,
                    ready_conditions=None,
                    runtime="qemu-unified",
                    network_config={
                        "profile": device_service_module.STICKS3_UNIFIED_PROFILE,
                        "policy": {
                            "isolation": isolation,
                            "egress": (
                                "native"
                                if isolation == "trusted-host"
                                else "deny-all"
                            ),
                            "dns": (
                                "slirp"
                                if isolation == "trusted-host"
                                else "deny"
                            ),
                        },
                    },
                    initial_state="running",
                    companions={
                        "http": {
                            "state": "running",
                            "port": device_service_module.UNIFIED_HTTP_PORTS[
                                device_service_module.STICKS3_UNIFIED_PROFILE
                            ],
                            "generation": 1,
                        }
                    },
                    persist=False,
                )
                with self.assertRaises(ServiceError) as error:
                    session._recover_companions()
                self.assertEqual(error.exception.code, expected_code)


class DeviceServiceHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.service = DeviceService(
            state_dir=Path(cls.tmp.name),
            api_token="test-auth-value",
        )
        Handler.service = cls.service
        Handler.api_token = None
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        cls.service.close_all()
        Handler.service = None
        cls.tmp.cleanup()

    def request(self, path, *, method="GET", data=None, headers=None):
        request = Request(self.base + path, method=method, data=data, headers=headers or {})
        with urlopen(request, timeout=5) as response:
            return response.status, json.load(response)

    def test_retired_admissions_report_the_field_before_allocating(self):
        fields = (
            ("sticks3", {"network": {"profile": "uiflow2-sticks3-wifi"}}, "network.profile"),
            ("stopwatch", {"network": {"profile": "uiflow2-stopwatch-unified"}}, "network.profile"),
            ("nanoc6", {"network": {"profile": "nanoc6-hci-ble"}}, "network.profile"),
            ("nesso-n1", {"network": {"profile": "nesso-unified"}}, "network.profile"),
            ("cores3", {"runtime_env": {"M5SW_CAMERA_TRACE": "1"}}, "runtime_env"),
            ("cores3", {"device_identity": {"key": "fixture"}}, "device_identity"),
            ("cores3", {"nvs": {"image_artifact_id": "1" * 64}}, "nvs"),
            ("sticks3", {"wifi_monitor_fixture": "raw"}, "wifi_monitor_fixture"),
            ("tab5", {"storage": {"filesystem": {}}}, "storage.filesystem"),
            ("tab5", {"uiflow_startup": {"mode": "cloud", "reference_sha256": "1" * 64}}, "uiflow_startup"),
        )
        headers = {"Content-Type": "application/json"}
        before = self.service.worker_status()["active_lease_count"]
        artifacts = set(self.service.artifacts.root.iterdir())
        sessions = set(self.service._sessions)
        with mock.patch.object(device_service_module.esp32sim.Installation, "identity") as installation:
            for runtime in ("qemu", "qemu-wifi", "qemu-ble", "qemu-unified", "esp-emu", "network"):
                for endpoint in ("/sessions", "/previews"):
                    with self.subTest(runtime=runtime, endpoint=endpoint):
                        payload = json.dumps({"device_id": "tab5", "runtime": runtime}).encode()
                        with mock.patch.object(Handler, "api_token", "test-auth-value"), self.assertRaises(HTTPError) as caught:
                            self.request("/api/v1" + endpoint, method="POST", data=payload,
                                         headers={**headers, "Idempotency-Key": "retired-admission-test",
                                                  "Authorization": "Bearer test-auth-value"})
                        with caught.exception as response:
                            error = json.load(response)["error"]
                            self.assertEqual(response.code, 409)
                        self.assertEqual((error["code"], error["field"]), ("retired_runtime", "runtime"))
            for device, options, field in fields:
                with self.subTest(device=device, field=field), self.assertRaises(HTTPError) as caught:
                    self.request("/api/v1/sessions", method="POST", headers=headers,
                                 data=json.dumps({"device_id": device, **options}).encode())
                with caught.exception as response:
                    error = json.load(response)["error"]
                    self.assertEqual(response.code, 409)
                self.assertEqual(error["field"], field)
                self.assertIn(field, error["message"])
        installation.assert_not_called()
        self.assertEqual(self.service.worker_status()["active_lease_count"], before)
        self.assertEqual(set(self.service._sessions), sessions)
        self.assertEqual(set(self.service.artifacts.root.iterdir()), artifacts)

    def test_reconcile_create_http_requires_configured_auth(self):
        _, proof = review_create_request()
        path = "/api/v1/sessions/reconcile-create"
        data = json.dumps(proof).encode()
        with self.assertRaises(HTTPError) as unconfigured:
            self.request(path, method="POST", data=data)
        self.assertEqual(unconfigured.exception.code, 503)
        with mock.patch.object(Handler, "api_token", "test-auth-value"):
            with self.assertRaises(HTTPError) as unauthenticated:
                self.request(path, method="POST", data=data)
            self.assertEqual(unauthenticated.exception.code, 401)
            auth = {"Authorization": "Bearer test-auth-value", "Content-Type": "application/json"}
            _, worker = self.request("/api/v1/worker", headers=auth)
            before = worker["active_lease_count"]
            self.assertEqual(worker["session_create_recovery"], "review-v1")
            status, result = self.request(path, method="POST", data=data, headers=auth)
            self.assertEqual(status, 200)
            self.assertEqual(result, {"state": "not_created", "session_id": None, "worker_id": worker["worker_id"]})
            _, after = self.request("/api/v1/worker", headers=auth)
            self.assertEqual(after["active_lease_count"], before)

    def test_reconcile_create_http_keeps_capability_when_journal_is_corrupt(self):
        frozen_session_adapter(self)
        request, proof = review_create_request()
        auth = {"Authorization": "Bearer test-auth-value", "Content-Type": "application/json"}
        ready = replace(self.service.specs["sticks3"], qemu=Path(sys.executable),
                        rom_dir=Path(self.tmp.name), flash_emulator=None, require_machine_probe=False,
                        default_runtime="qemu")
        with tempfile.TemporaryDirectory() as folder:
            journal = Path(folder) / "review-session-create.json"
            journal.write_text("{corrupt")
            recovery = type(self.service._review_create)(journal)
            with mock.patch.object(Handler, "api_token", "test-auth-value"), \
                 mock.patch.object(self.service, "_review_create", recovery), \
                 mock.patch.dict(self.service.specs, {"sticks3": ready}):
                _, worker = self.request("/api/v1/worker", headers=auth)
                self.assertEqual(worker["session_create_recovery"], "review-v1")
                for path, payload in (("/api/v1/sessions", request),
                                      ("/api/v1/sessions/reconcile-create", proof)):
                    with self.assertRaises(HTTPError) as failure:
                        self.request(path, method="POST", data=json.dumps(payload).encode(), headers=auth)
                    self.assertEqual(failure.exception.code, 503)
                    with failure.exception as response:
                        self.assertEqual(json.load(response)["error"]["code"], "session_create_recovery_unavailable")
                _, after = self.request("/api/v1/worker", headers=auth)
                self.assertEqual(after["active_lease_count"], worker["active_lease_count"])
            self.assertEqual(journal.read_text(), "{corrupt")

    def session_request(self, token, path, *, method="GET", payload=None):
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        data = None if payload is None else json.dumps(payload).encode()
        try:
            return self.request(path, method=method, data=data, headers=headers)
        except HTTPError as error:
            with error:
                return error.code, json.load(error)

    def ready_sticks3_spec(self):
        reference = Path(self.tmp.name) / "http-ownership-firmware.bin"
        reference.write_bytes(b"\xff" * (4 << 20))
        return replace(self.service.specs["sticks3"], qemu=Path(sys.executable),
                       rom_dir=reference.parent, flash_emulator=None, require_machine_probe=False,
                       default_runtime="qemu", reference_path=reference)

    def test_draining_create_error_uses_the_control_worker_projection(self):
        frozen_session_adapter(self)
        worker = self.service.worker
        active, recent = (uuid.uuid4().hex for _ in range(2))
        label = "foreign-owner-label"
        firmware_hash = "e" * 64
        recent_error = "private-result-description"
        worker.reserve_lease(active, owner=label)
        worker.reserve_lease(recent, owner=label)
        worker.release_lease(recent, result={"firmware_sha256": firmware_hash, "error": recent_error})
        try:
            with (mock.patch.object(Handler, "api_token", "test-auth-value"),
                  mock.patch.object(Handler, "session_admin_token", "administrator"),
                  mock.patch.dict(self.service.specs, {"sticks3": self.ready_sticks3_spec()})):
                status, draining = self.session_request("administrator", "/api/v1/worker/drain", method="POST")
                self.assertEqual(status, 200, draining)
                status, admin = self.session_request("administrator", "/api/v1/worker")
                self.assertEqual(status, 200, admin)
                self.assertIn(active, admin["active_lease_ids"])
                for value in (label, recent, firmware_hash, recent_error):
                    self.assertIn(value, json.dumps(admin))
                status, regular = self.session_request("test-auth-value", "/api/v1/worker")
                self.assertEqual(status, 200, regular)
                status, response = self.session_request("test-auth-value", "/api/v1/sessions",
                                                        method="POST", payload={"device_id": "sticks3"})
                self.assertEqual((status, response["error"]["code"]), (503, "worker_not_accepting"))
                projection = response["error"]["worker"]
                for key in ("accepting_leases", "active_lease_count", "active_lease_ids",
                            "active_leases", "abandoned_leases", "recent_results"):
                    self.assertEqual(projection[key], regular[key])
                self.assertGreaterEqual(projection["active_lease_count"], 1)
                for value in (active, label, recent, firmware_hash, recent_error):
                    self.assertNotIn(value, json.dumps(response))
        finally:
            worker.release_lease(active)
            self.service.resume_worker()

    def test_pre_ownership_workbench_journals_keep_bindings_without_granting_access(self):
        frozen_session_adapter(self)
        ready = self.ready_sticks3_spec()
        control, admin = "test-auth-value", "administrator"
        collection = "/api/v1/sessions"
        recovery = collection + "/reconcile-create"
        for protocol in ("workbench-v1", "workbench-v2"):
            with self.subTest(protocol=protocol), tempfile.TemporaryDirectory() as tmp:
                state = Path(tmp)
                old = DeviceService(state_dir=state, api_token=control)
                try:
                    old.specs["sticks3"] = ready
                    instance_id = old.workbench_instance_id
                    owner = f"Bearer {control}"
                    if protocol == "workbench-v1":
                        key = f"workbench-v1:{int(time.time()) + 120}:{uuid.uuid4().hex}"
                    else:
                        key = old.prepare_workbench_create({"instance_id": instance_id}, owner=owner)["idempotency_key"]
                    payload = {"device_id": "sticks3", "idempotency_key": key}
                    with mock.patch.object(DeviceSession, "start", autospec=True):
                        sid = old.create_session(payload, _session_owner=owner)["session_id"]
                finally:
                    old.close_all()
                record = state / "sessions" / sid / "session.json"
                previous = json.loads(record.read_text())
                # The pre-upgrade schema persisted the Workbench journal only.
                del previous["session_owner_digest"]
                record.write_text(json.dumps(previous))
                restored = DeviceService(state_dir=state, api_token=control)
                try:
                    restored.specs["sticks3"] = ready
                    # Model a retained worker lease while ordinary history is restored.
                    restored.worker.reserve_lease(sid, owner="legacy-workbench")
                    detail = collection + "/" + sid
                    lookup = {"instance_id": instance_id, "idempotency_key": key}
                    with (mock.patch.object(Handler, "service", restored),
                          mock.patch.object(Handler, "api_token", control),
                          mock.patch.object(Handler, "session_admin_token", admin),
                          mock.patch.object(DeviceSession, "start", autospec=True) as start):
                        self.assertEqual(self.session_request(control, detail)[0], 404)
                        self.assertEqual(self.session_request(control, detail + "/stop", method="POST", payload={})[0], 404)
                        self.assertEqual(self.session_request(admin, detail)[0], 200)
                        status, replay = self.session_request(control, collection, method="POST", payload=payload)
                        self.assertEqual((status, replay["error"]["code"]), (409, "session_create_binding_unavailable"))
                        self.assertNotIn(sid, json.dumps(replay))
                        status, receipt = self.session_request(control, recovery, method="POST", payload=lookup)
                        self.assertEqual((status, receipt["state"], receipt["session_id"]), (200, "pending", None))
                        restored.worker.release_lease(sid)
                        status, receipt = self.session_request(control, recovery, method="POST", payload=lookup)
                        self.assertEqual((status, receipt["state"], receipt["session_id"]), (200, "released", None))
                        start.assert_not_called()
                finally:
                    restored.worker.release_lease(sid)
                    restored.close_all()

    def test_post_stop_and_delete_enforce_the_same_purge_retention(self):
        sid = uuid.uuid4().hex
        session = mock.Mock(id=sid, management_binding=None)
        session.matches_session_owner.return_value = True
        session.stop.return_value = {"state": "stopped"}
        detail = "/api/v1/sessions/" + sid
        retention = self.service._retention()
        with (mock.patch.object(Handler, "api_token", "test-auth-value"),
              mock.patch.dict(self.service._sessions, {sid: session}),
              mock.patch.object(retention, "_ledger_roots", side_effect=ValueError("unreadable Preview ledger"))):
            for method, path, payload in (("POST", detail + "/stop", {"purge": True}),
                                          ("DELETE", detail + "?purge=1", None)):
                with self.subTest(method=method):
                    status, response = self.session_request("test-auth-value", path, method=method, payload=payload)
                    self.assertEqual((status, response["error"]["code"], response["error"]["retention_reason"]),
                                     (409, "retained_preview_history", "retention_barrier"))
                    session.stop.assert_not_called()
                    self.assertIn(sid, self.service._sessions)
            status, _ = self.session_request("test-auth-value", detail + "/stop", method="POST", payload={})
            self.assertEqual(status, 200)
            session.stop.assert_called_once_with(purge=False, retain_flash=None)

    def test_duplicate_authorization_is_rejected_before_role_selection(self):
        with (mock.patch.object(Handler, "api_token", "test-auth-value"),
              mock.patch.object(Handler, "session_admin_token", "administrator"),
              mock.patch.object(self.service, "observatory_snapshot") as snapshot,
              mock.patch.object(self.service, "list_sessions") as sessions):
            for path, values in (
                ("observatory/snapshot", ("administrator", "test-auth-value")),
                ("observatory/snapshot", ("test-auth-value", "administrator")),
                ("sessions", ("test-auth-value", "test-auth-value")),
            ):
                with self.subTest(path=path, values=values):
                    connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
                    try:
                        connection.putrequest("GET", f"/api/v1/{path}")
                        connection.putheader("Authorization", f"Bearer {values[0]}")
                        connection.putheader("authorization", f"Bearer {values[1]}")
                        connection.endheaders()
                        with connection.getresponse() as response:
                            self.assertEqual(response.status, 400)
                            self.assertIsNotNone(response.getheader("X-Request-ID"))
                            self.assertEqual(json.load(response)["error"]["code"], "ambiguous_authorization")
                    finally:
                        connection.close()
            snapshot.assert_not_called()
            sessions.assert_not_called()

    def test_session_ownership_rotation_and_admin(self):
        frozen_session_adapter(self)
        ready = self.ready_sticks3_spec()
        recovery = "/api/v1/sessions/reconcile-create"
        collection = "/api/v1/sessions"

        def call(token, path, method="GET", payload=None):
            headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
            data = None if payload is None else json.dumps(payload).encode()
            try:
                return self.request(path, method=method, data=data, headers=headers)
            except HTTPError as error:
                with error:
                    return error.code, json.load(error)

        with (mock.patch.object(Handler, "api_token", "test-auth-value"),
              mock.patch.object(Handler, "previous_api_token", "replacement"),
              mock.patch.object(Handler, "session_admin_token", "administrator"),
              mock.patch.dict(self.service.specs, {"sticks3": ready}),
              mock.patch.object(DeviceSession, "start", autospec=True)):
            owner, other, admin = "test-auth-value", "replacement", "administrator"
            before = self.service.worker_status()["active_lease_count"]
            instance = {"instance_id": self.service.workbench_instance_id}
            _, ticket = call(owner, collection + "/prepare-create", "POST", instance)
            lookup = {**instance, "idempotency_key": ticket["idempotency_key"]}
            status, created = call(owner, collection, "POST", {
                "device_id": "sticks3", "idempotency_key": ticket["idempotency_key"],
            })
            self.assertEqual(status, 202, created)
            sid = created["session_id"]
            detail = collection + "/" + sid
            self.addCleanup(lambda: sid in self.service._sessions and self.service.delete_session(sid))
            _, other_lease = call(other, collection, "POST", {"device_id": "sticks3"})
            other_id = other_lease["session_id"]
            self.addCleanup(lambda: other_id in self.service._sessions and self.service.delete_session(other_id))
            for token, visible, hidden in ((owner, sid, other_id), (other, other_id, sid), (admin, sid, None)):
                status, listing = call(token, collection)
                self.assertEqual(status, 200)
                ids = {row["session_id"] for row in listing["sessions"]}
                self.assertIn(visible, ids)
                self.assertNotIn(hidden, ids)
                self.assertNotIn("session_owner_digest", json.dumps(listing))
            for method, suffix in (
                ("GET", ""), ("GET", "/frame.png"), ("GET", "/serial"),
                ("GET", "/qom?path=/machine&property=type"), ("GET", "/evidence"),
                ("GET", "/program"), ("GET", "/storage/filesystem?include_source=bad"),
                ("POST", "/wait"), ("POST", "/qom-snapshot"), ("POST", "/flash-snapshot"),
                ("POST", "/qom"), ("POST", "/input"), ("POST", "/renew"),
                ("POST", "/stop"), ("POST", "/storage/sd/export"), ("DELETE", "?purge=1"),
            ):
                with self.subTest(method=method, suffix=suffix):
                    result = call(other, detail + suffix, method)
                    missing = collection + "/" + "0" * 32
                    self.assertEqual(result[0], 404, result)
                    self.assertEqual(result[1]["error"]["code"], call(other, missing + suffix, method)[1]["error"]["code"])
            for token in (owner, admin):
                self.assertEqual(call(token, detail)[0], 200)
                self.assertEqual(call(token, detail + "/events")[0], 200)
                self.assertEqual(call(token, detail + "/serial")[0], 200)
            self.assertNotIn(sid, json.dumps(call(other, "/api/v1/worker")[1]))
            self.assertIn(sid, call(admin, "/api/v1/worker")[1]["active_lease_ids"])
            self.assertNotIn(sid, json.dumps(call(other, "/api/v1/health")[1]))
            self.assertNotIn(sid, json.dumps(call(other, "/api/v1/capacity")[1]))
            for method, path in (
                ("GET", "/observatory/snapshot"), ("GET", "/storage"),
                ("POST", "/storage/prune"), ("POST", "/worker/drain"), ("POST", "/worker/resume"),
            ):
                self.assertEqual(call(other, "/api/v1" + path, method)[0], 403)
            self.assertEqual(call(admin, "/api/v1/observatory/snapshot")[0], 200)
            self.assertEqual(call(admin, recovery, "POST", lookup)[0], 401)
            self.assertEqual(self.service.worker_status()["active_lease_count"], before + 2)
            _, bound = call(owner, recovery, "POST", lookup)
            self.assertEqual((bound["state"], bound["session_id"]), ("bound", sid))

            Handler.api_token, Handler.previous_api_token = other, owner
            self.assertEqual(call(owner, detail)[0], 200)
            self.assertEqual(call(other, detail)[0], 404)
            Handler.previous_api_token = None
            for method, path in (("GET", collection), ("GET", detail), ("DELETE", detail),
                                 ("POST", recovery)):
                self.assertEqual(call(owner, path, method, lookup if path == recovery else None)[0], 401)
            self.assertEqual(call(other, detail, "DELETE")[0], 404)
            _, pending = call(other, recovery, "POST", lookup)
            self.assertEqual((pending["state"], pending["session_id"]), ("pending", None))
            self.assertEqual(self.service.worker_status()["active_lease_count"], before + 2)
            status, stopped = call(admin, detail, "DELETE")
            self.assertEqual((status, stopped["state"], stopped["worker"]["lease_active"]), (200, "stopped", False))
            _, released = call(other, recovery, "POST", lookup)
            self.assertEqual((released["state"], released["session_id"]), ("released", None))
            self.assertEqual(call(other, collection + "/" + other_id + "/stop", "POST", {})[1]["state"], "stopped")
            self.assertEqual(self.service.worker_status()["active_lease_count"], before)
            self.assertEqual(call(other, collection, "DELETE")[0], 200)
            self.assertEqual(call(admin, detail)[0], 200)
            self.assertEqual(call(admin, detail + "?purge=1", "DELETE")[0], 200)
            self.assertEqual(call(admin, detail)[0], 404)

    def test_session_create_replay_and_reviewer_recovery_require_the_owner(self):
        frozen_session_adapter(self)
        ready = self.ready_sticks3_spec()
        review, proof = review_create_request()
        collection = "/api/v1/sessions"
        reconcile = collection + "/reconcile-create"

        def post(path, payload, token):
            return self.request(path, method="POST", data=json.dumps(payload).encode(),
                                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})

        with (mock.patch.object(Handler, "api_token", "test-auth-value"),
              mock.patch.object(Handler, "previous_api_token", "other"),
              mock.patch.dict(self.service.specs, {"sticks3": ready}),
              mock.patch.object(DeviceSession, "start", autospec=True)):
            for payload in (review, {**review, "idempotency_key": uuid.uuid4().hex}):
                _, original = post(collection, payload, "test-auth-value")
                sid = original["session_id"]
                self.addCleanup(self.service.delete_session, sid)
                attempts = [(collection, payload), (collection, {**payload, "ttl_seconds": 61})]
                if payload is review:
                    attempts.append((reconcile, proof))
                for path, body in attempts:
                    with self.assertRaises(HTTPError) as denied:
                        post(path, body, "other")
                    with denied.exception as response:
                        self.assertEqual(response.code, 409)
                        self.assertNotIn(sid, json.dumps(json.load(response)))
                _, retry = post(collection, payload, "test-auth-value")
                self.assertEqual(retry["session_id"], sid)
                self.assertTrue(retry["idempotent_replay"])
                if payload is review:
                    _, binding = post(reconcile, proof, "test-auth-value")
                    self.assertEqual(binding["session_id"], sid)

    def test_site_config_exposes_only_the_serving_device_service_origin(self):
        status, config = self.request("/platform/web/site-config.json")
        self.assertEqual(status, 200)
        self.assertEqual(config["service_url"], self.base)
        self.assertEqual(config["schema_version"], 1)

    def test_device_capabilities_distinguishes_readiness_and_device_case_scope(self):
        device = "cardputer-adv"
        endpoint = f"/api/v1/devices/{device}/capabilities"
        installation = device_service_module.esp32sim.Installation
        leases_before = self.service.worker_status()["active_lease_count"]
        with mock.patch.object(installation, "ready", return_value=True):
            with urlopen(self.base + endpoint, timeout=5) as response:
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                present = json.load(response)
        self.assertEqual(present["model_status"], "supported")
        self.assertEqual(present["runtime"]["local_status"], "ready")
        self.assertEqual(present["runtime"]["default_mode"], "esp32sim")
        self.assertEqual(present["fixtures"]["sd"],
                         {"admission": "eligible", "interface": "spi", "hotplug": True, "write_stamp": True})
        self.assertEqual(present["network"]["native"]["review_sta"]["runtimes"], ["esp32sim"])
        sd = next(component for component in present["components"] if component["id"] == "sd")
        self.assertEqual(sd["evidence"], {"status": "case_registered", "case_ids": ["cardputer-adv-sd"]})

        with mock.patch.object(installation, "ready", return_value=False), \
             mock.patch.object(installation, "missing", return_value=[Path("runtime.json")]):
            _, missing = self.request(endpoint)
        self.assertEqual(missing["runtime"]["local_status"], "files_missing")
        self.assertEqual(missing["model_status"], "supported")
        self.assertEqual(missing["fixtures"]["sd"], {"admission": "backend_unavailable"})
        self.assertEqual(missing["components"], present["components"])
        self.assertNotIn("native", missing["network"])
        self.assertEqual(self.service.worker_status()["active_lease_count"], leases_before)

    def test_device_capabilities_preserves_tab5_coverage_and_unknown_targets(self):
        _, tab5 = self.request("/api/v1/devices/tab5/capabilities")
        components = {row["id"]: row for row in tab5["components"]}
        self.assertEqual(components["touch"]["device_status"], "simulated")
        self.assertEqual(components["touch"]["evidence"],
                         {"status": "case_registered", "case_ids": [
                             "tab5-st7123", "tab5-native-st7123",
                         ]})
        self.assertEqual(components["camera"]["device_status"], "simulated")
        self.assertEqual(components["camera"]["evidence"],
                         {"status": "case_registered", "case_ids": [
                             "tab5-csi-sc2356", "tab5-csi-esp-video-isp",
                         ]})
        self.assertEqual(components["camera-isp"]["device_status"], "simulated")
        self.assertEqual(components["camera-isp"]["evidence"],
                         {"status": "case_registered", "case_ids": ["tab5-csi-esp-video-isp"]})
        _, disabled = self.request("/api/v1/devices/cardputer-zero/capabilities")
        self.assertEqual(disabled["model_status"], "unsupported")
        self.assertEqual(disabled["runtime"]["local_status"], "not_applicable")
        self.assertIsNone(disabled["runtime"]["default_mode"])
        with self.assertRaises(HTTPError) as raised:
            self.request("/api/v1/devices/XIAOZHI_CARD_KIT/capabilities")
        self.assertEqual(raised.exception.code, 404)
        with raised.exception as response:
            self.assertEqual(json.load(response)["error"]["code"], "unknown_device")

    def test_v1_catalog_and_capacity(self):
        status, payload = self.request("/api/v1/devices")
        self.assertEqual(status, 200)
        self.assertEqual(payload["api_version"], "v1")
        self.assertCountEqual(
            [row["device_id"] for row in payload["devices"]], SERVICE_INVENTORY_IDS
        )
        rows = {row["device_id"]: row for row in payload["devices"]}
        self.assertIn("stickc-plus", rows)
        self.assertFalse(rows["cardputer-zero"]["supported"])
        self.assertFalse(rows["cardputer-zero"]["creatable"])
        status, capacity = self.request("/api/v1/capacity")
        self.assertEqual(status, 200)
        self.assertEqual(capacity["modes"]["esp32sim"], "enabled")
        self.assertEqual(capacity["worker"]["state"], "ready")
        self.assertFalse(capacity["worker"]["stale"])

        status, draining = self.request(
            "/api/v1/worker/drain",
            method="POST",
            data=b"",
        )
        self.assertEqual(status, 200)
        self.assertEqual(draining["worker"]["state"], "drained")
        status, resumed = self.request(
            "/api/v1/worker/resume",
            method="POST",
            data=b"",
        )
        self.assertEqual(status, 200)
        self.assertEqual(resumed["worker"]["state"], "ready")

    def test_session_renew_rejects_invalid_ttl_before_mutating_lease(self):
        from types import SimpleNamespace
        lease = SimpleNamespace(management_binding=None, renew=mock.Mock(return_value={"renewed": True}))
        with mock.patch.object(self.service, "get_session", return_value=lease):
            for ttl in (None, True, False, -1, 0, 29, 30.5, "60"):
                with self.subTest(ttl=ttl), self.assertRaises(HTTPError) as caught:
                    self.request("/api/v1/sessions/owned/renew", method="POST",
                                 data=json.dumps({"ttl_seconds": ttl}).encode(),
                                 headers={"Content-Type": "application/json"})
                self.assertEqual(caught.exception.code, 400)
                self.assertEqual(json.load(caught.exception)["error"]["code"], "invalid_ttl")
                lease.renew.assert_not_called()
            for payload, expected in (({"ttl_seconds": 30}, 30), ({"ttl_seconds": 7200}, 7200), ({}, self.service.default_ttl)):
                self.assertEqual(self.request("/api/v1/sessions/owned/renew", method="POST",
                                 data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})[0], 200)
                lease.renew.assert_called_with(expected)

    def test_openapi_is_served(self):
        with urlopen(self.base + "/api/v1/openapi.yaml", timeout=5) as response:
            self.assertEqual(response.status, 200)
            document = response.read()
            self.assertIn(b"openapi: 3.1.0", document)
            self.assertIn(b"qemu-unified", document)
            self.assertIn(b"ManifestFirmwareRequest", document)
            self.assertIn(b"network-fault", document)
            self.assertIn(b"/sessions/{session_id}/uiflow-push-download:", document)

    def test_uiflow_push_download_state_in_list_and_detail_is_owner_only(self):
        runtime = device_service_module.esp32sim
        session = Esp32SimDeviceSession(
            self.service, session_id="f" * 32, spec=self.service.specs["chain-captain"],
            runtime="esp32sim", initial_state="running", firmware_id="f" * 64,
            firmware_path=self.service.state_dir / "firmware.fixture", firmware_sha="f" * 64,
            firmware_source="uploaded", source_artifacts=[], ttl_seconds=60,
            ready_marker=None, ready_timeout=10, ready_conditions=None, persist=False,
            session_owner_digest=device_service_module.workbench_digest("Bearer test-creator"),
            network_config={"profile": "esp32sim-sta", "mode": "allowlist", "cloud_egress": {"state": "granted"},
                            "policy": {}},
        )
        session.flash_info = {"runtime_identity": {"service_features": [
            runtime.TCP_EGRESS_AUDIT_FEATURE, runtime.UIFLOW_PUSH_DOWNLOAD_FEATURE,
        ]}}
        session._uiflow_push_download_state = (1, True)
        collection = "/api/v1/sessions"
        detail = f"{collection}/{session.id}"
        with (
            mock.patch.object(Handler, "api_token", "test-creator"),
            mock.patch.object(Handler, "previous_api_token", "test-other"),
            mock.patch.dict(self.service._sessions, {session.id: session}),
        ):
            headers = {"Authorization": "Bearer test-creator"}
            _, result = self.request(collection, headers=headers)
            listed = next(row for row in result["sessions"] if row["session_id"] == session.id)
            _, direct = self.request(detail, headers=headers)
            for payload in (listed, direct):
                self.assertIs(payload["uiflow_push_download"], True)
            _, result = self.request(collection, headers={"Authorization": "Bearer test-other"})
            self.assertNotIn(session.id, [row["session_id"] for row in result["sessions"]])
            with self.assertRaises(HTTPError) as hidden:
                self.request(detail, headers={"Authorization": "Bearer test-other"})
            self.assertEqual(hidden.exception.code, 404)
            with self.assertRaises(HTTPError) as caught:
                self.request(detail + "/uiflow-push-download", method="POST",
                             data=json.dumps({"enabled": False, "padding": "x" * 512}).encode(),
                             headers={"Authorization": "Bearer test-creator", "Content-Type": "application/json"})
            with caught.exception as response:
                self.assertEqual(response.code, 413)

    def test_remote_worker_directory_http_contract(self):
        worker_id = f"remote-{uuid.uuid4().hex[:12]}"
        identity = {
            "worker_id": worker_id,
            "instance_id": "instance-a",
            "generation": 1,
            "stale_after_seconds": 30,
            "endpoint": "http://worker.example:8787",
            "capabilities": {"qemu": True, "network_namespace": True},
            "active_lease_ids": ["lease-1"],
        }
        status, registered = self.request(
            "/api/v1/workers",
            method="POST",
            data=json.dumps(identity).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 201)
        self.assertEqual(registered["worker"]["state"], "ready")
        self.assertEqual(
            registered["worker"]["active_lease_ids"],
            ["lease-1"],
        )

        status, listing = self.request("/api/v1/workers")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(listing["worker_count"], 1)
        self.assertIn(
            worker_id,
            {worker["worker_id"] for worker in listing["workers"]},
        )

        job_request = {
            "label": "queue-contract",
            "request": {
                "device_id": "sticks3",
                "profile": "uiflow2-sticks3-unified",
            },
            "required_capabilities": {"qemu": True},
            "max_attempts": 2,
            "idempotency_key": f"job-{uuid.uuid4().hex[:12]}",
        }
        status, submitted = self.request(
            "/api/v1/jobs",
            method="POST",
            data=json.dumps(job_request).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 201)
        job_id = submitted["job"]["job_id"]
        self.assertEqual(submitted["job"]["status"], "queued")
        status, replay = self.request(
            "/api/v1/jobs",
            method="POST",
            data=json.dumps(job_request).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 201)
        self.assertEqual(replay["job"]["job_id"], job_id)
        self.assertTrue(replay["job"]["idempotent_replay"])

        identity_payload = {
            "worker_id": worker_id,
            "instance_id": "instance-a",
            "generation": 1,
        }
        claim_payload = {
            **identity_payload,
            "claim_idempotency_key": "claim-response-loss-contract",
        }
        status, claimed = self.request(
            "/api/v1/jobs/claim",
            method="POST",
            data=json.dumps(claim_payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(claimed["job"]["job_id"], job_id)
        self.assertEqual(claimed["job"]["status"], "leased")
        self.assertFalse(
            claimed["job"]["claim_idempotent_replay"]
        )
        lease_id = claimed["job"]["lease"]["lease_id"]
        status, claim_replay = self.request(
            "/api/v1/jobs/claim",
            method="POST",
            data=json.dumps(claim_payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(claim_replay["job"]["job_id"], job_id)
        self.assertEqual(
            claim_replay["job"]["lease"]["lease_id"],
            lease_id,
        )
        self.assertTrue(
            claim_replay["job"]["claim_idempotent_replay"]
        )

        status, job_heartbeat = self.request(
            f"/api/v1/jobs/{job_id}/heartbeat",
            method="POST",
            data=json.dumps(
                {**identity_payload, "lease_id": lease_id}
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            job_heartbeat["job"]["lease"]["lease_id"],
            lease_id,
        )
        status, completed = self.request(
            f"/api/v1/jobs/{job_id}/result",
            method="POST",
            data=json.dumps(
                {
                    **identity_payload,
                    "lease_id": lease_id,
                    "state": "PASS",
                    "evidence_sha256": "b" * 64,
                    "summary": {"checks": 4},
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(completed["job"]["status"], "completed")
        status, jobs = self.request(
            "/api/v1/jobs?status=completed&limit=10"
        )
        self.assertEqual(status, 200)
        self.assertGreaterEqual(jobs["counts"]["completed"], 1)
        self.assertIn(
            job_id,
            {job["job_id"] for job in jobs["jobs"]},
        )
        status, cancel_submit = self.request(
            "/api/v1/jobs",
            method="POST",
            data=json.dumps(
                {
                    "label": "cancel-contract",
                    "request": {"device_id": "sticks3"},
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 201)
        cancel_job_id = cancel_submit["job"]["job_id"]
        status, cancelled = self.request(
            f"/api/v1/jobs/{cancel_job_id}/cancel",
            method="POST",
        )
        self.assertEqual(status, 200)
        self.assertEqual(cancelled["job"]["status"], "cancelled")

        heartbeat_payload = {
            "instance_id": "instance-a",
            "generation": 1,
            "active_lease_ids": [],
            "capabilities": {"qemu": True},
        }
        status, heartbeat = self.request(
            f"/api/v1/workers/{worker_id}/heartbeat",
            method="POST",
            data=json.dumps(heartbeat_payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(heartbeat["worker"]["active_lease_count"], 0)
        status, result = self.request(
            f"/api/v1/workers/{worker_id}/results",
            method="POST",
            data=json.dumps(
                {
                    "instance_id": "instance-a",
                    "generation": 1,
                    "lease_id": "lease-1",
                    "state": "PASS",
                    "evidence_sha256": "a" * 64,
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 201)
        self.assertEqual(result["result"]["lease_id"], "lease-1")
        status, drained = self.request(
            f"/api/v1/workers/{worker_id}/drain",
            method="POST",
            data=json.dumps(
                {"instance_id": "instance-a", "generation": 1}
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(drained["worker"]["state"], "drained")
        status, stopped = self.request(
            f"/api/v1/workers/{worker_id}/stop",
            method="POST",
            data=json.dumps(
                {"instance_id": "instance-a", "generation": 1}
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(stopped["worker"]["state"], "stopped")

        request = Request(
            self.base + f"/api/v1/workers/{worker_id}/heartbeat",
            method="POST",
            data=json.dumps(
                {"instance_id": "instance-b", "generation": 1}
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=5)
        self.assertEqual(caught.exception.code, 409)
        error = json.loads(caught.exception.read())
        self.assertEqual(
            error["error"]["code"],
            "worker_identity_mismatch",
        )

    def test_remote_worker_evidence_is_lease_bound_and_required_by_id(self):
        worker_id = f"evidence-{uuid.uuid4().hex[:12]}"
        identity = {
            "worker_id": worker_id,
            "instance_id": "evidence-instance",
            "generation": 1,
        }
        status, _ = self.request(
            "/api/v1/workers",
            method="POST",
            data=json.dumps(
                {
                    **identity,
                    "stale_after_seconds": 30,
                    "capabilities": {"evidence_storage": True},
                    "active_lease_ids": [],
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 201)
        status, submitted = self.request(
            "/api/v1/jobs",
            method="POST",
            data=json.dumps(
                {
                    "label": "evidence-storage",
                    "request": {"device_id": "sticks3"},
                    "required_capabilities": {
                        "evidence_storage": True
                    },
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 201)
        job_id = submitted["job"]["job_id"]
        claim_payload = {
            **identity,
            "job_id": job_id,
        }
        status, claimed = self.request(
            "/api/v1/jobs/claim",
            method="POST",
            data=json.dumps(claim_payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        lease_id = claimed["job"]["lease"]["lease_id"]
        payload = evidence_zip()
        digest = hashlib.sha256(payload).hexdigest()
        Handler.api_token = "test-auth-value"
        try:
            evidence_headers = {
                "Authorization": "Bearer test-auth-value",
                "Content-Type": "application/zip",
                "X-M5-Job-Id": job_id,
                "X-M5-Lease-Id": lease_id,
                "X-M5-Evidence-SHA256": digest,
                **sign_worker_request(
                    "test-auth-value",
                    identity,
                    "POST",
                    "/api/v1/evidence",
                    payload,
                ),
            }
            status, uploaded = self.request(
                "/api/v1/evidence",
                method="POST",
                data=payload,
                headers=evidence_headers,
            )
            self.assertEqual(status, 201)
            evidence = uploaded["evidence"]
            evidence_id = evidence["evidence_id"]
            self.assertEqual(evidence["job_id"], job_id)
            self.assertEqual(evidence["lease_id"], lease_id)
            self.assertEqual(evidence["content_sha256"], digest)
            self.assertFalse(evidence["idempotent_replay"])

            replay_headers = {
                **evidence_headers,
                **sign_worker_request(
                    "test-auth-value",
                    identity,
                    "POST",
                    "/api/v1/evidence",
                    payload,
                ),
            }
            status, replay = self.request(
                "/api/v1/evidence",
                method="POST",
                data=payload,
                headers=replay_headers,
            )
            self.assertEqual(status, 200)
            self.assertTrue(replay["evidence"]["idempotent_replay"])
            self.assertEqual(replay["evidence"]["evidence_id"], evidence_id)

            metadata_request = Request(
                self.base + f"/api/v1/evidence/{evidence_id}",
                headers={"Authorization": "Bearer test-auth-value"},
            )
            with urlopen(metadata_request, timeout=5) as response:
                stored = json.load(response)
            self.assertEqual(stored["evidence"]["evidence_id"], evidence_id)
            content_request = Request(
                self.base + f"/api/v1/evidence/{evidence_id}/content",
                headers={"Authorization": "Bearer test-auth-value"},
            )
            with urlopen(content_request, timeout=5) as response:
                self.assertEqual(response.read(), payload)

            mismatch_payload = {
                **identity,
                "lease_id": lease_id,
                "state": "PASS",
                "evidence_id": "0" * 64,
                "evidence_sha256": digest,
                "summary": {"checks": 1},
            }
            mismatch_body = json.dumps(mismatch_payload).encode()
            mismatch_headers = {
                "Authorization": "Bearer test-auth-value",
                "Content-Type": "application/json",
                **sign_worker_request(
                    "test-auth-value",
                    identity,
                    "POST",
                    f"/api/v1/jobs/{job_id}/result",
                    mismatch_body,
                ),
            }
            with self.assertRaises(HTTPError) as caught:
                self.request(
                    f"/api/v1/jobs/{job_id}/result",
                    method="POST",
                    data=mismatch_body,
                    headers=mismatch_headers,
                )
            self.assertEqual(caught.exception.code, 409)
            self.assertEqual(
                json.load(caught.exception)["error"]["code"],
                "evidence_id_mismatch",
            )

            result_payload = {
                **mismatch_payload,
                "evidence_id": evidence_id,
            }
            result_body = json.dumps(result_payload).encode()
            result_headers = {
                "Authorization": "Bearer test-auth-value",
                "Content-Type": "application/json",
                **sign_worker_request(
                    "test-auth-value",
                    identity,
                    "POST",
                    f"/api/v1/jobs/{job_id}/result",
                    result_body,
                ),
            }
            status, completed = self.request(
                f"/api/v1/jobs/{job_id}/result",
                method="POST",
                data=result_body,
                headers=result_headers,
            )
            self.assertEqual(status, 200)
            self.assertEqual(
                completed["job"]["result"]["evidence_id"],
                evidence_id,
            )
            self.assertEqual(
                completed["job"]["result"]["evidence_sha256"],
                digest,
            )
        finally:
            Handler.api_token = None

    def test_reclaimed_lease_rejects_the_previous_worker_result(self):
        worker_id = f"fence-{uuid.uuid4().hex[:12]}"
        identity = {
            "worker_id": worker_id,
            "instance_id": "fence-instance",
            "generation": 1,
        }
        status, _registered = self.request(
            "/api/v1/workers",
            method="POST",
            data=json.dumps(
                {
                    **identity,
                    "stale_after_seconds": 30,
                    "capabilities": {"lease_fence": True},
                    "active_lease_ids": [],
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 201)
        status, submitted = self.request(
            "/api/v1/jobs",
            method="POST",
            data=json.dumps(
                {
                    "label": "lease-fence",
                    "request": {"device_id": "sticks3"},
                    "required_capabilities": {"lease_fence": True},
                    "max_attempts": 2,
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 201)
        job_id = submitted["job"]["job_id"]
        status, first = self.request(
            "/api/v1/jobs/claim",
            method="POST",
            data=json.dumps({**identity, "job_id": job_id}).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        first_lease_id = first["job"]["lease"]["lease_id"]

        self.assertEqual(
            self.service.worker_queue.reconcile(
                [
                    {
                        **identity,
                        "state": "ready",
                        "stale": True,
                        "accepting_leases": False,
                    }
                ]
            )["released_jobs"],
            1,
        )
        status, second = self.request(
            "/api/v1/jobs/claim",
            method="POST",
            data=json.dumps({**identity, "job_id": job_id}).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        second_lease_id = second["job"]["lease"]["lease_id"]
        self.assertNotEqual(first_lease_id, second_lease_id)

        stale_result = Request(
            self.base + f"/api/v1/jobs/{job_id}/result",
            method="POST",
            data=json.dumps(
                {
                    **identity,
                    "lease_id": first_lease_id,
                    "state": "PASS",
                    "summary": {"stale": True},
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(stale_result, timeout=5)
        self.assertEqual(caught.exception.code, 409)
        error = json.loads(caught.exception.read())
        self.assertEqual(
            error["error"]["code"],
            "job_lease_mismatch",
        )
        still_leased = self.service.worker_queue.get_job(job_id)
        self.assertEqual(still_leased["status"], "leased")
        self.assertEqual(
            still_leased["lease"]["lease_id"],
            second_lease_id,
        )

        status, completed = self.request(
            f"/api/v1/jobs/{job_id}/result",
            method="POST",
            data=json.dumps(
                {
                    **identity,
                    "lease_id": second_lease_id,
                    "state": "PASS",
                    "summary": {"attempt": 2},
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(completed["job"]["status"], "completed")
        self.assertEqual(
            completed["job"]["result"]["lease_id"],
            second_lease_id,
        )
        status, _stopped = self.request(
            f"/api/v1/workers/{worker_id}/stop",
            method="POST",
            data=json.dumps(identity).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 200)

    def test_storage_stats_and_manual_prune(self):
        status, storage = self.request("/api/v1/storage")
        self.assertEqual(status, 200)
        self.assertIn("sessions", storage)
        self.assertIn("evidence", storage)
        self.assertIn("policy", storage)
        self.assertIn("free_bytes", storage["disk"])

        status, pruned = self.request(
            "/api/v1/storage/prune?include_cache=0",
            method="POST",
            data=b"",
        )
        self.assertEqual(status, 200)
        self.assertIn("pruned_sessions", pruned)
        self.assertIn("records_removed", pruned["evidence"])
        self.assertFalse(pruned["cache"]["freed_bytes"])

    def test_artifact_and_firmware_round_trip(self):
        status, artifact = self.request(
            "/api/v1/artifacts",
            method="POST",
            data=b"\xe9" + b"A" * 31,
            headers={
                "Content-Type": "application/octet-stream",
                "X-Artifact-Name": "probe.bin",
            },
        )
        self.assertEqual(status, 201)
        body = json.dumps(
            {
                "device_id": "sticks3",
                "kind": "merged",
                "artifact_id": artifact["artifact_id"],
            }
        ).encode()
        status, firmware = self.request(
            "/api/v1/firmware",
            method="POST",
            data=body,
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 201)
        self.assertEqual(firmware["device_id"], "sticks3")
        status, fetched = self.request(f"/api/v1/firmware/{firmware['firmware_id']}")
        self.assertEqual(status, 200)
        self.assertEqual(fetched["sha256"], firmware["sha256"])

    def test_streamed_artifact_http_upload(self):
        payload = b"web-burner-stream" * 32768
        first = payload[:200000]
        second = payload[200000:]
        status, upload = self.request(
            "/api/v1/artifact-uploads",
            method="POST",
            data=json.dumps(
                {
                    "expected_size": len(payload),
                    "expected_sha256": hashlib.sha256(payload).hexdigest(),
                    "name": "web-burner.bin",
                    "content_type": "application/octet-stream",
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 202)
        upload_id = upload["upload_id"]
        status, progress = self.request(
            f"/api/v1/artifact-uploads/{upload_id}/chunks",
            method="POST",
            data=first,
            headers={
                "Content-Type": "application/octet-stream",
                "X-Chunk-Offset": "0",
                "X-Chunk-SHA256": hashlib.sha256(first).hexdigest(),
            },
        )
        self.assertEqual(status, 202)
        self.assertEqual(progress["next_offset"], len(first))
        status, resumed = self.request(
            f"/api/v1/artifact-uploads/{upload_id}"
        )
        self.assertEqual(status, 200)
        self.assertEqual(resumed["received_bytes"], len(first))
        status, progress = self.request(
            f"/api/v1/artifact-uploads/{upload_id}/chunks",
            method="POST",
            data=second,
            headers={
                "Content-Type": "application/octet-stream",
                "X-Chunk-Offset": str(len(first)),
                "X-Chunk-SHA256": hashlib.sha256(second).hexdigest(),
            },
        )
        self.assertEqual(status, 202)
        self.assertEqual(progress["next_offset"], len(payload))
        status, artifact = self.request(
            f"/api/v1/artifact-uploads/{upload_id}/complete",
            method="POST",
            data=b"",
        )
        self.assertEqual(status, 201)
        self.assertEqual(
            artifact["artifact_id"], hashlib.sha256(payload).hexdigest()
        )
        status, stored = self.request(
            f"/api/v1/artifacts/{artifact['artifact_id']}"
        )
        self.assertEqual(status, 200)
        self.assertEqual(stored["size"], len(payload))

        status, aborted = self.request(
            "/api/v1/artifact-uploads",
            method="POST",
            data=json.dumps(
                {
                    "expected_size": 1,
                    "expected_sha256": hashlib.sha256(b"x").hexdigest(),
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 202)
        status, deleted = self.request(
            f"/api/v1/artifact-uploads/{aborted['upload_id']}",
            method="DELETE",
        )
        self.assertEqual(status, 200)
        self.assertTrue(deleted["aborted"])

    def test_webburner_http_import(self):
        package = webburner_package(build_flash())
        status, artifact = self.request(
            "/api/v1/artifacts",
            method="POST",
            data=package,
            headers={
                "Content-Type": "application/zip",
                "X-Artifact-Name": "web-probe.zip",
            },
        )
        self.assertEqual(status, 201)
        status, firmware = self.request(
            "/api/v1/firmware/import",
            method="POST",
            data=json.dumps(
                {
                    "device_id": "sticks3",
                    "artifact_id": artifact["artifact_id"],
                    "required_capabilities": ["wifi", "screen"],
                    "optional_capabilities": ["IR"],
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 201)
        self.assertEqual(firmware["kind"], "manifest")
        self.assertEqual(
            firmware["manifest"]["provenance"]["source_format"],
            "web-manifest",
        )
        self.assertEqual(firmware["manifest"]["artifact"]["kind"], "merged-flash")
        self.assertEqual(
            firmware["manifest"]["capabilities"],
            {
                "required": ["display", "wifi"],
                "optional": ["ir"],
                "detected": [],
                "observed": [],
                "observation": {
                    "status": "SCANNED",
                    "source": "normalized-flash",
                    "bytes_total": 8388608,
                    "bytes_scanned": 8388608,
                    "truncated": False,
                },
            },
        )
        mismatch_request = Request(
            self.base + "/api/v1/firmware/import",
            method="POST",
            data=json.dumps(
                {
                    "device_id": "sticks3",
                    "artifact_id": artifact["artifact_id"],
                    "required_capabilities": ["camera"],
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as mismatch_error:
            urlopen(mismatch_request, timeout=5)
        self.assertEqual(mismatch_error.exception.code, 409)
        mismatch = json.loads(mismatch_error.exception.read())
        self.assertEqual(
            mismatch["error"]["code"],
            "unsupported_firmware_capability",
        )
        self.assertTrue(
            any(
                issue.get("requirement") == "camera"
                for issue in mismatch["error"]["issues"]
            )
        )
        status, optional_firmware = self.request(
            "/api/v1/firmware/import",
            method="POST",
            data=json.dumps(
                {
                    "device_id": "sticks3",
                    "artifact_id": artifact["artifact_id"],
                    "required_capabilities": ["wifi"],
                    "optional_capabilities": ["camera"],
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 201)
        self.assertEqual(
            optional_firmware["manifest"]["validation"]["status"],
            "PASS",
        )
        self.assertIn(
            "unsupported_optional_capability",
            {
                warning["code"]
                for warning in optional_firmware["manifest"]["validation"][
                    "warnings"
                ]
            },
        )
        invalid_request = Request(
            self.base + "/api/v1/firmware/import",
            method="POST",
            data=json.dumps(
                {
                    "device_id": "sticks3",
                    "artifact_id": artifact["artifact_id"],
                    "required_capabilities": "wifi",
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as invalid_error:
            urlopen(invalid_request, timeout=5)
        self.assertEqual(invalid_error.exception.code, 400)
        invalid = json.loads(invalid_error.exception.read())
        self.assertEqual(
            invalid["error"]["code"],
            "invalid_capability_requirements",
        )

    def test_device_state_endpoint(self):
        spec = self.service.specs["sticks3"]
        firmware_path = Path(self.tmp.name) / "state-firmware.bin"
        firmware_path.write_bytes(b"\xff" * 1024)
        session = DeviceSession(
            self.service,
            session_id="b" * 32,
            spec=spec,
            firmware_id="f" * 64,
            firmware_path=firmware_path,
            firmware_sha="f" * 64,
            firmware_source="uploaded",
            source_artifacts=[],
            ttl_seconds=60,
            ready_marker=None,
            ready_timeout=10,
            ready_conditions=None,
        )
        session.state = "stopped"
        session.device_state_path.write_text(
            json.dumps(
                {
                    "session_id": session.id,
                    "device_id": "sticks3",
                    "state": "running",
                    "supported": True,
                    "available": True,
                    "source": "live",
                    "captured_at": "2026-10-22T00:00:00+00:00",
                    "components": {"power": {"properties": {"vbat-mv": 4000}}},
                    "errors": {},
                }
            )
        )
        self.service._sessions[session.id] = session
        status, payload = self.request(
            f"/api/v1/sessions/{session.id}/device-state"
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["source"], "persisted")
        self.assertEqual(
            payload["components"]["power"]["properties"]["vbat-mv"], 4000
        )
        self.service._sessions.pop(session.id, None)


class LegacyApiAuthTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.service = DeviceService(
            state_dir=Path(cls.tmp.name),
            api_token="test-auth-value",
        )

        class AuthHandler(Handler):
            api_token = "test-auth-value"
            service = cls.service

        cls.handler = AuthHandler
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), AuthHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        cls.service.close_all()
        cls.tmp.cleanup()

    def test_legacy_api_requires_token(self):
        with self.assertRaises(HTTPError) as context:
            urlopen(self.base + "/api/devices", timeout=5)
        self.assertEqual(context.exception.code, 401)
        request = Request(
            self.base + "/api/devices",
            headers={"Authorization": "Bearer test-auth-value"},
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)

    def test_remote_worker_api_requires_token(self):
        with self.assertRaises(HTTPError) as context:
            urlopen(self.base + "/api/v1/workers", timeout=5)
        self.assertEqual(context.exception.code, 401)

        request = Request(
            self.base + "/api/v1/workers",
            method="POST",
            data=json.dumps(
                {
                    "worker_id": "auth-worker",
                    "instance_id": "auth-instance",
                    "generation": 1,
                    "capabilities": {"qemu": True},
                }
            ).encode(),
            headers={
                "Authorization": "Bearer test-auth-value",
                "Content-Type": "application/json",
            },
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 201)
            payload = json.load(response)
        self.assertEqual(payload["worker"]["worker_id"], "auth-worker")

        with self.assertRaises(HTTPError) as unsigned:
            request = Request(
                self.base + "/api/v1/workers/auth-worker/heartbeat",
                method="POST",
                data=json.dumps(
                    {
                        "worker_id": "auth-worker",
                        "instance_id": "auth-instance",
                        "generation": 1,
                    }
                ).encode(),
                headers={
                    "Authorization": "Bearer test-auth-value",
                    "Content-Type": "application/json",
                },
            )
            urlopen(request, timeout=5)
        self.assertEqual(unsigned.exception.code, 401)

        heartbeat_payload = json.dumps(
            {
                "worker_id": "auth-worker",
                "instance_id": "auth-instance",
                "generation": 1,
                "state": "ready",
                "active_lease_ids": [],
            }
        ).encode()
        signed_headers = sign_worker_request(
            "test-auth-value",
            {
                "worker_id": "auth-worker",
                "instance_id": "auth-instance",
                "generation": 1,
            },
            "POST",
            "/api/v1/workers/auth-worker/heartbeat",
            heartbeat_payload,
        )
        request = Request(
            self.base + "/api/v1/workers/auth-worker/heartbeat",
            method="POST",
            data=heartbeat_payload,
            headers={
                "Authorization": "Bearer test-auth-value",
                "Content-Type": "application/json",
                **signed_headers,
            },
        )
        with urlopen(request, timeout=5) as response:
            self.assertEqual(response.status, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
