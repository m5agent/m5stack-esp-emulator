"""Pinned esp32sim native runtime and its private single-owner control stream."""
from __future__ import annotations

from dataclasses import dataclass, replace
from functools import lru_cache
import hashlib
import http.client
import ipaddress
import json
import math
import os
import shutil
import subprocess
import sys
from urllib.parse import urlencode, urlsplit
import re
from pathlib import Path
import socket
import struct
import threading
import time

from device_service_errors import ServiceError
from device_service_softap_peer import (
    PROFILE as CARDPUTER_SOFTAP_PROFILE, STICKS3_PROVISION_PROFILE, STOPWATCH_PROVISION_PROFILE,
)
from device_service_network import parse_network_policy
from device_service_input import action_seconds, control_name
from device_service_encoder import (
    DEFAULT_EDGE_PERIOD_MS, validate_encoder_delta, validate_encoder_edge_period_ms,
)
from firmware_analysis import find_flash_bootloader, parse_partition_table
from review_sta_config import PROFILE as REVIEW_STA_PROFILE, parse_review_sta

RUNTIME = "esp32sim"
BACKEND = "esp32sim-esp32s3"
ROOT = Path(__file__).resolve().parents[2]
LOCK = ROOT / "scripts/esp32sim-runtime.lock.json"
ROM_NAME = "esp32s3_rev0_rom.elf"
CLASSIC_ROM_NAME = "esp32_rev300_rom.elf"
P4_ROM_NAME = "esp32p4_rev0_rom.elf"
P4_REV3_ROM_NAME = "esp32p4_rev300_rom.elf"
COREP4X_FACTORY_SHA256 = "858b1c2194a9be201731c141ce87f4887149affef36b343cbc9761fddb278970"
C6_ROM_NAME = "esp32c6_rev0_rom.elf"
C61_ROM_NAME = "esp32c61_rev100_rom.elf"
COREP4X_A172_FEATURE = "corep4x-a172"
MAX_PCM_BYTES = 16 * 1024 * 1024
CARDPUTER_SOFTAP_DEVICE = "cardputer-adv"
DUAL_KMETER_BOARD = "m5stack-cores3+dual-kmeter"
DUAL_KMETER_PATH = "/board/dual-kmeter"
CLOUD_EGRESS_FEATURE = "net-allowlist-measured-flash"
CLOUD_TLS_SNI_FEATURE = "net-allowlist-tls-sni"
UIFLOW_PUSH_DOWNLOAD_HOST = "m5stack-cloud-project.oss-cn-shenzhen.aliyuncs.com"
UIFLOW_PUSH_DOWNLOAD_FEATURE = "uiflow-push-download"
TCP_EGRESS_AUDIT_FEATURE = "tcp-egress-audit"
TCP_EGRESS_FLUSH_FEATURE = "tcp-egress-flush"
TCP_EGRESS_SAMPLE_LIMIT = 32
TCP_EGRESS_REASONS = {
    "allowed": {"allowlisted_tuple", "allowlisted_sni"},
    "denied": {"tuple_not_allowlisted", "restricted_network", "executable_flash_modified",
               "sni_missing", "sni_mismatch", "sni_timeout", "sni_not_tls", "sni_malformed",
               "sni_oversized", "sni_encrypted", "sni_capacity"},
}
TCP_EGRESS_DNS_NAME = re.compile(r"[a-z0-9-]{1,63}(?:\.[a-z0-9-]{1,63})+")
C61_STATION_FEATURE = "c61-wifi-sta"
CLOUD_EGRESS_POLICY = Path(__file__).with_name("uiflow-cloud-egress.json")
MAX_CLOUD_GRANTS = 32
CLOUD_DNS_DEADLINE_SECONDS = 5
CLOUD_NONPUBLIC_RANGES = tuple(map(ipaddress.IPv4Network, (
    "168.63.129.16/32", "192.0.0.0/24", "192.88.99.0/24", "240.0.0.0/4",
)))
CLOUD_DNS_ERRORS = (ValueError, OSError, subprocess.SubprocessError, http.client.HTTPException, KeyError, TypeError)


@dataclass(frozen=True)
class Board:
    name: str
    flash: int
    psram: int
    size: tuple[int, int] | None
    chip_id: int = 9
    touch: bool = False
    repl: str = "uart0"
    uiflow2: bool = False
    needs_uart_dupterm: bool = False
    coprocessor: str | None = None

    @property
    def control_name(self):
        # The fork's attachment selector still reports the physical board.
        return "m5stack-cores3" if self.name == DUAL_KMETER_BOARD else self.name

    @property
    def is_p4(self):
        return self.chip_id == 0x12

    @property
    def is_tab5(self):
        return self.name.startswith("m5stack-tab5")

    @property
    def has_review_sta_radio(self):
        return self.chip_id in {0, 9, 13}

    def supports_default_station(self, features):
        # The classic radio is shared, but these boards lack same-board STA evidence.
        if self.name in {"m5stack-m5stick", "m5stack-stickt2"}:
            return False
        radio = self.has_review_sta_radio or self.is_tab5 or (
            self.coprocessor == "a172" and COREP4X_A172_FEATURE in features
        ) or (
            self.chip_id == 0x14 and C61_STATION_FEATURE in features
        )
        return radio and "net-restricted" in features

    @property
    def repl_console(self):
        return self.repl

    @property
    def backend(self):
        if self.is_p4:
            return "esp32sim-esp32p4"
        return "esp32sim-esp32c61" if self.chip_id == 0x14 else BACKEND

    @property
    def rom_name(self):
        return {0: CLASSIC_ROM_NAME, 13: C6_ROM_NAME, 0x12: P4_REV3_ROM_NAME, 0x14: C61_ROM_NAME}.get(self.chip_id, ROM_NAME)


def _load_boards():
    groups = {"esp32-lx6": 0, "esp32-s3": 9, "esp32-c6": 13, "esp32-p4": 0x12, "esp32-c61": 0x14}
    catalog = json.loads((ROOT / "devices/catalog.source.json").read_text())
    boards, variants = {}, {}
    for device in catalog["devices"]:
        native = device["runtime"].get(RUNTIME)
        if native is None:
            continue
        device_id = device["id"]
        board = Board(
            native["board"], native["flash_bytes"], native["psram_bytes"],
            tuple(native["frame_size"]) if "frame_size" in native else None,
            groups[device["group"]], native.get("touch", False),
            "usb" if device["group"] in {"esp32-c6", "esp32-c61"} else "uart0",
            device.get("uiflow2", {}).get("supported") is True,
            # Tab5 v2.5.5 does not expose the MicroPython REPL on USB-JTAG.
            device_id == "tab5"
            or (device["group"] == "esp32-s3" and device_id not in {"atoms3", "atom-echos3r"}),
        )
        boards[device_id] = board
        if native.get("variants"):
            variants[device_id] = {
                name: replace(board, name=values.get("board", board.name),
                              flash=values.get("flash_bytes", board.flash),
                              coprocessor=values.get("coprocessor"))
                for name, values in native["variants"].items()
            }
    return boards, variants


