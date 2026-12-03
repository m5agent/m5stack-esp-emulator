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


def parameters(row, examples):
    signature = row["params"]
    # These fixed-arity bindings are missing their signatures in the inventory.
    if not signature and row["module"] == "M5" and not row["class"]:
        signature = {"getDisplay": "index:int", "getDisplayIndex": "board:int"}.get(row["name"], "")
    if not signature and row["module"] == "M5" and row["class"].startswith("Btn"):
        if row["name"] in {"pressedFor", "releasedFor", "setDebounceThresh", "setHoldThresh"}:
            signature = "msec:int {0|1|100|1000}"
    result = []
    for part in signature.split(";"):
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
        baseline = default_value or {
            "int": "1", "float": "1.0", "bool": "False", "str": "'sweep'",
            "bytes": "b'sweep'", "list": "[]", "tuple": "()", "dict": "{}",
        }.get(typ, "None")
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
        result.append((name, baseline, list(dict.fromkeys(options)), default is not None))
    return result


def inventory(path):
    with path.open() as source:
        rows = csv.DictReader(line for line in source if line.strip() and not line.startswith("#"))
        return list({(r["module"], r["class"], r["name"], r["kind"]): r for r in rows
                     if r["kind"] != "constant"}.values())


def generate(rows, matrix, full_shared, source_root=None):
    constructors = {(r["module"], r["class"]): r for r in rows
                    if r["kind"] == "constructor"}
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
        params = parameters(row, matrix.get(section + "." + name, {}))
        keywords = keyword_parameters(row, source_root)
        button = module == "M5" and cls.startswith("Btn") and name == "setCallback"
        if button:
            params = [
                ("type", "0", [(str(i), False) for i in range(6)], False),
                ("cb", "sweep_callback", [("sweep_callback", False)], False),
            ]
        constructor = constructors.get((module, cls))
        ctor_args = None
        if constructor and kind not in {"constructor", "class"}:
            ctor_params = parameters(constructor, matrix.get(section + "." + cls, {}))
            ctor_args = [p[1] for p in ctor_params if not p[3]]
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
            widest = max(len(options) for _, _, options, _ in params)
            for index in range(widest):
                argv = list(baseline)
                invalid = False
                changed = False
                for position, (_, _, options, _) in enumerate(params):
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
def emit(prefix, value):
    print("\\n" + prefix + json.dumps(value))
def resolve(path):
    parts = path.split(".")
    obj = __import__(parts[0])
    for index, part in enumerate(parts[1:], 1):
        try:
            obj = getattr(obj, part)
        except AttributeError:
            __import__(".".join(parts[:index + 1]))
            obj = getattr(obj, part)
    return obj
def evaluate(text):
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
if _roots & {"M5", "M5GFX", "hardware", "m5ui", "widgets"}:
    try:
        resolve("M5").begin()
    except Exception as _error:
        print("SWEEP_INIT " + repr(_error)[:120])
for raw in CASES:
    case = raw if isinstance(raw, dict) else dict(zip(FIELDS, raw))
    key = case["id"]
    stage = "resolve"
    emit("SWEEP_START ", key)
    try:
        module = resolve(case["module"])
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


