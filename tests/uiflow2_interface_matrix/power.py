# UIFlow2 coder docs/system/power.md:96 and :120
import M5
M5.begin()
level = M5.Power.getBatteryLevel()
voltage = M5.Power.getBatteryVoltage()
assert 0 <= level <= 100 and voltage > 0
print("POWER_SAMPLE", level, voltage)
print("MATRIX_PASS")
