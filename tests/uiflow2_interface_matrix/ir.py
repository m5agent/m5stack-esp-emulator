# UIFlow2 coder docs/hardware/ir.md:148 and :154
import time
import M5
from hardware import IR
M5.begin()
IR().tx(0x10, 0x20)
time.sleep_ms(250)
print("MATRIX_PASS")
