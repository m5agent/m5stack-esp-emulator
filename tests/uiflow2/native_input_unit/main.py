from machine import I2C, Pin
from unit import Angle8Unit, CardKBUnit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
angle = Angle8Unit(bus)
assert angle.get_adc12_raw(1) == 2048
assert angle.get_adc12_raw(8) == 4095
assert angle.get_adc8_raw(1) == 128
assert angle.get_switch_status()
assert angle.get_device_spec(0xFE) == 1
angle.set_led_rgb(1, 0x123456, 75)
assert bus.readfrom_mem(0x43, 0x30, 4) == bytes((0x12, 0x34, 0x56, 75))
print("NATIVE_ANGLE8", angle.get_adc12_raw(1), angle.get_adc12_raw(8), angle.get_adc8_raw(1), angle.get_switch_status())

keyboard = CardKBUnit(bus, mode=CardKBUnit.CardKB_I2C_MODE)
assert keyboard.get_firmware_version() == 1
key = keyboard.get_char()
assert key == "A"
print("NATIVE_CARDKB2", key, keyboard.get_firmware_version())
print("MATRIX_PASS")
