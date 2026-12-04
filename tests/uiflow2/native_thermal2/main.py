from machine import I2C, Pin
from unit import Thermal2Unit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
unit = Thermal2Unit(bus)
assert unit.get_device_detail() == "0x4064"
assert unit.get_i2c_addr() == "0x32"
assert unit.get_temp_measure() == 29.5
assert unit.get_temp_measure(2) == 26.75
assert unit.get_temp_measure(4) == 1.5
assert unit.get_temp_alarm_status == 0
assert not unit.get_button_state(1)
assert unit.get_refresh_rate == 4
unit.set_refresh_rate(6)
assert unit.get_refresh_rate == 6
unit.set_temp_threshold(temp=22.5)
assert unit.get_temp_threshold() == 22.5
samples = unit.get_temp_data_buffer
assert len(samples) == 384
assert samples[:2] == [11968, 12000]
assert samples[31] == 12960 and samples[32] == 11968
print("NATIVE_THERMAL2", unit.get_device_detail(), unit.get_temp_measure(), unit.get_temp_measure(2), unit.get_temp_measure(4), unit.get_refresh_rate, len(samples), samples[:2])
print("MATRIX_PASS")
