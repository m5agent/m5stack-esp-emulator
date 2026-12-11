from __future__ import annotations

import copy
import hashlib
import json
import math
import unittest

from unit_runtime import (NATIVE_BOARD_I2C_PEERS, NATIVE_PORT_A_BOARD_ADDRESSES,
                          NATIVE_SERVOS8_HEX_FIELDS, UnitError, UnitRegistry,
                          native_register_fixture, scalar_value)
from _unit_host_control_evidence import CONTROL_WEB_CONTRACT
from _unit_host_sensor_evidence import SENSOR_WEB_CONTRACT


class UnitRuntimeContractTests(unittest.TestCase):
    def setUp(self):
        self.registry = UnitRegistry()

    def test_native_servos8_fixture_field_order(self):
        # Positional register blocks consumed by cli/src/port_a.rs::parse_servos8.
        self.assertEqual(list(NATIVE_SERVOS8_HEX_FIELDS.items()), [
            ("channel-modes-hex", 8), ("servo-angles-hex", 8),
            ("adc-values-hex", 16), ("rgb-hex", 64), ("pwm-hex", 8),
            ("timer-freq-hex", 4), ("uid-hex", 12), ("input-levels-hex", 8),
        ])

    def test_native_encoder_motor_fixture_field_order(self):
        self.assertEqual(
            native_register_fixture("encoder-motor-driver", {
                "encoder-count": -41, "motor-speed": 12, "input-current-a": 1.5,
                "input-voltage-mv": 5001, "input-voltage-adc": 3001}),
            "encoder-motor-driver,-41,12,1.5,5001,3001")
        self.assertEqual(
            native_register_fixture("encoder4-motor-driver", {
                "encoder-counts": [1, 2, 3, 4], "motor-speeds": [-5, 6, 7, 8],
                "input-current-a": 0.5, "input-voltage-mv": 12000,
                "input-voltage-adc": 1000}),
            "encoder4-motor-driver,1,2,3,4,-5,6,7,8,0.5,12000,1000")

    def test_native_port_a_uses_board_wiring_and_fails_closed(self):
        row = {"id": "external", "unit_id": "joystick2", "port_id": "port-a",
               "initial": {"x-position": 1234, "button-pressed": True}}
        for board, pins in (("core2", {"yellow": 32, "white": 33}),
                            ("corep4x", {"yellow": 18, "white": 16}),
                            ("cores3", {"yellow": 2, "white": 1})):
            with self.subTest(board=board):
                attachment, = self.registry.attachments(board, "esp32sim", [row])
                self.assertEqual(attachment["pins"], pins)
                self.assertEqual(attachment["initial"], row["initial"])
        for board, rows in (
            ("paperdiy", [row]),
            ("cores3", [{**row, "port_id": "port-b"}]),
            ("cores3", [{**row, "unit_id": "pir"}]),
        ):
            with self.subTest(board=board, rows=rows), self.assertRaises(UnitError) as caught:
                self.registry.attachments(board, "esp32sim", rows)
            self.assertEqual((caught.exception.code, caught.exception.status), ("units_not_supported", 409))

    def test_native_fire_and_m5go_reserve_the_onboard_imu(self):
        for board in ("fire-v26", "m5go-v26"):
            for unit in ("mini-imu", "dof6", "dof9", "dof10"):
                with self.subTest(board=board, unit=unit), self.assertRaises(UnitError) as caught:
                    self.registry.attachments(board, "esp32sim", [{
                        "id": "imu", "unit_id": unit, "port_id": "port-a",
                        "initial": {"imu-address": 0x68} if unit.startswith("dof") else {},
                    }])
                self.assertEqual(caught.exception.code, "unit_address_conflict")

    def test_native_separate_internal_bus_allows_reused_addresses(self):
        # Port A is a different net from the internal bus on these boards, so
        # a Unit may reuse the on-board address.
        for board in ("core2", "tough", "stickc", "stickc-plus", "stickc-plus2",
                      "atoms3", "atoms3r", "atoms3r-cam", "atoms3r-m12"):
            with self.subTest(board=board):
                attachment, = self.registry.attachments(board, "esp32sim", [{
                    "id": "imu", "unit_id": "dof9", "port_id": "port-a",
                    "initial": {"imu-address": 0x68},
                }])
                self.assertEqual(attachment["unit_id"], "dof9")
        # Cardputer-ADV's BMI270 is at 0x69 on the internal G8/G9 net.
        attachment, = self.registry.attachments("cardputer-adv", "esp32sim", [{
            "id": "bmi", "unit_id": "dof9", "port_id": "port-a",
            "initial": {"imu-address": 0x69},
        }])
        self.assertEqual(attachment["unit_id"], "dof9")

    def test_cardputer_adv_native_units_use_the_custom_connector(self):
        units = [
            {"id": unit_id, "unit_id": unit_id, "port_id": "custom"}
            for unit_id in ("joystick2", "env-iii", "tof4m", "cardkb")
        ]
        inventory = {unit["id"]: unit for unit in self.registry.inventory("cardputer-adv")["units"]}
        for attachment in self.registry.attachments("cardputer-adv", "esp32sim", units):
            with self.subTest(unit=attachment["unit_id"]):
                self.assertEqual(attachment["pins"], {"yellow": 2, "white": 1})
                self.assertEqual(inventory[attachment["unit_id"]]["host_admission"]["port_ids"], ["custom"])
        with self.assertRaises(UnitError) as caught:
            self.registry.attachments("cardputer-adv", "esp32sim", [{**units[0], "port_id": "ext"}])
        self.assertEqual((caught.exception.code, caught.exception.status), ("units_not_supported", 409))
        self.assertIn("port_id=custom", str(caught.exception))

    def test_native_port_a_reservations_match_shared_nets(self):
        def port_a(host):
            port = next((row for row in host["ports"] if row["id"] == "port-a"), None)
            if port is None:
                grove = [row for row in host["ports"] if row.get("visual_port") == "grove"]
                port = grove[0] if len(grove) == 1 else None
            return port

        expected = {}
        for board, (internal, devices) in NATIVE_BOARD_I2C_PEERS.items():
            port = port_a(self.registry.hosts[board])
            self.assertIsNotNone(port, board)
            pins = (port["pins"].get("yellow"), port["pins"].get("white"))
            expected[board] = tuple(sorted(devices)) if internal == pins else ()
        self.assertEqual(set(NATIVE_PORT_A_BOARD_ADDRESSES), {board for board, rows in expected.items() if rows})
        for board, rows in expected.items():
            self.assertEqual(tuple(NATIVE_PORT_A_BOARD_ADDRESSES.get(board, ())), rows, board)

    def test_native_joystick2_position_range_is_validated(self):
        with self.assertRaises(UnitError) as caught:
            self.registry.attachments("cores3", "esp32sim", [{
                "id": "stick", "unit_id": "joystick2", "port_id": "port-a",
                "initial": {"x-position": 5000},
            }])
        self.assertEqual(caught.exception.code, "invalid_unit_input")
        with self.assertRaises(UnitError):
            native_register_fixture("joystick2", {"y-position": -4097})
        self.assertEqual(
            native_register_fixture("joystick2", {"x-position": 4096, "button-pressed": True}),
            "joystick2,4096,0,true")

    def test_native_port_a_accepts_a_single_custom_grove_port(self):
        for board, pins in (("stickc", {"yellow": 32, "white": 33}),
                            ("atoms3", {"yellow": 2, "white": 1}),
                            ("nanoc6", {"yellow": 2, "white": 1})):
            with self.subTest(board=board):
                attachment, = self.registry.attachments(
                    board, "esp32sim",
                    [{"id": "step", "unit_id": "step16", "port_id": "port-a"}])
                self.assertEqual(attachment["pins"], pins)
        inventory = {unit["id"]: unit for unit in self.registry.inventory("stickc")["units"]}
        self.assertTrue(inventory["step16"]["host_admission"]["admitted"])

    def test_native_port_a_shares_bus_only_for_distinct_addresses(self):
        joystick = {"id": "joystick", "unit_id": "joystick2", "port_id": "port-a"}
        relay = {"id": "relay", "unit_id": "4relay", "port_id": "port-a"}
        attachments = self.registry.attachments("cores3", "esp32sim", [joystick, relay])
        self.assertEqual([row["id"] for row in attachments], ["joystick", "relay"])
        self.assertEqual(attachments[0]["pins"], attachments[1]["pins"])
        with self.assertRaises(UnitError) as caught:
            self.registry.attachments("cores3", "esp32sim", [joystick, {**joystick, "id": "duplicate"}])
        self.assertEqual((caught.exception.code, caught.exception.status), ("unit_address_conflict", 409))

    def test_native_pahub_dip_address_respects_onboard_reservation(self):
        row = {"id": "hub", "unit_id": "pahub-v21", "port_id": "port-a",
               "initial": {"i2c-address": 0x75}}
        with self.assertRaises(UnitError) as caught:
            self.registry.attachments("basic-v27", "esp32sim", [row])
        self.assertEqual((caught.exception.code, caught.exception.status), ("unit_address_conflict", 409))
        self.assertEqual(len(self.registry.attachments("cores3", "esp32sim", [row])), 1)

    def test_native_pahub_rejects_read_only_initial_values(self):
        for field in ("channel-mask", "channel-writes", "i2c-address"):
            row = {"id": "hub", "unit_id": "pahub-v20", "port_id": "port-a",
                   "initial": {field: 1}}
            with self.subTest(field=field), self.assertRaises(UnitError) as caught:
                self.registry.attachments("cores3", "esp32sim", [row])
            self.assertEqual(caught.exception.code, "invalid_unit_input")

    def test_native_pahub_child_cannot_reuse_the_hub_upstream_address(self):
        # ENV-III's QMP6988 answers 0x70, the PaHub default. The TCA9548A does
        # not isolate the hub from the selected channel, so both devices would
        # answer; the child must use a hub DIP address that does not collide.
        # ENV admission arrives with a later batch; the topology rule is here.
        self.registry.profiles["env-iii"]["esp32sim_hosts"] = ("cores3",)
        for hub_first in (True, False):
            hub = {"id": "hub", "unit_id": "pahub-v21", "port_id": "port-a"}
            env3 = {"id": "env3", "unit_id": "env-iii", "port_id": "channel-3", "parent_id": "hub"}
            rows = [hub, env3] if hub_first else [env3, hub]
            with self.subTest(hub_first=hub_first), self.assertRaises(UnitError) as caught:
                self.registry.attachments("cores3", "esp32sim", rows)
            self.assertEqual((caught.exception.code, caught.exception.status), ("unit_address_conflict", 409))
            self.assertIn("PaHub", caught.exception.message)
            self.assertIn("DIP", caught.exception.message)

    def test_native_pahub_upstream_conflicts_name_the_hub(self):
        self.registry.profiles["env-iii"]["esp32sim_hosts"] = ("cores3",)
        hub = {"id": "hub", "unit_id": "pahub-v20", "port_id": "port-a"}
        root = {"id": "env", "unit_id": "env-iii", "port_id": "port-a"}
        for rows in ([hub, root], [root, hub]):
            with self.subTest(rows=[row["id"] for row in rows]), self.assertRaises(UnitError) as caught:
                self.registry.attachments("cores3", "esp32sim", rows)
            self.assertEqual((caught.exception.code, caught.exception.status), ("unit_address_conflict", 409))
            self.assertIn("PaHub hub", caught.exception.message)

    def test_native_pahub_channels_isolate_equal_addresses(self):
        hub = {"id": "hub", "unit_id": "pahub-v20", "port_id": "port-a"}
        one = {"id": "first", "unit_id": "joystick2", "port_id": "channel-0", "parent_id": "hub"}
        two = {**one, "id": "second", "port_id": "channel-1"}
        rows = self.registry.attachments("cores3", "esp32sim", [one, hub, two])
        self.assertEqual([row["id"] for row in rows], ["hub", "first", "second"])
        self.assertEqual([row["channel"] for row in rows[1:]], [0, 1])
        with self.assertRaises(UnitError) as caught:
            self.registry.attachments("cores3", "esp32sim", [hub, one, {**two, "port_id": "channel-0"}])
        self.assertEqual((caught.exception.code, caught.exception.status), ("unit_address_conflict", 409))

    def test_native_inventory_reports_admission_on_both_boards(self):
        for board in ("core2", "cores3"):
            inventory = {unit["id"]: unit for unit in self.registry.inventory(board)["units"]}
            for unit in ("joystick2", "ncir2", "4relay"):
                with self.subTest(board=board, unit=unit):
                    admission = inventory[unit]["host_admission"]
                    self.assertTrue(admission["admitted"])
                    self.assertEqual(admission["runtime"], "esp32sim")
                    self.assertEqual(admission["port_ids"], ["port-a"])

    def test_full_visual_batch_has_explicit_runtime_boundaries(self):
        inventory = self.registry.inventory()
        self.assertEqual(len(inventory["units"]), 164)
        self.assertEqual(len(inventory["hosts"]), 37)



        for unit in inventory["units"]:
            self.assertIsInstance(unit["inputs"], dict)
            self.assertIsInstance(unit["outputs"], dict)
            self.assertEqual(unit["model_status"], unit["runtime"]["status"])
            self.assertEqual(unit["blocker"], unit["runtime"].get("blocker", ""))
            self.assertEqual(unit["research_snapshot"]["model_status"],
                             self.registry.units[unit["id"]].get("model_status"))
            if unit["runtime"]["status"] != "validated":
                self.assertTrue(unit["runtime"].get("blocker"), unit["id"])

    def test_unknown_and_unimplemented_units_cannot_create_fake_attachments(self):
        with self.assertRaises(UnitError) as caught:
            self.registry.attachments("cores3", "qemu", [{
                "id": "external", "unit_id": "not-a-product", "port_id": "port-a",
            }])
        self.assertEqual(caught.exception.code, "unknown_unit")
        self.registry.profiles["pir"]["status"] = "planned"
        with self.assertRaises(UnitError) as caught:
            self.registry.attachments("cores3", "qemu", [{
                "id": "external", "unit_id": "pir", "port_id": "port-a",
            }])
        self.assertEqual(caught.exception.code, "runtime_model_gap")

    def test_host_filtered_inventory_exposes_actual_port_admission(self):
        cores3 = {unit["id"]: unit for unit in self.registry.inventory("cores3")["units"]}
        env = cores3["env-iii"]["host_admission"]
        self.assertTrue(env["admitted"])
        self.assertEqual(env["port_ids"], ["port-a"])
        ports = {port["port_id"]: port for port in env["ports"]}
        self.assertEqual(ports["port-b"]["error"]["code"], "units_not_supported")
        self.assertFalse(ports["port-c"]["admitted"])
        self.assertEqual(cores3["8servos"]["host_admission"]["port_ids"], ["port-a"])
        servo_ports = {port["port_id"]: port for port in cores3["8servos"]["host_admission"]["ports"]}
        self.assertEqual(servo_ports["port-a"]["runtime"], "esp32sim")
        self.assertEqual(servo_ports["port-b"]["runtime"], "esp32sim")
        cardputer = {unit["id"]: unit for unit in self.registry.inventory("cardputer-adv")["units"]}
        step16 = cardputer["step16"]["host_admission"]
        self.assertTrue(step16["admitted"])
        self.assertEqual(step16["port_ids"], ["custom"])
        self.assertEqual(step16["ports"][0]["runtime"], "esp32sim")
        planned = cardputer["mini-pdm"]["host_admission"]
        self.assertFalse(planned["admitted"])
        self.assertNotIn("host_admission", self.registry.inventory()["units"][0])
        self.assertNotIn("host_admission", self.registry.unit("env-iii"))

    def test_host_admission_does_not_promote_planned_runtime(self):
        self.registry.profiles["env-iii"].pop("esp32sim_hosts", None)
        self.registry.profiles["env-iii"]["status"] = "planned"
        self.registry.profiles["env-iii"]["blocker"] = "missing controller"
        env = next(unit for unit in self.registry.inventory("cores3")["units"] if unit["id"] == "env-iii")
        self.assertFalse(env["host_admission"]["admitted"])
        self.assertEqual(env["host_admission"]["ports"][0]["error"], {
            "code": "units_not_supported", "message": "Unit has no native Port A model on this board",
        })

    def test_dial_audioplayer_media_is_scoped_and_creation_only(self):
        inventory = self.registry.inventory("dial")
        admitted = {
            unit["id"]: unit["host_admission"]["port_ids"]
            for unit in inventory["units"]
            if unit["host_admission"]["admitted"]
        }
        self.assertNotIn("audioplayer", admitted)
        attachment = self.registry.attachments("dial", "qemu", [{
            "id": "player", "unit_id": "audioplayer", "port_id": "port-b",
            "initial": {"media-track-count": 7},
        }])[0]
        self.assertEqual(attachment["pins"], {"yellow": 2, "white": 1})
        self.assertEqual(attachment["initial"], {"media-track-count": 7})
        with self.assertRaises(UnitError) as caught:
            self.registry.input_values("audioplayer", {"media-track-count": 8}, live=True)
        self.assertEqual(caught.exception.code, "unit_input_creation_only")
        for count in (-1, 65536, True):
            with self.subTest(count=count), self.assertRaises(UnitError):
                self.registry.input_values("audioplayer", {"media-track-count": count})

    def test_dial_wave_artifacts_freeze_order_and_track_count(self):
        tracks = ["b" * 64, "a" * 64]
        player = {"id": "player", "unit_id": "audioplayer", "port_id": "port-b"}
        attached, = self.registry.attachments("dial", "qemu", [
            {**player, "media_wav_artifact_ids": tracks},
        ])
        self.assertEqual(attached["media_wav_artifact_ids"], tracks)
        self.assertEqual(attached["initial"]["media-track-count"], 2)
        for extra in ({"initial": {"media-track-count": 1}}, {"media_wav_artifact_ids": []}):
            with self.assertRaises(UnitError) as error:
                self.registry.attachments("dial", "qemu", [
                    {**player, "media_wav_artifact_ids": tracks, **extra},
                ])
            self.assertEqual(error.exception.code, "invalid_unit_audio_media")
        with self.assertRaises(UnitError) as error:
            self.registry.attachments("dial", "qemu", [
                {**player, "media_wav_artifact_ids": tracks},
                {**player, "id": "other", "port_id": "port-a"},
            ])
        self.assertEqual(error.exception.code, "unit_audio_media_unsupported")

    def test_scroll_physical_source_is_distinct_from_read_only_logical_counter(self):
        unit = self.registry.unit("scroll")
        self.assertEqual(unit["interface"]["address_7bit"], [0x40])
        self.assertEqual(self.registry.input_values("scroll", {"source-count": -32768, "pressed": True}),
                         {"source-count": -32768, "pressed": True})
        self.assertEqual(self.registry.input_values("scroll", {"source-count": 32767}), {"source-count": 32767})
        for values in ({"source-count": -32769}, {"source-count": 32768}, {"source-count": True},
                       {"counter": 1}, {"increments": 1}, {"led-rgb": 0x123456}, {"ab-direction": 1}):
            with self.subTest(values=values), self.assertRaises(UnitError):
                self.registry.input_values("scroll", values)
        frozen = self.registry.freeze(["scroll"])
        self.assertEqual(frozen["profiles"]["scroll"]["state"]["counter"], {"property": "counter"})
        self.assertEqual(frozen["units"]["scroll"]["outputs"]["counter"]["minimum"], -(2**31))

    def test_scroll_program_metadata_preserves_exact_host_and_external_evidence_scope(self):
        profile = self.registry.profiles["scroll"]
        self.assertEqual(profile["model_completeness"], "partial")
        self.assertNotIn("host_validation", profile)
        self.assertEqual(set(profile["program_validation"]), {"cores3", "atoms3r", "sticks3", "stopwatch"})
        for host, validation in profile["program_validation"].items():
            with self.subTest(host=host):
                self.assert_external_validation(validation, host)
                self.assertEqual(validation["evidence_contract"], "same-guest-scroll-protocol-v1")
                self.assertEqual(validation["live_browser"], "PASS" if host == "cores3" else "NOT RUN")
                for field in ("firmware_sha256", "report_sha256", "evidence_sha256"):
                    self.assert_sha256(validation[field])
                self.assert_sha256(validation["session_id_sha256"])
                self.assertEqual(validation["runtime_proof_kind"], "macOS-proc_pidpath")
                self.assert_historical_path(validation["report"])
                if host == "cores3":
                    self.assert_historical_path(validation["live_browser_report"])
                    self.assert_sha256(validation["live_browser_report_sha256"])

    def test_attachment_caller_cannot_select_pins_or_qom_paths(self):
        for override in ({"pins": {"yellow": 0}}, {"qom_path": "/machine"}):
            with self.assertRaises(UnitError) as caught:
                self.registry.attachments("cores3", "qemu", [{
                    "id": "external", "unit_id": "button", "port_id": "port-a", **override,
                }])
            self.assertEqual(caught.exception.code, "invalid_units")

    def test_input_type_range_and_nonfinite_values_fail_closed(self):
        schema = {"type": "number", "minimum": -40, "maximum": 125}
        for value in (True, "24", None, math.nan, math.inf, -math.inf, 126, -41, 10**1000):
            with self.subTest(value=repr(value)[:40]), self.assertRaises(UnitError):
                scalar_value(value, schema, "temperature-c")
        self.assertEqual(scalar_value(24.5, schema, "temperature-c"), 24.5)
        with self.assertRaises(UnitError):
            scalar_value(1, {"type": "boolean"}, "pressed")

    def test_readback_is_queried_from_controller_not_echoed_initial_state(self):
        attachments = [{
            "id": "button1", "unit_id": "button", "port_id": "port-a",
            "initial": {"pressed": True},
        }]
        calls = []
        def read(path, prop):
            calls.append((path, prop))
            return {"pressed": False, "input-level": 1}.get(prop, 0)
        result = self.registry.state(attachments, read)
        self.assertIs(result[0]["properties"]["pressed"], False)
        self.assertEqual(calls, [
            ("/machine/units/button1", "pressed"),
            ("/machine/units/button1", "transactions"),
            ("/machine/units/button1", "read-bytes"),
            ("/machine/units/button1", "written-bytes"),
            ("/machine/units/button1", "input-events"),
            ("/machine/units/button1", "output-transitions"),
            ("/machine/units/button1", "input-level"),
        ])
        self.assertTrue(result[0]["available"])
        self.assertIs(attachments[0]["initial"]["pressed"], True)

    def test_qom_failure_stays_unavailable_and_preserves_reason(self):
        def read(path, prop):
            raise RuntimeError("model absent")
        result = self.registry.state([{"id": "relay1", "unit_id": "relay"}], read)
        self.assertFalse(result[0]["available"])
        self.assertEqual(result[0]["properties"], {})
        self.assertIn("model absent", result[0]["errors"]["output-level"])

    def test_confirmed_accessory_pin_table_is_not_a_mounted_connector(self):
        registry = copy.deepcopy(self.registry)
        registry.profiles["relay"].update(status="implemented", hosts=["cores3"])
        with self.assertRaises(UnitError) as caught:
            registry.attachments("cores3", "qemu", [{
                "id": "relay1", "unit_id": "relay", "port_id": "port-c",
            }])
        self.assertEqual(caught.exception.code, "unit_port_not_supported")

    def test_issue_unit_routes_and_controller_models_are_admitted(self):
        hat = self.registry.attachments("sticks3", "qemu", [{
            "id": "servo", "unit_id": "servo8-hat", "port_id": "hat",
        }])
        self.assertEqual(hat[0]["pins"], {"yellow": 8, "white": 0})
        servo = self.registry.attachments("cores3", "qemu", [{
            "id": "servo", "unit_id": "8servos", "port_id": "port-b",
        }])
        self.assertEqual(servo[0]["pins"], {"yellow": 9, "white": 8})
        sticks = self.registry.attachments("cores3", "qemu", [
            {"id": "hub", "unit_id": "hub", "port_id": "port-a"},
            {"id": "stick-a", "unit_id": "joystick2", "parent_id": "hub", "port_id": "grove-1"},
            {
                "id": "stick-b", "unit_id": "joystick2", "parent_id": "hub",
                "port_id": "grove-2", "initial": {"i2c-address": 0x64},
            },
        ])
        self.assertEqual([row["initial"].get("i2c-address") for row in sticks[1:]], [None, 0x64])
        nfc = self.registry.attachments("cores3", "qemu", [{
            "id": "nfc", "unit_id": "nfc", "port_id": "port-a",
        }])
        self.assertEqual(nfc[0]["pins"], {"yellow": 2, "white": 1})
        with self.assertRaises(UnitError) as caught:
            self.registry.attachments("cores3", "qemu", [{
                "id": "color", "unit_id": "color", "port_id": "port-b",
            }])
        self.assertEqual(caught.exception.code, "unit_port_not_supported")
        with self.assertRaises(UnitError) as caught:
            self.registry.attachments("sticks3", "qemu", [{
                "id": "env", "unit_id": "env-iii", "port_id": "hat",
            }])
        self.assertEqual(caught.exception.code, "unit_port_not_supported")
        with self.assertRaises(UnitError) as caught:
            self.registry.attachments("cores3", "qemu", [
                {"id": "hub", "unit_id": "hub", "port_id": "port-a"},
                {"id": "stick-a", "unit_id": "joystick2", "parent_id": "hub", "port_id": "grove-1"},
                {"id": "stick-b", "unit_id": "joystick2", "parent_id": "hub", "port_id": "grove-2"},
            ])
        self.assertEqual(caught.exception.code, "unit_address_conflict")

    def test_hub_children_share_real_pins_and_resolve_parent_first(self):
        attachments = self.registry.attachments("cores3", "qemu", [
            {"id": "env", "unit_id": "env-iii", "parent_id": "hub1", "port_id": "grove-1"},
            {"id": "ncir", "unit_id": "ncir", "parent_id": "hub1", "port_id": "grove-2"},
            {"id": "hub1", "unit_id": "hub", "port_id": "port-a"},
        ])
        self.assertEqual([row["id"] for row in attachments], ["hub1", "env", "ncir"])
        self.assertEqual(attachments[1]["pins"], attachments[0]["pins"])
        self.assertEqual(attachments[1]["visual_port"], "grove/grove-1")

    def test_hub_rejects_cycles_address_conflicts_and_gpio_contention(self):
        cases = [
            ([{"id": "hub1", "unit_id": "hub", "parent_id": "hub2", "port_id": "grove-1"},
              {"id": "hub2", "unit_id": "hub", "parent_id": "hub1", "port_id": "grove-1"}], "invalid_unit_topology"),
            ([{"id": "a", "unit_id": "ncir"}, {"id": "b", "unit_id": "ncir"}], "unit_address_conflict"),
            ([{"id": "a", "unit_id": "button"}, {"id": "b", "unit_id": "relay"}], "unit_bus_conflict"),
        ]
        for leaves, code in cases:
            if code != "invalid_unit_topology":
                leaves = [{"id": "hub1", "unit_id": "hub", "port_id": "port-a"}] + [
                    {**row, "parent_id": "hub1", "port_id": f"grove-{index + 1}"}
                    for index, row in enumerate(leaves)
                ]
            with self.subTest(code=code), self.assertRaises(UnitError) as caught:
                self.registry.attachments("cores3", "qemu", leaves)
            self.assertEqual(caught.exception.code, code)

    def test_session_contract_preserves_schema_after_catalog_changes(self):
        contract = self.registry.freeze(["button"])
        self.registry.units["button"]["inputs"]["pressed"]["type"] = "integer"
        self.registry.profiles["button"]["state"]["pressed"]["property"] = "different-model"
        frozen = UnitRegistry(contract=contract)
        self.assertEqual(frozen.input_values("button", {"pressed": True}), {"pressed": True})
        self.assertEqual(frozen.profiles["button"]["state"]["pressed"]["property"], "pressed")

    def test_adc_fixture_bytes_and_hash_are_frozen_with_the_unit_contract(self):
        contract = self.registry.freeze(["angle"])
        fixture = contract["fixtures"]["esp32s3-adc"]
        self.assertEqual(hashlib.sha256(fixture["raw_utf8"].encode()).hexdigest(), fixture["sha256"])
        self.assertEqual(contract["source_hashes"]["fixtures/esp32s3-adc-calibration.json"], fixture["sha256"])
        self.assertEqual(json.loads(fixture["raw_utf8"])["kind"], "synthetic-virtual-device-calibration")
        restored = UnitRegistry(contract=contract)
        self.assertEqual(restored.fixtures, contract["fixtures"])

    def test_explicit_historical_verifier_fails_when_archives_are_absent(self):
        import subprocess
        import sys
        import tempfile
        root = self.registry.root.parents[1]
        with tempfile.TemporaryDirectory(prefix="m5-missing-unit-evidence-") as temporary:
            result = subprocess.run([
                sys.executable, str(root / "tests/units/verify_historical_runtime_evidence.py"),
                "--evidence-root", temporary, "--suite", "scroll",
            ], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 1)
        self.assertIn("FileNotFoundError", result.stderr)
        self.assertIn("FAILED", result.stderr)

    def assert_sha256(self, value):
        self.assertIsInstance(value, str)
        self.assertRegex(value, r"^[a-f0-9]{64}$")

    def assert_historical_path(self, value):
        from pathlib import PurePosixPath
        self.assertIsInstance(value, str)
        path = PurePosixPath(value)
        self.assertTrue(value.startswith("docs/evidence/"), value)
        self.assertFalse(path.is_absolute(), value)
        self.assertNotIn("..", path.parts)
        self.assertNotIn("\\", value)
        self.assertEqual(path.as_posix(), value)
        self.assertFalse(any(ord(char) < 32 for char in value))

    def assert_external_validation(self, validation, host):
        # A pinned historical label is an auditable reference, never a current
        # execution result. The opt-in verifier checks the raw byte bindings.
        self.assertEqual(validation["evidence_storage"], "external")
        self.assertEqual(validation["validation_scope"], "historical-exact-runtime")
        commit = validation["evidence_commit"]
        self.assertRegex(commit, r"^[a-f0-9]{40}$")
        self.assertTrue(validation["archive_url"].startswith(
            f"https://github.com/m5agent/m5stack-esp-emulator/blob/{commit}/docs/evidence/") or
            validation["archive_url"].startswith(
            f"https://github.com/m5agent/m5stack-esp-emulator/tree/{commit}/docs/evidence/"))
        self.assertEqual(validation["device_id"], host)
        self.assertIn(host, self.registry.hosts)
        self.assertEqual(validation["runtime"], "qemu")
        self.assertEqual(validation["hardware"], "NOT RUN")
        self.assert_sha256(validation["runtime_binary_sha256"])

    def test_public_runtime_metadata_omits_raw_session_and_host_process_identifiers(self):
        def check(value):
            if isinstance(value, dict):
                for key, child in value.items():
                    self.assertNotIn(key, {"session_id", "pid", "worker_generation"})
                    if key == "session_id_sha256":
                        self.assert_sha256(child)
                    check(child)
            elif isinstance(value, list):
                for child in value:
                    check(child)
        check(self.registry.profiles)

    def test_all_guest_and_program_pass_labels_are_explicit_historical_references(self):
        checked = []
        for unit_id, profile in self.registry.profiles.items():
            guest = profile.get("guest_validation")
            records = ([guest] if guest else []) + list(profile.get("program_validation", {}).values())
            for validation in records:
                if validation.get("status") != "PASS":
                    continue
                with self.subTest(unit=unit_id, device=validation.get("device_id")):
                    self.assert_external_validation(validation, validation["device_id"])
                    if "report" in validation:
                        self.assert_historical_path(validation["report"])
                        self.assert_sha256(validation["report_sha256"])
                    for case in validation.get("cases", []):
                        self.assertEqual(case["device_id"], validation["device_id"])
                        self.assert_historical_path(case["report"])
                        self.assert_sha256(case["report_sha256"])
                        self.assertEqual(case["evidence_commit"], validation["evidence_commit"])
                        self.assertEqual(case["evidence_storage"], "external")
                        self.assertEqual(case["validation_scope"], "historical-exact-runtime")
                    checked.append((unit_id, validation["device_id"]))
        self.assertTrue(checked)

    def test_host_pass_metadata_binds_exact_identity_and_external_archive_references(self):
        checked = []
        for unit_id, profile in self.registry.profiles.items():
            for host_id, validation in profile.get("host_validation", {}).items():
                if validation["status"] != "PASS":
                    self.assertEqual(validation["status"], "NOT RUN")
                    self.assertTrue(validation.get("blocker"))
                    continue
                with self.subTest(unit=unit_id, host=host_id):
                    self.assert_external_validation(validation, host_id)
                    self.assertIn(host_id, profile["hosts"])
                    self.assert_sha256(validation["session_id_sha256"])
                    self.assertTrue(validation["firmware_flavor"])
                    self.assertEqual(validation["runtime_proof_kind"], "direct-pid")
                    self.assertEqual(validation["guest_controller"], "PASS")
                    self.assertEqual(validation["live_browser"], "PASS")
                    contract = validation.get("evidence_contract", "host-probe-dual-observer-v1")
                    self.assertIn(contract, {CONTROL_WEB_CONTRACT, SENSOR_WEB_CONTRACT, "host-probe-dual-observer-v1"})
                    for key in ("firmware_sha256", "report_sha256", "evidence_sha256", "batch_selection_sha256"):
                        self.assert_sha256(validation[key])
                    for key in ("report", "batch_selection"):
                        self.assert_historical_path(validation[key])
                    if contract in {CONTROL_WEB_CONTRACT, SENSOR_WEB_CONTRACT}:
                        self.assert_historical_path(validation["normalization_receipt"])
                        self.assert_sha256(validation["normalization_receipt_sha256"])
                    checked.append((unit_id, host_id))
        self.assertTrue(checked, "no host-local historical PASS references were checked")


if __name__ == "__main__":
    unittest.main()
