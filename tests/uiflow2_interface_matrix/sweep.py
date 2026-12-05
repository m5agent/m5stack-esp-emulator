"""Generate and run replayable inventory cases on an isolated Device Service."""
import argparse
import ast
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import time
from collections import Counter, defaultdict
from functools import lru_cache
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

SHARED = {"m5ui", "widgets", "M5.Widgets", "M5GFX", "network", "socket",
          "requests", "urequests", "umqtt", "umqtt.simple", "umqtt.robust",
          "json", "ujson", "time", "utime", "esp32", "machine"}
ACCESSORY = {"unit", "hat", "base", "module", "chain"}
SHARED.add("lvgl")
# These operations can erase boot files, change persistent security state, or
# terminate the program transport. They have separate fixture requirements.
ISOLATED_OPERATIONS = {
    "Displays", "addDisplay", "setPrimaryDisplay", "reset", "soft_reset", "bootloader", "deepsleep", "lightsleep", "shutdown",
    "powerOff", "poweroff", "end", "close", "erase", "erase_flash", "write_flash",
    "flash_user_start", "connect", "get", "post", "put", "patch", "delete",
    "request", "publish", "subscribe", "settimeofday",
    # CamelCase board bindings that change power or reset state.
    "deepSleep", "lightSleep", "softReset", "hardReset", "restart",
}
NETWORK_MODULES = {"network", "socket", "requests", "urequests", "umqtt"}
# Argument types and names that identify a bus or controller the driver
# expects.  The guest builds these from the board's registered port pins; a
# literal `None` makes every driver fail before its callable runs.
FIXTURE_TYPES = {
    "I2C": "sweep_i2c", "SoftI2C": "sweep_i2c", "IIC": "sweep_i2c",
    "UART": "sweep_uart", "SPI": "sweep_spi",
    "ChainBus": "sweep_chain", "CAN": "sweep_can", "Pin": "sweep_pin",
    "PAHUBUnit": "sweep_i2c", "SoftSPI": "sweep_spi",
}
FIXTURE_ARGUMENTS = {
    "i2c": "sweep_i2c", "iic": "sweep_i2c", "i2c_bus": "sweep_i2c",
    "iic_bus": "sweep_i2c", "i2c0": "sweep_i2c", "i2c1": "sweep_i2c",
    "bus": "sweep_i2c", "uart": "sweep_uart", "uart_bus": "sweep_uart",
    "spi": "sweep_spi", "spi_bus": "sweep_spi", "chainbus": "sweep_chain",
    "chain_bus": "sweep_chain",
}
PIN_ARGUMENTS = {
    "pin", "pin_num", "pin_rst", "pin_cs", "pin_irq", "pin_busy", "pin_dc",
    "pin_sck", "pin_mosi", "pin_miso", "scl", "sda", "sck", "mosi", "miso",
    "cs", "tx", "rx", "rst", "irq", "busy", "dc",
}
# Untyped inventory parameters fall back to `None`, which makes string,
# colour and geometry arguments raise while the receiver is being built.
SCALAR_ARGUMENTS = {
    "'sweep'": {
        "text", "url", "path", "str", "name", "label", "title", "msg",
        "message", "key", "keys", "json_key", "error_msg", "uri",
    },
    "0": {
        "color", "bg_color", "text_color", "border_color", "line_color",
        "fg_color", "bg_grad_color", "value_color", "rgb_color",
        "opa", "opacity", "alpha",
    },
    "1": {
        "x", "y", "w", "h", "width", "height", "size", "period", "timeout",
        "freq", "frequency", "index", "count", "length", "msec", "ms",
        "brightness", "speed", "channel", "id", "num", "number", "quantity",
    },
}


TYPE_BASELINES = {
    "int": "1", "float": "1.0", "bool": "False", "str": "'sweep'",
    "bytes": "b'sweep'", "list": "[]", "tuple": "()", "dict": "{}",
}


def primitive_name(typ):
    for candidate in re.split(r"[|,]", typ):
        candidate = candidate.strip()
        if candidate in TYPE_BASELINES:
            return candidate
    return ""


def fixture_baseline(row, name, typ, default_value, fixtures, position):
    """Return a guest expression for a bus, pin or untyped scalar argument."""
    if not fixtures:
        return None
    for candidate in re.split(r"[|,]", typ):
        candidate = candidate.strip()
        if candidate in FIXTURE_TYPES:
            return FIXTURE_TYPES[candidate]
    pins = fixtures.get("gpio") or []
    if name == "port" and (not typ or {"list", "tuple"} & set(
            part.strip() for part in re.split(r"[|,]", typ))) and len(pins) >= 2:
        return "[%d, %d]" % (pins[0], pins[1])
    if name in FIXTURE_ARGUMENTS and (not typ or typ in {"object", "any", "bytearray"}):
        return FIXTURE_ARGUMENTS[name]
    if (name in PIN_ARGUMENTS or name.startswith("pin_")
            or name.endswith("_pin")) and typ in {"", "int"}:
        if default_value in {None, "None", "-1"}:
            pins = fixtures.get("gpio") or []
            if not pins:
                return None
            return str(pins[position % len(pins)])
    if not typ:
        for value, names in SCALAR_ARGUMENTS.items():
            if name in names:
                return value
    return None


ROOT = Path(__file__).resolve().parents[2]
HOST_PORTS = ROOT / "platform/units/host-ports.json"
UNIT_CATALOG = ROOT / "platform/units/catalog.json"
UNIT_PROFILES = ROOT / "platform/units/runtime-profiles.json"
PERIPHERAL_CATALOG = ROOT / "platform/peripherals/catalog.json"
# Receivers the sweep builds itself, so an absent attribute is not a missing
# symbol in this image. `M5.Canvas` is created with `M5.Lcd.newCanvas`.
SYNTHESIZED_RECEIVERS = {("M5", "Canvas")}
# Unit driver source files that do not share a normalized name with their
# catalog id. The catalog still owns the model; this table only names it.
UNIT_DRIVER_ALIASES = {
    "Servos8Unit": "8servos",
    "Servos8V2Unit": "8servos2-i2c",
}
# Classes in a unit driver module that are helpers rather than a Unit model.
UNIT_HELPER_CLASSES = {"Pin", "KeyCode", "UnitError", "SerialCmdHelper",
                       "FingerprintPacket", "ByteUnit"}
BASE_CACHE_ERRORS = {"unknown_firmware", "uiflow_base_unreadable",
                     "uiflow_base_integrity_error", "uiflow_base_hash_mismatch",
                     "reference_firmware_missing", "firmware_device_mismatch"}
# Drivers that inspect only the first scanned address must be alone on the bus.
EXCLUSIVE_UNIT_SESSIONS = {"bps"}
# Boards whose Grove port is not registered in `platform/units/host-ports.json`.
# A driver needs a real bus object to run, so these bring the published board
# pin map.  Entries are limited to boards whose Port A pins are documented by
# the UIFlow/M5 board map; a board absent here gets no bus fixture rather than
# invented values.
BOARD_FALLBACK = {
    # Atom series: Grove on GPIO 26 (SDA) / 32 (SCL), same as the registered
    # atomu and atom-echo hosts.
    "atom-lite": {"yellow": 26, "white": 32,
                  "gpio": [26, 32, 25, 21, 22, 19, 18, 23, 33, 5]},
    "atom-matrix": {"yellow": 26, "white": 32,
                    "gpio": [26, 32, 25, 21, 22, 19, 18, 23, 33, 5]},
    "atom-matrix-v11": {"yellow": 26, "white": 32,
                        "gpio": [26, 32, 25, 21, 22, 19, 18, 23, 33, 5]},
    # AtomS3 series: Grove on GPIO 2 (SDA) / 1 (SCL), as atoms3r/atoms3u.
    "atoms3": {"yellow": 2, "white": 1, "gpio": [2, 1, 5, 6, 7, 8, 9, 10]},
    "atoms3-lite": {"yellow": 2, "white": 1, "gpio": [2, 1, 5, 6, 7, 8, 9, 10]},
    # Classic ESP32 M5 controllers: Grove on GPIO 21 (SDA) / 22 (SCL), as
    # basic-v27.
    "fire-v26": {"yellow": 21, "white": 22, "gpio": [21, 22, 25, 26, 27, 32, 33]},
    "m5go-v26": {"yellow": 21, "white": 22, "gpio": [21, 22, 25, 26, 27, 32, 33]},
    # Chain Captain's Chain port is UART TX GPIO18 / RX GPIO17; the runtime
    # carries a Chain responder model for this board.
    "chain-captain": {"yellow": 18, "white": 17, "gpio": [18, 17, 5, 6, 7, 8],
                      "uart": {"tx": 18, "rx": 17}},
}


def _unique(values):
    seen, result = set(), []
    for value in values:
        if type(value) is int and value not in seen:
            seen.add(value)
            result.append(value)
    return result


def board_fixtures(device):
    """Build the guest bus fixtures for a board from its registered port map."""
    host = None
    try:
        data = json.loads(HOST_PORTS.read_text())
        host = next((row for row in data.get("hosts", [])
                     if row.get("device_id") == device), None)
    except (OSError, ValueError):
        host = None
    ports = [port for port in (host or {}).get("ports", [])
             if port.get("wiring_status") == "confirmed"]
    fallback = BOARD_FALLBACK.get(device) or {}
    primary = next((port for port in ports if port["id"] in {"port-a", "custom"}),
                   ports[0] if ports else None)
    pins = primary.get("pins", {}) if primary else fallback
    if not isinstance(pins, dict) or not isinstance(pins.get("yellow"), int) \
            or not isinstance(pins.get("white"), int):
        return {}
    gpio = _unique([value for port in ports for value in port.get("pins", {}).values()]
                   + list(fallback.get("gpio", [])))
    if not gpio:
        gpio = _unique([pins["yellow"], pins["white"]])
    fixtures = {
        "source": "platform/units/host-ports.json" if primary else "board pin map fallback",
        "i2c": {"id": 0, "scl": pins["white"], "sda": pins["yellow"]},
        "uart": dict(fallback.get("uart") or {"id": 2, "tx": pins["yellow"],
                                              "rx": pins["white"]}),
        "gpio": gpio,
    }
    fixtures["uart"].setdefault("id", 2)
    spi = fallback.get("spi")
    if isinstance(spi, dict):
        fixtures["spi"] = spi
    return fixtures


