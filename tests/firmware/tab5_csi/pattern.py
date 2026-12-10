#!/usr/bin/env python3
"""Generate a P6 camera source and independently derive its BGGR RAW8 oracle."""

import argparse
import hashlib
import json
from pathlib import Path
import zlib

WIDTH = 1280
HEIGHT = 720


def rgb(x, y, variant):
    return (
        (x * 13 + y * 23 + 91 * variant) & 255,
        (x * 31 + y * 11 + 47 * variant) & 255,
        (x * 5 + y * 43 + 127 * variant) & 255,
    )


def fixture(variant=0):
    side = 16
    rows = [[rgb(x, y, variant) for x in range(side)] for y in range(side)]
    ppm = b"P6\n16 16\n255\n" + bytes(c for row in rows for pixel in row for c in pixel)
    # BGGR has B/G on even rows and G/R on odd rows.
    raw = bytes(rows[y * side // HEIGHT][x * side // WIDTH][2 - (y & 1) - (x & 1)]
                for y in range(HEIGHT) for x in range(WIDTH))
    return ppm, {
        "size": WIDTH * HEIGHT,
        "image_sha256": hashlib.sha256(ppm).hexdigest(),
        "crc32": f"{zlib.crc32(raw):08x}",
        "frame_sha256": hashlib.sha256(raw).hexdigest(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--variant", choices=(0, 1), type=int, default=0)
    args = parser.parse_args()
    image, expected = fixture(args.variant)
    args.output.write_bytes(image)
    print(json.dumps(expected, sort_keys=True))
