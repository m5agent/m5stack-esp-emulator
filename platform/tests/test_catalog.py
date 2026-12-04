#!/usr/bin/env python3
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import generate_catalog

ROOT = Path(__file__).resolve().parents[2]
EXPECTED = {
    "sticks3", "cores3", "stopwatch", "cardputer-adv", "cardputer-zero",
    "papermono", "core2", "papercolor", "nanoc6", "stackchan", "tab5", "corep4x",
    "atoms3r", "nesso-n1", "stamplc", "corematrix",
    "atoms3", "atoms3-lite", "dial", "stickc", "stickc-plus",
    "stickc-plus-se", "stickc-plus2", "atom-lite", "atom-matrix",
    "atom-matrix-v11", "atoms3u", "atom-echos3r", "atoms3r-cam", "atoms3r-m12",
    "basic-v27", "atomu", "atom-echo",
    "m5stick", "stickt2", "cardputer", "papers3", "paperdiy", "tough", "fire-v26", "unit-c6l", "m5go-v26", "m5paper", "chain-captain", "timercamera",
}
CANDIDATES = {
    "atoms3", "atoms3-lite", "dial", "stickc", "stickc-plus",
    "stickc-plus-se", "stickc-plus2", "atom-lite", "atom-matrix",
    "atom-matrix-v11", "atoms3u", "atom-echos3r", "atoms3r-cam", "atoms3r-m12",
    "basic-v27", "atomu", "atom-echo",
    "m5stick", "stickt2",
}


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source = json.loads((ROOT / "devices" / "catalog.source.json").read_text())
        cls.catalog = json.loads((ROOT / "devices" / "catalog.json").read_text())

    def test_expected_devices_are_unique(self) -> None:
        ids = [device["id"] for device in self.source["devices"]]
        self.assertEqual(EXPECTED, set(ids))
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(self.catalog["devices"]), len(EXPECTED))

    def test_unit_catalog_has_unique_skus(self) -> None:
        catalog = json.loads((ROOT / "platform" / "units" / "catalog.json").read_text())
        by_sku = {}
        for unit in catalog["units"]:
            sku = unit["sku"]
            self.assertNotIn(sku, by_sku, f"{sku}: {by_sku.get(sku)}, {unit['id']}")
            by_sku[sku] = unit["id"]

    def test_device_files_exist(self) -> None:
        for entry in self.catalog["devices"]:
            path = ROOT / "devices" / entry["path"]
            self.assertTrue((path / "device.json").is_file(), path)
            self.assertTrue((path / "firmware.json").is_file(), path)
            self.assertTrue((path / "README.md").is_file(), path)
            self.assertTrue((path / "index.html").is_file(), path)

    def test_device_readmes_link_to_authority_pages_without_copying_runs(self) -> None:
        for device in self.source["devices"]:
            group = next(
                group
                for group in self.source["groups"]
                if group["id"] == device["group"]
            )
            readme = (
                ROOT
                / "devices"
                / group["path"]
                / device["id"]
                / "README.md"
            ).read_text()
            for authority in (
                "docs/project-status.md",
                "docs/validation-ledger.md",
                "docs/project-backlog.md",
                "docs/code-map.md",
            ):
                self.assertIn(authority, readme)
            detail = device["runtime"].get("validation", {}).get("detail")
            if detail:
                self.assertNotIn(detail, readme)

    def test_generated_device_files_match_source(self) -> None:
        old_root = generate_catalog.ROOT
        old_catalog = generate_catalog.CATALOG
        try:
            with tempfile.TemporaryDirectory() as tmp:
                generated_root = Path(tmp)
                generate_catalog.ROOT = generated_root
                generate_catalog.CATALOG = (
                    generated_root / "devices" / "catalog.json"
                )
                generate_catalog.main()

                generated_files = [
                    path
                    for path in (generated_root / "devices").rglob("*")
                    if path.is_file()
                ]
                self.assertTrue(generated_files)
                for generated in generated_files:
                    relative = generated.relative_to(generated_root)
                    self.assertEqual(
                        generated.read_bytes(),
                        (ROOT / relative).read_bytes(),
                        relative,
                    )
        finally:
            generate_catalog.ROOT = old_root
            generate_catalog.CATALOG = old_catalog

    def test_required_profile_fields(self) -> None:
        for device in self.source["devices"]:
            for key in ("id", "name", "group", "category", "hardware", "shell", "runtime", "uiflow2"):
                self.assertIn(key, device)
            self.assertIn(device["runtime"]["status"], {
                "reference-ready",
                "headless-ready",
                "boot-capable",
                "backend-required",
                "candidate",
            })
            self.assertIn(device["shell"]["preset"], {
                "watch-round", "stick", "core", "cardputer", "paper", "tab",
                "atom", "robot", "industrial", "console-only",
            })

    def test_runtime_contract(self) -> None:
        by_id = {device["id"]: device for device in self.source["devices"]}
        self.assertEqual("reference-ready", by_id["stopwatch"]["runtime"]["status"])
        self.assertEqual("reference-ready", by_id["core2"]["runtime"]["status"])
        self.assertEqual("reference-ready", by_id["nesso-n1"]["runtime"]["status"])
        self.assertEqual("qemu-esp32s3", by_id["sticks3"]["runtime"]["backend"])
        self.assertEqual(
            "display-touch-peripherals-wifi-ble-pass",
            by_id["nesso-n1"]["runtime"]["validation"]["status"],
        )
        self.assertEqual("backend-required", by_id["cardputer-zero"]["runtime"]["status"])
        self.assertEqual("headless-ready", by_id["nanoc6"]["runtime"]["status"])
        self.assertFalse(by_id["cardputer-zero"]["uiflow2"]["supported"])
        self.assertIsNone(by_id["nanoc6"]["hardware"]["display"])
        for device_id in CANDIDATES:
            self.assertEqual("candidate", by_id[device_id]["runtime"]["status"])
        for device in self.source["devices"]:
            if device["runtime"]["status"] == "boot-capable":
                self.assertIn(device["runtime"]["chip"], {"esp32", "esp32s3", "esp32c6", "esp32p4"})

    def test_uiflow_firmware_source_contract(self) -> None:
        """Reviewed firmware sources: M5Burner CDN or a SHA-pinned official release.

        M5Burner entries are resolved through the public metadata API and keep
        their firmware_id.  The reviewed non-M5Burner exception is an official
        M5Stack GitHub release asset, which must pin the exact artifact sha256;
        a mutable or unpinned URL is rejected here.
        """
        pinned_prefix = (
            "https://github.com/m5stack/uiflow-micropython/"
            "releases/download/"
        )
        for device in self.source["devices"]:
            firmware = device["uiflow2"].get("firmware")
            if not firmware:
                continue
            url = firmware["download_url"]
            if url.startswith("https://m5burner-cdn.m5stack.com/"):
                self.assertTrue(firmware["firmware_id"])
                continue
            self.assertEqual(firmware.get("source"), "official-github-release")
            self.assertTrue(url.startswith(pinned_prefix))
            self.assertRegex(firmware.get("sha256", ""), r"^[0-9a-f]{64}$")


if __name__ == "__main__":
    unittest.main(verbosity=2)