def matrix_values(path):
    """Read per-parameter examples keyed by heading, callable and parameter."""
    values = defaultdict(dict)
    section = None
    callable_name = None
    for line in path.read_text().splitlines():
        if line.startswith("### "):
            section = line[4:].strip().strip("`")
            callable_name = None
        match = re.match(r"- \*\*`([^(]+)\(", line)
        if match and section:
            callable_name = section + "." + match[1].rsplit(".", 1)[-1]
        match = re.match(r"  - `(\w+)` \([^)]*\): (.+)", line)
        if match and callable_name:
            values[callable_name][match[1]] = match[2]
    return values


def split_values(source):
    """Separate top-level commas while preserving literal lists and strings."""
    return re.split(r',\s*(?=(?:[^"\']|"[^"]*"|\'[^\']*\')*$)(?![^\[\]{}()]*[\]})])', source)


def literal(source):
    source = source.strip()
    if re.fullmatch(r"(?:lv|M5|machine|network)\.[\w.]+", source):
        return source
    try:
        return repr(ast.literal_eval(source))
    except (SyntaxError, ValueError):
        return None


@lru_cache(maxsize=128)
def source_text(path):
    return path.read_text(errors="replace")


def keyword_parameters(row, source_root):
    """Use the binding table at the inventory's source location."""
    location, sep, number = row.get("source", "").rpartition(":")
    if not sep or not number.isdigit() or source_root is None:
        return set()
    path = source_root / location
    if not path.is_file():
        return set()
    lines = source_text(path).splitlines()
    start = int(number) - 1
    if path.suffix == ".py":
        try:
            tree = ast.parse(source_text(path))
        except SyntaxError:
            return set()
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.lineno == start + 1:
                return {arg.arg for arg in (*node.args.args, *node.args.kwonlyargs)}
    if path.suffix in {".c", ".cpp"}:
        body = "\n".join(lines[start:start + 80])
        table = re.search(r"mp_arg_t\s+\w+\[\]\s*=\s*\{(.*?)^\s*\};", body, re.S | re.M)
        if table and re.search(r"kw_args|kwarg|n_kw", body[:table.start()]):
            return set(re.findall(r"MP_QSTR_(\w+)", table[1]))
    return set()


def parameters(row, examples, fixtures=None):
    signature = row["params"]
    # These fixed-arity bindings are missing their signatures in the inventory.
    if not signature and row["module"] == "M5" and not row["class"]:
        signature = {"getDisplay": "index:int", "getDisplayIndex": "board:int"}.get(row["name"], "")
    if not signature and row["module"] == "M5" and row["class"].startswith("Btn"):
        if row["name"] in {"pressedFor", "releasedFor", "setDebounceThresh", "setHoldThresh"}:
            signature = "msec:int {0|1|100|1000}"
    result = []
    for position, part in enumerate(signature.split(";")):
        match = re.match(r"\s*(\w+)\s*(?::\s*([^={]+))?(?:=\s*([^{}]+))?(?:\s*\{([^{}]+)\})?", part)
        if not match:
            continue
        name, annotation, default, enum = match.groups()
        if name in {"self", "cls"}:
            continue
        typ = (annotation or "").strip()
        default_value = literal(default.split(" (0x", 1)[0]) if default else None
        if default and default_value is None and typ == "str":
            default_value = repr(default.strip())
        baseline = fixture_baseline(row, name, typ, default_value, fixtures, position)
        substituted = baseline is not None
        if baseline is None:
            baseline = default_value or TYPE_BASELINES.get(primitive_name(typ), "None")
        if row["module"] == "M5" and not row["class"] and row["name"] in {"getDisplay", "getDisplayIndex"}:
            baseline = "0"
        if name in {"cb", "callback"} and row["name"] == "setCallback":
            baseline = "sweep_callback"
        if typ == "object":
            baseline = {
                "font": "M5.Widgets.FONTS.DejaVu18" if row["module"] == "M5.Widgets"
                else "M5.Lcd.FONTS.DejaVu18",
                "buf": "bytearray(4096)", "buffer": "bytearray(4096)", "raw": "bytes(4096)",
                "uri": "'file://flash/sweep.wav'", "path": "'/flash/sweep.wav'",
                "text": "'sweep'", "text_sz": "1.0", "points": "[(1, 1)]",
            }.get(name, baseline)
        if row["class"] == "RTC" and typ.startswith("tuple"):
            baseline = ("(2026, 12, 4, 12, 0, 0, 0, 0)" if row["name"] == "init"
                        else "(2026, 12, 4, 4, 12, 0, 0, 0)")
        options = [(baseline, False)]
        if typ == "bool":
            options.extend((v, False) for v in ("True", "False"))
        for member in (enum or "").split("|"):
            member = member.strip()
            value = literal(member)
            if not value and member.isidentifier() and row["class"] in {"Display", "Lcd", "UserDisplay"} and name == "color":
                value = "M5.Lcd.COLOR." + member
            if member.isidentifier() and name == "font" and row["module"] in {"M5", "M5.Widgets"}:
                owner = "M5.Widgets" if row["module"] == "M5.Widgets" else "M5.Lcd"
                value = owner + ".FONTS." + member
            bounds = re.fullmatch(r"(-?\d+)\.\.(-?\d+)", member)
            if bounds:
                options.extend((bound, False) for bound in bounds.groups())
            if value:
                options.append((value, False))
        for sample in split_values(examples.get(name, "")):
            value = literal(sample.split(" ->", 1)[0].split(" (", 1)[0])
            if value and "->" not in sample:
                if name == "font" and typ == "object":
                    continue
                if typ.startswith("tuple") and row["class"] == "RTC":
                    continue
                options.append((value, False))
        result.append((name, baseline, list(dict.fromkeys(options)), default is not None,
                       substituted))
    return result


def inventory(path):
    with path.open() as source:
        rows = csv.DictReader(line for line in source if line.strip() and not line.startswith("#"))
        return list({(r["module"], r["class"], r["name"], r["kind"]): r for r in rows
                     if r["kind"] != "constant"}.values())


BASE_NOTE = re.compile(r"bases:\s*([\w., ]+)")


def inherited_constructor(rows, module, cls):
    """Find the constructor a class without an explicit __init__ inherits."""
    constructors = {(r["module"], r["class"]): r for r in rows
                    if r["class"] and r["kind"] == "constructor"}
    class_rows = {}
    for row in rows:
        if not row["class"]:
            continue
        key = (row["module"], row["class"])
        if row["kind"] == "class" or key not in class_rows:
            class_rows[key] = row
    seen = set()
    while cls and (module, cls) not in seen:
        seen.add((module, cls))
        constructor = constructors.get((module, cls))
        if constructor is not None:
            return constructor
        row = class_rows.get((module, cls))
        if row is None:
            return None
        match = BASE_NOTE.search(row.get("notes") or "")
        if not match:
            return None
        parent = match.group(1).split(",")[0].strip().split(".")[-1]
        if not parent:
            return None
        cls = parent
    return None


def generate(rows, matrix, full_shared, source_root=None, fixtures=None):
    constructors = {(r["module"], r["class"]): r for r in rows
                    if r["kind"] == "constructor"}
    new_constructors = {(r["module"], r["class"]): r for r in rows
                        if r["class"] and r["kind"] == "method"
                        and r["name"] == "__new__"}
    groups = defaultdict(list)
    skipped = {}
    for row in rows:
        module, cls, name, kind = (row[k] for k in ("module", "class", "name", "kind"))
        key = ".".join(filter(None, (module, cls, name)))
        shared = module in SHARED or (module in {"M5", "M5GFX"} and cls in {
            "Lcd", "Display", "UserDisplay", "Canvas", "Widgets", "Sprite"})
        network_module = module.split(".")[0] in NETWORK_MODULES
        if cls == "UserDisplay":
            skipped[key] = "requires a wired external SPI panel and board-specific pin fixture"
            continue
        if name == "__del__":
            skipped[key] = "requires isolated object lifecycle"
            continue
        if name in ISOLATED_OPERATIONS and (network_module or name not in {"get", "put", "delete", "close"}
                                            or (module == "M5" and cls in {"Lcd", "Display"})):
            skipped[key] = "requires isolated lifecycle or external fixture"
            continue
        if name in {"map", "write", "writeblocks", "erase_key"} and module in {"esp32", "machine", "os"}:
            skipped[key] = "requires a disposable storage fixture"
            continue
        section = ".".join(filter(None, (module, cls)))
        params = parameters(row, matrix.get(section + "." + name, {}), fixtures)
        keywords = keyword_parameters(row, source_root)
        button = module == "M5" and cls.startswith("Btn") and name == "setCallback"
        if button:
            params = [
                ("type", "0", [(str(i), False) for i in range(6)], False, False),
                ("cb", "sweep_callback", [("sweep_callback", False)], False, False),
            ]
        constructor = constructors.get((module, cls))
        if constructor is None:
            constructor = new_constructors.get((module, cls))
        if constructor is None and cls and kind not in {"constructor"}:
            constructor = inherited_constructor(rows, module, cls)
        ctor_args = None
        ctor_names = []
        ctor_types = []
        if constructor and kind not in {"constructor", "class"}:
            # Pass every constructor parameter with a valid baseline.  Driver
            # constructors validate their pins and buses even for defaults of
            # None or -1, so required-only arguments stop the callable early.
            ctor_params = parameters(constructor, matrix.get(section + "." + cls, {}), fixtures)
            ctor_names = [p[0] for p in ctor_params]
            ctor_types = [p[1] for p in ctor_params]
            if any(p[4] for p in ctor_params):
                # A bus, pin or untyped argument needs its substituted value,
                # which requires passing the optional parameters before it.
                ctor_args = [p[1] for p in ctor_params]
            else:
                ctor_args = [p[1] for p in ctor_params if not p[3]]
        if kind == "class" and constructor is not None:
            class_params = parameters(
                constructor, matrix.get(section + "." + cls, {}), fixtures)
            ctor_names = [p[0] for p in class_params]
            ctor_types = [p[1] for p in class_params]
        variants = []
        if kind in {"class", "property"}:
            variants.append(("get", [], False))
            if kind == "property":
                variants.append(("set", [], False))
        elif not params:
            variants.append(("discover" if not row["params"].strip() else "pos", [], False))
        else:
            baseline = [p[1] for p in params]
            required = [p[1] for p in params if not p[3]]
            variants.append(("pos", required, False))
            if button:
                variants.extend([
                    ("pos", ["255", "sweep_callback"], "return None"),
                    ("pos", ["0", "'not callable'"], "return None"),
                ])
            # Diagonal coverage: one variant per option index, setting every
            # parameter to its i-th documented value.  Every enum/constant,
            # example, boundary and default appears at least once without
            # running the full per-parameter cross-product.
            widest = max(len(options) for _, _, options, _, _ in params)
            for index in range(widest):
                argv = list(baseline)
                invalid = False
                changed = False
                for position, (_, _, options, _, _) in enumerate(params):
                    if index < len(options):
                        value, is_invalid = options[index]
                        argv[position] = value
                        invalid = invalid or is_invalid
                        changed = True
                if changed:
                    variants.append(("pos", argv, invalid))
                    if all(name in keywords for name, *_ in params):
                        variants.append(("kw", argv, invalid))
        unique = set()
        # Inventory includes drivers for every accessory supported by the
        # firmware. The bare board has no wired bus peer for these drivers.
        accessory = module.split(".")[0] in ACCESSORY
        one = accessory or (shared and not full_shared)
        for action, args, invalid in variants:
            marker = (action, tuple(args), invalid)
            if marker in unique:
                continue
            unique.add(marker)
            case = {
                "key": key, "module": module, "class": cls,
                "name": name, "kind": kind, "action": action, "args": args,
                "names": [p[0] for p in params], "invalid": invalid,
                "hardware": accessory,
                "documented": False, "ctor": ctor_args,
                "ctor_names": ctor_names, "ctor_types": ctor_types,
                "param_types": [p[1] for p in params],
                "source": row.get("source", ""),
            }
            case["id"] = hashlib.sha256(json.dumps(case, sort_keys=True).encode()).hexdigest()[:20]
            groups[module].append(case)
            if one:
                break
    if source_root and full_shared:
        display = source_root / "docs/source/hardware/display.rst"
        if display.is_file():
            text = source_text(display)
            for expression in ("M5.Lcd.width()", "M5.Lcd.height()",
                               "M5.Lcd.setRotation(2)", "M5.Lcd.fillScreen(0xFF0000)"):
                if not any(
                        line.strip() == expression for line in text.splitlines()):
                    continue
                case = dict(key="docs:" + expression, module="M5", **{"class": ""},
                            name="", kind="example", action="example", args=[expression],
                            names=[], invalid=False, hardware=False, documented=True, ctor=None)
                case["id"] = hashlib.sha256(json.dumps(case, sort_keys=True).encode()).hexdigest()[:20]
                groups["doc-examples"].append(case)
    return groups, skipped


