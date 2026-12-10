#!/usr/bin/env python3
"""Create deterministic NVS images containing string and typed u8 values."""

from __future__ import annotations

import argparse
import hashlib
import struct
import zlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

PAGE_SIZE = 4096
HEADER_SIZE = 32
BITMAP_OFFSET = 32
BITMAP_SIZE = 32
FIRST_ENTRY_OFFSET = 64
ENTRY_SIZE = 32
MAX_ENTRIES = 126
ACTIVE_STATE = 0xFFFFFFFE
VERSION2 = 0xFE
TYPE_U8 = 0x01
TYPE_STRING = 0x21
CHUNK_ANY = 0xFF


class NvsImageError(ValueError):
    """Raised when requested NVS contents cannot fit a valid image."""


@dataclass(frozen=True)
class NvsU8:
    """Explicit unsigned-byte value; integers never silently become strings."""

    value: int


def _crc32(data: bytes) -> int:
    return zlib.crc32(data, 0xFFFFFFFF) & 0xFFFFFFFF


def _entry_crc(entry: bytearray) -> None:
    crc_data = bytes(entry[0:4]) + bytes(entry[8:32])
    struct.pack_into("<I", entry, 4, _crc32(crc_data))


def _key_bytes(value: str, field: str) -> bytes:
    if not isinstance(value, str) or not value:
        raise NvsImageError(f"{field} must be a non-empty string")
    encoded = value.encode("utf-8")
    if len(encoded) > 15:
        raise NvsImageError(f"{field} must be at most 15 UTF-8 bytes")
    if b"\x00" in encoded:
        raise NvsImageError(f"{field} must not contain NUL")
    return encoded


def _namespace_entry(namespace_index: int, namespace: str) -> bytes:
    entry = bytearray(b"\xff" * ENTRY_SIZE)
    entry[0] = 0
    entry[1] = TYPE_U8
    entry[2] = 1
    entry[3] = CHUNK_ANY
    key_data = _key_bytes(namespace, "namespace")
    entry[8:24] = b"\x00" * 16
    entry[8 : 8 + len(key_data)] = key_data
    entry[24] = namespace_index
    _entry_crc(entry)
    return bytes(entry)