BOARDS, BOARD_VARIANTS = _load_boards()
TAB5_PANELS = {
    "auto": replace(BOARDS["tab5"], name="m5stack-tab5-auto"),
    "gt911-ili9881c": BOARDS["tab5"],
    **BOARD_VARIANTS["tab5"],
}
SD_DEVICES = frozenset({
    "cores3", "stackchan", "cardputer", "cardputer-adv", "tab5", "basic-v27", "fire-v26", "m5go-v26", "m5paper",
    "core2", "paperdiy", "papermono", "papers3", "papercolor", "stamplc",
})
CAMERA_DEVICES = frozenset({"timercamera", "cores3", "stackchan", "atoms3r-cam", "atoms3r-m12", "tab5"})
CAMERA_SEQUENCE_DEVICES = frozenset({"atoms3r-cam", "atoms3r-m12"})
GROVE_TMP105_DEVICES = frozenset({"atom-echo", "basic-v27"})
ATOM_IO_DEVICES = frozenset({"atom-echo", "atomu", "atom-lite", "atom-matrix", "atom-matrix-v11"})
REPL_DEVICES = frozenset(device_id for device_id, board in BOARDS.items() if board.uiflow2)
S3_ATOM_IO_PINS = {
    "atoms3-lite": 41, "atoms3u": 41, "atom-echos3r": 41,
    "atoms3r-cam": 41, "atoms3r-m12": 41,
}
# Paths are scoped by the catalog's per-device probes. For example, /board/imu
# is an MPU6886 on StickC and a BMI270 on StickS3.
LEGACY_STATE_PATHS = {
    "/machine/aw9523": "aw9523",
    "/machine/aw9523-59": "aw9523",
    "/machine/axp2101": "pmic",
    "/machine/bmi270": "imu",
    "/machine/bmm150": "magnetometer",
    "/machine/es8311": "es8311",
    "/machine/et047tc1": "panel/controller",
    "/machine/gc0308": "gc0308",
    "/machine/ina226": "ina226",
    "/machine/ina226-40": "ina226",
    "/machine/ip2315": "charger",
    "/machine/ip5306": "ip5306",
    "/machine/lm75-48": "lm75",
    "/machine/lp5562": "lp5562",
    "/machine/ltr553": "ltr553",
    "/machine/m5-lcd-cam": "camera",
    "/machine/m5ioe1": "ioe1",
    "/machine/m5pm1": "pmic",
    "/machine/mpu6886": "imu",
    "/machine/ov3660": "ov3660",
    "/machine/pcf8563": "rtc",
    "/machine/pi4ioe-43": "pi4ioe",
    "/machine/rx8130": "rtc",
    "/machine/rx8130-32": "rtc",
    "/machine/si12t": "si12t",
    "/machine/sht40": "sht40",
}
BOARD_STATE_DEVICES = frozenset({
    *S3_ATOM_IO_PINS, "atoms3", "atoms3r", "basic-v27", "papercolor", "paperdiy",
    "papermono", "papers3", "stackchan", "stamplc", "stickc", "stickc-plus",
    "stickc-plus2", "sticks3", "stopwatch",
})
NATIVE_BOARD_STATE_PATHS = {
    "chain-captain": {name: f"/machine/board/{name}" for name in ("pmic", "chain", "rgb")},
    "corematrix": {name: f"/machine/board/{path}" for name, path in (
        ("pm1", "pmic"), ("ioe1", "ioe1"), ("matrix", "matrix"), ("imu", "imu"),
    )},
    "nanoc6": {"rgb": "/machine/board/rgb", "ir": "/machine/board/ir",
               "button": "/machine/soc/gpio/9"},
    "nesso-n1": {name: f"/machine/board/{path}" for name, path in (
        ("pi4ioe-43", "pi4ioe-43"), ("pi4ioe-44", "pi4ioe-44"),
        ("bq27220", "bq27220"), ("aw32001", "aw32001"), ("bmi270", "imu"),
    )},
    "tab5": {name: f"/machine/board/{path}" for name, path in (
        ("pi4ioe-43", "pi4ioe-43"), ("pi4ioe-44", "pi4ioe-44"),
        ("ina226", "ina226"), ("rx8130", "rtc"), ("bmi270", "imu"), ("panel", "panel/controller"),
    )},
}


def supports_device_state(device, features):
    return (device == "stackchan"
            or device == "dial" and "dial-encoder-state" in features
            or device in ATOM_IO_DEVICES and "state-snapshot" in features
            or device in NATIVE_BOARD_STATE_PATHS and "expanded-board-state" in features
            or device in BOARD_STATE_DEVICES and "board-device-state" in features)

def partition_table_offset(device_id, firmware_sha):
    # The verified ESP-IDF UserDemo bootloader extends through 0x8000.
    if device_id == "corep4x" and firmware_sha == COREP4X_FACTORY_SHA256:
        return 0x9000
    return 0x8000


def p4_rom_name(flash):
    # The CLI selects rev >= 3 from the P4 bootloader header at 0x2000.
    with flash.open("rb") as stream:
        stream.seek(0x2000)
        header = stream.read(24)
    if len(header) == 24 and header[0] == 0xE9 and header[12:14] == b"\x12\0":
        if int.from_bytes(header[15:17], "little") >= 300:
            return P4_REV3_ROM_NAME
    return P4_ROM_NAME


DEFAULT_TAB5_BLE_SIDECAR = "2.12.6"
TAB5_BLE_SIDECARS = {DEFAULT_TAB5_BLE_SIDECAR: "tab5_c6_ble", "1.4.1": "tab5_c6_ble_factory"}


def tab5_c6_asset_key(ble):
    if ble is None:
        return "tab5_c6"
    return TAB5_BLE_SIDECARS[ble.get("sidecar_version", DEFAULT_TAB5_BLE_SIDECAR)]


def c6_asset_key(board, ble):
    if board.is_tab5:
        return tab5_c6_asset_key(ble)
    return "corep4x_a172" if board.coprocessor == "a172" else None


@dataclass(frozen=True)
class Installation:
    binary: Path
    rom: Path
    manifest: Path

    @classmethod
    def discover(cls):
        folder = Path(os.environ.get("M5_ESP32SIM_RUNTIME_DIR", ROOT / ".work/esp32sim-runtime")).resolve()
        rom_dir = Path(os.environ.get("ESP32SIM_ROM_DIR", folder / "roms")).resolve()
        return cls(folder / "esp32sim", rom_dir / ROM_NAME, folder / "runtime.json")

    def binary_for(self, board):
        return self.binary.with_name("esp32sim-p4") if board.is_p4 else self.binary

    def runtime_paths(self, board, lock, *, ble=None):
        key = c6_asset_key(board, ble)
        if key is None:
            return [self.binary_for(board), self.board_rom(board)]
        p4_roms = (P4_ROM_NAME, P4_REV3_ROM_NAME) if board.is_tab5 else (board.rom_name,)
        return [
            self.binary_for(board),
            *(self.rom.with_name(name) for name in (*p4_roms, C6_ROM_NAME)),
            *self.c6_paths(lock, key).values(),
        ]

    def c6_paths(self, lock, key):
        folder = self.manifest.parent / key.replace("_", "-")
        return {role: folder / row["path"] for role, row in lock[key]["files"].items()}

    def tab5_c6_paths(self, lock, *, ble):
        return self.c6_paths(lock, tab5_c6_asset_key(ble))

    def board_rom(self, board):
        return self.rom if board.rom_name == ROM_NAME else self.rom.with_name(board.rom_name)

    def missing(self, board):
        lock = json.loads(LOCK.read_text())
        return [path for path in [self.manifest, *self.runtime_paths(board, lock)] if not path.is_file()]

    def identity(self, board, flash=None, *, ble=None):
        try:
            lock = json.loads(LOCK.read_text())
            manifest = json.loads(self.manifest.read_text())
            binary, *assets = self.runtime_paths(board, lock, ble=ble)
            digest = asset_sha(binary)
            expected_binary = manifest["p4_binary_sha256" if board.is_p4 else "binary_sha256"]
            if (manifest["commit"] != lock["commit"] or expected_binary != digest
                    or manifest["service_patch_sha256"] != lock["service_patch_sha256"]
                    or not os.access(binary, os.X_OK)):
                raise ValueError("esp32sim executable differs from runtime manifest")
            rom = p4_rom_name(flash) if board.is_tab5 and flash is not None else assets[0].name
            observed = {path.name: asset_sha(path) for path in assets}
            expected = {path.name: lock["roms"][path.name] for path in assets if path.suffix == ".elf"}
            key = c6_asset_key(board, ble)
            if key is not None:
                sidecar = lock[key]
                expected.update({Path(row["path"]).name: row["sha256"]
                                 for row in sidecar["files"].values()})
            if observed != expected:
                raise ValueError("esp32sim ROM or co-processor asset differs from runtime lock")
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise ServiceError(
                "backend_not_ready",
                f"Provision the pinned esp32sim assets for {board.name}; see docs/deployment.md", 503,
            ) from error
        return {
            "runtime": RUNTIME, "commit": lock["commit"], "binary_sha256": digest,
            "rom_sha256": observed[rom], "board": board.name, "control_protocol": 1,
            "service_patch_sha256": lock["service_patch_sha256"],
            "flash_bytes": board.flash, "psram_bytes": board.psram,
            **({"service_features": lock["service_features"]} if "service_features" in lock else {}),
            **({"rom": rom, "coprocessor": {"esp_hosted_version": sidecar["version"],
                 "rom_sha256": observed[C6_ROM_NAME],
                 "images_sha256": {k: row["sha256"] for k, row in sidecar["files"].items()},
                 **{field: sidecar[field] for field in ("module", "image_origin", "ble_modem_sleep")
                    if field in sidecar}}} if key is not None else {}),
        }

    def ready(self, board, *, ble=None):
        try:
            self.identity(board, **({"ble": ble} if ble is not None else {}))
        except ServiceError:
            return False
        return True


@lru_cache(maxsize=16)
def file_sha(path, _inode, _size, _mtime):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def asset_sha(path):
    stat = path.stat()
    return file_sha(path, stat.st_ino, stat.st_size, stat.st_mtime_ns)


def validate_memory(board, data, psram):
    if psram is not None and (type(psram) is not int or not 0 <= psram <= board.psram):
        raise ServiceError("unsupported_firmware_capability", "Firmware PSRAM exceeds the esp32sim board capacity", 409)
    boot = find_flash_bootloader(data, board.chip_id)
    declared = boot.get("flash_size")
    partitions = parse_partition_table(data)["partitions"]
    partition_end = max((p["offset"] + p["size"] for p in partitions), default=0)
    if len(data) > board.flash or (declared is not None and (partition_end > declared or declared > board.flash)):
        raise ServiceError("firmware_flash_mismatch", "Firmware flash layout exceeds the esp32sim board capacity", 422)


