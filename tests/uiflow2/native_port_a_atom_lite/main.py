"""UIFlow2 v2.5.5 Port A Step16/DDS/Joystick2 probe on Atom Lite."""
from machine import I2C, Pin
from unit import DDSUnit, Joystick2Unit, Step16Unit

bus = I2C(0, sda=Pin(26), scl=Pin(32), freq=100000)
step = Step16Unit(bus)
assert step.get_addr() == 0x48
assert step.get_encoder_value() == 7
assert step.get_firmware_version() == 1

dds = DDSUnit(bus)
dds.set_freq(0, 1000)
assert bus.readfrom_mem(0x31, 0x30, 4) == b"\x80\x00\x68\xdb"

joystick = Joystick2Unit(bus)
assert joystick.get_axis_position() == (1234, 2345)
assert joystick.get_button_status()
print("NATIVE_PORT_A_UNITS", step.get_encoder_value(), step.get_addr(),
      bus.readfrom_mem(0x31, 0x30, 4).hex(), joystick.get_axis_position())
print("MATRIX_PASS")
