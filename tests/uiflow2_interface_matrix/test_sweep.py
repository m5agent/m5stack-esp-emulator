import json
from pathlib import Path
import unittest

import sweep


class SweepTest(unittest.TestCase):
    def test_unverified_keywords_and_negatives_are_not_generated(self):
        row = dict(module="M5", **{"class": "BtnA"}, name="removeCallback",
                   kind="method", params="type:int", doc="button.rst:12")
        groups, skipped = sweep.generate(
            [row], {"M5.BtnA.removeCallback": {"type": '0, -1, 255, "1" (str) -> TypeError'}}, True,
        )
        self.assertFalse(skipped)
        variants = {(r["action"], tuple(r["args"]), r["invalid"]) for r in groups["M5"]}
        self.assertEqual(variants, {("pos", (value,), False) for value in ("1", "0", "-1", "255")})

    def test_button_negatives_use_separate_inputs(self):
        row = dict(module="M5", **{"class": "BtnA"}, name="setCallback",
                   kind="method", params="type:int; cb:object", doc="")
        groups, _ = sweep.generate([row], {}, True)
        negatives = [case for case in groups["M5"] if case["invalid"]]
        self.assertEqual([case["args"] for case in negatives],
                         [["255", "sweep_callback"], ["0", "'not callable'"]])
        for case in negatives:
            self.assertEqual(sweep.classify(case, "invoke", "", "None"), "PASS expected return")

    def test_blank_params_request_discovery(self):
        row = dict(module="M5", **{"class": "Power"}, name="getPortCurrent",
                   kind="method", params="", doc="power.rst:12")
        groups, _ = sweep.generate([row], {}, True)
        self.assertEqual(groups["M5"][0]["action"], "discover")
        self.assertFalse(groups["M5"][0]["documented"])

    def test_shared_smoke_keeps_each_callable(self):
        rows = [
            dict(module="json", **{"class": ""}, name=name,
                 kind="function", params="value:str", doc="")
            for name in ("loads", "dumps")
        ]
        groups, skipped = sweep.generate(rows, {}, False)
        self.assertFalse(skipped)
        self.assertEqual([case["key"] for case in groups["json"]], ["json.loads", "json.dumps"])

    def test_guest_output(self):
        row = dict(module="json", **{"class": ""}, name="loads", kind="function",
                   params="s:str='[]'", doc="json.rst:1")
        groups, _ = sweep.generate([row], {}, True)
        case = next(row for row in groups["json"] if row["args"] == ["'[]'"])
        records = []
        exec(sweep.GUEST, {"CASES": [case], "print": records.append})
        start, invoke, result, done = [line.strip() for line in records]
        self.assertEqual(json.loads(start.removeprefix("SWEEP_START ")), case["id"])
        self.assertEqual(json.loads(invoke.removeprefix("SWEEP_INVOKE ")), case["id"])
        self.assertEqual(json.loads(result.removeprefix("SWEEP_RESULT ")),
                         [case["id"], "invoke", "", "[]"])
        self.assertEqual(done, "MATRIX_PASS")

    def test_unattached_accessory_gets_representative_call(self):
        row = dict(module="unit", **{"class": "ENV"}, name="getTemperature",
                   kind="method", params="index:int=0; unit:str='C'", doc="unit.rst:1")
        groups, _ = sweep.generate([row], {}, True)
        self.assertEqual(len(groups["unit"]), 1)
        case = groups["unit"][0]
        self.assertEqual(case["action"], "pos")
        self.assertEqual(case["args"], [])

    def test_compact_payload_round_trip(self):
        row = dict(module="json", **{"class": ""}, name="loads", kind="function",
                   params="s:str='[]'", doc="json.rst:1")
        groups, _ = sweep.generate([row], {}, True)
        case = groups["json"][0]
        payload = sweep.case_payload([case])
        self.assertIsInstance(payload[0], list)
        records = []
        exec(sweep.GUEST, {"CASES": payload, "print": records.append})
        self.assertEqual(json.loads(records[-2].strip().removeprefix("SWEEP_RESULT "))[0],
                         case["id"])

    def test_canvas_delete_does_not_invalidate_shared_canvas(self):
        rows = [dict(module="M5", **{"class": "Canvas"}, name=name, kind="method",
                     params=params, doc="display.rst:1")
                for name, params in (("delete", ""), ("drawArc", "x:int=1"))]
        groups, skipped = sweep.generate(rows, {}, True)
        self.assertNotIn("M5.Canvas.delete", skipped)
        made = []

        class Sprite:
            def __init__(self):
                self.alive = True
                made.append(self)

            def delete(self):
                self.alive = False

            def drawArc(self, *args):
                if not self.alive:
                    raise RuntimeError("deleted canvas used")

        class Lcd:
            newCanvas = staticmethod(lambda w, h: Sprite())

        fake = type("M5", (), {"Lcd": Lcd, "begin": staticmethod(lambda: None)})
        records = []
        real_import = __import__
        builtins = dict(__builtins__) if isinstance(__builtins__, dict) else dict(vars(__builtins__))
        builtins["__import__"] = lambda name, *a: fake if name == "M5" else real_import(name, *a)
        exec(sweep.GUEST, {"CASES": sweep.case_payload(groups["M5"]),
                           "print": records.append, "__builtins__": builtins})
        results = [json.loads(line.strip().removeprefix("SWEEP_RESULT "))
                   for line in records if line.strip().startswith("SWEEP_RESULT ")]
        self.assertEqual(len(results), len(groups["M5"]))
        self.assertTrue(all(row[2] == "" for row in results), results)
        self.assertEqual(len(made), 2)
        self.assertFalse(made[0].alive)
        self.assertTrue(made[1].alive)


