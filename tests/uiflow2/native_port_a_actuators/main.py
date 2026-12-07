from machine import I2C, Pin
from unit import HbridgeUnit, MiniScaleUnit, PAHUBUnit, ScalesUnit, WeightI2CUnit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
for channel, name, current in ((0, "hbridge", 0.25), (1, "hbridge-v11", 0.5)):
    motor = HbridgeUnit(PAHUBUnit(bus, channel=channel))
    assert motor.get_adc_value(1, 16) == 2048
    assert motor.get_vin_current() == current
    motor.set_direction(2)
    motor.set_16bit_pwm(32767)
    assert motor.get_driver_config(0) == 2 and motor.get_driver_config(2) == 32767
    print("NATIVE_ACTUATORS", name, motor.get_adc_value(1, 16), motor.get_vin_current())

weight = WeightI2CUnit(PAHUBUnit(bus, channel=2))
assert weight.get_adc_raw == 123456
assert weight.get_weight_float == -123.5 and weight.get_weight_int == -123
weight.set_reset_offset()
assert weight.get_weight_float == 0
print("NATIVE_ACTUATORS weight-i2c", weight.get_adc_raw, weight.get_weight_float)

scales = ScalesUnit(PAHUBUnit(bus, channel=3))
assert scales.get_scale_value(0) == -777
assert scales.get_scale_value(1) == -42
scales.set_current_raw_offset()
assert scales.get_scale_value(2) == -777
assert scales.get_scale_value(1) == 0
print("NATIVE_ACTUATORS scales", scales.get_scale_value(0), scales.get_scale_value(1))

mini = MiniScaleUnit(PAHUBUnit(bus, channel=4))
assert mini.adc == 120000 and mini.weight == 123.5
assert not mini.button
mini.set_average_filter_level(5)
assert mini.get_average_filter_level() == 5
mini.reset()
assert mini.weight == 0
print("NATIVE_ACTUATORS mini-scales", mini.adc, mini.weight, mini.get_average_filter_level())
print("MATRIX_PASS")
