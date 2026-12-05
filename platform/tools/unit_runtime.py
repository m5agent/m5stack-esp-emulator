"""Session-scoped Unit wiring and QOM transport.

This module validates host intent. Chip protocols execute inside QEMU; a state
read always queries that guest, never a Python copy of previously sent input.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any, Callable

from device_service_audio import UNIT_AUDIO_MAX_TRACKS

ROOT = Path(__file__).resolve().parents[2]
UNIT_ROOT = ROOT / "platform/units"
INSTANCE_ID = re.compile(r"[a-z][a-z0-9_-]{0,47}\Z")
NATIVE_CONTROL_DEFAULTS = {
    **dict.fromkeys(("roller485", "roller485-lite", "rollercan", "rollercan-lite"),
                    {"mode": "speed", "target-speed-rpm": 0, "target-position-deg": 0}),
    "step16": {"position": 0, "led-config": 0xFE, "led-brightness": 50,
               "direction": 1, "rgb": 0, "rgb-power": True, "rgb-brightness": 255},
    "timerpwr": {"schedule-on": "", "schedule-off": "", "usb-v": 5, "usb-i": 0,
                 "grove-v": 5, "grove-i": 0, "battery-mv": 3700, "battery-i-ma": 0,
                 "charging": False, "grove-output": False, "backlight": 1,
                 "trigger-bits": 0, "cycle": 0},
    **dict.fromkeys(("pbhub", "pbhub-v11"), {"digital-inputs": [False] * 6, "analog-inputs": [0] * 6}),
    "8encoder": {"counters": [0] * 8, "pressed": [False] * 8, "switch-on": False},
    "extencoder": {"counter": 0, "perimeter": 0, "pulse": 0, "zero-pulse": 0, "zero-mode": 0, "fw-version": 2},
    "8servos": {},
    "encoder-motor-driver": {"encoder-count": 0, "motor-speed": 0, "input-current-a": 0,
                             "input-voltage-mv": 0, "input-voltage-adc": 0},
    "encoder4-motor-driver": {"encoder-counts": [0, 0, 0, 0], "motor-speeds": [0, 0, 0, 0],
                              "input-current-a": 0, "input-voltage-mv": 0, "input-voltage-adc": 0},
}
NATIVE_SENSOR_DEFAULTS = {
    "rtc": {"unix-time": 1704067200, "running": True},
    "ameter": {"current-a": 0},
    "vmeter": {"voltage-v": 5},
    "qrcode": {"data-status": 1, "trigger-mode": 0, "button-pressed": False,
               "payload": b"M5STACK-TEST-QR".hex()},
    **dict.fromkeys(("hbridge", "hbridge-v11"), {"adc-mv": 0, "vin-current-a": 0}),
    "mq": {"sensor-mv": 500, "ref-mv": 1100, "ntc-mv": 800, "ntc-ohm": 10000,
           "valid-tags": True, "mq-mode": 0, "led": 0, "heat-high": 30, "heat-low": 5},
    "ain4-20ma": {"current-ma": 12, "cal-ma": 12, "adc-raw": 0, "fw-version": 1},
    "accel": {"accel-x-g": 0, "accel-y-g": 0, "accel-z-g": 1, "int-source": 0},
    "weight-i2c": {"weight-g": 0, "adc-raw": 0, "weight-fw": 3},
    "scales": {"weight-g": 0, "adc-raw": 0, "button-status": 0},
    "mini-scales": {"weight-g": 0, "adc-raw": 1000},
}
NATIVE_INSTRUMENT_DEFAULTS = {
    "cardkb": {'keycode': 0, 'keys': [False] * 50},
    "cardkb-original": {'keycode': 0, 'keys': []},
    "thermal": {},
    "env-pro": {'temperature-c': 25, 'humidity-pct': 50, 'pressure-pa': 101325, 'gas-resistance-ohm': 100000, 'data-ready': True},
    "mini-imu": {'accel-x-g': 0, 'accel-y-g': 0, 'accel-z-g': 1, 'gyro-x-dps': 0, 'gyro-y-dps': 0, 'gyro-z-dps': 0, 'temperature-c': 25, 'accel-range': 2, 'gyro-range': 250},
    "mini-imu-pro": {'acceleration-x': 0, 'acceleration-y': 0, 'acceleration-z': 1, 'gyroscope-x': 0, 'gyroscope-y': 0, 'gyroscope-z': 0, 'magnetic-x': 0, 'magnetic-y': 0, 'magnetic-z': 0, 'temperature-c': 25, 'pressure-pa': 101325},
    "heart": {'ir-sample': 0, 'red-sample': 0},
    "kmeter-iso-v11": {'thermocouple-temperature-c': 25, 'internal-temperature-c': 25, 'data-ready': True},
    "encoder": {'counter': 0, 'pressed': False},
    "scroll": {'source-count': 0, 'pressed': False},
    "dds": {'waveform': 1, 'frequency-hz': 1000, 'phase-deg': 0, 'freq-reg': 0, 'phase-reg': 0},
    "acssr": {'fw-version': 1},
}
NATIVE_ENVIRONMENT_DEFAULTS = {
    **dict.fromkeys(("bps", "mini-bps-v11"), {"temperature-c": 25, "pressure-pa": 101325}),
    **dict.fromkeys(("env", "env-ii", "env-iii", "env-iv"),
                    {"temperature-c": 25, "humidity-pct": 50, "pressure-pa": 101325}),
    "adc": {"voltage-v": 1},
    "adc-v11": {"voltage-mv": 1000},
    "dac2": {},
    "gesture": {"gesture": 0, "gesture-flags": 0},
    "tvoc": {"eco2-ppm": 400, "tvoc-ppb": 0, "raw-h2": 20000, "raw-ethanol": 20000},
    "ultrasonic-i2c": {"distance-mm": 1000},
    "rfid": {"card-present": False, "uid-hex": "04010203", "card-data-hex": "0" * 32},
}
NATIVE_DISPLAY_IO_DEFAULTS = {
    "digi-clock": {},
    "kmeter": {"thermocouple-c": 25, "internal-c": 25},
    "glass": {"button-states": 0, "buzzer-hex": ""},
    **dict.fromkeys(("glass2", "mini-oled", "oled"),
                    {"contrast": 0, "display-on": False, "inverse": False, "start-line": 0}),
    "lcd": {},
    "color": {"clear-raw": 1000, "red-raw": 400, "green-raw": 300, "blue-raw": 200},
    "dac": {"dac-raw": 0},
    "dcssr": {"relay-level": False},
    "dlight": {"illuminance-lx": 400},
    "extio": {"input-levels": [False] * 8},
    "extio2": {"input-levels": [False] * 8, "adc-mv": [0] * 8, "fw-version": 1},
    "servo8-hat": {},
}
NATIVE_RANGE_AND_TAG_DEFAULTS = {
    **dict.fromkeys(("co2", "co2l"),
                    {"co2-ppm": 400, "temperature-c": 25, "humidity-pct": 50, "data-ready": True}),
    **dict.fromkeys(("tof", "mini-tof-90"), {"distance-mm": 1000}),
    "tof4m": {"distance-mm": 1000, "data-ready": True},
    "tmos-pir": {"tobject-c": 25, "tambient-c": 25, "presence": False, "motion": False,
                 "shock": False, "gain-mode": 0, "odr": 0},
    "nfc": {"tag-present": False},
    "rfid2": {"card-present": False, "uid-hex": "04010203", "card-data-hex": ""},
}
NATIVE_REGISTER_DEFAULTS = NATIVE_CONTROL_DEFAULTS | NATIVE_SENSOR_DEFAULTS | NATIVE_INSTRUMENT_DEFAULTS | NATIVE_ENVIRONMENT_DEFAULTS | NATIVE_DISPLAY_IO_DEFAULTS | NATIVE_RANGE_AND_TAG_DEFAULTS
NATIVE_MQ_RANGES = {"sensor-mv": (0, 3300), "ref-mv": (1, 3300), "ntc-mv": (0, 3300),
                    "ntc-ohm": (0, 65535), "mq-mode": (0, 2), "led": (0, 1)}
NATIVE_TIMERPWR_MAXIMUMS = {"usb-v": 24, "usb-i": 5000, "grove-v": 24, "grove-i": 5000,
                            "battery-mv": 9000, "battery-i-ma": 5000, "backlight": 1,
                            "trigger-bits": 7, "cycle": 1}


def native_cardkb_fixture(unit_id: str, keycode: int, keys: list) -> str:
    if unit_id == "cardkb" and keys:
        if len(keys) != 50 or any(type(pressed) is not bool for pressed in keys):
            raise UnitError("invalid_unit_input", "CardKB v1.1 requires 50 physical key switches")
        layout = json.loads((UNIT_ROOT / "fixtures/cardkb-keymap.json").read_text())["keys"]
        down = [entry for entry, pressed in zip(layout, keys) if pressed]
        modifiers = [entry["modifier"] for entry in down if entry["modifier"]]
        mode = modifiers[-1] if modifiers else "normal"
        keys = []
        for entry in down:
            if not entry["modifier"]:
                keys.append(entry[mode])
                mode = "normal"
    if len(keys) > 63 or any(type(key) is not int or not 0 <= key <= 255 for key in keys):
        raise UnitError("invalid_unit_input", "CardKB key sequence must carry at most 63 key bytes")
    return ",".join([unit_id, "1", *(str(key) for key in [keycode, *keys] if key)])


def native_register_fixture(unit_id: str, initial: dict) -> str:
    if unit_id == "joystick2":
        values = {"x-position": 0, "y-position": 0, "button-pressed": False} | initial
        for field in ("x-position", "y-position"):
            if not -4096 <= values[field] <= 4096:
                raise UnitError("invalid_unit_input", f"joystick2 {field} must be between -4096 and 4096")
        return ",".join(["joystick2", str(values["x-position"]), str(values["y-position"]),
                         str(values["button-pressed"]).lower()])
    values = NATIVE_REGISTER_DEFAULTS[unit_id] | initial
    if unit_id in {"cardkb", "cardkb-original"}:
        return native_cardkb_fixture(unit_id, values["keycode"], values["keys"])
    if unit_id == "thermal":
        example = json.loads((UNIT_ROOT / "fixtures/mlx90640-public-example/fixture.json").read_text())
        values = example["initial"] | initial
        values = {key: values[key] for key in ("control-word", "eeprom-hex", "frame0-hex", "frame1-hex")}
        if any(not re.fullmatch(r"[0-9a-fA-F]{3328}", value)
               for key, value in values.items() if key.endswith("-hex")):
            raise UnitError("invalid_unit_input", "MLX90640 calibration and each subpage require 832 hex words")
    if unit_id == "mini-imu" and (values["accel-range"] not in (2, 4, 8, 16)
                                  or values["gyro-range"] not in (250, 500, 1000, 2000)):
        raise UnitError("invalid_unit_input", "Mini IMU range must match an MPU6886 scale setting")
    if unit_id == "rfid" and (
        not re.fullmatch(r"[0-9a-fA-F]{8}", values["uid-hex"])
        or not re.fullmatch(r"[0-9a-fA-F]{32}", values["card-data-hex"])
    ):
        raise UnitError("invalid_unit_input", "RFID requires a four-byte UID and 16-byte card block")
    if unit_id == "glass" and not re.fullmatch(r"(?:[0-9a-fA-F]{2}){0,8}", values["buzzer-hex"]):
        raise UnitError("invalid_unit_input", "Glass buzzer fixture must contain complete bytes")
    if unit_id in {"extio", "extio2"} and (len(values["input-levels"]) != 8
                                         or len(values.get("adc-mv", [0] * 8)) != 8):
        raise UnitError("invalid_unit_input", "EXTIO fixtures require eight channels")
    if unit_id == "rfid2" and (
        not re.fullmatch(r"[0-9a-fA-F]{8}(?:[0-9a-fA-F]{6}){0,2}", values["uid-hex"])
        or not re.fullmatch(r"(?:[0-9a-fA-F]{2048})?", values["card-data-hex"])
    ):
        raise UnitError("invalid_unit_input", "RFID2 needs a 4-, 7- or 10-byte UID and optional 1 KiB card")
    if unit_id == "timerpwr":
        for field in ("schedule-on", "schedule-off"):
            parts = (values[field] or "0:0").split(":")
            if len(parts) == 2:
                parts.append("0")
            if len(parts) != 3 or any(
                not part.isascii() or not part.isdecimal() or len(part) > 3 or int(part) > limit
                for part, limit in zip(parts, (255, 59, 59))
            ):
                raise UnitError("invalid_unit_input", f"{field} must be hours:minutes[:seconds]")
            values[field] = ":".join(str(int(part)) for part in parts)
        for field, maximum in NATIVE_TIMERPWR_MAXIMUMS.items():
            if not 0 <= values[field] <= maximum:
                raise UnitError("invalid_unit_input", f"{field} must be between 0 and {maximum}")

    if unit_id == "mq":
        for field, (minimum, maximum) in NATIVE_MQ_RANGES.items():
            if not minimum <= values[field] <= maximum:
                raise UnitError("invalid_unit_input", f"{field} must be between {minimum} and {maximum}")
    if unit_id in {"hbridge", "hbridge-v11"} and not -1000 <= values["vin-current-a"] <= 1000:
        raise UnitError("invalid_unit_input", "vin-current-a must be between -1000 and 1000")
    if unit_id in {"encoder-motor-driver", "encoder4-motor-driver"}:
        if not -1000 <= values["input-current-a"] <= 1000:
            raise UnitError("invalid_unit_input", "input-current-a must be between -1000 and 1000")
        for field in ("input-voltage-mv", "input-voltage-adc"):
            if not 0 <= values[field] <= 65535:
                raise UnitError("invalid_unit_input", f"{field} must be between 0 and 65535")
        channels = 1 if unit_id == "encoder-motor-driver" else 4
        counts = values.get("encoder-counts", [values.get("encoder-count", 0)] * channels)
        speeds = values.get("motor-speeds", [values.get("motor-speed", 0)] * channels)
        if len(counts) != channels or len(speeds) != channels:
            raise UnitError("invalid_unit_input", f"{unit_id} requires {channels} channels")
        if any(not -127 <= speed <= 127 for speed in speeds):
            raise UnitError("invalid_unit_input", "motor speed must be between -127 and 127")
    if unit_id == "rtc" and values["unix-time"] >= 4102444800:
        raise UnitError("invalid_unit_input", "BM8563 fixture requires a timestamp before 2100")

    fields = [unit_id]
    for value in values.values():
        for item in value if isinstance(value, list) else [value]:
            fields.append(str(item).lower() if isinstance(item, bool) else str(item))
    return ",".join(fields)


NATIVE_SERVOS8_HEX_FIELDS = {
    "channel-modes-hex": 8,
    "servo-angles-hex": 8,
    "adc-values-hex": 16,
    "rgb-hex": 64,
    "pwm-hex": 8,
    "timer-freq-hex": 4,
    "uid-hex": 12,
    "input-levels-hex": 8,
}
# On-board I2C peers and the (SDA, SCL) net each board wires them to. The
# nets follow M5Unified's `_pin_table_i2c_ex_in` In/EX columns and the board
# schematics; esp32sim attaches every peer with that same `I2cDevice::pins`
# pair. A Port A Unit may reuse an internal address only when the board routes
# the internal bus to different pins, so the model selects peers by net.
NATIVE_BOARD_I2C_PEERS: dict[str, tuple[tuple[int, int] | None, dict[int, str]]] = {
    "basic-v27": ((21, 22), {0x75: "IP5306"}),
    "m5go-v26": ((21, 22), {0x68: "MPU6886", 0x75: "IP5306"}),
    "fire-v26": ((21, 22), {0x68: "MPU6886", 0x75: "IP5306"}),
    "core2": ((21, 22), {0x34: "AXP2101", 0x38: "FT6336U", 0x40: "INA3221",
                         0x51: "BM8563", 0x68: "MPU6886"}),
    "tough": ((21, 22), {0x2E: "CHSC6540", 0x34: "AXP192", 0x51: "BM8563",
                         0x68: "MPU6886"}),
    "atom-lite": (None, {}),
    "atom-matrix": ((25, 21), {0x68: "MPU6886"}),
    "atom-matrix-v11": ((25, 21), {0x68: "BMI270"}),
    "atomu": (None, {}),
    "atom-echo": (None, {}),
    "stickc": ((21, 22), {0x34: "AXP192", 0x51: "BM8563", 0x68: "MPU6886"}),
    "stickc-plus": ((21, 22), {0x34: "AXP192", 0x51: "BM8563", 0x68: "MPU6886"}),
    "stickc-plus-se": ((21, 22), {0x34: "AXP192", 0x51: "BM8563"}),
    "stickc-plus2": ((21, 22), {0x51: "BM8563", 0x68: "MPU6886"}),
    "atoms3": ((38, 39), {0x68: "MPU6886"}),
    "atoms3-lite": (None, {}),
    "atoms3u": (None, {}),
    "atoms3r": ((45, 0), {0x30: "LP5562", 0x68: "BMI270"}),
    "atoms3r-cam": ((45, 0), {0x21: "GC0308", 0x68: "BMI270"}),
    "atoms3r-m12": ((45, 0), {0x3C: "OV3660", 0x68: "BMI270"}),
    "atom-echos3r": ((45, 0), {0x18: "ES8311"}),
    "cardputer-adv": ((8, 9), {0x18: "ES8311", 0x34: "TCA8418", 0x69: "BMI270"}),
    "sticks3": ((47, 48), {0x18: "ES8311", 0x68: "BMI270", 0x6E: "M5PM1"}),
    "cores3": ((12, 11), {0x21: "GC0308", 0x23: "LTR553", 0x34: "AXP2101",
                          0x36: "AW88298", 0x38: "FT6336U", 0x40: "ES7210",
                          0x51: "BM8563", 0x58: "AW9523", 0x69: "BMI270"}),
    # The NanoC6 ENV III variant places the SHT30/QMP6988 on the Grove net.
    "nanoc6": ((2, 1), {0x44: "SHT30", 0x70: "QMP6988"}),
}
# Port A addresses that are genuinely occupied because the board fans the
# internal bus out to the same GPIO pair (Basic v2.7, M5GO v2.6, Fire v2.6 on
# G21/G22; NanoC6 ENV III on G2/G1). Every other admitted board keeps its
# internal peers on a different net, so a Unit may reuse those addresses.
NATIVE_PORT_A_BOARD_ADDRESSES = {
    "basic-v27": (0x75,),
    "fire-v26": (0x68, 0x75),
    "m5go-v26": (0x68, 0x75),
    "nanoc6": (0x44, 0x70),
}
MAX_ATTACHMENTS = 16


class UnitError(ValueError):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def _load(path: Path, raw: bytes | None = None) -> dict:
    value = json.loads(raw if raw is not None else path.read_bytes())
    if not isinstance(value, dict) or value.get("schema_version") != 1:
        raise UnitError("invalid_unit_catalog", f"invalid schema in {path.name}", 500)
    return value


def scalar_value(value: Any, schema: dict, field: str) -> Any:
    kind = schema.get("type")
    if kind == "boolean":
        valid = isinstance(value, bool)
    elif kind in {"integer", "number"}:
        try:
            finite = math.isfinite(value)
        except (OverflowError, TypeError):
            finite = False
        valid = (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and finite
            and (kind != "integer" or isinstance(value, int))
        )
    elif kind == "string":
        valid = isinstance(value, str) and len(value) <= schema.get("maxLength", 256)
    elif kind == "array":
        if not isinstance(value, list) or not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", 4096):
            raise UnitError("invalid_unit_input", f"{field} has an invalid array length")
        return [scalar_value(item, schema.get("items", {}), f"{field}[{index}]") for index, item in enumerate(value)]
    else:
        raise UnitError("invalid_unit_schema", f"unsupported type for {field}", 500)
    if not valid:
        raise UnitError("invalid_unit_input", f"{field} must be {kind}")
    if "enum" in schema and value not in schema["enum"]:
        raise UnitError("invalid_unit_input", f"{field} is outside the allowed values")
    if kind == "string" and schema.get("pattern") and not re.fullmatch(schema["pattern"], value):
        raise UnitError("invalid_unit_input", f"{field} has an invalid encoding")
    if kind in {"integer", "number"} and (
        ("minimum" in schema and value < schema["minimum"])
        or ("maximum" in schema and value > schema["maximum"])
    ):
        raise UnitError("invalid_unit_input", f"{field} is outside the supported range")
    return value


class UnitRegistry:
    def __init__(self, root: Path = UNIT_ROOT, *, contract: dict | None = None):
        self.root = root
        if contract is not None:
            if not isinstance(contract, dict) or contract.get("schema_version") != 1 or any(
                not isinstance(contract.get(field), dict) for field in ("units", "profiles", "source_hashes")
            ):
                raise UnitError("invalid_unit_contract", "unsupported persisted Unit contract", 500)
            for unit_id, unit in contract["units"].items():
                profile = contract["profiles"].get(unit_id)
                if not isinstance(unit, dict) or not isinstance(profile, dict) or any(
                    not isinstance(unit.get(field), dict) for field in ("inputs", "outputs")
                ) or any(not isinstance(profile.get(field), dict) for field in ("inputs", "state")):
                    raise UnitError("invalid_unit_contract", "incomplete persisted Unit contract", 500)
            self.units = copy.deepcopy(contract["units"])
            self.profiles = copy.deepcopy(contract["profiles"])
            self.source_hashes = copy.deepcopy(contract["source_hashes"])
            self.fixtures = copy.deepcopy(contract.get("fixtures", {}))
            self.hosts = {}
            return
        sources = {
            filename: (root / filename).read_bytes()
            for filename in ("catalog.json", "host-ports.json", "runtime-profiles.json")
        }
        self.catalog = _load(root / "catalog.json", sources["catalog.json"])
        self.host_catalog = _load(root / "host-ports.json", sources["host-ports.json"])
        self.profiles = _load(root / "runtime-profiles.json", sources["runtime-profiles.json"])["units"]
        self.source_hashes = {
            filename: hashlib.sha256(raw).hexdigest()
            for filename, raw in sources.items()
        }
        self.units = {row["id"]: row for row in self.catalog["units"]}
        self.hosts = {row["device_id"]: row for row in self.host_catalog["hosts"]}
        if len(self.units) != len(self.catalog["units"]):
            raise UnitError("invalid_unit_catalog", "duplicate Unit id", 500)
        if len(self.hosts) != len(self.host_catalog["hosts"]):
            raise UnitError("invalid_unit_catalog", "duplicate host id", 500)

    def freeze(self, unit_ids: list[str]) -> dict:
        source_hashes = dict(self.source_hashes)
        fixtures = {}
        if any(unit_id in {"angle", "light"} for unit_id in unit_ids):
            relative = "fixtures/esp32s3-adc-calibration.json"
            raw = (self.root / relative).read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            fixtures["esp32s3-adc"] = {"raw_utf8": raw.decode("utf-8"), "sha256": digest}
            source_hashes[relative] = digest
        return {
            "schema_version": 1, "source_hashes": source_hashes, "fixtures": fixtures,
            "units": {unit_id: copy.deepcopy(self.units[unit_id]) for unit_id in unit_ids},
            "profiles": {unit_id: copy.deepcopy(self.profiles[unit_id]) for unit_id in unit_ids},
        }

    def unit(self, unit_id: str) -> dict:
        if unit_id not in self.units:
            raise UnitError("unknown_unit", f"unknown Unit: {unit_id}", 404)
        row = copy.deepcopy(self.units[unit_id])
        row["runtime"] = copy.deepcopy(self.profiles.get(unit_id, {
            "status": "planned", "blocker": "controller data plane not implemented",
        }))
        # Keep the original protocol-research snapshot explicit. Runtime
        # profiles (or the session's frozen copy) own all current status aliases.
        row["research_snapshot"] = {
            "scope": "protocol research only; not current runtime capability",
            "model_status": self.units[unit_id].get("model_status"),
            "runtime_status": self.units[unit_id].get("runtime", {}).get("status"),
            "blocker": self.units[unit_id].get("blocker"),
        }
        row["model_status"] = row["runtime"]["status"]
        row["blocker"] = row["runtime"].get("blocker", "")
        return row

    def inventory(self, device_id: str | None = None) -> dict:
        if device_id is not None and device_id not in self.hosts:
            raise UnitError("unknown_device", f"unknown host: {device_id}", 404)
        units = [self.unit(unit_id) for unit_id in self.units]
        if device_id is not None:
            for unit in units:
                runtime = "esp32sim" if device_id in unit["runtime"].get("esp32sim_hosts", ()) else "qemu"
                ports = []
                grove_ports = [row for row in self.hosts[device_id]["ports"]
                               if row.get("visual_port") == "grove"]
                for port in self.hosts[device_id]["ports"]:
                    # Native Unit wiring is the board's single Grove/Port A
                    # connector. Preserve options provided by the explicit QEMU
                    # backend on other ports.
                    primary = port["id"] == "port-a" or (
                        port.get("visual_port") == "grove" and len(grove_ports) == 1)
                    port_runtime = runtime if primary else "qemu"
                    admission = {"port_id": port["id"], "admitted": False, "runtime": port_runtime}
                    try:
                        self.attachments(device_id, port_runtime, [{
                            "id": "discovery", "unit_id": unit["id"], "port_id": port["id"],
                        }])
                        admission["admitted"] = True
                    except UnitError as error:
                        admission["error"] = {"code": error.code, "message": error.message}
                    ports.append(admission)
                unit["host_admission"] = {
                    "device_id": device_id, "runtime": runtime,
                    "admitted": any(port["admitted"] for port in ports),
                    "port_ids": [port["port_id"] for port in ports if port["admitted"]],
                    "ports": ports,
                    "scope": "per-port attachment runtime; not backend readiness or functional validation",
                }
        return {
            "schema_version": 1,
            "units": units,
            "hosts": copy.deepcopy(
                [self.hosts[device_id]] if device_id else list(self.hosts.values())
            ),
            "contract": "one session, one guest, controller-backed Unit state",
        }

    def input_values(self, unit_id: str, payload: Any, *, live: bool = False) -> dict:
        unit = self.unit(unit_id)
        fields = unit.get("inputs", {})
        if not isinstance(payload, dict):
            raise UnitError("invalid_unit_input", "Unit input must be an object")
        if not isinstance(fields, dict):
            raise UnitError("invalid_unit_schema", "Unit inputs must be a mapping", 500)
        unknown = sorted(set(payload) - set(fields))
        if unknown:
            raise UnitError("invalid_unit_input", f"unknown input fields: {', '.join(unknown)}")
        profile_fields = self.profiles.get(unit_id, {}).get("inputs", {})
        limit = self.profiles.get(unit_id, {}).get("max_live_input_fields")
        if live and limit is not None and len(payload) > limit:
            raise UnitError(
                "invalid_unit_input", f"{unit_id} accepts at most {limit} live input field per request; submit separate requests",
            )
        values = {}
        for field, value in payload.items():
            if field not in profile_fields:
                raise UnitError(
                    "unit_input_not_supported", f"{unit_id}.{field} has no controller input", 409,
                )
            if live and (fields[field].get("creation_only") or profile_fields[field].get("creation_only")):
                raise UnitError(
                    "unit_input_creation_only", f"{unit_id}.{field} is frozen after creation; create a new session to select it", 409,
                )
            values[field] = scalar_value(value, fields[field], field)
        return values

    def native_attachments(self, device_id: str, rows: list) -> list[dict]:
        ports = self.hosts.get(device_id, {}).get("ports", ())
        port = next((port for port in ports if port["id"] == "port-a"), None)
        if port is None:
            # Some boards label their single Grove connector PORT.CUSTOM or
            # CUSTOM. It is still the board's only Grove/Port A data bus.
            grove = [port for port in ports if port.get("visual_port") == "grove"]
            if len(grove) == 1:
                port = grove[0]
        if port is None:
            raise UnitError("units_not_supported", "esp32sim Port A wiring is unavailable", 409)
        attachments, occupied, instances = [], {}, {}
        upstream_addresses, hub_addresses = set(), {}
        onboard_addresses = NATIVE_PORT_A_BOARD_ADDRESSES.get(device_id, ())
        muxes = {"pahub-v20", "pahub-v21"}
        for row in rows:
            if not isinstance(row, dict) or set(row) - {"id", "unit_id", "port_id", "initial", "parent_id"}:
                raise UnitError("invalid_units", "invalid native Unit attachment fields")
            if not isinstance(row.get("id"), str) or not INSTANCE_ID.fullmatch(row["id"]):
                raise UnitError("invalid_units", "Unit instance id must be a short lowercase identifier")
            unit_id = row.get("unit_id")
            if not isinstance(unit_id, str) or device_id not in self.profiles.get(unit_id, {}).get("esp32sim_hosts", ()):
                raise UnitError("units_not_supported", "Unit has no native Port A model on this board", 409)
            parent = row.get("parent_id")
            port_id = row.get("port_id")
            channel = None
            if parent is None:
                if port_id not in {"port-a", port["id"]}:
                    raise UnitError("units_not_supported", "Native root Units require Port A", 409)
            else:
                if not isinstance(parent, str) or not INSTANCE_ID.fullmatch(parent):
                    raise UnitError("invalid_unit_topology", "parent_id must identify an attached PaHub")
                if unit_id in muxes or not isinstance(port_id, str) or not re.fullmatch(r"channel-[0-5]", port_id):
                    raise UnitError("invalid_unit_topology", "PaHub children require channel-0 through channel-5")
                channel = int(port_id[-1])
            initial = self.input_values(unit_id, row.get("initial", {}))
            if unit_id == "joystick2":
                for field in ("x-position", "y-position"):
                    if not -4096 <= initial.get(field, 0) <= 4096:
                        raise UnitError("invalid_unit_input", f"joystick2 {field} must be between -4096 and 4096")
            for field in initial:
                if self.units[unit_id]["inputs"][field].get("readOnly"):
                    raise UnitError("invalid_unit_input", f"{unit_id}.{field} is read-only")
            if unit_id == "joystick2" and initial.get("i2c-address", 0x63) != 0x63:
                raise UnitError("unit_input_not_supported", "esp32sim Joystick2 uses its default address", 409)
            rgb = initial.get("rgb-hex", "")
            if unit_id in {"bytebutton", "byteswitch"} and rgb and not re.fullmatch(r"[0-9a-fA-F]{54}", rgb):
                raise UnitError("invalid_unit_input", "rgb-hex must encode nine RGB triples")
            if unit_id == "8angle":
                for field in ("adc12-raw", "adc8-raw"):
                    if field in initial and len(initial[field]) != 8:
                        raise UnitError("invalid_unit_input", f"{field} must carry eight channels")
            if unit_id == "cardkb2" and initial.get("mode", 0) != 0:
                raise UnitError("unit_input_not_supported", "Native CardKB2 uses legacy I2C mode", 409)
            if unit_id == "8servos2-i2c":
                for field, length in NATIVE_SERVOS8_HEX_FIELDS.items():
                    value = initial.get(field, "")
                    if value and not re.fullmatch(rf"[0-9a-fA-F]{{{2 * length}}}", value):
                        raise UnitError("invalid_unit_input", f"{field} must encode {length} bytes")
            if unit_id in muxes:
                address = initial.get("i2c-address", 0x70)
                if not 0x70 <= address <= 0x77:
                    raise UnitError("invalid_unit_input", "PaHub addresses must be 0x70 through 0x77")
                addresses = {address}
            elif unit_id == "8servos2-i2c":
                addresses = {0x25 + initial.get("rotary", 0)}
            else:
                addresses = set(self.units[unit_id]["interface"]["address_7bit"])
                if unit_id in {"dof6", "dof9", "dof10"}:
                    addresses.difference_update((0x68, 0x69))
                    addresses.add(initial.get("imu-address", 0x68))
            if unit_id in {"glass2", "mini-oled", "oled", "lcd"}:
                addresses = {0x3e if unit_id == "lcd" else 0x3c}
            mask = 0xff if channel is None else 1 << channel
            for address in addresses:
                if address in onboard_addresses:
                    raise UnitError("unit_address_conflict", f"I2C address 0x{address:02x} is occupied by a board device", 409)
                if unit_id in muxes:
                    # The hub controller shares the bus with root Units and any
                    # selected channel child, so none of them may reuse its address.
                    if address in upstream_addresses or address in hub_addresses or occupied.get(address, 0):
                        raise UnitError(
                            "unit_address_conflict",
                            f"I2C address 0x{address:02x} overlaps PaHub {row['id']}; set a different PaHub DIP address", 409)
                    hub_addresses[address] = row["id"]
                elif channel is None:
                    if address in hub_addresses:
                        raise UnitError("unit_address_conflict", f"I2C address 0x{address:02x} overlaps PaHub {hub_addresses[address]}", 409)
                    if address in upstream_addresses or occupied.get(address, 0):
                        raise UnitError("unit_address_conflict", "I2C Units share an address on the same bus", 409)
                    upstream_addresses.add(address)
                else:
                    # The PaHub does not isolate the hub controller from the
                    # selected channel, so a child cannot reuse the hub's
                    # upstream address; both devices would answer. The hub DIP
                    # switch (0x70..0x77) moves the hub away from such a Unit.
                    if address in hub_addresses:
                        raise UnitError(
                            "unit_address_conflict",
                            f"I2C address 0x{address:02x} conflicts with PaHub {hub_addresses[address]} upstream address; "
                            "set a different PaHub DIP address", 409)
                    if address in upstream_addresses or occupied.get(address, 0) & mask:
                        raise UnitError("unit_address_conflict", "I2C Units share an address on the same bus", 409)
                    occupied[address] = occupied.get(address, 0) | mask
            if row["id"] in instances:
                raise UnitError("invalid_units", "Unit instance ids must be unique")
            instance = {**row, "initial": initial, "pins": port["pins"], "visual_port": port["visual_port"]}
            if unit_id in NATIVE_REGISTER_DEFAULTS:
                native_register_fixture(unit_id, initial)
            if channel is not None:
                instance["channel"] = channel
            instances[row["id"]] = instance
            attachments.append(instance)
        hubs = [row for row in attachments if row["unit_id"] in muxes]
        if len(hubs) > 1:
            raise UnitError("invalid_unit_topology", "Only one native PaHub can be attached", 409)
        for row in attachments:
            if "channel" in row and (not hubs or row["parent_id"] != hubs[0]["id"]):
                raise UnitError("invalid_unit_topology", "parent_id must reference the attached PaHub")
        return hubs + [row for row in attachments if row["unit_id"] not in muxes]

    def attachments(self, device_id: str, runtime: str, value: Any) -> list[dict]:
        if value is None:
            return []
        if not isinstance(value, list) or len(value) > MAX_ATTACHMENTS:
            raise UnitError("invalid_units", f"units must be a list of at most {MAX_ATTACHMENTS}")
        if not value:
            return []
        if runtime == "esp32sim":
            return self.native_attachments(device_id, value)
        if runtime not in {"qemu", "qemu-wifi", "qemu-ble", "qemu-unified"}:
            raise UnitError("units_not_supported", "Units require a QEMU guest", 409)
        host = self.hosts.get(device_id)
        if host is None:
            raise UnitError("units_not_supported", "host port wiring is not registered", 409)
        ports = {port["id"]: port for port in host["ports"]}
        rows, occupied = {}, set()
        for row in value:
            if not isinstance(row, dict) or set(row) - {
                "id", "unit_id", "port_id", "initial", "parent_id", "media_wav_artifact_ids",
            }:
                raise UnitError("invalid_units", "invalid Unit attachment fields")
            instance, unit_id, port_id = row.get("id"), row.get("unit_id"), row.get("port_id")
            if not isinstance(instance, str) or not INSTANCE_ID.fullmatch(instance):
                raise UnitError("invalid_units", "Unit instance id must be a short lowercase identifier")
            if instance in rows:
                raise UnitError("invalid_units", "Unit instance ids must be unique")
            if not isinstance(unit_id, str) or not isinstance(port_id, str):
                raise UnitError("invalid_units", "unit_id and port_id are required strings")
            self.unit(unit_id)
            profile = self.profiles.get(unit_id, {})
            if profile.get("status") not in {"implemented", "validated"}:
                raise UnitError("runtime_model_gap", profile.get("blocker", f"{unit_id} is not implemented"), 409)
            if device_id not in profile.get("hosts", []):
                raise UnitError("runtime_model_gap", f"{unit_id} has no controller wiring for {device_id}", 409)
            parent = row.get("parent_id")
            if parent is not None and (not isinstance(parent, str) or not INSTANCE_ID.fullmatch(parent)):
                raise UnitError("invalid_units", "parent_id must identify an attached HUB")
            connector = (parent, port_id)
            if connector in occupied:
                raise UnitError("unit_port_conflict", "each physical connector accepts only one Unit", 409)
            occupied.add(connector)
            initial = self.input_values(unit_id, row.get("initial", {}))
            if "media_wav_artifact_ids" in row:
                media = row["media_wav_artifact_ids"]
                if (not isinstance(media, list) or not 1 <= len(media) <= UNIT_AUDIO_MAX_TRACKS
                        or any(not isinstance(artifact, str) or not re.fullmatch(r"[0-9a-f]{64}", artifact)
                               for artifact in media)):
                    raise UnitError("invalid_unit_audio_media", "Unit media requires 1 to 16 WAV artifact SHA-256 IDs")
                if (device_id, runtime, unit_id) != ("dial", "qemu", "audioplayer"):
                    raise UnitError("unit_audio_media_unsupported", "WAV media requires a native Dial AudioPlayer", 409)
                if initial.get("media-track-count", len(media)) != len(media):
                    raise UnitError("invalid_unit_audio_media", "media-track-count must match the WAV track list")
                initial["media-track-count"] = len(media)
            rows[instance] = {**row, "initial": initial}

        if (any("media_wav_artifact_ids" in row for row in rows.values())
                and sum(row["unit_id"] == "audioplayer" for row in rows.values()) != 1):
            raise UnitError("unit_audio_media_unsupported", "WAV media requires a single attached AudioPlayer", 409)

        resolved, visiting = {}, set()

        def resolve(instance: str) -> dict:
            if instance in resolved:
                return resolved[instance]
            if instance in visiting:
                raise UnitError("invalid_unit_topology", "Unit attachment topology contains a cycle")
            visiting.add(instance)
            row = rows[instance]
            parent, port_id = row.get("parent_id"), row["port_id"]
            if parent is not None:
                if parent not in rows or rows[parent]["unit_id"] != "hub":
                    raise UnitError("invalid_unit_topology", "parent_id must reference an attached passive HUB")
                if port_id not in {"grove-1", "grove-2", "grove-3"}:
                    raise UnitError("unit_port_not_supported", "HUB output must be grove-1, grove-2 or grove-3", 409)
                upstream = resolve(parent)
                pins = upstream["pins"]
                visual_port = f"{upstream['visual_port']}/{port_id}" if upstream.get("visual_port") else None
            else:
                port = ports.get(port_id)
                if not port or port.get("wiring_status") != "confirmed":
                    raise UnitError("unit_port_not_supported", "selected physical port wiring is not confirmed", 409)
                if port.get("physical_presence") != "main-device":
                    raise UnitError("unit_port_not_supported", "port requires an accessory configuration not attached to this host", 409)
                admitted_units = port.get("admitted_unit_ids")
                if admitted_units is not None and row["unit_id"] not in admitted_units:
                    raise UnitError(
                        "unit_port_not_supported",
                        f"{row['unit_id']} is not admitted on {port_id}",
                        409,
                    )
                pins, visual_port = port.get("pins", {}), port.get("visual_port")
            if any(type(pins.get(wire)) is not int or pins[wire] < 0 for wire in ("yellow", "white")):
                raise UnitError("unit_port_not_supported", "host pin mapping is incomplete", 409)
            result = {
                "id": instance, "unit_id": row["unit_id"], "port_id": port_id,
                "pins": {wire: pins[wire] for wire in ("yellow", "white")},
                "visual_port": visual_port, "initial": row["initial"],
                **({"parent_id": parent} if parent is not None else {}),
            }
            if "media_wav_artifact_ids" in row:
                result["media_wav_artifact_ids"] = row["media_wav_artifact_ids"]
            resolved[instance] = result
            visiting.remove(instance)
            return result

        for instance in rows:
            resolve(instance)
        buses: dict[tuple[int, int], list[dict]] = {}
        for row in resolved.values():
            if row["unit_id"] != "hub":
                pins = row["pins"]
                buses.setdefault((pins["yellow"], pins["white"]), []).append(row)
        for leaves in buses.values():
            if len(leaves) < 2:
                continue
            addresses: set[int] = set()
            for leaf in leaves:
                interface = self.units[leaf["unit_id"]]["interface"]
                if interface["bus"] != "i2c":
                    raise UnitError("unit_bus_conflict", "parallel GPIO, ADC, PWM, RMT and UART attachments require an explicit contention model", 409)
                profile = self.profiles[leaf["unit_id"]]
                address_input = profile.get("address_input")
                if address_input:
                    current = {
                        leaf["initial"].get(
                            address_input,
                            profile.get("default_address_7bit"),
                        )
                    }
                else:
                    current = set(interface.get("address_7bit", []))
                if addresses & current:
                    raise UnitError("unit_address_conflict", "passive HUB cannot separate duplicate I2C addresses", 409)
                addresses.update(current)
        # DFS inserts parents first, so runtime and visual attachment order agree.
        return list(resolved.values())

    def state(self, attachments: list[dict], qom: Callable) -> list[dict]:
        states = []
        for attachment in attachments:
            profile = self.profiles[attachment["unit_id"]]
            properties, errors = {}, {}
            for field, descriptor in profile.get("state", {}).items():
                path = f"/machine/units/{attachment['id']}{descriptor.get('path', '')}"
                try:
                    properties[field] = qom(path, descriptor["property"])
                except Exception as error:
                    errors[field] = str(error)
            states.append({
                **copy.deepcopy(attachment), "source": "guest-qom",
                "available": bool(properties) and not errors,
                "properties": properties, "errors": errors,
            })
        return states


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--device")
    args = parser.parse_args()
    registry = UnitRegistry()
    inventory = registry.inventory(args.device)
    if args.check:
        for unit in inventory["units"]:
            for direction in ("inputs", "outputs"):
                if not isinstance(unit.get(direction), dict):
                    raise UnitError("invalid_unit_catalog", f"{unit['id']} {direction} must be a mapping", 500)
            if unit["runtime"]["status"] != "validated" and not unit["runtime"].get("blocker"):
                raise UnitError("invalid_unit_catalog", f"{unit['id']} requires an explicit runtime blocker", 500)
        print("UNIT_CATALOG_OK")
    else:
        print(json.dumps(inventory, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
