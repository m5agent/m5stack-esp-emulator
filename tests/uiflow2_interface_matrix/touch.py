# UIFlow2 coder docs/hardware/touch.md:65, :77 and :89
import time
import M5
M5.begin()
M5.update()
assert M5.Touch.getCount() == 0
print("MATRIX_READY")
deadline = time.ticks_add(time.ticks_ms(), 12000)
while time.ticks_diff(deadline, time.ticks_ms()) > 0:
    M5.update()
    if M5.Touch.getCount():
        print("TOUCH_SAMPLE", M5.Touch.getX(), M5.Touch.getY())
        print("MATRIX_PASS")
        break
    time.sleep_ms(10)
else:
    raise RuntimeError("Touch input not observed")
