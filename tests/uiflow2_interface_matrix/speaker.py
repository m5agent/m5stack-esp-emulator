# UIFlow2 coder docs/hardware/speaker.md:199
import time
import M5
M5.begin()
M5.Speaker.tone(440, 250)
time.sleep_ms(400)
print("MATRIX_PASS")
