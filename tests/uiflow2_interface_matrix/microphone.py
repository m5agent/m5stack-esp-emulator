# UIFlow2 coder docs/hardware/mic.md:125 and :155
import time
import M5
M5.begin()
assert M5.Mic.begin()
try:
    samples = bytearray(1600)
    assert M5.Mic.record(samples, 8000, False)
    deadline = time.ticks_add(time.ticks_ms(), 3000)
    while M5.Mic.isRecording() and time.ticks_diff(deadline, time.ticks_ms()) > 0:
        time.sleep_ms(20)
    assert not M5.Mic.isRecording()
    assert any(samples)
finally:
    M5.Mic.end()
print("MATRIX_PASS")
