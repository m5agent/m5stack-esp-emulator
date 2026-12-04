from machine import I2C, Pin
from unit import ADCUnit, ADCV11Unit, DAC2Unit, GestureUnit, PAHUBUnit, RFIDUnit, TVOCUnit, UltrasoundI2CUnit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
adc = ADCUnit(PAHUBUnit(bus, address=0x77, channel=0))
voltage = adc.get_voltage()
assert abs(voltage - 1.75) < 0.01, voltage
print("NATIVE_MIXED adc", voltage)

adc11 = ADCV11Unit(PAHUBUnit(bus, address=0x77, channel=1))
voltage = adc11.get_voltage()
assert abs(voltage - 2.5) < 0.01, voltage
print("NATIVE_MIXED adc-v11", voltage)

dac = DAC2Unit(bus)
dac.set_dacoutput_voltage_range(dac.RANGE_10V)
dac.set_voltage_both(3, 6)
raw = bus.readfrom_mem(0x59, 1, 5)
assert raw == b"\x11\xcc\x4c\x99\x99", raw
print("NATIVE_MIXED dac2", raw.hex())

sonar = UltrasoundI2CUnit(bus)
distance = sonar.get_target_distance()
assert abs(distance - 345.25) < 0.02, distance
print("NATIVE_MIXED ultrasonic-i2c", distance)

tvoc = TVOCUnit(bus)
raw = tvoc.measure_raw()
assert tuple(raw) == (23456, 12345), raw
print("NATIVE_MIXED tvoc", raw)

rfid = RFIDUnit(bus)
assert rfid.is_new_card_present()
uid = rfid.read_card_uid()
assert bytes(uid[:4]) == b"\x04\x01\x02\x03", uid
assert bytes(rfid.read(4)) == bytes(16)
rfid.write(4, bytearray(range(1, 17)))
data = rfid.read(4)
assert bytes(data) == bytes(range(1, 17)), data
print("NATIVE_MIXED rfid", bytes(uid[:4]).hex(), bytes(data).hex())

gesture = GestureUnit(bus)
assert bus.readfrom_mem(0x73, 0, 2) == b"\x20\x76"
print("NATIVE_MIXED gesture", bus.readfrom_mem(0x73, 0x43, 1).hex())
print("MATRIX_PASS")
