# UIFlow2 coder docs/m5ui/label.md:78 (M5Label)
import M5
import m5ui
M5.begin()
M5.Lcd.setRotation(0)
m5ui.init()
label = m5ui.M5Label(text="UIFlow2 matrix", x=8, y=8)
M5.update()
print("MATRIX_PASS")