RESOLVE = """\
def resolve(path):
    parts = path.split(".")
    root = parts[0]
    if root == "lv":
        # UIFlow sources import `lvgl as lv`; the guest module is `lvgl`.
        parts[0] = "lvgl"
    obj = __import__(parts[0])
    for index, part in enumerate(parts[1:], 1):
        try:
            obj = getattr(obj, part)
        except AttributeError:
            __import__(".".join(parts[:index + 1]))
            obj = getattr(obj, part)
    return obj
"""


GUEST = """\
import sys
try:
    import json
except ImportError:
    import ujson as json
instances = {}
def sweep_callback(*args):
    print("SWEEP_CALLBACK")

env = {"sweep_callback": sweep_callback}
try:
    FIXTURES_CFG = FIXTURES
except NameError:
    FIXTURES_CFG = {}
_fixture_cache = {}
_fixture_error = {}
def _make_i2c():
    import machine
    cfg = FIXTURES_CFG["i2c"]
    scl = machine.Pin(cfg["scl"])
    sda = machine.Pin(cfg["sda"])
    for bus in (cfg.get("id", 0), 1):
        try:
            return machine.I2C(bus, scl=scl, sda=sda, freq=100000)
        except Exception:
            pass
    return machine.SoftI2C(scl=scl, sda=sda, freq=100000)
def _make_uart():
    import machine
    cfg = FIXTURES_CFG["uart"]
    for bus in (cfg.get("id", 2), 1):
        try:
            return machine.UART(bus, baudrate=115200, tx=machine.Pin(cfg["tx"]),
                                rx=machine.Pin(cfg["rx"]), rxbuf=2048)
        except Exception:
            pass
    raise OSError("no UART controller accepted the port pins")
def _make_spi():
    import machine
    cfg = FIXTURES_CFG["spi"]
    return machine.SPI(cfg.get("id", 1), baudrate=1000000, sck=machine.Pin(cfg["sck"]),
                       mosi=machine.Pin(cfg["mosi"]), miso=machine.Pin(cfg["miso"]))
def _make_chain():
    chain = __import__("chain")
    cfg = FIXTURES_CFG["uart"]
    return chain.ChainBus(cfg.get("id", 2), cfg["tx"], cfg["rx"])
def _make_can():
    import machine
    return machine.CAN()
def _make_pin():
    import machine
    return machine.Pin(FIXTURES_CFG["gpio"][0], machine.Pin.OUT)
FIXTURE_NAMES = ("sweep_i2c", "sweep_uart", "sweep_spi", "sweep_chain",
                 "sweep_can", "sweep_pin")
def fixture(name):
    if name in _fixture_cache:
        if _fixture_cache[name] is None:
            raise OSError(_fixture_error.get(name, "fixture unavailable"))
        return _fixture_cache[name]
    makers = {"sweep_i2c": _make_i2c, "sweep_uart": _make_uart,
              "sweep_spi": _make_spi, "sweep_chain": _make_chain,
              "sweep_can": _make_can, "sweep_pin": _make_pin}
    try:
        value = makers[name]()
    except Exception as error:
        _fixture_cache[name] = None
        _fixture_error[name] = name + ": " + repr(error)[:100]
        raise OSError(_fixture_error[name])
    _fixture_cache[name] = value
    return value
def emit(prefix, value):
    print("\\n" + prefix + json.dumps(value))
""" + RESOLVE + """\
def evaluate(text):
    if text in FIXTURE_NAMES:
        return fixture(text)
    try:
        return eval(text, env)
    except NameError:
        env[text.split(".")[0]] = resolve(text.split(".")[0])
        return eval(text, env)
def get_owner(case, module):
    cls = case["class"]
    if not cls:
        return module
    key = (case["module"], cls)
    if key == ("M5", "Canvas"):
        if case["name"] == "delete":
            # delete() frees the sprite and leaves the object with a null
            # LGFX pointer, as on hardware.  Give it a disposable canvas so
            # later Canvas cases keep a live receiver.
            return module.Lcd.newCanvas(16, 16)
        if key not in instances:
            instances[key] = (True, module.Lcd.newCanvas(16, 16))
        return instances[key][1]
    if cls == "Display" and case["module"] == "M5":
        return module.Lcd
    owner = getattr(module, cls)
    if isinstance(owner, type) and case["ctor"] is None:
        raise RuntimeError("No receiver fixture for " + cls)
    if not isinstance(owner, type):
        return owner
    if key not in instances:
        try:
            instances[key] = (True, owner(*[evaluate(v) for v in case["ctor"]]))
        except Exception as error:
            instances[key] = (False, error)
    ok, result = instances[key]
    if not ok:
        raise result
    return result
def discover(fn):
    try:
        import inspect
        signature = inspect.signature(fn)
        required = [p for p in signature.parameters.values()
                    if p.default is p.empty and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
        if not required:
            return fn()
        return fn(*[None for p in required])
    except ImportError:
        pass
    code = getattr(fn, "__code__", None)
    if code is not None:
        count = code.co_argcount - len(getattr(fn, "__defaults__", ()) or ())
        if getattr(fn, "__self__", None) is not None:
            count -= 1
        return fn(*([None] * max(0, count)))
    # MicroPython builtins usually expose neither inspect nor __code__.
    # Call the builtin and recover its minimum arity when the VM reports it.
    try:
        return fn()
    except TypeError as error:
        message = str(error)
        prefix = "function takes "
        if prefix not in message or " positional arguments but " not in message:
            raise
        expected, rest = message.split(prefix, 1)[1].split(" positional arguments but ", 1)
        supplied = rest.split(" ", 1)[0]
        if not expected.isdigit() or not supplied.isdigit():
            raise
        missing = int(expected) - int(supplied)
        if not 0 < missing <= 8:
            raise
        return fn(*([None] * missing))
FIELDS = ("id", "module", "class", "name", "kind", "action", "args", "names", "ctor")
_roots = set()
for _raw in CASES:
    _case = _raw if isinstance(_raw, dict) else dict(zip(FIELDS, _raw))
    _roots.add(_case["module"].split(".")[0])
_display_roots = {"m5ui", "M5.Widgets", "widgets", "label_plus", "image_plus"}
if _roots & ({"M5", "M5GFX", "hardware", "m5ui", "widgets"} | _display_roots):
    try:
        resolve("M5").begin()
    except Exception as _error:
        print("SWEEP_INIT " + repr(_error)[:120])
    if _roots & _display_roots:
        try:
            resolve("m5ui").init()
        except Exception as _error:
            print("SWEEP_INIT_M5UI " + repr(_error)[:120])
for raw in CASES:
    case = raw if isinstance(raw, dict) else dict(zip(FIELDS, raw))
    key = case["id"]
    stage = "resolve"
    emit("SWEEP_START ", key)
    try:
        module = resolve(case["module"])
        if case["kind"] == "probe":
            # Same attribute path the real case uses, so a plan can drop
            # callables this image does not expose before creating them.
            owner = module
            if case["class"]:
                owner = getattr(owner, case["class"])
            if case["name"]:
                owner = getattr(owner, case["name"])
            emit("SWEEP_RESULT ", [key, "probe", "", "present"])
            continue
        if case["action"] == "example":
            env["M5"] = module
            emit("SWEEP_INVOKE ", key)
            stage = "invoke"
            exec(case["args"][0], env)
            emit("SWEEP_RESULT ", [key, stage, "", "completed"])
            continue
        if case["kind"] in ("constructor", "class"):
            owner = module
            obj = getattr(module, case["class"] or case["name"])
        else:
            owner = get_owner(case, module)
            obj = getattr(owner, case["name"])
        values = [evaluate(value) for value in case["args"]]
        emit("SWEEP_INVOKE ", key)
        stage = "invoke"
        action = case["action"]
        if action == "get":
            value = obj
        elif action == "set":
            setattr(owner, case["name"], obj)
            value = getattr(owner, case["name"])
        elif action == "kw":
            value = obj(**dict(zip(case["names"], values)))
        elif action == "discover":
            value = discover(obj)
        else:
            value = obj(*values)
        emit("SWEEP_RESULT ", [key, stage, "", repr(value)[:120]])
    except Exception as error:
        emit("SWEEP_RESULT ", [key, stage, type(error).__name__, str(error)[:150]])
print("MATRIX_PASS")
"""


