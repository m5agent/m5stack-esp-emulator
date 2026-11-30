#!/usr/bin/env python3
"""Reproduce the CoreS3 Arduino WAV documentation card used by the browser."""

import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import tempfile
from unittest.mock import patch
import wave
import zlib

from pyfatfs.DosDateTime import DosDateTime
from pyfatfs.PyFatFS import PyFatFS

from sd_image import BYTES_PER_SECTOR, MBR_PARTITION_START, create_fat32_mbr_image


FIRMWARE_SHA256 = "22eb0ffce846a6175de97e2c2f82c02bbef092724874b317297cf5c95751bff5"
SEED_SHA256 = "93a9550a6d325ec8be0d9710eb7c079af24ba7d5ffb8c5c2db423c26e6fb1233"
TONE_SHA256 = "f24b12a40e74bc9f3dc0977f127d55923b7d73183445ad2a9c23f1410f65604c"
DIRECTORY_TIMESTAMP = DosDateTime(2026, 11, 25, 17, 19, 54)


def picture(pair: tuple[bytes, bytes]) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack("!I", len(data)) + kind + data + struct.pack("!I", zlib.crc32(kind + data))

    pixels = b"".join(b"\0" + b"".join(pair[(x // 40 + y // 40) % 2] for x in range(320)) for y in range(240))
    header = struct.pack("!2I5B", 320, 240, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b"")


def tone() -> bytes:
    rate = 16_000
    pcm = io.BytesIO()
    with wave.open(pcm, "wb") as writer:
        writer.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        samples = [int(8192 * math.sin(2 * math.pi * (440 if index // rate % 2 == 0 else 660) * index / rate))
                   for index in range(rate * 12)]
        writer.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return pcm.getvalue()


def build(output: Path) -> None:
    audio = tone()
    if hashlib.sha256(audio).hexdigest() != TONE_SHA256:
        raise ValueError("Generated WAV differs from the original fixture")
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as directory:
        image = Path(directory) / "cores3-docs.img"
        create_fat32_mbr_image(image)
        patterns = [(b"\xff\0\0", b"\xff\xff\xff"), (b"\0\0\xff", b"\xff\xff\0")]
        with patch.object(DosDateTime, "now", return_value=DIRECTORY_TIMESTAMP):
            with PyFatFS(str(image), offset=MBR_PARTITION_START * BYTES_PER_SECTOR) as card:
                for index, pair in enumerate(patterns, start=1):
                    png = picture(pair)
                    card.writebytes(f"TestPicture{index:02}.png", png)
                    card.writebytes(f"cores3_test_picture{index:02}.png", png)
                card.writebytes("sample-12s.wav", audio)
        with image.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != SEED_SHA256:
            raise ValueError(f"Generated SD image differs from the original fixture: {digest}")
        manifest = {"schema_version": 1, "examples": [{
            "device": "cores3", "firmware_sha256": FIRMWARE_SHA256,
            "image": image.name, "bytes": image.stat().st_size, "sha256": digest,
        }]}
        path = Path(directory) / "manifest.json"
        path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        image.replace(output / image.name)
        path.replace(output / path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    build(parser.parse_args().output)