def _string_entries(namespace_index: int, key: str, value: str) -> list[bytes]:
    key_data = _key_bytes(key, "key")
    if not isinstance(value, str):
        raise NvsImageError(f"value for {key!r} must be a string")
    data = value.encode("utf-8") + b"\x00"
    data_slots = max(1, (len(data) + ENTRY_SIZE - 1) // ENTRY_SIZE)
    header = bytearray(b"\xff" * ENTRY_SIZE)
    header[0] = namespace_index
    header[1] = TYPE_STRING
    header[2] = data_slots + 1
    header[3] = CHUNK_ANY
    header[8:24] = b"\x00" * 16
    header[8 : 8 + len(key_data)] = key_data
    struct.pack_into("<H", header, 24, len(data))
    struct.pack_into("<I", header, 28, _crc32(data))
    _entry_crc(header)
    padded = data.ljust(data_slots * ENTRY_SIZE, b"\xff")
    return [
        bytes(header),
        *(
            padded[index : index + ENTRY_SIZE]
            for index in range(0, len(padded), ENTRY_SIZE)
        ),
    ]


def build_string_nvs_image(
    partition_size: int,
    namespaces: Mapping[str, Mapping[str, str]],
) -> bytes:
    for values in namespaces.values() if isinstance(namespaces, Mapping) else ():
        if isinstance(values, Mapping) and any(not isinstance(value, str) for value in values.values()):
            raise NvsImageError("string NVS values must be strings")
    return build_nvs_image(partition_size, namespaces)


def _u8_entry(namespace_index: int, key: str, value: int) -> bytes:
    if type(value) is not int or not 0 <= value <= 255:
        raise NvsImageError("u8 NVS values must be integers from 0 to 255")
    entry = bytearray(_namespace_entry(namespace_index, key))
    entry[0] = namespace_index
    entry[24] = value
    _entry_crc(entry)
    return bytes(entry)


# Official UIFlow2 v2.5.3–v2.5.5 factory configurations with blank Wi-Fi
# credentials. This layout leaves space in page 0 after slot 35. Saved
# configuration, encrypted partitions and unknown factory layouts are skipped.
_UIFLOW_FACTORY_PARTITIONS = frozenset({
    "a4b368c9eab659ed554fbdf13971b30e4a301761cbda52b50139f72f2f83765a",
    "41ae2ba19925c9bd4942527efcf6ffec93776331f87933a5286b614736b3879e",
})


def provision_uiflow_factory_station(
    partition: bytes, ssid: str, password: str, *, network_only_boot: bool = False,
) -> bytes | None:
    """Add a station to a recognized factory NVS image, preserving other entries."""
    if hashlib.sha256(partition).hexdigest() not in _UIFLOW_FACTORY_PARTITIONS:
        return None

    image = bytearray(partition)
    # IDF NVS marks a written entry as 0b10 and an erased entry as 0b00.
    # The two empty strings each occupy a header and a data slot.
    for slot in range(15, 19):
        image[BITMAP_OFFSET + slot // 4] &= ~(2 << (slot % 4 * 2))
    if network_only_boot:
        offset = FIRST_ENTRY_OFFSET + 35 * ENTRY_SIZE
        image[offset : offset + ENTRY_SIZE] = _u8_entry(1, "boot_option", 2)
    entries = [
        *_string_entries(1, "ssid0", ssid),
        *_string_entries(1, "pswd0", password),
        _u8_entry(1, "m5emu_sta", 1),
    ]
    for slot, entry in enumerate(entries, start=36):
        offset = FIRST_ENTRY_OFFSET + slot * ENTRY_SIZE
        image[offset : offset + ENTRY_SIZE] = entry
        image[BITMAP_OFFSET + slot // 4] &= ~(1 << (slot % 4 * 2))
    return bytes(image)


def build_nvs_image(
    partition_size: int,
    namespaces: Mapping[str, Mapping[str, str | NvsU8]],
) -> bytes:
    """Build one active NVSv2 page followed by erased pages.

    The supported subset is namespaces with string and explicit NvsU8 values.
    This is sufficient for first-boot configuration fixtures while keeping
    the generator deterministic and dependency-free.
    """

    if (
        isinstance(partition_size, bool)
        or not isinstance(partition_size, int)
        or partition_size < PAGE_SIZE
        or partition_size % PAGE_SIZE
    ):
        raise NvsImageError("partition size must be a positive multiple of 4096")
    if not isinstance(namespaces, Mapping) or not namespaces:
        raise NvsImageError("at least one namespace is required")

    entries: list[bytes] = []
    for namespace_index, (namespace, values) in enumerate(
        namespaces.items(),
        start=1,
    ):
        entries.append(_namespace_entry(namespace_index, namespace))
        if not isinstance(values, Mapping) or not values:
            raise NvsImageError(f"namespace {namespace!r} must contain values")
        for key, value in values.items():
            if not isinstance(key, str):
                raise NvsImageError("keys must be strings")
            if isinstance(value, NvsU8):
                entries.append(_u8_entry(namespace_index, key, value.value))
            else:
                entries.extend(_string_entries(namespace_index, key, value))
    if len(entries) > MAX_ENTRIES:
        raise NvsImageError(
            f"NVS fixture needs {len(entries)} entries; maximum is {MAX_ENTRIES}"
        )

    page = bytearray(b"\xff" * PAGE_SIZE)
    header = bytearray(b"\xff" * HEADER_SIZE)
    struct.pack_into("<I", header, 0, ACTIVE_STATE)
    struct.pack_into("<I", header, 4, 0)
    header[8] = VERSION2
    struct.pack_into("<I", header, 28, _crc32(bytes(header[4:28])))
    page[:HEADER_SIZE] = header

    bitmap = bytearray(b"\xff" * BITMAP_SIZE)
    for index, entry in enumerate(entries):
        offset = FIRST_ENTRY_OFFSET + index * ENTRY_SIZE
        page[offset : offset + ENTRY_SIZE] = entry
        bitmap[(index * 2) // 8] &= ~(1 << ((index * 2) & 7))
    page[BITMAP_OFFSET : BITMAP_OFFSET + BITMAP_SIZE] = bitmap

    image = bytearray(b"\xff" * partition_size)
    image[:PAGE_SIZE] = page
    return bytes(image)


def create_string_nvs_image(
    path: Path,
    *,
    partition_size: int,
    namespaces: Mapping[str, Mapping[str, str]],
) -> dict:
    data = build_string_nvs_image(partition_size, namespaces)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return {
        "path": str(path),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "page_size": PAGE_SIZE,
        "version": 2,
        "namespaces": list(namespaces),
        "entry_count": sum(len(values) for values in namespaces.values()),
    }


def _parse_set(value: str) -> tuple[str, str, str]:
    try:
        namespace, assignment = value.split(":", 1)
        key, entry_value = assignment.split("=", 1)
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            "--set must use namespace:key=value"
        ) from error
    return namespace, key, entry_value


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--partition-size", type=lambda value: int(value, 0))
    parser.add_argument(
        "--set",
        action="append",
        type=_parse_set,
        default=[],
        metavar="NAMESPACE:KEY=VALUE",
    )
    args = parser.parse_args()
    namespaces: dict[str, dict[str, str]] = {}
    for namespace, key, value in args.set:
        namespaces.setdefault(namespace, {})[key] = value
    if args.partition_size is None:
        args.partition_size = PAGE_SIZE * max(1, len(args.set))
    result = create_string_nvs_image(
        args.out,
        partition_size=args.partition_size,
        namespaces=namespaces,
    )
    print(result)


if __name__ == "__main__":
    main()
