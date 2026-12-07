# UIFlow2 coder docs/hardware/display.md:436 (fillScreen)
import M5
M5.begin()
M5.Lcd.fillScreen(0xE01230)
assert M5.Lcd.width() > 0 and M5.Lcd.height() > 0
print("MATRIX_PASS")
import time
time.sleep_ms(2500)