PERIPHERAL_MESSAGES = ("not connect", "not found", "maybe not", "no device",
                       "unit maybe", "grove", "check the unit", "no sensor")


def classify(case, stage, error, detail):
    peripheral = ("REVIEW unit model mismatch" if case.get("unit_id")
                  else "needs peripheral model")
    if stage == "resolve":
        if detail.startswith("No receiver fixture for "):
            return "needs receiver fixture"
        if "invalid pin" in detail:
            return "invalid pin fixture"
        if "sweep fixture" in detail:
            return "needs bus fixture"
        accessory = case["module"].split(".")[0] in ACCESSORY
        if error == "AttributeError" and (
                "'module' object has no attribute" in detail
                or re.fullmatch(r"\w+", detail.strip())):
            # The package table has no such name (for example Roller485 on a
            # build that dropped it), so there is nothing to construct.
            return "not in this image"
        if error in {"UnitError", "ModuleError"} or any(
                text in detail.lower() for text in PERIPHERAL_MESSAGES):
            return peripheral
        if "NoneType" in detail:
            # A receiver or argument that stayed None: an accessory driver
            # needs its peer, a plain driver needs its bus fixture.
            return peripheral if accessory else "needs bus fixture"
        if accessory and error in {"AttributeError", "TypeError", "IndexError",
                                   "OSError", "Exception", "RuntimeError"}:
            return peripheral
        if error in {"AttributeError", "ImportError"}:
            return "not in this image"
        if case["hardware"] and (error in {"OSError", "RuntimeError"} or "ESP_ERR" in detail):
            return "needs external stimulus"
        return "HARNESS"
    if stage == "timeout":
        return "REVIEW isolated timeout"
    if case["invalid"] == "return None":
        return "PASS expected return" if not error and detail == "None" else "FIRMWARE candidate"
    if not error:
        return "OK"
    if case["hardware"] and case["kind"] == "constructor" and (error == "OSError" or "ESP_ERR" in detail):
        return "needs external stimulus"
    if case["action"] == "discover" and error == "TypeError":
        return "HARNESS arity unresolved"
    if case["hardware"] and (error == "OSError" or "ESP_ERR" in detail):
        return "needs external stimulus"
    if case["documented"] and error in {"TypeError", "ValueError"}:
        return "DOC/FIRMWARE candidate"
    return "HARNESS unresolved"


class Service:
    def __init__(self, url, token, allow_agent_service=False):
        origin = urlsplit(url)
        # 19743 is the shared agent service; keep it opt-in so a run cannot
        # silently consume the sessions other agents are using.
        reserved = {None, 8787, 8830, 18787, 18853, 8892, 56865}
        if not allow_agent_service:
            reserved.add(19743)
        if (origin.scheme != "http" or origin.hostname != "127.0.0.1"
                or origin.port in reserved
                or origin.path or origin.query or origin.fragment or origin.username):
            raise ValueError("Use an isolated loopback Device Service")
        self.url = url + "/api/v1"
        self.headers = {"Authorization": "Bearer " + token}

    def call(self, path, body=None, *, method=None, artifact=None, binary=False, timeout=40):
        headers = dict(self.headers)
        if artifact:
            headers.update({"Content-Type": "application/octet-stream", "X-Artifact-Name": artifact})
        elif body is not None:
            body = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        request = Request(self.url + path, body, headers, method=method)
        with urlopen(request, timeout=timeout) as response:
            data = response.read()
        return data if binary else json.loads(data)


