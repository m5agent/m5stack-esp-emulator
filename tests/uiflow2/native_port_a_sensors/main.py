from machine import I2C, Pin
from time import sleep_ms
from unit import AIN4_20MAUnit, AMeterUnit, AccelUnit, MQUnit, PAHUBUnit, QRCodeUnit, RTC8563Unit, VoltmeterUnit
from unit.rtc8563 import MONTH, SECONDS, YEAR

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
rtc = RTC8563Unit(PAHUBUnit(bus, channel=0))
assert rtc.get_date_time(YEAR) == 24 and rtc.get_date_time(MONTH) == 1
before = rtc.get_date_time(SECONDS)
sleep_ms(2200)
after = rtc.get_date_time(SECONDS)
assert (after - before) % 60 >= 2
print("NATIVE_SENSORS rtc", before, after)

ammeter = AMeterUnit(PAHUBUnit(bus, channel=1))
current, raw = ammeter.get_current(), ammeter.get_adc_raw()
assert abs(current - 1250) < 1 and raw < 0
calibration = ammeter.read_calibration(5)
assert tuple(calibration) == (1000, 1000), calibration

print("NATIVE_SENSORS ameter", current, raw)

voltmeter = VoltmeterUnit(PAHUBUnit(bus, channel=2))
voltage, raw = voltmeter.get_voltage(), voltmeter.get_adc_raw()
assert abs(voltage + 5000) < 5 and raw > 0
calibration = voltmeter.read_calibration(2)
assert tuple(calibration) == (1000, 1000), calibration

print("NATIVE_SENSORS vmeter", voltage, raw)

accel = AccelUnit(PAHUBUnit(bus, channel=3))
axes = accel.get_accel()
assert all(abs(a - b) < 0.03 for a, b in zip(axes, (-5.02, 2.51, 10.04))), axes
print("NATIVE_SENSORS accel", axes)

loop_input = AIN4_20MAUnit(bus)
assert loop_input.get_adc_raw_value() == 2048
assert abs(loop_input.get_current_value() - 12.5) < 0.02
loop_input.set_cal_current(10)
assert bus.readfrom_mem(0x55, 0x30, 2) == bytes((0xe8, 0x03))
print("NATIVE_SENSORS ain4-20ma", loop_input.get_adc_raw_value(), loop_input.get_current_value())

mq = MQUnit(bus)
assert mq.get_adc_value(1) == 2048
assert mq.get_ntc_res_value() == 10000
assert bus.readfrom_mem(0x11, 0x40, 1) == b"\x00"
assert not mq.get_valid_tags()
mq.set_heat_time(42, 6)
assert mq.get_heat_time() == [42, 6]
print("NATIVE_SENSORS mq", mq.get_adc_value(1), mq.get_ntc_res_value(), mq.get_valid_tags())

reader = QRCodeUnit(i2c=bus)
assert reader.get_qrcode_data_status() == 1
assert reader.get_qrcode_data(decode=True) == "M5STACK-TEST-QR"
reader.clear_qrcode_data_status()
assert reader.get_qrcode_data_status() == 0
reader.set_device_i2c_address(0x22)
assert reader.get_device_info(0xff) == 0x22 and 0x21 not in bus.scan()
print("NATIVE_SENSORS qrcode", reader.get_device_info(0xff), reader.get_qrcode_data_status())
print("MATRIX_PASS")
