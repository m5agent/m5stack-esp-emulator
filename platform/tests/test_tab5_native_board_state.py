import json
from pathlib import Path
import tempfile
from threading import RLock
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from device_service import Esp32SimDeviceSession
from device_service_errors import ServiceError


class Tab5NativeBoardStateTests(unittest.TestCase):
    def setUp(self):
        self.session = Esp32SimDeviceSession.__new__(Esp32SimDeviceSession)
        self.session._lock = RLock()
        self.session.id = "tab5-board-state"
        self.session.state = "running"
        self.session.spec = SimpleNamespace(id="tab5", state_probes={})
        self.session.flash_info = {"runtime_identity": {
            "service_features": ["state-snapshot", "expanded-board-state"],
        }}
        self.session.control = Mock()
        self.session._check_cancelled = Mock()
        self.session._record_event = Mock()
        self.session._require_runtime_permission = Mock()

    def test_writes_reach_the_runtime_board_properties(self):
        for component, prop, value in (
            ("ina226", "bus-voltage-mv", 7800),
            ("ina226", "current-ma", -420),
            ("rtc", "unix-time", 1792630923),
            ("imu", "accel-x", 0.5),
            ("imu", "accel-y", -0.25),
            ("imu", "accel-z", 0.75),
            ("imu", "gyro-x", 125.0),
            ("imu", "gyro-y", -62.5),
            ("imu", "gyro-z", 31.25),
        ):
            with self.subTest(component=component, prop=prop):
                self.session.control.reset_mock()
                self.session._require_runtime_permission.reset_mock()
                response = self.session.qom_set({
                    "path": f"/machine/board/{component}", "property": prop, "value": value,
                })
                self.assertEqual(response, {"session_id": self.session.id, "qom_set": {"return": {}}})
                self.session.control.request.assert_called_once_with(
                    "state-set", (f"/board/{component}", prop, json.dumps(value)),
                )
                self.session._require_runtime_permission.assert_called_once_with("input.write")

    def test_sensor_writes_require_feature_and_numeric_values(self):
        rtc = {"path": "/machine/board/rtc", "property": "unix-time", "value": 1792630923}
        for value in (True, "1792630923", None):
            with self.subTest(value=value), self.assertRaises(ServiceError) as raised:
                self.session.qom_set(rtc | {"value": value})
            self.assertEqual(raised.exception.code, "not_supported_on_runtime")
        self.session.flash_info["runtime_identity"]["service_features"].remove("expanded-board-state")
        with self.assertRaises(ServiceError) as raised:
            self.session.qom_set(rtc)
        self.assertEqual(raised.exception.code, "not_supported_on_runtime")
        self.session.control.request.assert_not_called()

    def test_expanders_expose_independent_readbacks_without_host_output_overrides(self):
        output_path = "/machine/board/pi4ioe-43"
        with self.assertRaises(ServiceError) as raised:
            self.session.qom_set({"path": output_path, "property": "output-bits", "value": 0x7C})
        self.assertEqual(raised.exception.code, "not_supported_on_runtime")
        self.session.control.request.assert_not_called()
        runtime_state = {
            "/soc": {},
            "/board": {},
            "/board/pi4ioe-43": {"output-bits": 0x7C},
            "/board/pi4ioe-44": {"output-bits": 0x8B},
            "/board/ina226": {"bus-voltage-mv": 7800, "current-ma": 420},
            "/board/rtc": {"registers": [0x03, 0x02], "irq": False},
            "/board/imu": {"accel-x": 0.5, "gyro-x": 125.0},
            "/board/panel/controller": {"scans": 20},
        }
        self.session.control.request.return_value = {"value": runtime_state}
        with tempfile.TemporaryDirectory() as directory:
            self.session.device_state_path = Path(directory) / "state.json"
            state = self.session.device_state()
        self.session.control.request.assert_called_once_with("state-snapshot")
        self.assertEqual(state["source"], "live")
        self.assertEqual(state["errors"], {})
        for name, path in (
            ("pi4ioe-43", "/board/pi4ioe-43"),
            ("pi4ioe-44", "/board/pi4ioe-44"),
            ("ina226", "/board/ina226"),
            ("rx8130", "/board/rtc"),
            ("bmi270", "/board/imu"),
        ):
            with self.subTest(name=name):
                self.assertEqual(state["components"][name], {
                    "path": "/machine" + path, "properties": runtime_state[path],
                })
