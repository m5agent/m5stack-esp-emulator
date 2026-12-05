"""UIFlow2 v2.5.5 RollerCANUnit I2C register probe on Core2 Port A."""
from machine import I2C, Pin
from unit import RollerCANUnit

bus = I2C(0, sda=Pin(32), scl=Pin(33), freq=100000)
unit = RollerCANUnit(bus, mode=RollerCANUnit.I2C_MODE)
assert unit.get_firmware_version() == 3
assert bus.readfrom_mem(0x64, 0xf4, 1) == bytes((2,))
assert unit.get_motor_speed() == -103
unit.set_motor_mode(2)
unit.set_motor_speed(-148)
unit.set_motor_position(-111)
assert unit.get_motor_mode() == 2
assert unit.get_motor_speed() == -148
assert unit.get_motor_position() == -111
print("NATIVE_ROLLERCANUNIT_CORE2", unit.get_motor_mode(),
      unit.get_motor_speed(), unit.get_motor_position())
print("MATRIX_PASS")
