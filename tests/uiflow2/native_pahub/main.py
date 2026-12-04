from machine import I2C, Pin
from unit import Joystick2Unit, PAHUBUnit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
assert bus.readfrom(0x70, 1) == b"\x00"
assert 0x63 not in bus.scan()
left_bus = PAHUBUnit(bus, channel=0)
right_bus = PAHUBUnit(bus, channel=1)
for channel, channel_bus, expected in (
    (0, left_bus, (321, 654)),
    (1, right_bus, (777, 888)),
):
    channel_bus.select_channel(channel)
    assert bus.readfrom(0x70, 1) == bytes([1 << channel])
    channel_bus.release_channel(channel)
    unit = Joystick2Unit(channel_bus)
    value = tuple(unit.get_axis_position())
    assert value == expected
    assert bus.readfrom(0x70, 1) == b"\x00"
    assert 0x63 not in bus.scan()
    print("NATIVE_PAHUB", channel, value)
print("MATRIX_PASS")
