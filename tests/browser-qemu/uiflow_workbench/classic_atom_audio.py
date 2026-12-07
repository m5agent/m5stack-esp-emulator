"""Exercise the real GPIO39, RMT and I2S routes on classic Atom boards."""

import M5
import time
from hardware import RGB


def record():
    buffer = bytearray(6400)
    assert M5.Mic.begin()
    assert M5.Mic.record(buffer, 16000, False)
    deadline = time.ticks_add(time.ticks_ms(), 2000)
    while M5.Mic.isRecording():
        assert time.ticks_diff(deadline, time.ticks_ms()) > 0
        time.sleep_ms(20)
    M5.Mic.end()
    return sum(1 for value in buffer if value), max(buffer) - min(buffer)


M5.begin()
board = M5.getBoard()
assert board == (130 if DEVICE == "atomu" else 142)
rgb = RGB(io=27, n=1, type="WS2812")
rgb.set_brightness(100)
rgb.fill_color(0x204060)
print("CLASSIC_ATOM_SILENCE", *record())
print("CLASSIC_ATOM_READY", board)
last = False
count = 0
heartbeat = time.ticks_ms()
while True:
    M5.update()
    pressed = M5.BtnA.isPressed()
    if pressed != last:
        count += int(pressed)
        rgb.fill_color(0x40A020 if pressed else 0x204060)
        print("CLASSIC_ATOM_BUTTON", int(pressed), count)
        if not pressed:
            print("CLASSIC_ATOM_MIC", *record())
            if DEVICE == "atom-echo":
                assert M5.Speaker.begin()
                M5.Speaker.setVolumePercentage(0.6)
                M5.Speaker.tone(440, 400)
        last = pressed
    now = time.ticks_ms()
    if time.ticks_diff(now, heartbeat) >= 1000:
        print("CLASSIC_ATOM_HEARTBEAT", now)
        heartbeat = now
    time.sleep_ms(20)
