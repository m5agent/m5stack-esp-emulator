from machine import I2C, Pin
from unit import BMM350Unit, Thermal2Unit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
unit = BMM350Unit(bus)
mapped = unit.get_mag()
assert all(abs(value - fixture) < 0.03 for value, fixture in zip(mapped, (18.5, -12.25, -31.0)))
unit.set_axis_mapping(1, 2, 3)
field = unit.get_mag()
expected = (12.25, -18.5, 31.0)
assert all(abs(value - fixture) < 0.03 for value, fixture in zip(field, expected))
temperature = unit.get_temperature()
assert abs(temperature - 27.5) < 0.03
assert unit.get_mag_raw()[1] < 0
unit.set_output_data_rate(50)
assert unit.get_output_data_rate() == 50
print("NATIVE_BMM350", field, temperature, unit.get_output_data_rate())

thermal = Thermal2Unit(bus)
assert thermal.get_temp_measure() == 29.5
assert thermal.get_temp_measure(2) == 26.75
assert len(thermal.get_temp_data_buffer) == 384
print("NATIVE_THERMAL2_SHARED", thermal.get_temp_measure(), thermal.get_temp_measure(2))
print("MATRIX_PASS")
