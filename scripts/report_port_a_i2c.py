#!/usr/bin/env python3
"""Print each native Port A board's on-board I2C peers next to its Port A pins.

The peer nets in `unit_runtime.NATIVE_BOARD_I2C_PEERS` mirror the esp32sim
board models, which take them from M5Unified's `_pin_table_i2c_ex_in` In/EX
columns. The Port A side comes from the checked-in host wiring.
"""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "platform/tools"))

from unit_runtime import NATIVE_BOARD_I2C_PEERS, NATIVE_PORT_A_BOARD_ADDRESSES  # noqa: E402

HOST_PORTS = json.loads((ROOT / "platform/units/host-ports.json").read_text())["hosts"]


def port_a(host: dict) -> dict | None:
    port = next((row for row in host["ports"] if row["id"] == "port-a"), None)
    if port is None:
        grove = [row for row in host["ports"] if row.get("visual_port") == "grove"]
        port = grove[0] if len(grove) == 1 else None
    return port


def main() -> int:
    rows = []
    for board, (internal, devices) in sorted(NATIVE_BOARD_I2C_PEERS.items()):
        host = next((row for row in HOST_PORTS if row["device_id"] == board), None)
        port = port_a(host) if host else None
        pins = (port["pins"].get("yellow"), port["pins"].get("white")) if port else None
        shared = internal is not None and internal == pins
        reserved = NATIVE_PORT_A_BOARD_ADDRESSES.get(board, ())
        rows.append((board, pins, internal, devices, shared, reserved))
    print("| board | Port A SDA/SCL | internal SDA/SCL | on-board peers | shared net | reserved |")
    print("| --- | --- | --- | --- | --- | --- |")
    for board, pins, internal, devices, shared, reserved in rows:
        peer_text = ", ".join(f"0x{address:02x} {name}" for address, name in sorted(devices.items())) or "-"
        reserved_text = ", ".join(f"0x{address:02x}" for address in reserved) or "-"
        print(f"| {board} | {fmt(pins)} | {fmt(internal)} | {peer_text} | "
              f"{'yes' if shared else 'no'} | {reserved_text} |")
    return 0


def fmt(pins: tuple[int, int] | None) -> str:
    if pins is None or pins[0] is None or pins[1] is None:
        return "-"
    return f"G{pins[0]}/G{pins[1]}"


if __name__ == "__main__":
    raise SystemExit(main())
