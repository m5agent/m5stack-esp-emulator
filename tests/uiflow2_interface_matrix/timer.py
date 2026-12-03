# UIFlow2 source micropython/docs/library/machine.Timer.rst:66
import time
from machine import Timer
fired = False
def on_timer(timer):
    global fired
    fired = True
timer = Timer(MATRIX_CONFIG["timer"])
try:
    timer.init(mode=Timer.ONE_SHOT, period=120, callback=on_timer)
    time.sleep_ms(500)
    assert fired
finally:
    timer.deinit()
print("MATRIX_PASS")