def dump(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def http_error_body(error, limit=4000):
    """Read a bounded error body once, for attribution and retry decisions."""
    try:
        return error.read().decode(errors="replace")[:limit]
    except Exception:
        return ""


def error_code(detail):
    try:
        return (json.loads(detail).get("error") or {}).get("code")
    except (ValueError, AttributeError):
        return None


def session(service, args, firmware, out, units=None):
    payload = dict(device_id=args.device, runtime=args.runtime, ttl_seconds=1800,
                   owner="uiflow2-interface-sweep", idempotency_key=uuid4().hex,
                   program_mode="uiflow-live", base_firmware_id=firmware["firmware_id"],
                   expected_base_sha256=firmware["sha256"])
    if units:
        payload["units"] = units
    if args.runtime_variant:
        payload["runtime_variant"] = args.runtime_variant
    deadline = time.monotonic() + 300
    conflicts = 0
    while True:
        active = service.call("/sessions")["sessions"]
        if os.getloadavg()[0] > 10 and any(
                item["state"] in {"starting", "running"} for item in active
        ):
            time.sleep(10)
            continue
        try:
            receipt = service.call("/sessions", payload)
            break
        except HTTPError as error:
            if error.code == 429:
                if time.monotonic() > deadline:
                    raise
                time.sleep(30)
                continue
            detail = http_error_body(error)
            code = error_code(detail)
            if error.code not in {404, 409} or conflicts >= 4 or time.monotonic() > deadline:
                print("SESSION_ERROR", error.code, code, detail, flush=True)
                raise
            conflicts += 1
            print("SESSION_RECOVER", error.code, code, detail, flush=True)
            if code in BASE_CACHE_ERRORS:
                # The cache may have evicted the uploaded base while no live
                # session referenced it. The API reports a missing record as
                # 404 unknown_firmware; older paths can report a 409 base error.
                try:
                    firmware = upload_firmware(service, args, args.out)
                except Exception as refresh:
                    print("SESSION_BASE_REFRESH_FAILED", repr(refresh), flush=True)
                payload.update(base_firmware_id=firmware["firmware_id"],
                               expected_base_sha256=firmware["sha256"])
            time.sleep(5)
    out.mkdir()
    dump(out / "session.json", receipt)
    return "/sessions/" + receipt["session_id"]


def ready(service, path):
    for _ in range(180):
        state = service.call(path)
        caps = state.get("program_capabilities") or {}
        if state["state"] == "running" and caps.get("reason") != "bootstrap-probe-pending":
            return state
        if state["state"] in {"failed", "expired", "stopped"}:
            break
        time.sleep(0.5)
    raise RuntimeError("Guest program bootstrap unavailable")


def case_payload(cases):
    """Serialize cases compactly; the guest names the tuple fields."""
    fields = ("id", "module", "class", "name", "kind", "action", "args", "names", "ctor")
    return [ [case[name] for name in fields] for case in cases ]


def fixture_hash(fixtures):
    return hashlib.sha256(json.dumps(fixtures, sort_keys=True).encode()).hexdigest()


def probe_hash():
    return hashlib.sha256((RESOLVE + IMAGE_GUEST).encode()).hexdigest()


def sweep_identity(args, fixtures, artifact_sha):
    """Identity that a resume checkpoint is bound to."""
    return {
        "base_sha256": artifact_sha,
        "device": args.device,
        "runtime": args.runtime,
        "runtime_variant": args.runtime_variant,
        "source_root": str(args.source_root.resolve()) if args.source_root else None,
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "fixtures_sha256": fixture_hash(fixtures),
        "probe_sha256": probe_hash(),
    }


def resume_checkpoint(output, identity, checkpoint):
    """Drop a checkpoint written by a different runner, fixture set or probe."""
    manifest = output / "input.json"
    previous = json.loads(manifest.read_text()) if manifest.exists() else None
    if checkpoint and previous != identity:
        archive = output / ("checkpoint-replaced-" + uuid4().hex[:8] + ".json")
        active = output / "checkpoint.json"
        if active.exists():
            # Move the live file out of the way before the new manifest exists,
            # so a crash cannot leave it accepted under the new identity.
            os.replace(active, archive)
        else:
            archive.write_text(json.dumps(checkpoint) + "\n")
        print("RESUME_RESET", archive.name, flush=True)
        checkpoint = {}
    dump(manifest, identity)
    return checkpoint


def upload_firmware(service, args, output):
    base = args.firmware.read_bytes()
    sha = hashlib.sha256(base).hexdigest()
    upload = service.call("/artifacts", base, artifact=args.firmware.name, timeout=120)
    if upload["sha256"] != sha:
        raise RuntimeError("Firmware upload hash mismatch")
    firmware = service.call("/firmware/import", dict(device_id=args.device,
                                                     artifact_id=upload["artifact_id"]))
    dump(output / "firmware.json", firmware)
    if firmware.get("device_id") != args.device:
        raise RuntimeError("Imported firmware belongs to a different device")
    try:
        service.call(f"/firmware/{firmware['firmware_id']}/pin",
                     {"ttl_seconds": 7 * 86400}, method="POST")
    except HTTPError as error:
        # Older services lack the pin endpoint; the sweep still re-imports on
        # an explicit base error.
        if error.code not in {404, 405}:
            raise
    return firmware


IMAGE_GUEST = """\
import sys
try:
    import json
except ImportError:
    import ujson as json
def emit(value):
    print("\\nIMAGE " + json.dumps(value))
""" + RESOLVE + """\
_names = {}
for path in MODULES:
    try:
        module = resolve(path)
    except AttributeError as error:
        emit({"module": path, "absent": True, "error": repr(error)[:100]})
        continue
    except ImportError as error:
        emit({"module": path, "absent": True, "error": repr(error)[:100]})
        continue
    except Exception as error:
        # A module that fails to initialise is unknown, never absent.
        emit({"module": path, "error": repr(error)[:100]})
        continue
    names = []
    try:
        names.extend(dir(module))
    except Exception:
        pass
    try:
        # UIFlow packages resolve drivers lazily through this table, so their
        # classes are absent from dir() until first use.
        names.extend(list(getattr(module, "_attrs", {}).keys()))
    except Exception:
        pass
    _names[path] = names
    emit({"module": path, "ok": True, "names": names})
for item in PATHS:
    module_path, suffix = item
    names = _names.get(module_path)
    if names is None:
        continue
    full = module_path + "." + suffix
    if suffix.split(".")[0] in names:
        emit({"path": full, "present": True})
        continue
    try:
        resolve(full)
    except AttributeError as error:
        emit({"path": full, "absent": True, "error": repr(error)[:100]})
    except ImportError as error:
        emit({"path": full, "absent": True, "error": repr(error)[:100]})
    except Exception as error:
        # A name whose import raises is unknown: keep its plan rows.
        emit({"path": full, "present": True, "error": repr(error)[:100]})
    else:
        emit({"path": full, "present": True})
print("IMAGEPASS")
"""


def image_modules(cases):
    return sorted({case["module"] for case in cases})


def probe_plan(cases):
    """Group the module surface and paths the probe must resolve."""
    scope = {}
    for case in cases:
        module = case["module"]
        if case["kind"] in {"constructor", "class"}:
            suffix = case["class"] or case["name"]
        elif case["class"]:
            suffix = case["class"]
        else:
            suffix = case["name"]
        if not suffix:
            continue
        suffixes = scope.setdefault(module, [])
        if suffix not in suffixes:
            suffixes.append(suffix)
    return {module: sorted(suffixes) for module, suffixes in scope.items()}


def case_probe_path(case):
    """The attribute path the sweep resolves before it can build a receiver."""
    if case["kind"] in {"constructor", "class"}:
        suffix = case["class"] or case["name"]
    elif case["class"]:
        # The sweep resolves method names on the receiver instance; the class
        # is the safe boundary the probe can prove without constructing it.
        suffix = case["class"]
    else:
        suffix = case["name"]
    return case["module"] + ("." + suffix if suffix else "")


def synthesized_receiver(case):
    """True when the guest builds this receiver without an image attribute."""
    return (case["module"], case["class"]) in SYNTHESIZED_RECEIVERS


def filter_plan(cases, image, keep_modules=()):
    """Drop planned cases for paths the image does not expose.

    Modules excluded from execution stay in the plan whatever the cached image
    says, because the probe never verified them.  A receiver the sweep builds
    itself (M5.Canvas) is present even when the image has no such attribute: the
    probe cannot see M5.Lcd.newCanvas through `getattr(M5, "Canvas")`.
    """
    absent_modules = set(image.get("absent_modules", []))
    absent_paths = set(image.get("absent_paths", []))
    keep = set(keep_modules or ())
    kept, dropped = [], {}
    for case in cases:
        if case["module"] in keep:
            kept.append(case)
        elif (case["module"] in absent_modules
              or case_probe_path(case) in absent_paths) and not synthesized_receiver(case):
            dropped[case["key"]] = "not in this image"
        else:
            kept.append(case)
    return kept, dropped


def unit_skips(dropped):
    counts = Counter()
    for key in dropped:
        counts[key.split(".")[0]] += 1
    return dict(sorted(counts.items(), key=lambda item: -item[1]))


def _unit_key(value):
    return re.sub(r"[^a-z0-9]", "", (value or "").lower())


def _unit_model_index(units):
    """Map exact catalog ids and UIFlow driver files to unit ids."""
    identities = {}
    files = defaultdict(set)
    for unit in units:
        identities.setdefault(_unit_key(unit["id"]), unit["id"])
        for evidence in unit.get("evidence", []):
            if evidence.get("kind") != "official-driver":
                continue
            match = re.search(
                r"/m5stack/libs/(?:unit|driver|hat|base|module)/(.+?)\.py$",
                evidence.get("url", ""))
            if match:
                files[_unit_key(Path(match.group(1)).name)].add(unit["id"])
    return identities, files


def _unit_addresses(unit_id, unit, profile):
    """Addresses the native model answers on (upper bound for collisions)."""
    if unit_id == "8servos2-i2c":
        return {0x25}
    if unit_id in {"pahub-v20", "pahub-v21"}:
        return {profile.get("default_address_7bit", 0x70)}
    if unit_id in {"glass2", "mini-oled", "oled"}:
        return {0x3c}
    if unit_id == "lcd":
        return {0x3e}
    return set(unit["interface"].get("address_7bit") or [])


def _unit_default_address(unit_id, unit, profile):
    if unit_id == "8servos2-i2c":
        return 0x25
    if unit_id in {"pahub-v20", "pahub-v21"}:
        return profile.get("default_address_7bit", 0x70)
    if unit_id in {"glass2", "mini-oled", "oled"}:
        return 0x3c
    if unit_id == "lcd":
        return 0x3e
    if profile.get("default_address_7bit") is not None:
        return profile["default_address_7bit"]
    addresses = unit["interface"].get("address_7bit") or []
    return addresses[0] if addresses else None


def _driver_transport(case):
    """Name the peer a Unit driver actually uses, from its class and signature."""
    label = (case.get("class") or "").lower()
    if "modbus" in label:
        return "Modbus"
    if "espnow" in label or "esp-now" in label:
        return "ESP-NOW"
    if "uart" in label:
        return "UART"
    if "roller485" in label or "485" in label:
        return "RS485"
    if "rollercan" in label or label == "canunit":
        return "CAN"
    if "i2c" in label or "iic" in label:
        return "I2C"
    names = (case.get("ctor_names") or []) + ([] if case.get("ctor_names")
                                               else (case.get("names") or []))
    types = (case.get("ctor_types") or []) + ([] if case.get("ctor_types")
                                               else (case.get("param_types") or []))
    joined = " ".join([*(names or []), *(types or [])]).lower()
    if any(name in {"i2c", "iic", "i2c_bus", "iic_bus"} for name in names) \
            or "i2c" in joined or "pahub" in joined:
        return "I2C"
    if any(name in {"uart", "tx", "rx"} for name in names) or "uart" in joined:
        return "UART"
    if any(name in {"can", "twai"} for name in names) or "can" in joined:
        return "CAN"
    if "port" in names or not names:
        return "GPIO/ADC"
    return "non-I2C"


def _unit_class_ids(case, index, units, profiles, device):
    """Return (attachable I2C unit id, every catalog candidate, transport)."""
    cls = case["class"]
    source = case.get("source", "")
    identities, files = index
    if cls in UNIT_DRIVER_ALIASES:
        candidates = {UNIT_DRIVER_ALIASES[cls]}
    else:
        stem = Path(source).stem if source else ""
        class_key = _unit_key(re.sub(r"(Unit|Driver|Packet|Base|Helper)$", "", cls))
        stem_key = _unit_key(stem)
        if class_key in identities:
            candidates = {identities[class_key]}
        elif stem_key in identities:
            candidates = {identities[stem_key]}
        elif class_key in files:
            candidates = set(files[class_key])
        elif stem_key in files:
            candidates = set(files[stem_key])
        else:
            candidates = set(files.get(class_key, set())) | set(files.get(stem_key, set()))
    transport = _driver_transport(case)
    if transport != "I2C":
        return None, sorted(candidates), transport
    attachable = []
    for unit_id in sorted(candidates):
        unit = units.get(unit_id)
        if unit is None or unit["interface"].get("bus") != "i2c":
            continue
        if device in ((profiles.get(unit_id) or {}).get("esp32sim_hosts") or []):
            attachable.append(unit_id)
    return (attachable[0] if attachable else None), sorted(candidates), transport


def _rewrite_unit_args(expressions, names, address):
    """Point a Unit constructor at the session bus and the modeled address."""
    rewritten = list(expressions or [])
    for position, name in enumerate(names or []):
        if position >= len(rewritten):
            break
        if name in {"i2c", "iic", "i2c_bus", "iic_bus", "bus"}:
            rewritten[position] = "sweep_i2c"
        elif name in {"address", "addr", "i2c_address", "address_7bit"} and address is not None:
            rewritten[position] = str(address)
        elif name == "type" and rewritten[position] == "None":
            rewritten[position] = "1"
    return rewritten


def _board_onboard_addresses(device):
    """Board I2C peers that share the Port A controller (authoritative map)."""
    try:
        import sys
        tools = str(ROOT / "platform/tools")
        if tools not in sys.path:
            sys.path.insert(0, tools)
        from unit_runtime import NATIVE_PORT_A_BOARD_ADDRESSES
        return set(NATIVE_PORT_A_BOARD_ADDRESSES.get(device, ()))
    except Exception:
        return set()


def unit_plan(cases, device, fixtures, units_file=UNIT_CATALOG,
              profiles_file=UNIT_PROFILES):
    """Attach matching native I2C Unit models and route their driver cases.

    The return value records the exact session Unit sets so a result can be
    replayed.  A Unit driver without an admitted model keeps a reason instead
    of being counted as a firmware failure.
    """
    result = {"device": device, "sessions": [], "unit_by_class": {},
              "blocked": {}, "attached": []}
    try:
        units = {unit["id"]: unit for unit in json.loads(units_file.read_text())["units"]}
        profiles = json.loads(profiles_file.read_text())["units"]
    except (OSError, ValueError, KeyError):
        return result
    index = _unit_model_index(units.values())
    mapped = {}
    onboard = _board_onboard_addresses(device)
    for case in cases:
        if case["module"] != "unit" or not case["class"]:
            continue
        if case["class"] in UNIT_HELPER_CLASSES or re.search(
                r"(Base|Packet|Helper)$", case["class"]):
            continue
        unit_id, candidates, transport = _unit_class_ids(
            case, index, units, profiles, device)
        if unit_id is None:
            if candidates:
                buses = sorted({units[x]["interface"].get("bus") for x in candidates
                                if x in units})
                if transport != "I2C":
                    reason = f"needs peripheral model: {transport} peer"
                else:
                    reason = ("needs peripheral model: Unit " + "/".join(buses) +
                              " peer, not an I2C Port A model")
                if transport == "I2C" and any(
                        device not in ((profiles.get(x) or {}).get("esp32sim_hosts") or [])
                        for x in candidates):
                    reason = "needs peripheral model: Unit is not modeled on this board's Port A"
            else:
                reason = "needs peripheral model: no catalog model"
            case["skip_reason"] = reason
            result["blocked"].setdefault(case["class"], {"reason": reason, "cases": 0})
            result["blocked"][case["class"]]["cases"] += 1
            continue
        addresses = _unit_addresses(
            unit_id, units[unit_id], profiles.get(unit_id) or {})
        if addresses & onboard:
            reason = "needs peripheral model: Unit conflicts with an on-board I2C address"
            case["skip_reason"] = reason
            result["blocked"].setdefault(case["class"], {"reason": reason, "cases": 0})
            result["blocked"][case["class"]]["cases"] += 1
            continue
        mapped.setdefault(case["class"], unit_id)
        result["unit_by_class"][case["class"]] = unit_id
        case["unit_id"] = unit_id
    # Build collision-free sessions; one native attachment per model is enough
    # for every driver class that names it.
    sessions = []
    for unit_id in sorted(set(mapped.values()),
                          key=lambda value: (min(_unit_addresses(
                              value, units[value], profiles.get(value) or {}) or {999}),
                              value)):
        addresses = _unit_addresses(unit_id, units[unit_id], profiles.get(unit_id) or {})
        if unit_id in EXCLUSIVE_UNIT_SESSIONS:
            sessions.append([unit_id])
            continue
        for session in sessions:
            if len(session) >= 16:
                continue
            if any(other in EXCLUSIVE_UNIT_SESSIONS for other in session):
                continue
            if all(not (addresses & _unit_addresses(
                    other, units[other], profiles.get(other) or {}))
                   for other in session):
                session.append(unit_id)
                break
        else:
            sessions.append([unit_id])

    for index_, session in enumerate(sessions):
        rows = []
        for unit_id in session:
            instance = "u-" + re.sub(r"[^a-z0-9_-]", "-", unit_id.lower())
            rows.append({"id": instance, "unit_id": unit_id, "port_id": "port-a"})
        result["sessions"].append({
            "index": index_, "units": session, "attachments": rows,
            "addresses": {unit_id: sorted(_unit_addresses(
                unit_id, units[unit_id], profiles.get(unit_id) or {}))
                for unit_id in session},
        })
    result["attached"] = sorted(set(mapped.values()))
    session_for = {unit_id: session["index"]
                   for session in result["sessions"] for unit_id in session["units"]}
    for case in cases:
        unit_id = case.get("unit_id")
        if unit_id is None:
            continue
        if unit_id not in session_for:
            case["skip_reason"] = "needs peripheral model: Unit is not modeled on this board's Port A"
            continue
        case["unit_session"] = session_for[unit_id]
        address = _unit_default_address(
            unit_id, units[unit_id], profiles.get(unit_id) or {})
        if case.get("ctor") is not None:
            case["ctor"] = _rewrite_unit_args(
                case["ctor"], case.get("ctor_names"), address)
        if case.get("args"):
            case["args"] = _rewrite_unit_args(
                case["args"], case.get("names"), address)
        case["id"] = hashlib.sha256(
            json.dumps(case, sort_keys=True).encode()).hexdigest()[:20]
    return result


def chain_responder_boards(peripherals_file=PERIPHERAL_CATALOG):
    """Boards whose native runtime carries the modeled Chain UART responder."""
    try:
        catalog = json.loads(peripherals_file.read_text())
    except (OSError, ValueError):
        return set()
    components = (catalog.get("models") or catalog.get("components")
                  or catalog.get("peripherals") or {})
    for component in components.values():
        if not isinstance(component, dict):
            continue
        if "chain-uart" in (component.get("capabilities") or []):
            return set(component.get("tested_devices") or ())
    return set()


def apply_chain_policy(cases, device, fixtures):
    """Execute chain only where a real modeled responder exists."""
    capable = device in chain_responder_boards() and bool(fixtures.get("uart"))
    allowed = 0
    for case in cases:
        if case["module"].split(".")[0] != "chain":
            continue
        if capable:
            case["chain"] = True
            allowed += 1
        else:
            case["skip_reason"] = "needs peripheral model: Chain responder"
    return allowed


def unit_plan_report(plan, cases):
    """Bounded machine-readable summary of the session Unit sets."""
    blocked = defaultdict(lambda: {"reason": "", "cases": 0})
    for case in cases:
        reason = case.get("skip_reason", "")
        if not reason:
            continue
        row = blocked[case["class"] or case["key"]]
        row["reason"] = reason
        row["cases"] += 1
    return {
        "device": plan.get("device"),
        "sessions": plan.get("sessions", []),
        "attached": plan.get("attached", []),
        "unit_by_class": plan.get("unit_by_class", {}),
        "blocked": dict(sorted(blocked.items(), key=lambda item: (
            -item[1]["cases"], item[0]))),
    }


def image_skips(dropped):
    counts = Counter()
    for key in dropped:
        counts[key.split(".")[0]] += 1
    return dict(sorted(counts.items(), key=lambda item: -item[1]))


def probe_scope(cases, modules, excluded):
    """Cases the probe may import: selected modules minus excluded ones."""
    excluded = set(excluded or ())
    return [case for case in cases
            if case["module"] not in excluded
            and (not modules or case["module"] in modules)]


def probe(service, args, cases, output, firmware, artifact_sha):
    """Resolve the planned paths on the guest with the sweep's own resolver."""
    scope = probe_plan(cases)
    pending = [[module, list(scope[module])] for module in sorted(scope)]
    names = {}
    absent_modules = []
    absent_paths = []
    present_paths = []
    errors = {}
    unknown = 0
    retries = Counter()
    segment = output / ("probe-" + uuid4().hex[:10])
    path = None

    def unresolved_paths(module, suffixes):
        prefix = module + "."
        return [suffix for suffix in suffixes
                if prefix + suffix not in present_paths
                and prefix + suffix not in absent_paths
                and prefix + suffix not in errors]

    def chunk_done(chunk):
        for module, suffixes in chunk:
            if module in names:
                if unresolved_paths(module, suffixes):
                    return False
            elif module not in absent_modules and module not in errors:
                return False
        return True

    def requeue(chunk):
        result = []
        for module, suffixes in chunk:
            if module in names:
                missing = unresolved_paths(module, suffixes)
                if missing:
                    result.append([module, missing])
            elif module not in absent_modules and module not in errors:
                result.append([module, suffixes])
        return result

    try:
        path = session(service, args, firmware, segment)
        status = ready(service, path)
        channels = [row["channel"] for row in status.get("serial_channels", [])] or ["console"]
        execution = (status.get("program") or {}).get("execution_id")
        batch = 4
        while pending:
            chunk, pending = pending[:batch], pending[batch:]
            offsets = {channel: service.call(
                path + "/serial?channel=" + channel).get("next_offset", 0) for channel in channels}
            modules = [module for module, _ in chunk]
            paths = [[module, suffix] for module, suffixes in chunk for suffix in suffixes]
            source = ("MODULES = " + repr(modules) + "\nPATHS = " + repr(paths)
                      + "\n" + IMAGE_GUEST)
            complete = False
            try:
                response = service.call(path + "/program", {
                    "expected_execution_id": execution,
                    "source": source,
                    "timeout_seconds": 30,
                }, timeout=90)
            except HTTPError as error:
                detail = error.read().decode(errors="replace")[:200]
                print("PROBE_ERROR", error.code, detail, flush=True)
            else:
                execution = (response.get("program") or {}).get("execution_id")
                deadline = time.monotonic() + 45
                while time.monotonic() < deadline:
                    for channel in channels:
                        payload = service.call(
                            path + "/serial?channel=" + channel + "&offset=" + str(offsets[channel]))
                        data = payload.get("data", "")
                        offsets[channel] = payload.get("next_offset", offsets[channel])
                        for line in data.splitlines():
                            if "IMAGE " not in line:
                                continue
                            try:
                                entry = json.loads(line.split("IMAGE ", 1)[1])
                            except ValueError:
                                continue
                            if "module" in entry:
                                if entry.get("absent"):
                                    absent_modules.append(entry["module"])
                                elif entry.get("ok"):
                                    names[entry["module"]] = entry.get("names", [])
                                else:
                                    # Import raised a non-absence exception.
                                    errors[entry["module"]] = entry.get("error", "")
                            elif "path" in entry:
                                if entry.get("absent"):
                                    absent_paths.append(entry["path"])
                                else:
                                    present_paths.append(entry["path"])
                                    if entry.get("error"):
                                        errors[entry["path"]] = entry["error"]
                    if chunk_done(chunk):
                        complete = True
                        break
                    time.sleep(0.1)
            if complete:
                batch = 4
                continue
            # A module import crashed or wedged the guest; isolate it.
            close(service, path, segment)
            segment = output / ("probe-" + uuid4().hex[:10])
            path = session(service, args, firmware, segment)
            status = ready(service, path)
            channels = [row["channel"] for row in status.get("serial_channels", [])] or ["console"]
            execution = (status.get("program") or {}).get("execution_id")
            retry = requeue(chunk)
            print("PROBE_BATCH", len(chunk), len(retry), len(pending), flush=True)
            if len(chunk) <= 1:
                unknown += len(retry)
                batch = 4
                continue
            batch = max(1, batch // 2)
            for item in retry:
                module = item[0]
                retries[module] += 1
                if retries[module] <= 3:
                    pending.append(item)
                else:
                    unknown += 1
    finally:
        if path:
            close(service, path, segment)
    image = {
        "schema": 2,
        "probe_sha256": probe_hash(),
        "device": args.device,
        "sha256": artifact_sha,
        "modules": image_modules(cases),
        "names": {module: sorted(set(values)) for module, values in names.items()},
        "absent_modules": sorted(set(absent_modules)),
        "absent_paths": sorted(set(absent_paths)),
        "probe_errors": dict(sorted(errors.items())),
        "unknown": unknown,
        "partial": bool(args.module),
    }
    dump(output / "image.json", image)
    return image


def batch_limit_after(current, configured, missing, reboot):
    """Return the batch size after a batch result.

    A completed batch ends the isolated-retry window; without this reset every
    later batch would stay single-case after one timeout.
    """
    if not missing and not reboot:
        return configured
    return current


def route_key(case):
    """Batches sharing a guest must share the same attached Unit set."""
    if case.get("unit_session") is not None:
        return (1, case["unit_session"])
    return (0, -1)


def route_units(plan, route):
    if not plan or route[0] == 0:
        return None
    try:
        return plan["sessions"][route[1]]["attachments"]
    except (KeyError, IndexError):
        return None


def gc_revisions(service):
    """Release revisions that no live session references."""
    try:
        result = service.call("/program-revisions/gc", {})
    except Exception as error:
        print("REVISION_GC_FAILED", repr(error), flush=True)
        return None
    print("REVISION_GC", json.dumps(result, sort_keys=True), flush=True)
    return result


def next_batch(pending, route, batch_limit):
    """Take one batch from pending without crossing a route/module boundary.

    A Chain case owns the guest UART and spawns a driver thread, so it must run
    alone.  Other modules keep their phase-6 boundary so one module's receiver
    state cannot leak into another module's batch.
    """
    if not pending:
        return []
    module = pending[0]["module"]
    chain = bool(pending[0].get("chain"))
    limit = 1 if chain else batch_limit
    batch = []
    for case in pending[:limit]:
        if route_key(case) != route or case["module"] != module:
            break
        if bool(case.get("chain")) != chain:
            break
        batch.append(case)
    return batch


def resume_sort_key(case, culprit):
    """Keep route/module/Chain contiguity after moving a culprit first."""
    return (route_key(case), case["id"] != culprit, case["module"],
            bool(case.get("chain")), case["id"])


def execute(service, args, cases, output, prior, firmware, fixtures, plan=None):
    pending = [case for case in cases
               if case["id"] not in prior and not case.get("skip_reason")]
    path = None
    segment = None
    status = None
    execution = None
    route = None
    runs = 0
    batch_limit = args.batch_size
    throttled = 0
    conflict_retries = 0
    revision_gcs = 0
    isolation = {}
    index = output / "evidence-index.json"
    evidence = json.loads(index.read_text()) if index.exists() else {}
    try:
        pending.sort(key=lambda case: (route_key(case), case["module"],
                                       bool(case.get("chain")), case["id"]))
        while pending:
            wanted = route_key(pending[0])
            if wanted != route or path is None:
                if path is not None:
                    closing, path = path, None
                    close(service, closing, segment)
                route = wanted
                runs += 1
                if runs > args.max_sessions:
                    raise RuntimeError("Guest recovery limit reached")
                segment = output / ("session-" + uuid4().hex[:10])
                path = session(service, args, firmware, segment,
                               units=route_units(plan, route))
                status = ready(service, path)
                dump(segment / "running.json", status)
                execution = (status.get("program") or {}).get("execution_id")
            batch = next_batch(pending, route, batch_limit)
            module = batch[0]["module"]
            chain_batch = bool(batch[0].get("chain"))
            batch_timeout = max(args.timeout, 30) if chain_batch else args.timeout
            idle_limit = batch_timeout if batch_timeout > 30 else min(10, batch_timeout)
            if chain_batch:
                # A chain enumeration retries three times with a 3 s budget.
                idle_limit = batch_timeout
            source = ("FIXTURES = " + repr(fixtures) + "\nCASES = "
                      + repr(case_payload(batch)) + "\n" + GUEST)
            source_bytes = len(source.encode("utf-8"))
            channels = [row["channel"] for row in status.get("serial_channels", [])] or ["console"]
            try:
                offsets = {ch: service.call(
                    path + "/serial?channel=" + ch).get("next_offset", 0)
                    for ch in channels}
            except HTTPError as error:
                detail = http_error_body(error)
                print("SESSION_VANISHED_OFFSET", error.code, detail, flush=True)
                closing, path = path, None
                close(service, closing, segment)
                continue
            transport_error = ""
            try:
                payload = {"expected_execution_id": execution,
                           "timeout_seconds": batch_timeout}
                if batch_timeout > 30 or source_bytes > 60000:
                    # Packages allow a 120 s execution budget and 256 KiB files.
                    payload.update(files={"main.py": {"encoding": "utf8", "data": source}},
                                   entrypoint="main.py", timeout_seconds=max(batch_timeout, 65))
                else:
                    payload["source"] = source
                response = service.call(path + "/program", payload,
                                        timeout=batch_timeout + 40)
                program = response.get("program") or {}
                execution = program.get("execution_id", execution)
            except HTTPError as error:
                detail = http_error_body(error, 8000)
                code = error_code(detail)
                if error.code == 409 or error.code == 429:
                    print("PROGRAM_ERROR", error.code, code, detail, flush=True)
                if error.code == 409 and code == "program_generation_conflict":
                    # No program started.  Adopt the guest's current execution
                    # generation and retry on the same session.
                    conflict_retries += 1
                    if conflict_retries > 5:
                        closing, path = path, None
                        close(service, closing, segment)
                    else:
                        state = service.call(path)
                        execution = (state.get("program") or {}).get("execution_id")
                    continue
                if error.code == 429:
                    if code == "program_revision_quota_exceeded":
                        # The store grew beyond its configured bound. Release
                        # revisions no live session references and retry.
                        revision_gcs += 1
                        if revision_gcs > 5 or gc_revisions(service) is None:
                            raise RuntimeError(
                                "Device Service program revision store is full") from error
                        continue
                    if code == "program_quota_exceeded":
                        closing, path = path, None
                        close(service, closing, segment)
                        continue
                    throttled += 1
                    if throttled > 10:
                        raise RuntimeError("Device Service continued throttling program delivery") from error
                    time.sleep(30)
                    continue
                transport_error = f"{error}: {detail[:300]}"
            except OSError as error:
                transport_error = str(error)
            throttled = 0
            conflict_retries = 0
            revision_gcs = 0
            result = {}
            started = []
            invoked = set()
            complete = False
            reboot = False
            vanished = False
            deadline = time.monotonic() + batch_timeout
            progress_at = time.monotonic()
            while time.monotonic() < deadline and not complete and not reboot:
                previous = len(started) + len(result)
                for ch in channels:
                    try:
                        payload = service.call(
                            path + "/serial?channel=" + ch + "&offset=" + str(offsets[ch]))
                    except HTTPError as error:
                        if error.code in {404, 409}:
                            detail = http_error_body(error)
                            print("SESSION_VANISHED", error.code, detail, flush=True)
                            transport_error = f"{error}: {detail[:300]}"
                            vanished = True
                            reboot = True
                            break
                        raise
                    data = payload.get("data", "")
                    offsets[ch] = payload.get("next_offset", offsets[ch])
                    if "MATRIX_PASS" in data.splitlines():
                        complete = True
                    if "Rebooting..." in data or "SW_CPU_RESET" in data or "Guru Meditation" in data:
                        reboot = True
                    for line in data.splitlines():
                        match = re.search(r"SWEEP_(START|INVOKE|RESULT) (.+)", line)
                        if not match:
                            continue
                        try:
                            item = json.loads(match[2])
                        except ValueError:
                            continue
                        if match[1] == "START":
                            if item not in started:
                                started.append(item)
                        elif match[1] == "INVOKE":
                            invoked.add(item)
                        else:
                            result[item[0]] = item[1:]
                if vanished:
                    break
                if len(started) + len(result) > previous:
                    deadline = time.monotonic() + batch_timeout
                    progress_at = time.monotonic()
                if complete or reboot or len(result) == len(batch):
                    break
                if time.monotonic() - progress_at > idle_limit:
                    break
                time.sleep(0.1)
            for case in batch:
                key = case["id"]
                if key in result:
                    prior[key] = result[key]
                    if key in isolation:
                        if not result[key][1]:
                            prior[key] = ["invoke", "", result[key][2], "HARNESS batch timeout reproduced only in batch"]
                        batch_limit = args.batch_size
            culprit = batch[0]["id"]
            missing = [case for case in batch if case["id"] not in prior]
            batch_limit = batch_limit_after(
                batch_limit, args.batch_size, missing, reboot)
            if missing:
                transfer_failed = bool(transport_error) and (
                    not started or "source transfer" in transport_error)
                if transfer_failed and not vanished:
                    # The batch itself never reached the guest (or the console
                    # dropped the paste).  Shrink it rather than blaming a
                    # callable.
                    if len(batch) == 1:
                        prior[batch[0]["id"]] = ["resolve", "TransportError", transport_error]
                        batch_limit = args.batch_size
                    else:
                        batch_limit = max(1, min(batch_limit, len(batch)) // 2)
                elif not vanished:
                    started_ids = [key for key in started if key not in result]
                    culprit = started_ids[-1] if started_ids else missing[0]["id"]
                    detail = transport_error or ("Guest reset" if reboot else "Guest exceeded deadline")
                    if culprit in isolation:
                        prior[culprit] = ["timeout" if culprit in invoked else "resolve",
                                          "Timeout", detail]
                        batch_limit = args.batch_size
                    else:
                        isolation[culprit] = detail
                        pending.sort(key=lambda case: resume_sort_key(case, culprit))
                        batch_limit = 1
                if (reboot or transport_error
                        or batch_limit == 1 or not complete):
                    # A new session also drops driver threads the interrupted
                    # program left behind (chain buses create one per receiver).
                    if path is not None:
                        closing, path = path, None
                        close(service, closing, segment)
            for key in result:
                evidence[key] = segment.name
            if missing and culprit in prior:
                evidence[culprit] = segment.name
            dump(output / "evidence-index.json", evidence)
            temporary = output / "checkpoint.tmp"
            dump(temporary, prior)
            temporary.replace(output / "checkpoint.json")
            pending = [case for case in pending if case["id"] not in prior]
    finally:
        if path:
            close(service, path, segment)


def close(service, path, directory):
    directory.mkdir(parents=True, exist_ok=True)
    try:
        try:
            evidence = service.call(path + "/evidence?include=manifest,serial,frames,logs,qom",
                                    binary=True, timeout=90)
            (directory / "evidence.zip").write_bytes(evidence)
        except Exception as error:
            (directory / "evidence-error.txt").write_text(str(error))
        try:
            dump(directory / "stop.json", service.call(path + "?purge=0", method="DELETE"))
        except HTTPError as error:
            if error.code != 404:
                raise
            (directory / "stop-missing.txt").write_text(
                http_error_body(error) or "session already gone")
            return
        for _ in range(30):
            try:
                status = service.call(path)
            except HTTPError as error:
                if error.code == 404:
                    (directory / "terminal-missing.txt").write_text(
                        http_error_body(error) or "session already gone")
                    return
                raise
            if status.get("state") in {"stopped", "failed", "expired"}:
                dump(directory / "terminal.json", status)
                return
            time.sleep(0.5)
    except Exception as error:
        (directory / "close-error.txt").write_text(str(error))
        return
    raise RuntimeError("Could not confirm guest cleanup")


def reports(out, cases, skipped, checkpoint, fixtures, source_root=None):
    columns = ["id", "callable", "action", "args", "invalid", "stage",
               "exception", "value", "class", "unit", "repro"]
    totals = defaultdict(Counter)
    index = out / "evidence-index.json"
    evidence = json.loads(index.read_text()) if index.exists() else {}
    retained = set()
    with (out / "candidates.jsonl").open("w") as jsonl, (out / "results.csv").open("w") as results, (out / "candidates.csv").open("w") as candidates:
        result = csv.writer(results)
        candidate = csv.writer(candidates)
        for writer in (result, candidate):
            writer.writerow(columns)
        for case in cases:
            name = case["key"]
            totals[name]["planned"] += 1
            if case["id"] not in checkpoint:
                if case.get("skip_reason"):
                    totals[name][case["skip_reason"]] += 1
                continue
            stage, error, value, *annotation = checkpoint[case["id"]]
            verdict = annotation[0] if annotation else classify(case, stage, error, value)
            attempted = stage in {"invoke", "timeout"}
            totals[name]["attempted"] += attempted
            totals[name]["ok"] += attempted and (not error or verdict.startswith("PASS"))
            totals[name]["exception"] += bool(error)
            totals[name][verdict] += 1
            row = [case["id"], name, case["action"], json.dumps(case["args"]),
                   case["invalid"], stage, error, value, verdict,
                   case.get("unit_id", ""),
                   "FIXTURES = " + repr(fixtures) + "\nCASES = "
                   + repr([case]) + "\n" + GUEST]
            result.writerow(row)
            if verdict != "OK" and not verdict.startswith("PASS "):
                candidate.writerow(row)
                segment = evidence.get(case["id"])
                if segment:
                    retained.add(segment)
                jsonl.write(json.dumps({
                    "board": out.name, "case": case, "stage": stage,
                    "exception": error, "value": value, "class": verdict,
                    "evidence": f"{segment}/evidence.zip" if segment else None,
                    "repro": row[-1],
                }) + "\n")
    planned = {case["id"] for case in cases}
    unplanned = {key: value for key, value in checkpoint.items() if key not in planned}
    for key in unplanned:
        segment = evidence.get(key)
        if segment:
            retained.add(segment)
    dump(out / "unplanned-checkpoint.json", unplanned)
    if unplanned:
        print("REPORTS_UNPLANNED", len(unplanned), flush=True)
    planned_total = len(cases)
    skipped_reasons = Counter(case.get("skip_reason", "") for case in cases
                              if case.get("skip_reason"))
    skipped_total = sum(skipped_reasons.values())
    executable_total = planned_total - skipped_total
    invoked_total = sum(stats["attempted"] for stats in totals.values())
    ok_total = sum(stats["ok"] for stats in totals.values())
    exception_total = sum(stats["exception"] for stats in totals.values())
    invoked_share = (round(invoked_total / executable_total, 4)
                     if executable_total else 0.0)
    summary = {
        "board": out.name,
        "source_root": str(source_root.resolve()) if source_root else None,
        "planned": planned_total,
        "executable": executable_total,
        "invoked": invoked_total,
        "ok": ok_total,
        "exception": exception_total,
        "invoked_share": invoked_share,
        "skipped": dict(sorted(skipped_reasons.items())),
        "image_skipped_callables": skipped,
    }
    dump(out / "summary.json", summary)
    with (out / "coverage.csv").open("w") as stream:
        writer = csv.writer(stream)
        writer.writerow(["callable", "planned", "attempted", "ok", "exception", "class"])
        writer.writerow([
            "(summary)", planned_total, invoked_total, ok_total, exception_total,
            f"executable={executable_total}; invoked_share={invoked_share:.4f}; "
            f"skipped={skipped_total}",
        ])
        for name in sorted(set(totals) | set(skipped)):
            stats = totals[name]
            categories = set(stats) - {"planned", "attempted", "ok", "exception"}
            writer.writerow([name, *(stats[field] for field in ("planned", "attempted", "ok", "exception")),
                             skipped.get(name) or "; ".join(sorted(categories)) or "NOT RUN"])
        if unplanned:
            attempted = sum(1 for value in unplanned.values() if value[0] in {"invoke", "timeout"})
            ok = sum(1 for value in unplanned.values()
                     if value[0] in {"invoke", "timeout"} and not value[1])
            raised = sum(1 for value in unplanned.values() if value[1])
            writer.writerow(["(checkpointed outside the filtered plan)", len(unplanned),
                             attempted, ok, raised, "checkpointed outside filtered plan"])

    for archive in out.glob("session-*/evidence.zip"):
        if archive.parent.name not in retained:
            archive.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--source-root", type=Path)
    parser.add_argument("--no-source-root", action="store_true",
                        help="Plan without the UIFlow source tree; drops keyword and docs examples")
    parser.add_argument("--device", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--firmware", type=Path)
    parser.add_argument("--token-file", type=Path)
    parser.add_argument("--url", default="http://127.0.0.1:19780")
    parser.add_argument("--runtime", default="esp32sim")
    parser.add_argument("--runtime-variant")
    parser.add_argument("--batch-size", type=int, default=150)
    parser.add_argument("--timeout", type=int, default=20)
    parser.add_argument("--max-sessions", type=int, default=200)
    parser.add_argument("--full-shared", action="store_true")
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--skip-reason", help="Record a known device-wide blocker without creating a session")
    parser.add_argument("--limit", type=int, help="Maximum pending cases for a bounded pilot")
    parser.add_argument("--module", action="append", help="Run only selected inventory modules")
    parser.add_argument("--exclude-module", action="append", default=[],
                        help="Keep the module in the plan but do not execute it")
    parser.add_argument("--allow-agent-service", action="store_true",
                        help="Permit the shared 127.0.0.1:19743 service explicitly")
    parser.add_argument("--no-image-probe", action="store_true",
                        help="Plan every inventory row even if the image lacks the name")
    args = parser.parse_args()
    if min(args.batch_size, args.timeout, args.max_sessions) < 1:
        parser.error("Batch size, timeout and max sessions must be positive")
    if not args.plan_only and not args.skip_reason and not (args.firmware and args.token_file):
        parser.error("Live execution requires --firmware and --token-file")
    if args.source_root is not None and not args.source_root.is_dir():
        parser.error("--source-root must be an existing UIFlow source directory")
    if args.source_root is not None and args.no_source_root:
        parser.error("--source-root and --no-source-root are mutually exclusive")
    if args.source_root is None and not args.no_source_root:
        parser.error("--source-root is required; pass --no-source-root to plan without it")
    if args.no_source_root:
        print("SOURCE_ROOT_DISABLED: keyword and docs cases are omitted", flush=True)
    rows = inventory(args.inventory / "boards" / (args.device + ".csv"))
    fixtures = board_fixtures(args.device)
    matrix = matrix_values(args.inventory / "parameter-matrix.md")
    full_shared = args.full_shared or args.device == "cores3"
    groups, skipped = generate(rows, matrix, full_shared, args.source_root, fixtures)
    cases = [case for group in groups.values() for case in group]

    def apply_policies(items):
        plan = unit_plan(items, args.device, fixtures)
        chain_allowed = apply_chain_policy(items, args.device, fixtures)
        dump(args.out / "unit-plan.json", unit_plan_report(plan, items))
        if plan["sessions"]:
            print("UNIT_SESSIONS", len(plan["sessions"]),
                  sum(len(session["units"]) for session in plan["sessions"]), flush=True)
        if chain_allowed:
            print("CHAIN_ENABLED", chain_allowed, flush=True)
        return plan

    args.out.mkdir(parents=True, exist_ok=True)
    checkpoint_file = args.out / "checkpoint.json"
    checkpoint = json.loads(checkpoint_file.read_text()) if checkpoint_file.exists() else {}
    service = None
    firmware = None
    plan = None
    try:
        if args.skip_reason:
            (args.out / "image-skips.json").unlink(missing_ok=True)
            plan = apply_policies(cases)
            dump(args.out / "plan.json", cases)
            skipped.update({case["key"]: args.skip_reason for case in cases})
        elif not args.plan_only:
            identity = sweep_identity(
                args, fixtures, hashlib.sha256(args.firmware.read_bytes()).hexdigest())
            checkpoint = resume_checkpoint(args.out, identity, checkpoint)
            service = Service(args.url, args.token_file.read_text().strip(),
                              allow_agent_service=args.allow_agent_service)
            firmware = upload_firmware(service, args, args.out)
            if not args.no_image_probe:
                image = None
                image_file = args.out / "image.json"
                if image_file.exists():
                    cached = json.loads(image_file.read_text())
                    if (cached.get("schema") == 2
                            and cached.get("sha256") == identity["base_sha256"]
                            and cached.get("probe_sha256") == identity["probe_sha256"]
                            and not cached.get("partial")
                            and isinstance(cached.get("names"), dict)):
                        image = cached
                if image is None:
                    probed = probe_scope(cases, args.module, args.exclude_module)
                    image = probe(service, args, probed, args.out, firmware,
                                  identity["base_sha256"])
                cases, dropped = filter_plan(cases, image, args.exclude_module)
                skipped.update(dropped)
                dump(args.out / "image-skips.json", image_skips(dropped))
            else:
                (args.out / "image-skips.json").unlink(missing_ok=True)
            plan = apply_policies(cases)
            dump(args.out / "plan.json", cases)
            excluded = set(args.exclude_module)
            pending = [case for case in cases if case["id"] not in checkpoint
                       and case["module"] not in excluded
                       and not case.get("skip_reason")
                       and (not args.module or case["module"] in args.module)]
            execute(service, args, pending[:args.limit], args.out, checkpoint,
                    firmware, fixtures, plan)
        else:
            image_file = args.out / "image.json"
            if image_file.exists() and not args.no_image_probe:
                image = json.loads(image_file.read_text())
                if (image.get("schema") == 2
                        and image.get("device") == args.device
                        and image.get("probe_sha256") == probe_hash()
                        and not image.get("partial")
                        and isinstance(image.get("names"), dict)):
                    cases, dropped = filter_plan(cases, image, args.exclude_module)
                    skipped.update(dropped)
                    dump(args.out / "image-skips.json", image_skips(dropped))
            else:
                (args.out / "image-skips.json").unlink(missing_ok=True)
            plan = apply_policies(cases)
            dump(args.out / "plan.json", cases)
    finally:
        if service is not None and firmware:
            try:
                service.call(f"/firmware/{firmware['firmware_id']}/pin",
                             method="DELETE")
            except Exception as error:
                print("FIRMWARE_UNPIN_FAILED", repr(error), flush=True)
        reports(args.out, cases, skipped, checkpoint, fixtures, args.source_root)


if __name__ == "__main__":
    main()
