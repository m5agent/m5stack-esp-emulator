import json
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
        image = {"names": {"modbus": ["ModbusRTUMaster"]}, "absent_modules": ["usb"]}
        kept, dropped = sweep.filter_plan(cases, image)
        self.assertEqual([case["key"] for case in kept], ["modbus.ModbusRTUMaster"])
        self.assertEqual(set(dropped.values()), {"not in this image"})
        self.assertEqual(sweep.image_skips(dropped), {"modbus": 1, "usb": 1})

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


if __name__ == "__main__":
    unittest.main()
