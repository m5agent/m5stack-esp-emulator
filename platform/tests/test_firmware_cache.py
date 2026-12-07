"""Firmware cache bookkeeping: usage sidecar, pins, list and delete."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "platform/tools"))

from device_service import ArtifactStore, FirmwareStore, ServiceError


class FirmwareCacheTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.store = FirmwareStore(self.root / "firmware",
                                   ArtifactStore(self.root / "artifacts"), {})
        self.ids = [hashlib.sha256(value).hexdigest() for value in (b"a", b"b")]
        for firmware_id in self.ids:
            (self.store.root / f"{firmware_id}.json").write_text(json.dumps({
                "firmware_id": firmware_id, "device_id": "cores3",
                "created_at": "2026-12-05T00:00:00+00:00",
            }))
            (self.store.root / f"{firmware_id}.bin").write_bytes(b"x")

    def test_touch_and_cache_used_at_survive_list_and_delete(self):
        firmware_id = self.ids[0]
        self.assertIsNone(self.store.cache_used_at(firmware_id))
        receipt = self.store.touch(firmware_id)
        self.assertEqual(self.store.cache_used_at(firmware_id), receipt["last_used_at"])
        # The dotfile sidecar must not be returned as a firmware record.
        self.assertEqual(len(self.store.list()), 2)
        self.store.delete(firmware_id)
        self.assertIsNone(self.store.cache_used_at(firmware_id))
        self.assertEqual(len(self.store.list()), 1)

    def test_pin_and_unpin_are_bounded_and_removed_on_delete(self):
        firmware_id = self.ids[0]
        receipt = self.store.pin(firmware_id, 120)
        self.assertTrue(self.store.is_pinned(firmware_id))
        self.assertGreater(receipt["expires_at"], 0)
        self.assertTrue(self.store.unpin(firmware_id)["unpinned"])
        self.assertFalse(self.store.is_pinned(firmware_id))
        self.store.pin(firmware_id, 120)
        self.store.delete(firmware_id)
        self.assertFalse(self.store.is_pinned(firmware_id))
        with self.assertRaises(ServiceError) as caught:
            self.store.pin(firmware_id, 0)
        self.assertEqual(caught.exception.status, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
