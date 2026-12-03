# UIFlow2 source micropython/docs/library/machine.SDCard.rst:26
from machine import SDCard
card = SDCard(**MATRIX_CONFIG["controller"])
sector = bytearray(512)
assert card.readblocks(0, sector) in (None, 0)
assert sector.hex() == MATRIX_CONFIG["sector0_hex"]
print("MATRIX_PASS")