def cloud_egress_enabled(features):
    return CLOUD_EGRESS_FEATURE in features and os.environ.get("M5_ESP32SIM_UIFLOW_CLOUD", "1") == "1"


def parse_tcp_egress_audit(message):
    """Read metadata only from the private runtime channel."""
    counts = {decision: message.get(decision) for decision in TCP_EGRESS_REASONS}
    rows = message.get("attempts")
    if (not all(type(value) is int and 0 <= value < 2**63 for value in counts.values())
            or not isinstance(rows, list) or len(rows) > 2 * TCP_EGRESS_SAMPLE_LIMIT):
        return None
    attempts = []
    for row in rows:
        if not isinstance(row, dict):
            return None
        decision, reason = row.get("decision"), row.get("reason")
        port, guest_us = row.get("dest_port"), row.get("guest_us")
        ip, names = row.get("dest_ip"), row.get("dns_names")
        if (not isinstance(decision, str) or not isinstance(reason, str)
                or reason not in TCP_EGRESS_REASONS.get(decision, ())
                or type(port) is not int or not 0 <= port <= 65535
                or type(guest_us) is not int or not 0 <= guest_us < 2**63
                or not isinstance(ip, str) or len(ip) > 15
                or not isinstance(names, list) or len(names) > 4
                or not all(isinstance(name, str) and len(name) <= 253
                           and TCP_EGRESS_DNS_NAME.fullmatch(name) for name in names)):
            return None
        try:
            address = str(ipaddress.IPv4Address(ip))
        except ipaddress.AddressValueError:
            return None
        if reason == "allowlisted_sni":
            if row.get("sni") != "matched":
                return None
        elif "sni" in row:
            return None
        attempts.append({
            "guest_us": guest_us, "dest_ip": address, "dest_port": port,
            "dns_names": names, "decision": decision, "reason": reason,
            **({"sni": "matched"} if reason == "allowlisted_sni" else {}),
        })
    return counts, attempts


def _cloud_egress_policy():
    # An operator may stamp a deployment with its own registry. The path is
    # trusted input on the same level as the checked-in file: whoever sets it
    # already controls the service process.
    policy = json.loads(Path(os.environ.get("M5_ESP32SIM_UIFLOW_CLOUD_POLICY", CLOUD_EGRESS_POLICY)).read_text())
    if not isinstance(policy["endpoints"], list) or len(policy["endpoints"]) > MAX_CLOUD_GRANTS:
        raise ValueError("invalid UIFlow2 cloud egress policy")
    return policy


def recognizes_cloud_image(device_id, *image_sha256s):
    allowed = _cloud_egress_policy()["official_images"].get(device_id, {})
    return any(digest in allowed for digest in image_sha256s)


def cloud_flash_measurements(image, table):
    """Physical boot sectors and every app slot, including empty slots.

    The OTA selection sector is boot state, not executable Flash: it only
    chooses among application slots that are all measured here, so writing it
    cannot introduce unmeasured code. An ESP-Hosted C6 bootloader synthesises
    that selection on an OTA-less first boot.
    """
    boot_end = table["offset"] + 4096
    partitions = table["partitions"]
    ranges = [(0, boot_end)]
    ranges.extend((part["offset"], part["size"]) for part in partitions
                  if part["type"] in {0, 2, 3})
    if not table["valid"] or not any(part["type"] == 0 for part in partitions):
        return []
    if any(start < 0 or size <= 0 or start + size > len(image) for start, size in ranges):
        return []
    # Aliasing a data partition with protected sectors is not a valid cloud layout.
    for part in partitions:
        if part["type"] != 1 or part["subtype"] == 0:
            continue
        lo, hi = part["offset"], part["offset"] + part["size"]
        if any(lo < start + size and start < hi for start, size in ranges):
            return []
    view = memoryview(image)
    return [(start, size, hashlib.sha256(view[start:start + size]).hexdigest())
            for start, size in sorted(ranges)]


def cloud_egress_endpoints(image, partitions, *, features=()):
    """Select static transports and SNI-bound cloud endpoints for an admitted image."""
    policy = _cloud_egress_policy()
    app_ranges = [(part["offset"], part["offset"] + part["size"]) for part in partitions if part["type"] == 0]
    endpoints = []
    for row in policy["endpoints"]:
        if (row["name"].lower() == UIFLOW_PUSH_DOWNLOAD_HOST or row.get("requires_opt_in") is True
                or row.get("enabled", True) is not True):
            continue
        endpoint = {field: row[field] for field in ("name", "protocol", "port")}
        if "require_tls_sni" in row:
            if row["require_tls_sni"] is not True or endpoint["protocol"] != "tcp":
                raise ValueError("invalid UIFlow2 cloud TLS SNI grant")
            if CLOUD_TLS_SNI_FEATURE not in features:
                continue
            endpoint["require_tls_sni"] = True
            marker = row["firmware_marker"].encode("ascii") if "firmware_marker" in row else None
        else:
            marker = row["firmware_marker"].encode("ascii")
        if marker is not None and not any(image.find(marker, start, end) >= 0 for start, end in app_ranges):
            continue
        endpoints.append(endpoint)
    return endpoints


def cloud_push_download_endpoint():
    for row in _cloud_egress_policy()["endpoints"]:
        if (row["name"] == UIFLOW_PUSH_DOWNLOAD_HOST and row["protocol"] == "tcp" and row["port"] == 443
                and row.get("require_tls_sni") is True and row.get("enabled", True) is True):
            return {field: row[field] for field in ("name", "protocol", "port", "require_tls_sni")}
    return None


def _cloud_dns_resolvers():
    configured = os.environ.get("M5_ESP32SIM_UIFLOW_DNS_HTTPS")
    if configured is None:
        configured = _cloud_egress_policy()["resolver_https"]
    if isinstance(configured, str):
        # An explicitly empty override retains the host resolver opt-in.
        if not configured:
            return [""]
        configured = configured.split(",")
    if not isinstance(configured, list) or not all(isinstance(entry, str) for entry in configured):
        raise ValueError("invalid UIFlow2 cloud DNS resolver list")
    return [entry.strip() for entry in configured if entry.strip()]


def _resolve_cloud_ipv4(name, external_route):
    resolvers = _cloud_dns_resolvers()
    deadline = time.monotonic() + CLOUD_DNS_DEADLINE_SECONDS
    for index, resolver in enumerate(resolvers):
        now = time.monotonic()
        remaining = deadline - now
        if remaining <= 0:
            break
        budget = remaining / (len(resolvers) - index)
        attempt_deadline = now + budget
        try:
            # A socket timeout cannot bound getaddrinfo or a slow sequence of reads.
            # The parent kills and reaps a lookup that exhausts its share.
            output = subprocess.check_output(
                [sys.executable, str(Path(__file__).resolve()), resolver, name],
                timeout=budget, text=True, stderr=subprocess.DEVNULL,
            )
            addresses = _validated_cloud_addresses(json.loads(output), external_route, deadline=attempt_deadline)
        except CLOUD_DNS_ERRORS:
            continue
        if addresses and time.monotonic() <= attempt_deadline:
            return addresses, index + 1 if resolver else None
    return [], None


def _query_cloud_ipv4(resolver, name):
    if not resolver:
        return sorted({info[4][0] for info in socket.getaddrinfo(name, None, socket.AF_INET, socket.SOCK_STREAM)})

    # Guest queries cannot select the certificate-verified DNS JSON resolver
    # or name, and redirects are never followed.
    url = urlsplit(resolver)
    if (url.scheme != "https" or not url.hostname or not url.path
            or url.query or url.fragment or url.username is not None):
        raise ValueError("UIFlow2 cloud DNS resolver must be an HTTPS URL without credentials or query")
    connection = http.client.HTTPSConnection(url.hostname, url.port or 443, timeout=4)
    try:
        query = urlencode({"name": name, "type": "A"})
        connection.request("GET", f"{url.path}?{query}", headers={"Accept": "application/dns-json"})
        response = connection.getresponse()
        if response.status != 200:
            return []
        body = response.read(16385)
        if len(body) > 16384:
            return []
        data = json.loads(body)
        if not isinstance(data, dict):
            return []
        if data.get("Status") != 0 or data.get("TC"):
            return []
        return _cloud_a_answers(name, data.get("Answer", []))
    finally:
        connection.close()


