from machine import I2C, Pin
from time import sleep_ms
from unit import PAHUBUnit, TOF4MUnit, ToF90Unit, ToFUnit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
for name, factory, channel, millimeters in (("tof", ToFUnit, 0, 734), ("mini-tof-90", ToF90Unit, 1, 1250)):
    port = PAHUBUnit(bus, channel=channel)
    sensor = factory(port)
    value = sensor.get_range()
    assert value == millimeters, (name, value)
    print("NATIVE_RANGING", name, value)

port = PAHUBUnit(bus, channel=2)
long_tof = TOF4MUnit(port)
long_tof.set_continuous_start_measurement()
sleep_ms(80)
assert long_tof.get_data_ready
assert long_tof.get_distance == 2800, long_tof.get_distance
assert long_tof.get_model_info == (0xea, 0xcc, 0x10)
long_tof.set_i2c_address(0x2a)
assert 0x2a in port.scan() and 0x29 not in port.scan()
print("NATIVE_RANGING tof4m", 2800, 0x2a)
print("MATRIX_PASS")
