from machine import I2C, Pin
from unit import IDUnit, JoystickUnit, NCIRUnit, PAHUBUnit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
for channel, expected in enumerate(((35, 207, True), (201, 49, False))):
    joystick = JoystickUnit(PAHUBUnit(bus, channel=channel))
    axes = (joystick.get_x_raw(), joystick.get_y_raw(), joystick.get_button_status())
    assert axes == expected
    assert joystick.get_x() == expected[0] - 128
    assert joystick.get_y() == expected[1] - 128
    print("NATIVE_LEGACY_JOYSTICK", channel, axes)

infrared = NCIRUnit(bus)
ambient, target = infrared.get_ambient_temperature(), infrared.get_object_temperature()
assert abs(ambient - 23.25) < 0.02 and abs(target - 37.65) < 0.02
print("NATIVE_NCIR", ambient, target)

identity = IDUnit(bus)
revision, serial = identity.get_revision_number(), identity.get_serial_number()
assert revision == "0x260" and serial == "101112131415161718"
sample = identity.randint(0, 100)
assert sample == 60
print("NATIVE_ID", revision, sample)
print("MATRIX_PASS")