def _cloud_a_answers(name, rows):
    """Follow one unambiguous CNAME chain, accepting only its terminal A set."""
    def dns_name(value):
        if not isinstance(value, str):
            raise ValueError("invalid DNS name")
        normalized = value.removesuffix(".").lower()
        if not 0 < len(normalized) <= 253 or any(
            not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
            for label in normalized.split(".")
        ):
            raise ValueError("invalid DNS name")
        return normalized

    if not isinstance(rows, list):
        return []
    aliases, addresses = {}, {}
    for row in rows:
        if not isinstance(row, dict) or type(row.get("type")) is not int:
            return []
        kind = row["type"]
        if kind == 1:
            addresses.setdefault(dns_name(row.get("name")), []).append(row.get("data"))
        elif kind == 5:
            aliases.setdefault(dns_name(row.get("name")), set()).add(dns_name(row.get("data")))
    owner = dns_name(name)
    visited = set()
    while owner in aliases:
        targets = aliases[owner]
        if owner in visited or len(targets) != 1 or owner in addresses:
            return []
        visited.add(owner)
        owner = next(iter(targets))
    selected = addresses.get(owner, [])
    if not all(isinstance(address, str) for address in selected):
        return []
    return [str(ipaddress.IPv4Address(address)) for address in selected]


def _cloud_external_route(address, *, timeout):
    # An otherwise public IPv4 destination can be assigned to this host or be
    # on-link. A resolver result only grants an address reached through a gateway.
    if sys.platform == "darwin":
        output = subprocess.check_output(
            ["/sbin/route", "-n", "get", str(address)], timeout=timeout, text=True, stderr=subprocess.DEVNULL,
        )
        match = re.search(r"flags: <([^>]+)>", output)
        if not match:
            return False
        flags = set(match[1].split(","))
        return "GATEWAY" in flags and not flags & {"LOCAL", "REJECT", "BLACKHOLE"}
    if sys.platform.startswith("linux") and (ip := shutil.which("ip")):
        output = subprocess.check_output(
            [ip, "-j", "-4", "route", "get", str(address)], timeout=timeout, text=True, stderr=subprocess.DEVNULL,
        )
        routes = json.loads(output)
        return bool(routes) and all(
            row.get("gateway") and row.get("type", "unicast") == "unicast" for row in routes
        )
    return False


def _validated_cloud_addresses(resolved, external_route, *, deadline=None):
    addresses = sorted({ipaddress.IPv4Address(address) for address in resolved})
    if len(addresses) > MAX_CLOUD_GRANTS or not all(
        address.is_global and not address.is_multicast
        and not any(address in network for network in CLOUD_NONPUBLIC_RANGES)
        for address in addresses
    ):
        return []
    for address in addresses:
        timeout = 2 if deadline is None else min(2, deadline - time.monotonic())
        if timeout <= 0:
            return []
        routed = (_cloud_external_route(address, timeout=timeout)
                  if external_route is None else external_route(address))
        if not routed:
            return []
    return addresses


