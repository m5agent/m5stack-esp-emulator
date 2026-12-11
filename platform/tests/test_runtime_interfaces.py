#!/usr/bin/env python3
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "platform/tools"))
from runtime_interfaces import build_interfaces, case_interfaces


class RuntimeInterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = build_interfaces()

    def test_every_simulated_model_has_runtime_evidence(self):
        models = self.payload["models"]
        simulated = {
            model_id
            for model_id, model in models.items()
            if model["status"] == "simulated"
        }
        missing = sorted(
            model_id for model_id in simulated
            if not models[model_id]["evidence_cases"]
        )
        self.assertEqual(missing, [])

    def test_button_does_not_inherit_imu_qom_interface(self):
        interfaces = self.payload["models"]["gpio-button"]["interfaces"]
        self.assertTrue(interfaces)
        self.assertFalse(
            any(
                item.get("adapter") == "qmp-qom"
                and "bmi270" in item.get("path", "")
                for item in interfaces
            )
        )

    def test_case_interface_collection_preserves_full_case_evidence(self):
        interfaces = self.payload["devices"]["sticks3"]["case_interfaces"][
            "sticks3-peripherals"
        ]
        self.assertTrue(
            any(
                item.get("adapter") == "qmp-qom"
                and item.get("path") == "/machine/bmi270"
                for item in interfaces
            )
        )
        self.assertTrue(
            any(item.get("adapter") == "qmp-input" for item in interfaces)
        )

    def test_bmi270_exposes_qom_inputs(self):
        model = self.payload["models"]["bmi270"]
        properties = {
            item["property"]
            for item in model["interfaces"]
            if item["adapter"] == "qmp-qom"
            and item["direction"] == "input"
        }
        self.assertTrue(
            {"accel-x", "accel-y", "accel-z", "gyro-x", "gyro-y", "gyro-z"}
            <= properties
        )

    def test_audio_exposes_pcm_input_and_output(self):
        speaker_directions = {
            item["direction"]
            for item in self.payload["models"]["es8311"]["interfaces"]
            if item.get("format") == "pcm-s16le"
        }
        microphone_directions = {
            item["direction"]
            for item in self.payload["models"]["es7210"]["interfaces"]
            if item.get("format") == "pcm-s16le"
        }
        self.assertIn("output", speaker_directions)
        self.assertIn("input", microphone_directions)

    def test_interfaces_are_json_serializable(self):
        encoded = json.dumps(self.payload)
        decoded = json.loads(encoded)
        catalog = json.loads((ROOT / "platform/peripherals/catalog.json").read_text())
        self.assertEqual(set(decoded["models"]), set(catalog["models"]))
        self.assertEqual(set(decoded["devices"]), set(catalog["devices"]))
        self.assertEqual(decoded["model_count"], len(catalog["models"]))
        self.assertEqual(decoded["device_count"], len(catalog["devices"]))
    def test_device_case_groups_are_resolved(self):
        stackchan = self.payload["devices"]["stackchan"]
        self.assertEqual(len(stackchan["matrix"]), 8)
        self.assertEqual(
            {case["machine"] for case in stackchan["matrix"]},
            {"m5stackchan"},
        )
        tab5 = self.payload["devices"]["tab5"]
        self.assertEqual(len(tab5["external"]), 18)
        external_cases = {case["id"] for case in tab5["external"]}
        self.assertIn("tab5-usb-msc-device-service", external_cases)
        self.assertIn("tab5-native-hosted-ble", external_cases)
        self.assertIn("tab5-csi-esp-video-isp", external_cases)
        self.assertEqual(tab5["case_models"]["tab5-usb-msc-device-service"], ["usb-host-p4-dwc"])
        self.assertEqual(tab5["case_models"]["tab5-csi-sc2356"], ["sc2356"])
        self.assertEqual(tab5["case_models"]["tab5-csi-esp-video-isp"], ["sc2356", "esp32p4-isp"])
        self.assertEqual(tab5["case_models"]["tab5-native-board-state"],
                         ["ina226", "rx8130", "bmi270", "pi4ioe5v6408"])
        self.assertEqual(tab5["case_models"]["tab5-native-audio"], ["es7210", "es8388", "ns4150b"])
        self.assertEqual(tab5["case_models"]["tab5-native-port-a-units"],
                         ["unit-joystick2", "unit-ncir2", "unit-4relay"])
        self.assertEqual(tab5["case_models"]["tab5-sdmmc-slot0"], ["sd-card"])
        self.assertEqual(tab5["case_models"]["tab5-native-st7123"], ["touch-st7123"])
        self.assertEqual(tab5["case_models"]["tab5-native-standby-latch"], ["tab5-standby-latch"])
        self.assertEqual(tab5["case_models"]["tab5-st7123"], ["touch-st7123"])
        self.assertEqual(tab5["case_models"]["tab5-st7123-power-latch"], ["tab5-standby-latch"])
        self.assertIn(
            "stackchan-peripherals",
            stackchan["case_models"],
        )

    def test_model_interfaces_include_all_device_local_cases(self):
        model_cases = set(self.payload["models"]["pcf8563"]["evidence_cases"])
        self.assertTrue(
            {
                "cores3-peripherals",
                "stackchan-peripherals",
                "core2-peripherals",
            }
            <= model_cases
        )
        self.assertIn(
            "core2-peripherals",
            self.payload["devices"]["core2"]["case_interfaces"],
        )

    def test_runtime_sequence_interfaces_are_exposed(self):
        sequence = [
            item
            for item in self.payload["models"]["axp2101"]["interfaces"]
            if item.get("value_type") == "qom-sequence"
        ]
        self.assertTrue(sequence)
        self.assertTrue(
            any(item.get("case") == "cores3-power-transitions"
                for item in sequence)
        )
        self.assertIn("delay_seconds", sequence[0])
    def test_synchronized_qom_steps_are_exported(self):
        interfaces = case_interfaces(
            {
                "qom_steps": [
                    (
                        0,
                        "/machine/example",
                        "state",
                        "2",
                        "READY_FOR_STATE_2",
                    )
                ]
            }
        )
        self.assertEqual(
            interfaces[0]["wait_marker"],
            "READY_FOR_STATE_2",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
