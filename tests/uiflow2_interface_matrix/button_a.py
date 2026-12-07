# UIFlow2 coder docs/hardware/button.md:71 (wasPressed)
import time
import M5
M5.begin()
M5.update()
assert not M5.BtnA.wasPressed()
print("MATRIX_READY")
deadline = time.ticks_add(time.ticks_ms(), 12000)
while time.ticks_diff(deadline, time.ticks_ms()) > 0:
    M5.update()
    if M5.BtnA.wasPressed():
        print("MATRIX_PASS")
        break
    time.sleep_ms(10)
else:
    raise RuntimeError("Button A edge not observed")
