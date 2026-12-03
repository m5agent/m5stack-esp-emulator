# UIFlow2 coder docs/widgets/label.md:45
import M5
from M5 import Widgets
M5.begin()
assert M5.Lcd.width() > 0 and M5.Lcd.height() > 0, "No active display"
Widgets.fillScreen(0x222222)
label = Widgets.Label("UIFlow2 matrix", 8, 8, 1.0, 0xFFFFFF, 0x222222,
                      Widgets.FONTS.DejaVu18)
M5.update()
print("MATRIX_PASS")
