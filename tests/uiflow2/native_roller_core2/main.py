"""UIFlow2 v2.5.5 Roller485Unit I2C register probe on Core2 Port A."""
from machine import I2C, Pin
from unit import Roller485Unit

bus = I2C(0, sda=Pin(32), scl=Pin(33), freq=100000)
unit = Roller485Unit(bus, mode=Roller485Unit.I2C_MODE)
assert unit.get_firmware_version() == 3
assert bus.readfrom_mem(0x64, 0xf4, 1) == bytes((1,))
assert unit.get_motor_speed() == -101
unit.set_motor_mode(2)
unit.set_motor_speed(-146)
unit.set_motor_position(-111)
assert unit.get_motor_mode() == 2
assert unit.get_motor_speed() == -146
assert unit.get_motor_position() == -111
print("NATIVE_ROLLER485UNIT_CORE2", unit.get_motor_mode(),
      unit.get_motor_speed(), unit.get_motor_position())
print("MATRIX_PASS")
