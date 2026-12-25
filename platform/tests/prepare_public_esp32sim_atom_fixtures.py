#!/usr/bin/env python3
"""Build the classic Atom browser gate inputs in ignored storage."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import urllib.request
import wave

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "platform/tools"))
from uiflow_source import build_uiflow_source_image

DEVICES = ("atomu", "atom-echo")
SOURCE = ROOT / "tests/browser-qemu/uiflow_workbench/classic_atom_audio.py"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if ROOT / ".work" not in output.parents:
        parser.error("fixture output must be inside .work")
    catalog = json.loads((ROOT / "devices/catalog.json").read_text())
    source = SOURCE.read_text()
    for device in DEVICES:
        row = next(row for row in catalog["devices"] if row["id"] == device)
        base = row["uiflow2"]["firmware"]
        directory = output / device
        directory.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(base["download_url"], timeout=120) as response:
            firmware = response.read((4 << 20) + 1)
        if digest(firmware) != base["sha256"]:
            raise ValueError(f"{device}: official base digest mismatch")
        prefix = f"DEVICE = {device!r}\n"
        # These pinned browser probes predate the native default Wi-Fi boot script.
        files = {"boot.py": "_uiflow_run_main = True\n", "main.py": prefix + source}
        image, receipt = build_uiflow_source_image(firmware, 4 << 20, files)
        (directory / "matrix.bin").write_bytes(image)
        (directory / "composition.json").write_text(json.dumps(receipt, indent=2) + "\n")
        print(f"{device}: {digest(image)}")

    # A long mono source remains live while the keyboard and the mic DMA are exercised.
    with wave.open(str(output / "classic-atom-733.wav"), "wb") as tone:
        tone.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        samples = [int(5000 * math.sin(math.tau * 733 * i / 16000)) for i in range(16000)]
        tone.writeframes(struct.pack("<16000h", *samples) * 16)


if __name__ == "__main__":
    main()
