#!/usr/bin/env python3
"""Generate camera tiles and an independent RGB565 oracle for fixed gamma."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
from zlib import crc32

WIDTH, HEIGHT = 1600, 1200
COLORS = (
    ((200, 64, 48), (52, 192, 64), (48, 60, 216), (188, 168, 48)),
    ((48, 184, 188), (200, 80, 180), (176, 190, 208), (72, 112, 72)),
)



def statistics_oracle(tiles):
    def luma(rgb):
        r, g, b = rgb
        return (77 * r + 150 * g + 29 * b) // 256

    # esp_video selects the central 60% region. Each of its four quadrants
    # has the same number of pixels and passes the fixture's white thresholds.
    awb_pixels = (WIDTH * 3 // 10) * (HEIGHT * 3 // 10)
    raw = [luma(rgb) for rgb in tiles]
    gamma = [luma(tuple(channel // 2 for channel in rgb)) for rgb in tiles]
    # The IDF HAL divides the inclusive endpoint difference by five.
    # Intersect those windows with each tile at the 2×2 sampling grid.
    w, h = (WIDTH * 3 // 5 - 1) // 5, (HEIGHT * 3 // 5 - 1) // 5

    def axis_counts(start, size, middle):
        first = (start + 1) // 2
        end = (start + size + 1) // 2
        left = max(0, min(end, middle // 2) - first)
        return 2 * left, 2 * (end - first - left)

    def areas(row, col):
        left, right = axis_counts(WIDTH // 5 + col * w, w, WIDTH // 2)
        top, bottom = axis_counts(HEIGHT // 5 + row * h, h, HEIGHT // 2)
        return left * top, right * top, left * bottom, right * bottom

    histogram = [0] * 16
    for row in range(5):
        for col in range(5):
            # IDF v5.5.5 writes the final weight to the high byte using
            # the four-weight layout. ISP_HIST_WEIGHT_44 is the low byte.
            weight = 1 if row == col == 4 else 10 + max(0, 2 - abs(row - 2) - abs(col - 2))
            for intensity, area in zip(gamma, areas(row, col)):
                histogram[intensity // 16] += area * weight
    center = areas(2, 2)
    # Window A is a centered 1024x1024 crop. Each tile contributes
    # 512x512 pixels. At 2x2 granularity each horizontal boundary
    # contributes twice per row when weighted back to full pixels.
    half_window = 512
    af_edges = 2 * half_window * (abs(gamma[0] - gamma[1]) + abs(gamma[2] - gamma[3]))
    af_luma = half_window ** 2 * sum(gamma)
    return {
        "ae": sum(lum * count for lum, count in zip(raw, center)) // sum(center),
        "awb": [4 * awb_pixels] + [sum(channel) * awb_pixels for channel in zip(*tiles)],
        "af": [af_edges, af_luma],
        "hist": [weighted_count // 256 for weighted_count in histogram],
    }

def fixture(variant):
    tiles = COLORS[variant]
    ppm = b"P6\n2 2\n255\n" + bytes(channel for rgb in tiles for channel in rgb)

    def pixel565(rgb):
        r, g, b = (channel // 2 for channel in rgb)
        return pack("<H", ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3))

    frame = b"".join((pixel565(tiles[i]) * (WIDTH // 2) +
                      pixel565(tiles[i + 1]) * (WIDTH // 2)) * (HEIGHT // 2) for i in (0, 2))
    return ppm, {
        "image_sha256": sha256(ppm).hexdigest(), "size": len(frame),
        "frame_sha256": sha256(frame).hexdigest(), "crc32": f"{crc32(frame):08x}",
        "stats": statistics_oracle(tiles),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--variant", type=int, choices=range(len(COLORS)), default=0)
    args = parser.parse_args()
    image, expected = fixture(args.variant)
    args.output.write_bytes(image)
    print(json.dumps(expected, sort_keys=True))
