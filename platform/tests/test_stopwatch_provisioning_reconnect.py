import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile


VERIFIER = (
    Path(__file__).resolve().parents[2]
    / "tests/network/stopwatch_provisioning/verify_reconnect.py"
)
POWERON = b"rst:0x1 (POWERON),boot:0xf (SPI_FAST_FLASH_BOOT)\n"
COLD = POWERON + (
    b"Config exit requested from web\n"
    b"WifiManager: Starting station\n"
    b"WifiStation: Got IP:\n"
)
WARM = POWERON + b"WifiManager: Starting station\nWifiStation: Got IP:\n"


class StopWatchReconnectGateTest(unittest.TestCase):
    def evidence(self, path, usb, reset_count, *, uart=b"", session_id="session"):
        manifest = {
            "session": {
                "session_id": session_id, "device_id": "stopwatch", "runtime": "esp32sim",
                "artifact_sha256": "606aac7831cb4ca2bd45fdac40f0755fc918d1c7772caeaafa7965ef72c64bac",
                "firmware_sha256": "normalized", "runtime_identity": {"commit": "runtime"},
                "network": {"profile": "stopwatch-open-softap-provisioning"},
            },
            "timeline": [{"event": "reset"} for _ in range(reset_count)],
            "files": {},
        }
        with ZipFile(path, "w") as archive:
            for name, data in (("usb-serial-jtag.log", usb), ("uart0.log", uart)):
                manifest["files"][name] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                archive.writestr(name, data)
            archive.writestr("manifest.json", json.dumps(manifest))

    def verify(self, warm, *, reset_count=1, uart=b"", session_id="session"):
        with tempfile.TemporaryDirectory() as directory:
            before = Path(directory) / "before.zip"
            after = Path(directory) / "after.zip"
            self.evidence(before, COLD, 0)
            self.evidence(after, COLD + warm, reset_count, uart=uart, session_id=session_id)
            return subprocess.run(
                [sys.executable, str(VERIFIER), str(before), str(after)],
                capture_output=True, text=True,
            )

    def test_accepts_exactly_one_request_and_poweron(self):
        result = self.verify(WARM)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_rejects_stack_overflow_beyond_a_64k_serial_page(self):
        result = self.verify(
            POWERON + b"Scan diagnostics.\n" * 4500
            + b"***ERROR*** A stack overflow in task sys_evt has been detected.\n" + WARM
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("Guest fault on usb-serial-jtag.log: stack overflow", result.stderr)

    def test_rejects_extra_unexplained_reset_even_after_dhcp(self):
        result = self.verify(
            WARM + b"rst:0xc (RTC_SW_CPU_RST),boot:0xf (SPI_FAST_FLASH_BOOT)\n"
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("exactly one post-request POWERON", result.stderr)

    def test_rejects_fault_on_the_other_serial_channel(self):
        result = self.verify(WARM, uart=b"Guru Meditation Error\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Guest fault on uart0.log", result.stderr)

    def test_rejects_duplicate_service_resets(self):
        result = self.verify(WARM, reset_count=2)
        self.assertEqual(result.returncode, 1)
        self.assertIn("one Device Service reset", result.stderr)

    def test_rejects_serial_from_a_different_session(self):
        result = self.verify(WARM, session_id="different")
        self.assertEqual(result.returncode, 1)
        self.assertIn("same session", result.stderr)