def classify(case, stage, error, detail):
    if stage == "resolve":
        if detail.startswith("No receiver fixture for "):
            return "needs receiver fixture"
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
    def __init__(self, url, token):
        origin = urlsplit(url)
        if (origin.scheme != "http" or origin.hostname != "127.0.0.1"
                or origin.port in {None, 8787, 8830, 18787, 18853, 19743, 8892, 56865}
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


def session(service, args, firmware, out):
    payload = dict(device_id=args.device, runtime=args.runtime, ttl_seconds=1800,
                   owner="uiflow2-interface-sweep", idempotency_key=uuid4().hex,
                   program_mode="uiflow-live", base_firmware_id=firmware["firmware_id"],
                   expected_base_sha256=firmware["sha256"])
    if args.runtime_variant:
        payload["runtime_variant"] = args.runtime_variant
    deadline = time.monotonic() + 300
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
            if error.code != 429 or time.monotonic() > deadline:
                raise
            time.sleep(30)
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


def execute(service, args, cases, output, prior):
    base = args.firmware.read_bytes()
    sha = hashlib.sha256(base).hexdigest()
    upload = service.call("/artifacts", base, artifact=args.firmware.name, timeout=120)
    if upload["sha256"] != sha:
        raise RuntimeError("Firmware upload hash mismatch")
    firmware = service.call("/firmware/import", dict(device_id=args.device, artifact_id=upload["artifact_id"]))
    dump(output / "firmware.json", firmware)
    pending = [case for case in cases if case["id"] not in prior]
    path = None
    execution = None
    runs = 0
    batch_limit = args.batch_size
    throttled = 0
    conflict_retries = 0
    isolation = {}
    index = output / "evidence-index.json"
    evidence = json.loads(index.read_text()) if index.exists() else {}
    try:
        while pending:
            if path is None:
                runs += 1
                if runs > args.max_sessions:
                    raise RuntimeError("Guest recovery limit reached")
                segment = output / ("session-" + uuid4().hex[:10])
                path = session(service, args, firmware, segment)
                status = ready(service, path)
                dump(segment / "running.json", status)
                execution = (status.get("program") or {}).get("execution_id")
            module = pending[0]["module"]
            batch = []
            for case in pending[:batch_limit]:
                if case["module"] != module:
                    break
                batch.append(case)
            source = "CASES = " + repr(case_payload(batch)) + "\n" + GUEST
            source_bytes = len(source.encode("utf-8"))
            channels = [row["channel"] for row in status.get("serial_channels", [])] or ["console"]
            offsets = {ch: service.call(path + "/serial?channel=" + ch).get("next_offset", 0)
                       for ch in channels}
            transport_error = ""
            try:
                payload = {"expected_execution_id": execution,
                           "timeout_seconds": args.timeout}
                if args.timeout > 30 or source_bytes > 60000:
                    # Packages allow a 120 s execution budget and 256 KiB files.
                    payload.update(files={"main.py": {"encoding": "utf8", "data": source}},
                                   entrypoint="main.py", timeout_seconds=max(args.timeout, 65))
                else:
                    payload["source"] = source
                response = service.call(path + "/program", payload, timeout=args.timeout + 40)
                program = response.get("program") or {}
                execution = program.get("execution_id", execution)
            except HTTPError as error:
                detail = error.read().decode(errors="replace")
                try:
                    code = json.loads(detail).get("error", {}).get("code")
                except (ValueError, AttributeError):
                    code = None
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
                        raise RuntimeError("Device Service program revision store is full") from error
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
            result = {}
            started = []
            invoked = set()
            complete = False
            reboot = False
            deadline = time.monotonic() + args.timeout
            idle_limit = args.timeout if args.timeout > 30 else min(10, args.timeout)
            progress_at = time.monotonic()
            while time.monotonic() < deadline and not complete and not reboot:
                previous = len(started) + len(result)
                for ch in channels:
                    payload = service.call(path + "/serial?channel=" + ch + "&offset=" + str(offsets[ch]))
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
                if len(started) + len(result) > previous:
                    deadline = time.monotonic() + args.timeout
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
            if missing:
                transfer_failed = bool(transport_error) and (
                    not started or "source transfer" in transport_error)
                if transfer_failed:
                    # The batch itself never reached the guest (or the console
                    # dropped the paste).  Shrink it rather than blaming a
                    # callable.
                    if len(batch) == 1:
                        prior[batch[0]["id"]] = ["resolve", "TransportError", transport_error]
                        batch_limit = args.batch_size
                    else:
                        batch_limit = max(1, min(batch_limit, len(batch)) // 2)
                else:
                    started_ids = [key for key in started if key not in result]
                    culprit = started_ids[-1] if started_ids else missing[0]["id"]
                    detail = transport_error or ("Guest reset" if reboot else "Guest exceeded deadline")
                    if culprit in isolation:
                        prior[culprit] = ["timeout" if culprit in invoked else "resolve",
                                          "Timeout", detail]
                        batch_limit = args.batch_size
                    else:
                        isolation[culprit] = detail
                        pending.sort(key=lambda case: case["id"] != culprit)
                        batch_limit = 1
                if not complete or reboot or batch_limit == 1:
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
        dump(directory / "stop.json", service.call(path + "?purge=0", method="DELETE"))
        for _ in range(30):
            status = service.call(path)
            if status.get("state") in {"stopped", "failed", "expired"}:
                dump(directory / "terminal.json", status)
                return
            time.sleep(0.5)
    except Exception as error:
        (directory / "close-error.txt").write_text(str(error))
        return
    raise RuntimeError("Could not confirm guest cleanup")


def reports(out, cases, skipped, checkpoint):
    columns = ["id", "callable", "action", "args", "invalid", "stage", "exception", "value", "class", "repro"]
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
                   "CASES = " + repr([case]) + "\n" + GUEST]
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
    with (out / "coverage.csv").open("w") as stream:
        writer = csv.writer(stream)
        writer.writerow(["callable", "planned", "attempted", "ok", "exception", "class"])
        for name in sorted(set(totals) | set(skipped)):
            stats = totals[name]
            categories = set(stats) - {"planned", "attempted", "ok", "exception"}
            writer.writerow([name, *(stats[field] for field in ("planned", "attempted", "ok", "exception")),
                             skipped.get(name) or "; ".join(sorted(categories)) or "NOT RUN"])

    for archive in out.glob("session-*/evidence.zip"):
        if archive.parent.name not in retained:
            archive.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--source-root", type=Path)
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
    args = parser.parse_args()
    if min(args.batch_size, args.timeout, args.max_sessions) < 1:
        parser.error("Batch size, timeout and max sessions must be positive")
    if not args.plan_only and not args.skip_reason and not (args.firmware and args.token_file):
        parser.error("Live execution requires --firmware and --token-file")
    rows = inventory(args.inventory / "boards" / (args.device + ".csv"))
    groups, skipped = generate(rows, matrix_values(args.inventory / "parameter-matrix.md"),
                               args.full_shared or args.device == "cores3", args.source_root)
    cases = [case for group in groups.values() for case in group]
    args.out.mkdir(parents=True, exist_ok=True)
    dump(args.out / "plan.json", cases)
    checkpoint_file = args.out / "checkpoint.json"
    checkpoint = json.loads(checkpoint_file.read_text()) if checkpoint_file.exists() else {}
    try:
        if args.skip_reason:
            skipped.update({case["key"]: args.skip_reason for case in cases})
        elif not args.plan_only:
            identity = {
                "base_sha256": hashlib.sha256(args.firmware.read_bytes()).hexdigest(),
                "device": args.device, "runtime": args.runtime, "runtime_variant": args.runtime_variant,
            }
            manifest = args.out / "input.json"
            if manifest.exists() and json.loads(manifest.read_text()) != identity:
                raise RuntimeError("Output directory belongs to a different firmware or runtime")
            dump(manifest, identity)
            service = Service(args.url, args.token_file.read_text().strip())
            pending = [case for case in cases if case["id"] not in checkpoint
                       and (not args.module or case["module"] in args.module)]
            execute(service, args, pending[:args.limit], args.out, checkpoint)
    finally:
        reports(args.out, cases, skipped, checkpoint)


if __name__ == "__main__":
    main()