def pin_cloud_egress(endpoints, *, resolve=None, external_route=None, max_grants=MAX_CLOUD_GRANTS):
    """Budget all runtime grants and failed DNS entries, with direct grants first."""
    grants = []
    unresolved_names = []
    grant_omissions = []
    resolver_indices = {}
    groups = {}
    for endpoint in endpoints:
        key = (endpoint.get("require_tls_sni") is True, endpoint["name"])
        groups.setdefault(key, []).append(endpoint)
    resolved = {}
    for (_, name), rules in sorted(groups.items()):
        if name in unresolved_names:
            continue
        remaining = max_grants - len(grants) - len(unresolved_names)
        if remaining == 0:
            grant_omissions.append({"name": name, "reason": "grant_budget_exhausted"})
            continue
        if name not in resolved:
            resolver_index = None
            try:
                if resolve is None:
                    addresses, resolver_index = _resolve_cloud_ipv4(name, external_route)
                else:
                    addresses = _validated_cloud_addresses(resolve(name), external_route)
            except CLOUD_DNS_ERRORS:
                addresses = []
            resolved[name] = addresses, resolver_index
        addresses, resolver_index = resolved[name]
        if not addresses:
            unresolved_names.append(name)
            continue
        # Retain every port in a group for each address the guest can resolve.
        selected = addresses[:remaining // len(rules)]
        if len(selected) < len(addresses):
            grant_omissions.append({
                "name": name, "reason": "grant_budget_truncated" if selected else "grant_budget_exhausted",
            })
        if selected and resolver_index is not None:
            resolver_indices[name] = resolver_index
        grants.extend({**endpoint, "address": str(address)}
                      for endpoint in rules for address in selected)
    binding = {"grants": grants, "unresolved_names": unresolved_names}
    if grant_omissions:
        binding["grant_omissions"] = grant_omissions
    return binding, resolver_indices


def is_restricted_station_request(value):
    return (
        isinstance(value, dict)
        and value.get("profile", "esp32sim-sta") == "esp32sim-sta"
        and value.get("mode") == "restricted"
    )


def parse_network(value, *, restricted_supported=False, softap_supported=False, review_sta_supported=False):
    if value is None:
        return {}
    if isinstance(value, dict) and value.get("profile") == REVIEW_STA_PROFILE:
        if not review_sta_supported:
            raise ServiceError("not_supported_on_runtime", "esp32sim review-sta requires a pinned fixture runtime", 409)
        config = parse_review_sta(value, nic="esp32sim-virtual-ap")
        for key in ("wifi_ssid", "wifi_password"):
            if config[key] and ("," in config[key] or not config[key].isprintable()):
                raise ServiceError("invalid_network", "esp32sim AP settings must be printable and comma-free", 400)
        return {**config, "mode": "restricted", "ssid": config["wifi_ssid"], "psk": config["wifi_password"]}
    if not isinstance(value, dict):
        raise ServiceError("invalid_network", "network must be an object", 400)
    if unsupported := sorted(set(value) - {"profile", "ssid", "psk", "policy", "mode"}):
        field = f"network.{unsupported[0]}"
        raise ServiceError("not_supported_on_runtime", f"{field} is unavailable on esp32sim-sta/softap",
                           409, field=field)
    profile = value.get("profile", "esp32sim-sta")
    if profile == "esp32sim-softap":
        if not softap_supported or value.get("mode") != "restricted" or "policy" in value:
            raise ServiceError("not_supported_on_runtime", "esp32sim-softap requires a supported board, restricted mode and no host policy", 409)
    elif profile != "esp32sim-sta":
        raise ServiceError("not_supported_on_runtime", "Unsupported esp32sim network.profile", 409)
    request_policy = value.get("policy")
    mode = value.get("mode", "nat")
    if mode == "restricted":
        if not restricted_supported or "policy" in value:
            raise ServiceError("not_supported_on_runtime", "Restricted esp32sim mode requires a pinned runtime and no host policy", 409)
        dns = "guest" if profile == "esp32sim-softap" else "emulated"
        policy_evidence = {"isolation": "emulator", "egress": "deny-all", "dns": dns}
    elif mode == "nat":
        policy = parse_network_policy(request_policy)
        if (not isinstance(request_policy, dict)
                or request_policy.keys() - {"isolation", "egress", "dns"}
                or request_policy.get("isolation") != "trusted-host"
                or policy.isolation != "trusted-host" or policy.egress != "native"
                or policy.allowed_hosts or policy.allowed_domains or policy.allowed_endpoints):
            raise ServiceError("not_supported_on_runtime", "network.policy for esp32sim NAT requires explicit trusted-host native policy", 409)
        policy_evidence = policy.evidence()
    else:
        raise ServiceError("invalid_network", "esp32sim network mode must be nat or restricted", 400)
    ssid, psk = value.get("ssid", "esp32sim"), value.get("psk", "")
    for text, name, minimum, maximum in ((ssid, "ssid", 1, 32), (psk, "psk", 8, 63)):
        if (not isinstance(text, str) or not text.isascii() or "," in text
                or (text and not text.isprintable())
                or (name == "ssid" or text) and not minimum <= len(text) <= maximum):
            raise ServiceError("invalid_network", f"Invalid esp32sim Wi-Fi {name}", 400)
    return {"profile": profile, "ssid": ssid, "psk": psk, "mode": mode, "policy": policy_evidence}


STICKS3_MONITOR_FEATURE = "sticks3-monitor-probe"
STICKS3_MONITOR_FIRMWARE_SHA256 = "84582c9b4179b11a6d7fc1e918731e44b066f24ea7fbbfe6f9516a910c44b653"


USB_MSC_FEATURE = "tab5-usb-msc"
USB_MSC_SECTOR_BYTES = 512
MAX_USB_MSC_BYTES = 64 << 20


BLE_LINK_FEATURE = "c6-ble-link-layer"
S3_BLE_LINK_FEATURE = "s3-ble-link-layer"
S3_BLE_BOARDS = frozenset({"m5stack-cores3", "m5stack-sticks3", "stopwatch"})
TAB5_BLE_FEATURE = "tab5-hosted-ble"
BLE_LINK_PATH = "/machine/soc/ble"
BLE_UUID = re.compile(r"(?:[0-9a-fA-F]{32}|[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})")


def ble_feature(board):
    if board is not None:
        if board.is_tab5:
            return TAB5_BLE_FEATURE
        if board.chip_id == 13:
            return BLE_LINK_FEATURE
        if board.name in S3_BLE_BOARDS:
            return S3_BLE_LINK_FEATURE
    return None


def parse_ble_execution(value, *, board):
    if (not isinstance(value, dict) or value.keys() - {"active_scan", "sidecar_version"}
            or type(value.get("active_scan", False)) is not bool):
        raise ServiceError("invalid_ble", "ble must be an object with optional boolean active_scan", 400)
    if ble_feature(board) is None:
        raise ServiceError("not_supported_on_runtime", "ble requires native ESP32-C6, CoreS3, StickS3, StopWatch or Tab5", 409)
    config = {"active_scan": value.get("active_scan", False)}
    if "sidecar_version" in value:
        version = value["sidecar_version"]
        if not board.is_tab5 or not isinstance(version, str) or version not in TAB5_BLE_SIDECARS:
            raise ServiceError("invalid_ble", "ble.sidecar_version must select a pinned Tab5 BLE image", 400)
        config["sidecar_version"] = version
    return config


def ble_input_command(payload):
    action = payload.get("action")
    if action in ("connect", "disconnect", "central-stop", "subscribe-hid") and payload.keys() == {"kind", "action"}:
        return [action]
    if action == "encrypt-test-bond" and payload.keys() <= {"kind", "action", "mismatch"}:
        mismatch = payload.get("mismatch", False)
        if type(mismatch) is bool:
            return [action, "mismatch"] if mismatch else [action]
    if action == "read-uuid" and payload.keys() == {"kind", "action", "service", "characteristic"}:
        uuids = [payload["service"], payload["characteristic"]]
        if all(isinstance(value, str) and BLE_UUID.fullmatch(value) for value in uuids):
            return [action, *uuids]
    raise ServiceError("invalid_input", "Invalid virtual BLE central action or arguments", 400)


def spawn_command(installation, board, fd, flash, *, sd=None, cam=None, mic=None, network=None,
                  pcap=None, flash_readback=None, sd_initially_ejected=False, grove_tmp105=False,
                  stereo_capture=False, stereo_capture_i2s0=False, fixture_fd=None, fixture_mac=None, portal_mac=None,
                  hci_port=None, ble=None, station_mac=None, usb_msc_image=None):
    rom = installation.rom.with_name(p4_rom_name(flash)) if board.is_tab5 else installation.board_rom(board)
    command = [
        str(installation.binary_for(board)), "--board", board.name, "--rom", str(rom),
        "--boot", "rom", "--flash-image", str(flash), "--console", "none",
        "--service-fd", str(fd),
    ]
    timer_capture = (network and network["profile"] == "esp32sim-softap"
                     and board.name == "m5stack-timercamera")
    uses_fixture = timer_capture or network and (
        network["profile"] in {REVIEW_STA_PROFILE, STICKS3_PROVISION_PROFILE, STOPWATCH_PROVISION_PROFILE,
                               CARDPUTER_SOFTAP_PROFILE} or hci_port is not None
    )
    if fixture_fd is not None:
        if (not uses_fixture
                or network["mode"] != "restricted" or board.is_p4 or fixture_mac is None or fixture_fd == fd):
            raise ValueError("esp32sim requires a separate restricted fixture socket")
        if timer_capture:
            if portal_mac is None:
                raise ValueError("TimerCamera capture requires a virtual station")
            settings = f"ssid={network['ssid']},mac={portal_mac}"
            if network["psk"]:
                settings += f",psk={network['psk']}"
            command += ["--wifi-sta", settings]
        if network["profile"] == STICKS3_PROVISION_PROFILE:
            if board.name != "m5stack-sticks3" or portal_mac is None:
                raise ValueError("esp32sim provisioning requires the StickS3 portal station")
            command += ["--wifi-sta", f"ssid=StickS3-Setup,mac={portal_mac}"]
        if network["profile"] == STOPWATCH_PROVISION_PROFILE:
            if board != BOARDS["stopwatch"] or portal_mac is None:
                raise ValueError("esp32sim provisioning requires the StopWatch portal station")
            # Demo Plus uses the last two AP MAC octets in its setup SSID.
            # ESP-IDF 5.5.4 generate_mac() increments only the last octet for SoftAP.
            penultimate, last = bytes.fromhex(fixture_mac.replace(":", ""))[-2:]
            ssid = f"M5StopWatch-{penultimate:02X}{(last + 1) & 0xff:02X}"
            command += ["--wifi-sta", f"ssid={ssid},mac={portal_mac}"]
        if network["profile"] == CARDPUTER_SOFTAP_PROFILE:
            if board != BOARDS[CARDPUTER_SOFTAP_DEVICE] or portal_mac is None:
                raise ValueError("esp32sim Cardputer SoftAP requires a virtual station")
            command += ["--wifi-sta", f"ssid=fixture-ap-test,mac={portal_mac}"]
        if hci_port is not None:
            if board.name != "m5stack-papercolor":
                raise ValueError("esp32sim UART1 H4 bridge requires PaperColor")
            command += ["--uart1-tcp", f"connect:{hci_port}"]
        command += ["--wifi-fixture-fd", str(fixture_fd)]
        command += ["--mac", fixture_mac]
    elif uses_fixture:
        raise ValueError("esp32sim fixture socket is missing")
    chip = {0: "esp32", 13: "c6", 0x14: "c61"}.get(board.chip_id)
    if chip:
        command += ["--chip", chip, "--flash-mb", str(board.flash >> 20)]
    if ble is not None:
        command += ["--ble", "full", "--ble-observe"]
        if ble["active_scan"]:
            command.append("--ble-scan")
    if board.name == "m5stack-chain-captain":
        command += ["--flash-mb", str(board.flash >> 20), "--psram-mb", str(board.psram >> 20)]
    if chip == "c61":
        command += ["--psram-mb", str(board.psram >> 20)]
    if key := c6_asset_key(board, ble):
        lock = json.loads(LOCK.read_text())
        sidecar = lock[key]
        paths = {"rom": installation.rom.with_name(C6_ROM_NAME)}
        paths.update(installation.c6_paths(lock, key))
        if any("," in str(path) for path in paths.values()):
            raise ServiceError("backend_not_ready", "Co-processor asset paths cannot contain commas", 503)
        options = [f"{key}={path}" for key, path in paths.items()]
        if board.is_tab5 and "bb_init" in sidecar:
            # Shim for the pinned WLAN baseband calibration routine.
            options.append(f"stub={sidecar['bb_init']}=0")
        command += ["--coproc", "c6:" + ",".join(options)]
    for flag, path in (("--sd-rw", sd), ("--cam-image", cam), ("--mic-wav", mic),
                       ("--usb-msc-image", usb_msc_image)):
        if path is not None:
            command += [flag, str(path)]
    if flash_readback is not None:
        command += ["--service-flash-out", str(flash_readback)]
    if stereo_capture:
        command.append("--service-stereo-i2s0" if stereo_capture_i2s0 else "--service-stereo")
    if sd_initially_ejected:
        command += ["--sd-ejected"]
    if grove_tmp105:
        command += ["--grove", "tmp105"]
    if network:
        settings = f"ssid={network['ssid']}"
        if network["psk"]:
            settings += f",psk={network['psk']}"
        if timer_capture:
            command += ["--wifi", "ssid=timer-camera-validation-fixture", "--net", "restricted"]
        elif network.get("profile") == "esp32sim-softap":
            command += ["--wifi-sta", settings]
        else:
            command += ["--wifi", settings, "--net", network.get("mode", "nat")]
        if network.get("mode") == "allowlist":
            if station_mac is None or pcap is not None:
                raise ValueError("UIFlow2 cloud requires a session MAC and disables payload capture")
            if not network.get("cloud_flash_measurements"):
                raise ValueError("UIFlow2 cloud requires measured executable Flash")
            command += ["--mac", station_mac]
            for offset, size, digest in network["cloud_flash_measurements"]:
                command += ["--net-flash-region", f"{offset},{size},{digest}"]
            grants = network["policy"]["grants"]
            unresolved_names = network["policy"].get("unresolved_names", ())
            if len(grants) + len(unresolved_names) > MAX_CLOUD_GRANTS:
                raise ValueError("UIFlow2 cloud runtime grant budget exceeded")
            for grant in grants:
                rule = "{name},{address},{protocol},{port}".format(**grant)
                command += ["--net-allow", rule + ",tls-sni" if grant.get("require_tls_sni") is True else rule]
            for name in unresolved_names:
                command += ["--net-allow", name]
        if pcap is not None:
            command += ["--pcap", str(pcap)]
    return command


KEYS = frozenset("abcdefghijklmnopqrstuvwxyz0123456789`-=[];',./\\") | {
    "tab", "fn", "shift", "ctrl", "opt", "alt", "del", "enter", "space",
}
KEY_ALIASES = {
    "backspace": "del", "delete": "del", "return": "enter", "ret": "enter",
    "spc": "space", "compose": "fn", "menu": "fn", "meta_l": "opt",
    "comma": ",", "dot": ".", "slash": "/", "semicolon": ";",
    "grave_accent": "`", "bracket_left": "[", "bracket_right": "]",
    "backslash": "\\", "apostrophe": "'", "minus": "-", "equal": "=",
}


def usb_cdc_input_command(payload):
    action = payload.get("action")
    if action in ("open", "close") and set(payload) == {"kind", "action"}:
        return action, (action,), 0
    if action == "transfer" and set(payload) <= {"kind", "action", "tx_hex", "read_ms"}:
        read_ms = payload.get("read_ms", 150)
        tx_hex = payload.get("tx_hex", "")
        if (type(read_ms) is int and 1 <= read_ms <= 500 and isinstance(tx_hex, str)
                and len(tx_hex) <= 512 and re.fullmatch(r"(?:[0-9a-fA-F]{2})*", tx_hex)):
            return action, (action, read_ms, tx_hex or "-"), len(tx_hex) // 2
    raise ServiceError("invalid_input", "USB CDC expects open, close or transfer with 0–256 hex bytes and 1–500 read_ms", 400)


def input_command(device, payload, *, board=None):
    if not isinstance(payload, dict) or not isinstance(payload.get("kind"), str):
        raise ServiceError("invalid_input", "input kind is required", 400)
    kind = payload["kind"]
    action = payload.get("action", "tap")
    if not isinstance(action, str):
        raise ServiceError("invalid_input", "action must be a string", 400)
    action = action.lower()
    settle = action_seconds(payload, "settle_seconds", 0.3, minimum=0)
    board = board or BOARDS[device]
    if kind == "chain-input" and device == "chain-captain":
        accessory = payload.get("accessory")
        layouts = {
            "encoder": (1, (("count", -32768, 32767), ("delta", -32768, 32767), ("button", 0, 1))),
            "joystick": (2, (("x", 0, 65535), ("y", 0, 65535), ("button", 0, 1))),
            "key": (3, (("button", 0, 1),)),
            "angle": (4, (("value", 0, 4095),)),
            "tof": (5, (("mm", 0, 65535),)),
        }
        if not isinstance(accessory, str) or accessory not in layouts:
            raise ServiceError("invalid_input", "Unknown Chain accessory", 400)
        index, fields = layouts[accessory]
        values = tuple(bounded_int(payload.get(field), field, maximum, minimum=minimum)
                       for field, minimum, maximum in fields)
        return "chain-input", (index, accessory, *values), settle
    if kind == "module-llm" and device == "cores3":
        if action in {"attach", "detach"}:
            return "module-llm", (action,), settle
        if action == "utterance" and all(isinstance(payload.get(field), str) for field in ("asr", "llm")):
            fixture = json.dumps({field: payload[field] for field in ("asr", "llm")}, ensure_ascii=True).encode()
            if len(fixture) <= 512:
                return "module-llm", (action, fixture.hex()), settle
        raise ServiceError("invalid_input", "Module LLM requires attach, detach or a bounded ASR/LLM text fixture", 400)
    if kind in {"touch", "longpress"} and board.touch:
        width, height = board.size
        x = bounded_int(payload.get("x"), "x", width - 1)
        y = bounded_int(payload.get("y"), "y", height - 1)
        if action not in ("tap", "click", "hold", "down", "up"):
            raise ServiceError("invalid_input", "Expected tap, click, hold, down or up", 400)
        if action in {"down", "up"}:
            return "touch", (x, y, int(action == "down"), 0), settle
        seconds = action_seconds(payload, "seconds", 1) if action == "hold" else (
            action_seconds(payload, "hold_seconds", 0.5) if kind == "longpress" else 0.12)
        return "touch", (x, y, 1, math.ceil(seconds * 1000)), settle
    if kind == "drag" and board.touch:
        width, height = board.size
        points = tuple(bounded_int(payload.get(field), field, limit)
                       for field, limit in (("x1", width - 1), ("y1", height - 1),
                                            ("x2", width - 1), ("y2", height - 1)))
        return "drag", points, settle
    if kind == "encoder" and device in {"dial", "stickt2"}:
        delta = validate_encoder_delta(payload.get("delta"))
        if device == "stickt2":
            if "edge_period_ms" in payload:
                raise ServiceError("not_supported_on_runtime", "StickT2's I2C encoder accepts a detent delta", 409)
            return "encoder-step", (delta,), settle
        period = validate_encoder_edge_period_ms(payload.get("edge_period_ms", DEFAULT_EDGE_PERIOD_MS))
        return "encoder", (delta, period), settle
    if device in {"tab5", "corep4x"} and kind == "touch-contact":
        width, height = BOARDS[device].size
        contact = bounded_int(payload.get("contact_id"), "contact_id", 4)
        x = bounded_int(payload.get("x"), "x", width - 1)
        y = bounded_int(payload.get("y"), "y", height - 1)
        if action not in {"down", "up"}:
            raise ServiceError("invalid_input", "touch-contact requires down or up", 400)
        return "contact", (contact, x, y, int(action == "down")), settle
    if device == "tab5" and kind == "usb-msc":
        if payload.keys() <= {"kind", "action", "settle_seconds"}:
            if action == "attach":
                return "usb-msc", ("fs",), settle
            if action == "detach":
                return "usb-unplug", (), settle
        raise ServiceError("invalid_input", "USB MSC requires attach or detach", 400)
    if device == "tab5" and kind == "usb-hid":
        if action == "attach" and payload.get("device") in ("keyboard", "gamepad"):
            return "usb-hid", (payload["device"],), settle
        if action == "detach":
            return "usb-unplug", (), settle
        if action == "report":
            data = payload.get("report")
            if isinstance(data, list) and len(data) in (3, 8):
                return "usb-report", tuple(f"{bounded_int(value, 'report byte', 255):02x}" for value in data), settle
        raise ServiceError("invalid_input", "Use usb-hid attach, detach or a 3/8-byte report", 400)
    if kind in {"key", "keyboard", "button"}:
        field = "control" if kind == "button" else "key"
        name = control_name(payload.get(field), field)
        if device == "corematrix" and kind in {"button", "key"} and name in {"a", "b", "c"}:
            if action not in {"down", "up"}:
                raise ServiceError("invalid_input", "CoreMatrix matrix keys require down or up", 400)
            return "key-edge", (name, int(action == "down")), settle
        if kind == "key" and name in {"p", "3"} and device in {
            "cores3", "papercolor", "papermono", "stackchan", "sticks3", "stopwatch",
        }:
            name = "power"
        core2_button_x = {"a": 63, "b": 160, "c": 258}.get(name) if device == "core2" else None
        if core2_button_x is not None and kind != "keyboard":
            # The FT6336 touch strip extends past the 240-row framebuffer.
            if action in ("down", "up"):
                return "touch", (core2_button_x, 260, int(action == "down"), 0), settle
            if action in ("tap", "click", "hold"):
                seconds = action_seconds(payload, "seconds", 1, maximum=10) if action == "hold" else (
                    action_seconds(payload, "hold_seconds", 0.45) if kind == "key" else 0.12)
                return "touch", (core2_button_x, 260, 1, math.ceil(seconds * 1000)), settle
        if kind == "button" and device == "cardputer-adv" and name in {"boot", "g0", "btn", "gpio0"} and action in ("down", "up"):
            return "gpio", (int(action == "up"),), settle
        if device in {"cardputer", "cardputer-adv"} and kind in {"keyboard", "key"} and action in ("down", "up"):
            key = KEY_ALIASES.get(name, name)
            if key in KEYS:
                return "key-edge", (key, int(action == "down")), settle
        mapped = gpio_button(device, name) if kind in {"button", "key"} else None
        if mapped and action in {"down", "up"}:
            return "button", (mapped, int(action == "up"), 0), settle
        expander_key = ({"key1": "A", "key2": "B", "a": "A", "b": "B"}.get(name)
                     if kind in {"button", "key"} and device == "nesso-n1" else None)
        if device == "unit-c6l" and kind in {"button", "key"} and name in {"a", "key1"}:
            expander_key = "A"
        if expander_key and action in {"down", "up"}:
            return "key", (expander_key, action), settle
        if action not in ("tap", "click", "hold"):
            raise ServiceError("invalid_input", "Expected tap, click or hold", 400)
        duration = action_seconds(payload, "seconds", 1, maximum=10 if kind == "button" else 5) if action == "hold" else (
            action_seconds(payload, "hold_seconds", 0.12) if kind == "key" else 0.12)
        hold = math.ceil(duration * 1000)
        if mapped:
            return "button", (mapped, 0, hold), settle
        if expander_key:
            return "key", (expander_key, "down", hold), settle
        if kind in {"button", "key"}:
            if device in {"cores3", "stackchan", "corematrix"} and name in {"power", "pwr"}:
                return "pwrkey", (hold,), settle
            if device in {"papercolor", "papermono", "sticks3", "stopwatch", "chain-captain"} and name in {"power", "pwr"}:
                if action == "hold":
                    raise ServiceError("not_supported_on_runtime", "This PM1 model exposes a power-key pulse", 409)
                return "pwrkey", (), settle
            if device in {"cardputer", "cardputer-adv"} and name in {"boot", "g0", "btn", "gpio0"}:
                return "press", (hold,), settle
            if device == "stamplc":
                key = {"key1": "a", "key2": "b", "key3": "c", "a": "a", "b": "b", "c": "c"}.get(name)
                if key:
                    return "plc-key", (key, hold), settle
            if device in {"stickc", "stickc-plus", "stickc-plus-se", "stickt2"} and name in {"power", "pwr"}:
                return "pmic-key", ("long" if action == "hold" else "short",), settle
        if kind != "button" and device in {"cardputer", "cardputer-adv"}:
            key = KEY_ALIASES.get(name, name)
            if key not in KEYS:
                raise ServiceError("not_supported_on_runtime",
                                   f"Keyboard key {name!r} has no esp32sim mapping for {device}", 409)
            return "key", (key, hold), settle
    if kind == "imu":
        accel = vector(payload, "accel", 32)
        gyro = vector(payload, "gyro", 4000)
        if "mag" in payload:
            if device not in {"cores3", "stackchan"}:
                raise ServiceError("not_supported_on_runtime", "Use a separate mag sample on boards with a separate magnetometer command", 409)
            return kind, (*accel, *gyro, *vector(payload, "mag", 2000)), settle
        return kind, (*accel, *gyro), settle
    if kind == "mag" and device in {"atoms3r", "atoms3r-cam", "atoms3r-m12", "m5stick"}:
        return kind, tuple(vector(payload, "mag", 2000)), settle
    if kind == "als" and device in {"cores3", "stackchan"}:
        return kind, tuple(bounded_int(payload.get(key), key, limit)
                           for key, limit in (("ch0", 65535), ("ch1", 65535), ("proximity", 2047))), settle
    if kind == "battery" and device in {"cores3", "stackchan"}:
        charging = payload.get("charging")
        if type(charging) is not bool or ("vbus" in payload and type(payload["vbus"]) is not bool):
            raise ServiceError("invalid_input", "battery charging and optional vbus must be boolean", 400)
        args = (bounded_int(payload.get("mv"), "mv", 16383),
                bounded_int(payload.get("percent"), "percent", 100), int(charging))
        return kind, (*args, int(payload["vbus"])) if "vbus" in payload else args, settle
    if kind == "battery" and device == "tab5":
        charging = payload.get("charging")
        if type(charging) is not bool:
            raise ServiceError("invalid_input", "battery charging must be boolean", 400)
        return kind, (bounded_int(payload.get("mv"), "mv", 16000),
                      bounded_int(payload.get("ma"), "ma", 32767, minimum=-32768),
                      int(charging)), settle
    if kind == "battery":
        return (*battery_command(device, board, payload), settle)
    if kind in {"rfid", "nfc-tag"}:
        op = {("dial", "rfid"): "rfid", ("papermono", "nfc-tag"): "paper-tag",
              ("stackchan", "nfc-tag"): "nfc-tag"}.get((device, kind))
        if op:
            uid = payload.get("uid")
            allowed = (8,) if op == "rfid" else (8, 14)
            if uid is None:
                return op, ("none",), settle
            if (not isinstance(uid, str) or len(uid) not in allowed
                    or any(c not in "0123456789abcdefABCDEF" for c in uid)):
                raise ServiceError("invalid_input", "Provide a hexadecimal tag UID or null", 400)
            return op, (uid.lower(),), settle
    if kind == "ir-nec" and device in {"sticks3", "stackchan"}:
        address = bounded_int(payload.get("address"), "address", 65535)
        command = bounded_int(payload.get("command"), "command", 255)
        return kind, (f"{address:04x}", f"{command:02x}"), settle
    if (kind == "sht40" and device == "papercolor" or
            kind == "enviii" and board.name == "m5stack-nanoc6-enviii"):
        return kind, (bounded_number(payload, "temperature_c", -40, 125),
                      bounded_number(payload, "humidity_pct", 0, 100)), settle
    if kind == "head-touch" and device == "stackchan":
        return kind, (bounded_int(payload.get("pad"), "pad", 2),
                      bounded_int(payload.get("strength"), "strength", 3)), settle
    if kind == "plc-temperature" and device == "stamplc":
        return kind, (round(bounded_number(payload, "temperature_c", -55, 125) * 1000),), settle
    if (kind == "plc-input" and device == "stamplc" or
            kind == "pm1-gpio" and device in {"sticks3", "stopwatch"}):
        level = payload.get("high")
        if type(level) is not bool:
            raise ServiceError("invalid_input", "high must be boolean", 400)
        return kind, (bounded_int(payload.get("channel"), "channel", 7 if kind == "plc-input" else 4),
                      int(level)), settle
    if kind == "adc" and board.chip_id == 9:
        pin = bounded_int(payload.get("gpio"), "gpio", 20, minimum=1)
        volts = payload.get("volts")
        if type(volts) not in (int, float) or not 0 <= volts <= 3.3:
            raise ServiceError("invalid_input", "volts must be between 0 and 3.3", 400)
        return kind, (pin, volts), settle
    raise ServiceError("not_supported_on_runtime", "Input has no esp32sim board mapping", 409)


def gpio_button(device, name):
    if device == "stackchan":
        return {"a": "a", "left": "a", "1": "a", "b": "b", "right": "b", "2": "b"}.get(name)
    if device in {"atom-lite", "atom-matrix", "atom-matrix-v11", "atomu", "atom-echo"}:
        return "a" if name in {"a", "user", "button", "btn", "btn1"} else None
    if device.startswith("atoms3") or device == "atom-echos3r":
        return {"a": "button", "user": "button", "button": "button", "boot": "boot"}.get(name)
    if device == "nanoc6":
        return "boot" if name in {"a", "button", "boot"} else None
    if device == "dial":
        return {"a": "a", "button": "a", "boot": "boot"}.get(name)
    if device == "cardputer":
        return "g0" if name in {"g0", "boot", "btn", "gpio0", "f12"} else None
    if device == "m5stick":
        return "a" if name == "a" else None
    if device == "stickc-plus2" and name in {"c", "pwr", "power"}:
        return "pwr"
    if device in {"basic-v27", "fire-v26", "m5go-v26", "m5paper", "chain-captain"}:
        return name if name in {"a", "b", "c"} else None
    if device in {"papermono", "papercolor"}:
        return {
            "a": "a", "b": "b", "key1": "a", "key2": "b",
            **({"c": "c", "key3": "c"} if device == "papercolor" else {}),
        }.get(name)
    if device in {"paperdiy", "stickc", "stickc-plus", "stickc-plus-se", "stickc-plus2", "stickt2",
                  "sticks3", "stopwatch"}:
        return name if name in {"a", "b"} else None
    return None


def battery_command(device, board, payload):
    def number(field, maximum, minimum=0):
        return bounded_int(payload.get(field), field, maximum, minimum=minimum)

    def flag(field):
        value = payload.get(field)
        if type(value) is not bool:
            raise ServiceError("invalid_input", f"{field} must be boolean", 400)
        return int(value)

    if device in {"sticks3", "stopwatch"}:
        return "battery", (number("mv", 65535), flag("charging"))
    if device in {"papermono", "papercolor"}:
        args = (number("mv", 4500, 2500), flag("charging"))
        return "paper-battery", (*args, number("vbus_mv", 5500)) if "vbus_mv" in payload else args
    if device == "core2":
        if board.name == "m5stack-core2-axp192":
            return "battery", (number("mv", 65535), number("ma", 32767, -32768))
        return "battery", (number("mv", 16383), number("percent", 100), flag("charging"))
    if device in {"basic-v27", "fire-v26", "m5go-v26"}:
        return "battery", (number("bars", 4), flag("charging"), flag("full"))
    if device == "nesso-n1":
        return "battery", (number("mv", 65535), number("ma", 32767, -32768),
                           number("percent", 100), flag("vbus"))
    if device in {"stickc", "stickc-plus", "stickc-plus-se", "m5stick"}:
        return "battery-mv", (number("mv", 65535),)
    raise ServiceError("not_supported_on_runtime", "Battery has no esp32sim board mapping", 409)


def bounded_number(payload, field, minimum, maximum):
    value = payload.get(field)
    if type(value) not in (int, float) or not minimum <= value <= maximum:
        raise ServiceError("invalid_input", f"{field} must be between {minimum} and {maximum}", 400)
    return value


def bounded_int(value, field, maximum, *, minimum=0):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ServiceError("invalid_input", f"{field} must be an integer between {minimum} and {maximum}", 400)
    return value


def vector(payload, field, limit):
    value = payload.get(field)
    if (not isinstance(value, list) or len(value) != 3
            or any(type(component) not in (int, float) or not -limit <= component <= limit for component in value)):
        raise ServiceError("invalid_input", f"{field} requires three numbers between {-limit} and {limit}", 400)
    return value


def decode_frame(data, board):
    if len(data) < 5 or data[0] != 1:
        raise ServiceError("invalid_runtime_frame", "Missing esp32sim framebuffer", 502)
    width, height = struct.unpack_from("<HH", data, 1)
    if (width, height) != board.size or len(data) != 5 + width * height * 2:
        raise ServiceError("invalid_runtime_frame", "Unexpected esp32sim framebuffer geometry", 502)
    return width, height, data[5:]


def read_guest_progress(control):
    reply = control.request("guest-progress")
    progress = reply.get("value") if isinstance(reply, dict) else None

    def is_counter(value):
        return type(value) is int and value >= 0

    if (isinstance(progress, dict)
            and type(progress.get("schema_version")) is int and progress["schema_version"] == 1
            and progress.get("source") == "runtime" and progress.get("kind") == "retired_instructions"
            and all(is_counter(progress.get(key)) for key in ("value", "virtual_time_ns", "reset_count"))
            and "last_reset_reason" in progress):
        reason = progress["last_reset_reason"]
        cores = progress.get("cores")
        if (((progress["reset_count"] == 0 and reason is None)
             or (progress["reset_count"] > 0 and is_counter(reason)))
                and isinstance(cores, list) and cores
                and all(isinstance(core, dict) and is_counter(core.get("id"))
                        and core["id"] == index and is_counter(core.get("retired"))
                        for index, core in enumerate(cores))
                and progress["value"] == sum(core["retired"] for core in cores)):
            return progress
    raise ServiceError("invalid_runtime_state", "Invalid esp32sim guest-progress sample", 502)


def read_state(control):
    reply = control.request("state-snapshot")
    nodes = reply.get("value") if isinstance(reply, dict) else None
    if (not isinstance(nodes, dict) or "/soc" not in nodes or "/board" not in nodes
            or any(not isinstance(fields, dict) or path.split("/", 2)[:2] not in (["", "soc"], ["", "board"])
                   for path, fields in nodes.items())):
        raise ServiceError("invalid_runtime_state", "Invalid esp32sim state snapshot", 502)
    tree = {"/machine": {}}
    for path, fields in nodes.items():
        parent = "/machine"
        for component in path[1:].split("/"):
            parent += "/" + component
            tree.setdefault(parent, {})
        tree[parent].update(fields)
    return tree


def state_properties(tree, path):
    if not isinstance(path, str) or path not in tree:
        raise ServiceError("unknown_state_path", "No modeled esp32sim component at this path", 404)
    fields = dict(tree[path])
    prefix = path + "/"
    direct = sorted(name[len(prefix):] for name in tree
                    if name.startswith(prefix) and "/" not in name[len(prefix):])
    return fields, direct


def atom_io_state(tree, pin=39, *, with_leds=True):
    high = tree.get(f"/machine/soc/gpio/{pin}", {}).get("level")
    if type(high) is not bool:
        return None
    values = {"pressed": not high, "input-level": high}
    if not with_leds:
        return values
    leds = tree.get("/machine/board/leds", {})
    rgb, updates = leds.get("rgb"), leds.get("updates")
    if (not isinstance(rgb, list) or len(rgb) not in {1, 25}
            or type(updates) is not int or updates < 0):
        return None
    if any(not isinstance(pixel, list) or len(pixel) != 3
           or any(type(value) is not int or not 0 <= value <= 255 for value in pixel)
           for pixel in rgb):
        return None
    packed = [int.from_bytes(bytes(pixel), "big") for pixel in rgb]
    return {**values, "led-rgb": packed[0] if len(packed) == 1 else packed, "led-frames": updates}


def legacy_device_state(tree, probes):
    components, errors = {}, {}
    for name, probe in probes.items():
        path = probe["path"]
        node = LEGACY_STATE_PATHS.get(path)
        if path == "/machine/rmt0":
            fields = tree.get("/machine/soc/rmt/0", {})
        else:
            fields = tree.get(f"/machine/board/{node}" if node else path, {})
        expected = probe["properties"]
        properties = {key: fields[key] for key in expected if key in fields}
        if properties:
            components[name] = {"path": path, "properties": properties}
        missing = {key: "No modeled esp32sim property" for key in expected if key not in fields}
        if missing:
            errors[name] = missing
    return components, errors


def state_type(value):
    return {int: "int", bool: "bool", str: "str", float: "number", list: "array", dict: "object"}.get(type(value), "null")


class Control:
    """Single socket reader, bounded waits, and a reply ID for each scheduler sample."""

    IDLE_TIMEOUT_SECONDS = 15

    def __init__(self, sock, on_text, on_audio, on_stereo=None):
        self.socket = sock
        # A busy host can leave a guest unscheduled for several seconds.
        # Keep the stream open through a bounded scheduling gap.
        self.socket.settimeout(self.IDLE_TIMEOUT_SECONDS)
        self.on_text = on_text
        self.on_audio = on_audio
        self.on_stereo = on_stereo
        self.condition = threading.Condition()
        self.write_lock = threading.Lock()
        self.pending = {}
        self.sequence = 0
        self.closed = False
        self.poweroff_frame = None
        self.reader = threading.Thread(target=self._read, name="esp32sim-control", daemon=True)
        self.reader.start()

    def _read(self):
        try:
            with self.socket.makefile("rb") as stream:
                # A healthy VM emits stats frequently. Socket deadlines
                # bound transport stalls even between requests.
                while header := stream.read(2):
                    opcode, size = header
                    if size >= 126:
                        size = int.from_bytes(stream.read(2 if size == 126 else 8), "big")
                    if not 0 < size <= 8 << 20:
                        raise ValueError("invalid esp32sim message length")
                    data = stream.read(size)
                    if len(data) != size:
                        raise EOFError()
                    if opcode == 0x81:
                        message = json.loads(data)
                        if message.get("t") == "service":
                            self._reply(message["id"], message)
                        else:
                            self.on_text(message)
                    elif opcode == 0x82 and data[0] == 6:
                        self._reply(struct.unpack_from("<I", data, 1)[0], data[5:])
                    elif opcode == 0x82 and data[0] == 2:
                        self.on_audio(struct.unpack_from("<I", data, 1)[0], data[5:])
                    elif opcode == 0x82 and data[0] == 8 and self.on_stereo is not None:
                        self.on_stereo(struct.unpack_from("<I", data, 1)[0], data[5:])
                    elif opcode == 0x82 and data[0] == 7:
                        with self.condition:
                            self.poweroff_frame = data[1:]
        except (OSError, ValueError, EOFError, struct.error):
            pass
        finally:
            with self.condition:
                self.closed = True
                self.condition.notify_all()
            self._shutdown()

    def _reply(self, request_id, message):
        with self.condition:
            if request_id in self.pending:
                self.pending[request_id] = message
                self.condition.notify_all()

    def send(self, message):
        encoded = json.dumps(message, separators=(",", ":")).encode()
        try:
            with self.write_lock:
                self.socket.sendall(struct.pack(">I", len(encoded)) + encoded)
        except OSError as error:
            self._shutdown()
            raise ServiceError("runtime_control_unavailable", "esp32sim control socket closed", 503) from error

    def request(self, op, args=(), *, allow_disconnect=False):
        # Frame observation can wait as long as the native transport stays open.
        reply_timeout = self.IDLE_TIMEOUT_SECONDS if op == "frame" else 10
        if op in {"guest-progress", TCP_EGRESS_FLUSH_FEATURE}:
            reply_timeout = 1
        deadline = time.monotonic() + reply_timeout
        with self.condition:
            if self.closed or len(self.pending) >= 32:
                raise ServiceError("runtime_control_unavailable", "esp32sim control unavailable", 503)
            self.sequence = (self.sequence + 1) % (1 << 32)
            request_id = self.sequence
            self.pending[request_id] = None
        try:
            self.send({"t": "service", "id": request_id, "op": op, "args": " ".join(map(str, args))})
            with self.condition:
                while self.pending[request_id] is None and not self.closed:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    self.condition.wait(remaining)
                reply = self.pending[request_id]
            if reply is None:
                if allow_disconnect and self.closed:
                    return None
                if op == TCP_EGRESS_FLUSH_FEATURE:
                    code = "runtime_control_closed" if self.closed else "runtime_control_timeout"
                    raise ServiceError(code, "esp32sim did not acknowledge the egress audit flush", 503)
                raise ServiceError("runtime_control_unavailable", f"esp32sim gave no {op} reply", 503)
            if isinstance(reply, dict) and not reply.get("ok"):
                if op == "frame":
                    raise ServiceError("frame_unavailable", "esp32sim has not produced a framebuffer", 404)
                raise ServiceError("runtime_input_rejected", f"esp32sim refused {op}", 409)
            return reply
        finally:
            with self.condition:
                self.pending.pop(request_id, None)

    def _shutdown(self):
        try:
            self.socket.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    def close(self):
        self._shutdown()
        self.reader.join(timeout=6)
        self.socket.close()


if __name__ == "__main__":
    print(json.dumps(_query_cloud_ipv4(*sys.argv[1:])))
