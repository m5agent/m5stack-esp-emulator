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


if __name__ == "__main__":
    unittest.main()
