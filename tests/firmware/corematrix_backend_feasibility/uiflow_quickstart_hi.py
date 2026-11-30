# Reproduce the 16×16 “Hi” drawn in the official CoreMatrix UIFlow2 quickstart.
import M5

M5.Lcd.clear(0)
M5.Lcd.fillRect(1, 2, 1, 12, 0xFFFFFF)
M5.Lcd.fillRect(7, 2, 1, 12, 0xFFFFFF)
M5.Lcd.fillRect(2, 7, 5, 1, 0xFFFFFF)
M5.Lcd.fillRect(11, 3, 1, 1, 0xFFFFFF)
M5.Lcd.fillRect(11, 6, 1, 8, 0xFFFFFF)
print("CM_QUICKSTART_HI")
