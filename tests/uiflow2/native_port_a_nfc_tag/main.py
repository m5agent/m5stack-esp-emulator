from machine import I2C, Pin
from unit import NFCUnit

# The session fixture seeds the deterministic ISO14443A tag (UID F1256072).
# The stock UIFlow2 NFCUnit/NFCReader path must detect it and report the UID.
bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
nfc = NFCUnit(bus)
card = nfc.detect()
assert card is not None, "the seeded tag was not detected"
assert bytes(card.uid) == b"\xf1\x25\x60\x72", card.uid
assert card.uid_len == 4, card.uid_len
print("NATIVE_PORT_A_NFC_TAG", card.uid_str, card.type_name, card.atqa, card.sak)
print("MATRIX_PASS")
