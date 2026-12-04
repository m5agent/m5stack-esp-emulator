from machine import I2C, Pin
from unit import ByteButtonUnit, ByteSwitchUnit
bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
button = ByteButtonUnit(bus)
switch = ByteSwitchUnit(bus)
for name, unit, bitmap, address in (
    ("bytebutton", button, 0xA5, 0x47),
    ("byteswitch", switch, 0x5A, 0x46),
):
    measured = unit.get_byte_button_status()
    assert measured == bitmap
    assert unit.get_firmware_version() == 1
    assert unit.get_i2c_address() == address
    assert unit.get_led_brightness(1) == 91
    unit.set_led_brightness(1, 67)
    assert unit.get_led_brightness(1) == 67
    unit.set_irq_enable(True)
    assert unit.get_irq_enable() == 1
    unit.set_i2c_address(address + 0x10)
    assert unit.get_i2c_address() == address + 0x10
    assert unit.get_byte_button_status() == bitmap
    print("NATIVE_BYTE", name, measured, unit.get_firmware_version(), unit.get_i2c_address(), unit.get_led_brightness(1), unit.get_irq_enable())
print("MATRIX_PASS")
