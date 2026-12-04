from machine import I2C, Pin
from unit import ACMeasureUnit, BLDCDriverUnit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
drive = BLDCDriverUnit(bus)
assert drive.get_motor_pole_pairs == 7
assert drive.get_read_back_rpm_int == 1200
drive.set_rpm_int(1800)
assert drive.get_read_back_rpm_int == 1800
assert drive.get_read_back_freq_int == 30
drive.set_open_loop_pwm(720)
assert drive.get_open_loop_pwm == 720
print("NATIVE_BLDC", drive.get_read_back_rpm_int, drive.get_read_back_freq_int, drive.get_open_loop_pwm)

meter = ACMeasureUnit(bus)
assert meter.get_voltage_byte() == 23450
assert meter.get_current_byte() == 1250
assert meter.get_active_power_byte() == 23000
assert meter.get_voltage_str().strip() == "234.5"
meter.set_voltage_coeff(13)
assert meter.get_voltage_coeff() == 13
print("NATIVE_AC_MEASURE", meter.get_voltage_byte(), meter.get_current_byte(), meter.get_active_power_byte(), meter.get_voltage_coeff())
print("MATRIX_PASS")
