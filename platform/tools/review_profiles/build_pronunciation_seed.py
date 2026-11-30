"""Build the CardputerDict pronunciation SD fixture v2 with pyfatfs 1.1.0."""
from argparse import ArgumentParser
from hashlib import file_digest
from pathlib import Path
import struct
from unittest.mock import patch

from pyfatfs.DosDateTime import DosDateTime
from pyfatfs.PyFatFS import PyFatFS

from sd_image import BYTES_PER_SECTOR, MBR_PARTITION_START, create_fat32_mbr_image


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    args = parser.parse_args()
    if args.image.exists():
        parser.error("the output file already exists")
    definition = b"A word used as a greeting."
    index = b"hello\0" + struct.pack(">II", 0, len(definition))
    info = ("StarDict's dict ifo file\nversion=2.4.2\nwordcount=1\n"
            f"idxfilesize={len(index)}\nbookname=M5 Fixture\nsametypesequence=m\n")
    files = {"ecdict.ifo": info.encode(), "ecdict.idx": index, "ecdict.dict": definition}
    offset = MBR_PARTITION_START * BYTES_PER_SECTOR
    create_fat32_mbr_image(args.image)
    with patch.object(DosDateTime, "now", return_value=DosDateTime(2026, 11, 18, 0, 0, 0)):
        with PyFatFS(str(args.image), offset=offset) as card:
            card.makedir("dictionaries")
            for name, data in files.items():
                card.writebytes(f"dictionaries/{name}", data)
    with PyFatFS(str(args.image), offset=offset, read_only=True) as card:
        assert set(card.listdir("/")) == {"dictionaries"}
        assert set(card.listdir("dictionaries")) == set(files)
        for name, data in files.items():
            assert card.readbytes(f"dictionaries/{name}") == data
    with args.image.open("rb") as stream:
        print(file_digest(stream, "sha256").hexdigest())


if __name__ == "__main__":
    main()