class FixtureTest(unittest.TestCase):
    def test_board_bus_fixtures_follow_the_registered_port_map(self):
        fixtures = sweep.board_fixtures("cores3")
        self.assertEqual(fixtures["i2c"], {"id": 0, "scl": 1, "sda": 2})
        self.assertEqual(fixtures["uart"]["tx"], 2)
        self.assertIn(1, fixtures["gpio"])
        self.assertIn(2, fixtures["gpio"])
        self.assertEqual(sweep.board_fixtures("unknown-board"), {})

    def test_bus_parameter_uses_a_fixture_instead_of_none(self):
        row = dict(module="unit", **{"class": "ENVUnit"}, name="read_temperature",
                   kind="method", params="", doc="")
        constructor = dict(module="unit", **{"class": "ENVUnit"}, name="ENVUnit",
                           kind="constructor", params="i2c:I2C | PAHUBUnit; type:int=3",
                           doc="")
        groups, _ = sweep.generate([constructor, row], {}, True, None,
                                   {"i2c": {"scl": 1, "sda": 2}, "gpio": [1, 2]})
        case = next(item for item in groups["unit"]
                    if item["key"] == "unit.ENVUnit.read_temperature")
        self.assertEqual(case["ctor"], ["sweep_i2c", "3"])

    def test_pin_parameter_uses_a_board_pin(self):
        row = dict(module="hardware", **{"class": "Button"}, name="Button",
                   kind="constructor", params="pin_num; active_low=True", doc="")
        groups, _ = sweep.generate([row], {}, True, None,
                                   {"i2c": {"scl": 1, "sda": 2}, "gpio": [7, 8]})
        self.assertEqual(groups["hardware"][0]["args"], ["7"])

    def test_inherited_constructor_is_used_for_a_subclass(self):
        rows = [
            dict(module="chain", **{"class": "ChainDevice"}, name="ChainDevice",
                 kind="constructor", params="bus:ChainBus; device_id:int", doc="",
                 notes=""),
            dict(module="chain", **{"class": "KeyChain"}, name="KeyChain", kind="class",
                 params="", doc="", notes="no explicit __init__; bases: ChainDevice"),
            dict(module="chain", **{"class": "KeyChain"}, name="get_button_status",
                 kind="method", params="", doc="", notes=""),
        ]
        groups, _ = sweep.generate(rows, {}, True, None,
                                   {"i2c": {"scl": 1, "sda": 2}, "gpio": [1, 2]})
        case = next(item for item in groups["chain"]
                    if item["key"] == "chain.KeyChain.get_button_status")
        self.assertEqual(case["ctor"], ["sweep_chain", "1"])

    def test_filter_plan_reports_image_skips(self):
        rows = [
            dict(module="modbus", **{"class": ""}, name="ModbusMaster",
                 kind="class", params="", doc=""),
            dict(module="modbus", **{"class": ""}, name="ModbusRTUMaster",
                 kind="constructor", params="uart", doc=""),
            dict(module="usb", **{"class": ""}, name="Mouse", kind="class",
                 params="", doc=""),
        ]
        groups, _ = sweep.generate(rows, {}, True)
        cases = [case for group in groups.values() for case in group]
        image = {"absent_paths": ["modbus.ModbusMaster"], "absent_modules": ["usb"]}
        kept, dropped = sweep.filter_plan(cases, image)
        self.assertEqual([case["key"] for case in kept], ["modbus.ModbusRTUMaster"])
        self.assertEqual(set(dropped.values()), {"not in this image"})
        self.assertEqual(sweep.image_skips(dropped), {"modbus": 1, "usb": 1})

    def test_filter_plan_keeps_the_synthesized_canvas_receiver(self):
        rows = [dict(module="M5", **{"class": "Canvas"}, name=name, kind="method",
                     params=params, doc="display.rst:1")
                for name, params in (("drawArc", "x:int=1"), ("fillRect", "x:int=1"))]
        groups, _ = sweep.generate(rows, {}, True)
        cases = [case for group in groups.values() for case in group]
        image = {"absent_paths": ["M5.Canvas"], "absent_modules": []}
        kept, dropped = sweep.filter_plan(cases, image)
        self.assertTrue(kept)
        self.assertTrue(all(case["key"].startswith("M5.Canvas.") for case in kept))
        self.assertFalse(dropped)
        # A genuinely absent M5 receiver is still filtered.
        rows[0]["class"] = "Sprite"
        for row in rows[1:]:
            row["class"] = "Sprite"
        groups, _ = sweep.generate(rows, {}, True)
        cases = [case for group in groups.values() for case in group]
        kept, dropped = sweep.filter_plan(
            cases, {"absent_paths": ["M5.Sprite"], "absent_modules": []})
        self.assertEqual(kept, [])
        self.assertEqual(set(dropped.values()), {"not in this image"})

    def test_unit_plan_attaches_models_and_rewrites_constructor_buses(self):
        rows = [
            dict(module="unit", **{"class": "HbridgeUnit"}, name="HbridgeUnit",
                 kind="constructor", params="i2c:I2C; address:int=0x20", doc="",
                 source="m5stack/libs/unit/hbridge.py:47"),
            dict(module="unit", **{"class": "HbridgeUnit"}, name="set_speed",
                 kind="method", params="speed:int=1", doc="",
                 source="m5stack/libs/unit/hbridge.py:60"),
            dict(module="unit", **{"class": "RGBUnit"}, name="RGBUnit",
                 kind="constructor", params="port; number:int=3", doc="",
                 source="m5stack/libs/unit/rgb.py:9"),
        ]
        groups, _ = sweep.generate(rows, {}, True, None, sweep.board_fixtures("cores3"))
        cases = [case for group in groups.values() for case in group]
        plan = sweep.unit_plan(cases, "cores3", sweep.board_fixtures("cores3"))
        by_key = {case["key"]: case for case in cases}
        constructor = by_key["unit.HbridgeUnit.HbridgeUnit"]
        method = by_key["unit.HbridgeUnit.set_speed"]
        self.assertEqual(constructor["unit_id"], "hbridge")
        self.assertEqual(method["ctor"], ["sweep_i2c", "32"])
        self.assertIsNotNone(method["unit_session"])
        self.assertEqual(plan["unit_by_class"]["HbridgeUnit"], "hbridge")
        rgb = by_key["unit.RGBUnit.RGBUnit"]
        self.assertNotIn("unit_id", rgb)
        self.assertTrue(rgb["skip_reason"].startswith("needs peripheral model"))

    def test_unit_session_addresses_are_disjoint(self):
        rows = [
            dict(module="unit", **{"class": cls}, name=cls, kind="constructor",
                 params="i2c:I2C; address:int", doc="", source=source)
            for cls, source in (
                ("Joystick2Unit", "m5stack/libs/unit/joystick2.py:1"),
                ("RollerCAN", "m5stack/libs/unit/rollercan.py:1"),
                ("HbridgeUnit", "m5stack/libs/unit/hbridge.py:1"),
                ("IDUnit", "m5stack/libs/unit/id.py:1"),
                ("BPSUnit", "m5stack/libs/unit/bps.py:1"),
            )
        ]
        groups, _ = sweep.generate(rows, {}, True, None, sweep.board_fixtures("cores3"))
        cases = [case for group in groups.values() for case in group]
        plan = sweep.unit_plan(cases, "cores3", sweep.board_fixtures("cores3"))
        units = {unit["id"]: unit for unit in json.loads(
            sweep.UNIT_CATALOG.read_text())["units"]}
        profiles = json.loads(sweep.UNIT_PROFILES.read_text())["units"]
        for session in plan["sessions"]:
            seen = set()
            for unit_id in session["units"]:
                addresses = sweep._unit_addresses(
                    unit_id, units[unit_id], profiles.get(unit_id) or {})
                self.assertFalse(seen & addresses, (session["index"], unit_id))
                seen |= addresses
        joystick = sweep._unit_addresses(
            "joystick2", units["joystick2"], profiles["joystick2"])
        self.assertEqual(joystick, {0x63, 0x64})
        self.assertTrue(all(session["units"] == ["bps"]
                            for session in plan["sessions"]
                            if "bps" in session["units"]))
        self.assertEqual(sweep._unit_default_address(
            "dof10", units["dof10"], profiles["dof10"]), 0x68)
        self.assertEqual(sweep._unit_default_address(
            "mini-imu-pro", units["mini-imu-pro"], profiles["mini-imu-pro"]), 0x68)

    def test_isolation_sort_keeps_module_groups(self):
        cases = [
            {"id": "z", "module": "M5", "class": "", "chain": False},
            {"id": "a", "module": "json", "class": "", "chain": False},
            {"id": "b", "module": "json", "class": "", "chain": False},
            {"id": "c", "module": "chain", "class": "", "chain": True},
            {"id": "d", "module": "M5", "class": "", "chain": False},
        ]
        ordered = sorted(cases, key=lambda case: sweep.resume_sort_key(case, "a"))
        self.assertEqual([row["id"] for row in ordered], ["a", "d", "z", "c", "b"])
        self.assertEqual([row["module"] for row in ordered],
                         ["json", "M5", "M5", "chain", "json"])

    def test_display_new_is_the_i2c_constructor(self):
        rows = [
            dict(module="unit", **{"class": "OLEDUnit"}, name="OLEDUnit",
                 kind="class", params="", doc="", source="m5stack/libs/unit/oled.py:15"),
            dict(module="unit", **{"class": "OLEDUnit"}, name="__new__",
                 kind="method", params="i2c:I2C | PAHUBUnit; address:int=0x3C",
                 doc="", source="m5stack/libs/unit/oled.py:34"),
            dict(module="unit", **{"class": "OLEDUnit"}, name="show",
                 kind="method", params="", doc="", source="m5stack/libs/unit/oled.py:80"),
        ]
        groups, _ = sweep.generate(rows, {}, True, None, sweep.board_fixtures("cores3"))
        cases = [case for group in groups.values() for case in group]
        plan = sweep.unit_plan(cases, "cores3", sweep.board_fixtures("cores3"))
        show = next(case for case in cases if case["key"] == "unit.OLEDUnit.show")
        self.assertEqual(show["unit_id"], "oled")
        self.assertEqual(show["ctor"], ["sweep_i2c", "60"])
        self.assertEqual(plan["unit_by_class"]["OLEDUnit"], "oled")

    def test_only_i2c_drivers_get_an_i2c_model(self):
        rows = [
            ("ACSSRModbusUnit", "acssr", ["uart"], ["UART"]),
            ("CardKBUART", "cardkb", ["uart"], ["UART"]),
            ("CardKBESPNOW", "cardkb", ["espnow"], ["object"]),
            ("Roller485", "roller485", ["bus"], [""]),
            ("RollerCAN", "rollercan", ["bus"], [""]),
            ("RollerI2C", "roller485", ["i2c", "address"], ["I2C", "int"]),
            ("CardKBI2C", "cardkb", ["i2c", "address"], ["I2C", "int"]),
        ]
        cases = []
        for cls, stem, names, types in rows:
            cases.append({
                "module": "unit", "class": cls, "name": cls, "kind": "constructor",
                "names": names, "param_types": types, "ctor_names": [],
                "ctor_types": [], "source": f"m5stack/libs/unit/{stem}.py:1",
                "key": "unit." + cls, "id": cls, "args": [], "ctor": None,
            })
        plan = sweep.unit_plan(cases, "cores3", sweep.board_fixtures("cores3"))
        by_class = {case["class"]: case for case in cases}
        for cls, transport in (("ACSSRModbusUnit", "Modbus"),
                               ("CardKBUART", "UART"),
                               ("CardKBESPNOW", "ESP-NOW"),
                               ("Roller485", "RS485"),
                               ("RollerCAN", "CAN")):
            self.assertEqual(by_class[cls]["skip_reason"],
                             f"needs peripheral model: {transport} peer")
            self.assertNotIn("unit_id", by_class[cls])
        self.assertEqual(by_class["RollerI2C"]["unit_id"], "roller485")
        self.assertEqual(by_class["CardKBI2C"]["unit_id"], "cardkb")
        self.assertEqual(plan["unit_by_class"]["RollerI2C"], "roller485")

    def test_board_onboard_addresses_block_a_unit_session(self):
        rows = [
            dict(module="unit", **{"class": "DoF10Unit"}, name="DoF10Unit",
                 kind="constructor", params="i2c:I2C; address:int=0x68",
                 doc="", source="m5stack/libs/unit/dof10.py:1"),
        ]
        # M5GO v2.6 routes Port A to GPIO21/22, the same net as its on-board
        # MPU6886, so a Unit at 0x68 must be rejected.
        groups, _ = sweep.generate(rows, {}, True, None, sweep.board_fixtures("m5go-v26"))
        cases = [case for group in groups.values() for case in group]
        plan = sweep.unit_plan(cases, "m5go-v26", sweep.board_fixtures("m5go-v26"))
        self.assertEqual(plan["sessions"], [])
        self.assertEqual(cases[0]["skip_reason"],
                         "needs peripheral model: Unit conflicts with an on-board I2C address")

    def test_core2_separate_bus_allows_a_reused_unit_address(self):
        rows = [
            dict(module="unit", **{"class": "DoF10Unit"}, name="DoF10Unit",
                 kind="constructor", params="i2c:I2C; address:int=0x68",
                 doc="", source="m5stack/libs/unit/dof10.py:1"),
        ]
        # Core2 routes Port A to GPIO32/33 and the internal peers (MPU6886 at
        # 0x68) to GPIO21/22, so the same address is not a conflict.
        groups, _ = sweep.generate(rows, {}, True, None, sweep.board_fixtures("core2"))
        cases = [case for group in groups.values() for case in group]
        plan = sweep.unit_plan(cases, "core2", sweep.board_fixtures("core2"))
        self.assertTrue(plan["sessions"])
        self.assertNotIn("skip_reason", cases[0])

    def test_batches_keep_module_and_chain_boundaries(self):
        def case(cid, module, chain=False):
            return {"id": cid, "module": module, "chain": chain}

        pending = [case("a", "json"), case("b", "json"), case("c", "M5"),
                   case("d", "chain", True), case("e", "chain", True)]
        batch = sweep.next_batch(pending, sweep.route_key(pending[0]), 150)
        self.assertEqual([row["id"] for row in batch], ["a", "b"])
        batch = sweep.next_batch(pending[2:], sweep.route_key(pending[2]), 150)
        self.assertEqual([row["id"] for row in batch], ["c"])
        batch = sweep.next_batch(pending[3:], sweep.route_key(pending[3]), 150)
        self.assertEqual([row["id"] for row in batch], ["d"])

    def test_session_recovers_a_404_evicted_base(self):
        import io
        import tempfile
        from types import SimpleNamespace
        from unittest import mock as umock
        from urllib.error import HTTPError

        calls = {"sessions": 0, "refresh": 0}
        firmware = {"firmware_id": "a" * 64, "sha256": "b" * 64}

        class FakeService:
            def call(self, path, body=None, **kwargs):
                if path == "/sessions" and body is None:
                    return {"sessions": []}
                if path == "/sessions":
                    calls["sessions"] += 1
                    if calls["sessions"] == 1:
                        detail = json.dumps({"error": {"code": "unknown_firmware"}}).encode()
                        raise HTTPError(path, 404, "Not Found", {}, io.BytesIO(detail))
                    return {"session_id": "s-1", "device_id": "cores3"}
                raise AssertionError(path)

        args = SimpleNamespace(device="cores3", runtime="esp32sim",
                               runtime_variant=None, out=Path(tempfile.mkdtemp()))
        old = sweep.time.sleep
        sweep.time.sleep = lambda _seconds: None
        try:
            with umock.patch.object(
                    sweep, "upload_firmware",
                    side_effect=lambda *_args: (calls.__setitem__("refresh", calls["refresh"] + 1)
                                                or firmware)) as refresh:
                path = sweep.session(FakeService(), args, firmware, args.out / "segment")
        finally:
            sweep.time.sleep = old
        self.assertEqual(path, "/sessions/s-1")
        self.assertEqual(calls, {"sessions": 2, "refresh": 1})
        refresh.assert_called_once()

    def test_reports_write_executable_denominator_and_share(self):
        import csv
        import tempfile

        cases = [
            dict(key="json.loads", module="json", **{"class": ""}, name="loads",
                 kind="function", action="pos", args=["'[]'"], names=[],
                 invalid=False, hardware=False, documented=False, ctor=None,
                 id="okcase"),
            dict(key="chain.KeyChain.run", module="chain", **{"class": "KeyChain"},
                 name="run", kind="method", action="pos", args=[], names=[],
                 invalid=False, hardware=True, documented=False, ctor=None,
                 id="skipcase", skip_reason="needs peripheral model: Chain responder"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            sweep.reports(out, cases, {}, {"okcase": ["invoke", "", "[]"]},
                          {"i2c": {"scl": 1, "sda": 2}, "gpio": [1, 2]})
            summary = json.loads((out / "summary.json").read_text())
            self.assertEqual((summary["planned"], summary["executable"],
                              summary["invoked"], summary["invoked_share"]),
                             (2, 1, 1, 1.0))
            with (out / "coverage.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            total = next(row for row in rows if row["callable"] == "(summary)")
            self.assertIn("executable=1", total["class"])
            self.assertIn("invoked_share=1.0000", total["class"])

    def test_chain_policy_uses_only_a_modeled_responder(self):
        rows = [dict(module="chain", **{"class": "KeyChain"}, name="get_button_status",
                     kind="method", params="", doc="")]
        groups, _ = sweep.generate(rows, {}, True)
        cases = [case for group in groups.values() for case in group]
        fixtures = sweep.board_fixtures("cores3")
        self.assertEqual(sweep.apply_chain_policy(cases, "cores3", fixtures), 0)
        self.assertEqual(cases[0]["skip_reason"],
                         "needs peripheral model: Chain responder")
        cases = [dict(cases[0])]
        cases[0].pop("skip_reason", None)
        self.assertEqual(sweep.apply_chain_policy(
            cases, "chain-captain", sweep.board_fixtures("chain-captain")), 1)
        self.assertTrue(cases[0]["chain"])
        self.assertNotIn("skip_reason", cases[0])

    def test_resolution_failures_classify_by_blocker(self):
        case = dict(module="unit", **{"class": "AccelUnit"}, name="get_accel",
                    kind="method", action="pos", args=[], invalid=False,
                    hardware=True, documented=False, ctor=["sweep_i2c"])
        self.assertEqual(sweep.classify(case, "resolve", "UnitError",
                                        "A unit maybe not connect"),
                         "needs peripheral model")
        self.assertEqual(sweep.classify(case, "resolve", "AttributeError",
                                        "'NoneType' object has no attribute 'scan'"),
                         "needs peripheral model")
        self.assertEqual(sweep.classify(case, "resolve", "OSError",
                                        "sweep fixture sweep_i2c: unavailable"),
                         "needs bus fixture")
        self.assertEqual(sweep.classify(case, "resolve", "ValueError",
                                        "invalid pin"),
                         "invalid pin fixture")

    def test_guest_builds_the_receiver_with_the_bus_fixture(self):
        made = []

        class Bus:
            def scan(self):
                return [0x44]

        class I2C:
            def __init__(self, bus, scl=None, sda=None, freq=None):
                self.pins = (scl, sda)
                made.append(self)

            def scan(self):
                return [0x44]

        class Pin:
            OUT = 1

            def __init__(self, number, mode=None):
                self.number = number

        class ENVUnit:
            def __init__(self, i2c, kind=3):
                self.i2c = i2c
                self.kind = kind

            def read_temperature(self):
                return self.i2c.scan()[0]

        machine = type("machine", (), {"I2C": I2C, "Pin": Pin})
        unit = type("unit", (), {"ENVUnit": ENVUnit})
        case = dict(key="unit.ENVUnit.read_temperature", module="unit",
                    **{"class": "ENVUnit"}, name="read_temperature", kind="method",
                    action="pos", args=[], names=[], invalid=False,
                    hardware=True, documented=False, ctor=["sweep_i2c", "3"])
        case["id"] = "fixturecase"
        records = []
        real_import = __import__
        builtins = dict(__builtins__) if isinstance(__builtins__, dict) else dict(vars(__builtins__))
        fakes = {"machine": machine, "unit": unit}

        def fake_import(name, *args):
            return fakes[name] if name in fakes else real_import(name, *args)

        builtins["__import__"] = fake_import
        exec(sweep.GUEST, {"CASES": [[case[field] for field in (
            "id", "module", "class", "name", "kind", "action", "args", "names", "ctor")]],
            "FIXTURES": {"i2c": {"id": 0, "scl": 2, "sda": 1}, "gpio": [2, 1]},
            "print": records.append, "__builtins__": builtins})
        result = json.loads(next(line for line in records
                                 if line.strip().startswith("SWEEP_RESULT "))[len("SWEEP_RESULT "):])
        self.assertEqual(result[:3], ["fixturecase", "invoke", ""])
        self.assertEqual(len(made), 1)
        self.assertEqual(made[0].pins[0].number, 2)


class ProbeTest(unittest.TestCase):
    def _run_probe(self, modules, paths, fakes):
        records = []
        real_import = __import__
        builtins = dict(__builtins__) if isinstance(__builtins__, dict) else dict(vars(__builtins__))

        def fake_import(name, *args):
            if name in fakes:
                value = fakes[name]
                if isinstance(value, Exception):
                    raise value
                return value
            return real_import(name, *args)

        builtins["__import__"] = fake_import
        exec(sweep.IMAGE_GUEST, {"MODULES": modules, "PATHS": paths,
                                 "print": records.append, "__builtins__": builtins})
        entries = []
        for record in records:
            for line in record.splitlines():
                if "IMAGE " in line:
                    entries.append(json.loads(line.split("IMAGE ", 1)[1]))
        return entries

    def test_resolver_maps_lv_and_imports_the_submodule(self):
        from types import SimpleNamespace

        arc = SimpleNamespace(MODE=SimpleNamespace(NORMAL="NORMAL"))
        lvgl = SimpleNamespace(arc=arc)
        pkg = SimpleNamespace()
        sub = SimpleNamespace(Thing=object)

        def fake_import(name, *args):
            if name == "lvgl":
                return lvgl
            if name == "pkg":
                return pkg
            if name == "pkg.sub":
                pkg.sub = sub
                return sub
            raise ImportError(name)

        namespace = {}
        exec(sweep.RESOLVE, {"__import__": fake_import}, namespace)
        resolve = namespace["resolve"]
        self.assertIs(resolve("lv.arc.MODE"), arc.MODE)
        self.assertIs(resolve("pkg.sub.Thing"), sub.Thing)
        # The sweep and the probe must share one resolver.
        self.assertIn("def resolve(path):", sweep.GUEST)
        self.assertIn("def resolve(path):", sweep.IMAGE_GUEST)

    def test_probe_import_error_is_absence_but_runtime_error_is_unknown(self):
        from types import SimpleNamespace

        pkg = SimpleNamespace(Thing=object)
        fakes = {"bad": RuntimeError("init failed"), "gone": ImportError("absent"),
                 "pkg": pkg}
        entries = self._run_probe(["bad", "gone", "pkg"],
                                  [["pkg", "Thing"], ["pkg", "Missing"]], fakes)
        by_module = {entry["module"]: entry for entry in entries if "module" in entry}
        by_path = {entry["path"]: entry for entry in entries if "path" in entry}
        self.assertFalse(by_module["bad"].get("absent"))
        self.assertIn("init failed", by_module["bad"]["error"])
        self.assertTrue(by_module["gone"].get("absent"))
        self.assertTrue(by_path["pkg.Thing"]["present"])
        self.assertTrue(by_path["pkg.Missing"].get("absent"))

    def test_filter_keeps_modules_with_probe_errors(self):
        rows = [
            dict(module="bad", **{"class": ""}, name="Wobbly", kind="class",
                 params="", doc=""),
            dict(module="gone", **{"class": ""}, name="Missing", kind="class",
                 params="", doc=""),
        ]
        groups, _ = sweep.generate(rows, {}, True)
        cases = [case for group in groups.values() for case in group]
        image = {"absent_modules": ["gone"], "absent_paths": [],
                 "probe_errors": {"bad": "init failed"}}
        kept, dropped = sweep.filter_plan(cases, image)
        self.assertEqual([case["key"] for case in kept], ["bad.Wobbly"])
        self.assertEqual(list(dropped), ["gone.Missing"])

    def test_excluded_modules_are_never_probed(self):
        cases = [{"module": "unit"}, {"module": "chain"}]
        scope = sweep.probe_scope(cases, None, ["chain"])
        self.assertEqual([case["module"] for case in scope], ["unit"])
        self.assertEqual([case["module"] for case in sweep.probe_scope(cases, ["unit"], [])],
                         ["unit"])


class ResumeTest(unittest.TestCase):
    def test_batch_limit_resets_when_a_batch_completes(self):
        self.assertEqual(sweep.batch_limit_after(1, 150, [], False), 150)
        self.assertEqual(sweep.batch_limit_after(1, 150, ["case"], False), 1)
        self.assertEqual(sweep.batch_limit_after(150, 150, [], True), 150)

    def test_changed_identity_moves_the_checkpoint_before_the_manifest(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            identity = {"base_sha256": "f", "device": "board", "runtime": "esp32sim",
                        "runtime_variant": None, "runner_sha256": "r1",
                        "fixtures_sha256": "x", "probe_sha256": "p"}
            checkpoint = {"case": ["invoke", "", "0"]}
            (out / "input.json").write_text(json.dumps(identity))
            (out / "checkpoint.json").write_text(json.dumps(checkpoint))
            self.assertEqual(sweep.resume_checkpoint(out, identity, dict(checkpoint)),
                             checkpoint)
            self.assertTrue((out / "checkpoint.json").exists())

            changed = dict(identity, fixtures_sha256="y")
            self.assertEqual(sweep.resume_checkpoint(out, changed, dict(checkpoint)), {})
            self.assertFalse((out / "checkpoint.json").exists())
            archive = list(out.glob("checkpoint-replaced-*.json"))
            self.assertEqual(len(archive), 1)
            self.assertEqual(json.loads(archive[0].read_text()), checkpoint)
            self.assertEqual(json.loads((out / "input.json").read_text()), changed)

    def test_missing_manifest_is_an_identity_mismatch(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            identity = {"base_sha256": "f", "device": "board", "runtime": "esp32sim",
                        "runtime_variant": None, "runner_sha256": "r1",
                        "fixtures_sha256": "x", "probe_sha256": "p"}
            checkpoint = {"case": ["invoke", "", "0"]}
            (out / "checkpoint.json").write_text(json.dumps(checkpoint))
            self.assertEqual(sweep.resume_checkpoint(out, identity, dict(checkpoint)), {})
            self.assertFalse((out / "checkpoint.json").exists())
            self.assertEqual(len(list(out.glob("checkpoint-replaced-*.json"))), 1)
            self.assertTrue((out / "input.json").exists())


class CliTest(unittest.TestCase):
    def test_plan_only_no_image_probe_and_excluded_modules(self):
        import subprocess
        import sys
        import tempfile

        header = "module,class,name,kind,params,returns,source,doc,boards_included,notes\n"
        rows = (
            "json,,loads,function,s:str='[]',None,,,,\n"
            "unit,ENVUnit,ENVUnit,constructor,i2c,None,,,,\n"
            "unit,ENVUnit,getValue,method,,None,,,,\n"
            "chain,KeyChain,KeyChain,constructor,bus:ChainBus; device_id:int,None,,,,\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            inventory = Path(tmp) / "inventory"
            (inventory / "boards").mkdir(parents=True)
            (inventory / "parameter-matrix.md").write_text("")
            (inventory / "boards" / "comboboard.csv").write_text(header + rows)
            out = Path(tmp) / "out"
            out.mkdir()
            image = {"schema": 2, "device": "comboboard", "sha256": "f",
                     "probe_sha256": sweep.probe_hash(),
                     "names": {"json": ["loads"], "unit": []},
                     "absent_modules": ["chain"], "absent_paths": ["unit.ENVUnit"],
                     "probe_errors": {}, "unknown": 0, "partial": False}
            (out / "image.json").write_text(json.dumps(image))
            (out / "image-skips.json").write_text("{}")
            command = [sys.executable, str(Path(sweep.__file__)),
                       "--inventory", str(inventory), "--device", "comboboard",
                       "--out", str(out), "--plan-only", "--no-source-root",
                       "--exclude-module", "chain"]
            subprocess.run(command, check=True, capture_output=True)
            plan = json.loads((out / "plan.json").read_text())
            keys = {case["key"] for case in plan}
            self.assertIn("json.loads", keys)
            self.assertIn("chain.KeyChain.KeyChain", keys)
            self.assertNotIn("unit.ENVUnit.getValue", keys)
            self.assertTrue((out / "image-skips.json").exists())

            subprocess.run(command + ["--no-image-probe"], check=True, capture_output=True)
            plan = json.loads((out / "plan.json").read_text())
            keys = {case["key"] for case in plan}
            self.assertIn("unit.ENVUnit.getValue", keys)
            self.assertFalse((out / "image-skips.json").exists())

    def test_reproducer_carries_the_fixture_setup(self):
        import csv
        import tempfile

        case = dict(key="json.loads", module="json", **{"class": ""}, name="loads",
                    kind="function", action="pos", args=["'[]'"], names=[],
                    invalid=False, hardware=False, documented=False, ctor=None)
        case["id"] = "reprocase"
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            sweep.reports(out, [case], {},
                          {"reprocase": ["invoke", "", "[]"],
                           "orphan": ["invoke", "", "1"]},
                          {"i2c": {"scl": 1, "sda": 2}, "gpio": [1, 2]})
            with (out / "results.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            self.assertIn("FIXTURES = ", rows[0]["repro"])
            self.assertIn("'sda': 2", rows[0]["repro"])
            with (out / "coverage.csv").open() as stream:
                coverage = list(csv.DictReader(stream))
            orphan = next(row for row in coverage
                          if row["callable"].startswith("(checkpointed outside"))
            self.assertEqual((orphan["planned"], orphan["attempted"]),
                             ("1", "1"))
            self.assertEqual(json.loads((out / "unplanned-checkpoint.json").read_text()),
                             {"orphan": ["invoke", "", "1"]})

    def test_skip_reason_removes_stale_image_report(self):
        import subprocess
        import sys
        import tempfile

        header = "module,class,name,kind,params,returns,source,doc,boards_included,notes\n"
        rows = ("json,,loads,function,s:str='[]',None,,,,\n"
                "unit,ENVUnit,ENVUnit,constructor,i2c,None,,,,\n")
        with tempfile.TemporaryDirectory() as tmp:
            inventory = Path(tmp) / "inventory"
            (inventory / "boards").mkdir(parents=True)
            (inventory / "parameter-matrix.md").write_text("")
            (inventory / "boards" / "comboboard.csv").write_text(header + rows)
            out = Path(tmp) / "out"
            out.mkdir()
            (out / "image-skips.json").write_text("{}")
            subprocess.run([sys.executable, str(Path(sweep.__file__)),
                            "--inventory", str(inventory), "--device", "comboboard",
                            "--out", str(out), "--skip-reason", "blocked",
                            "--no-source-root"],
                           check=True, capture_output=True)
            self.assertFalse((out / "image-skips.json").exists())

    def test_source_root_is_required_unless_explicitly_disabled(self):
        import subprocess
        import sys
        import tempfile

        header = "module,class,name,kind,params,returns,source,doc,boards_included,notes\n"
        with tempfile.TemporaryDirectory() as tmp:
            inventory = Path(tmp) / "inventory"
            (inventory / "boards").mkdir(parents=True)
            (inventory / "parameter-matrix.md").write_text("")
            (inventory / "boards" / "comboboard.csv").write_text(
                header + "json,,loads,function,s:str='[]',None,,,,\n")
            out = Path(tmp) / "out"
            out.mkdir()
            command = [sys.executable, str(Path(sweep.__file__)),
                       "--inventory", str(inventory), "--device", "comboboard",
                       "--out", str(out), "--plan-only"]
            failed = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(failed.returncode, 0)
            self.assertIn("--source-root is required", failed.stderr)
            passed = subprocess.run(command + ["--no-source-root"],
                                    capture_output=True, text=True)
            self.assertEqual(passed.returncode, 0, passed.stderr)
            self.assertIn("SOURCE_ROOT_DISABLED", passed.stdout)

    def test_unplanned_checkpoint_keeps_its_evidence_zip(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            segment = out / "session-orphan"
            segment.mkdir()
            (segment / "evidence.zip").write_bytes(b"zip")
            (out / "evidence-index.json").write_text(json.dumps({"orphan": "session-orphan"}))
            case = dict(key="json.loads", module="json", **{"class": ""}, name="loads",
                        kind="function", action="pos", args=["'[]'"], names=[],
                        invalid=False, hardware=False, documented=False, ctor=None)
            case["id"] = "reprocase"
            sweep.reports(out, [case], {},
                          {"orphan": ["invoke", "", "0"]},
                          {"i2c": {"scl": 1, "sda": 2}, "gpio": [1, 2]})
            self.assertTrue((segment / "evidence.zip").exists())
            self.assertEqual(len(json.loads((out / "unplanned-checkpoint.json").read_text())), 1)


if __name__ == "__main__":
    unittest.main()
