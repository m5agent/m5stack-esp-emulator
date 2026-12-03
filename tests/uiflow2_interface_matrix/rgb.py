# UIFlow2 source micropython/docs/library/neopixel.rst:24–34
import time
from machine import Pin
from neopixel import NeoPixel
leds = NeoPixel(Pin(MATRIX_CONFIG["gpio"]), MATRIX_CONFIG["count"])
leds[0] = (12, 34, 56)
leds.write()
time.sleep_ms(300)
print("MATRIX_PASS")
