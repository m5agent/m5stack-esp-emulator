from machine import I2C, Pin
from unit import ACSSRUnit, CardKBUnit, DDSUnit, EncoderUnit, KMeterISOUnit, PAHUBUnit, ScrollUnit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
for name, channel, keys in (("cardkb", 0, [81]), ("cardkb-original", 1, [97, 98])):
    keyboard = CardKBUnit(PAHUBUnit(bus, channel=channel), mode=CardKBUnit.CardKB_I2C_MODE)
    readback = [keyboard.get_key() for _ in keys]
    assert readback == keys, readback
    print("NATIVE_INSTRUMENTS", name, readback, keyboard.get_firmware_version())

encoder = EncoderUnit(PAHUBUnit(bus, channel=2))
assert encoder.get_button_status()
encoder.set_rotary_value(-16)
assert encoder.get_rotary_value() == -16
print("NATIVE_INSTRUMENTS encoder", encoder.get_rotary_value(), encoder.get_button_status())

scroll = ScrollUnit(PAHUBUnit(bus, channel=3))
assert scroll.get_button_status()
scroll.set_rotary_value(1234)
assert scroll.get_rotary_value() == 1234
scroll.reset_rotary_value()
assert scroll.get_rotary_value() == 0
print("NATIVE_INSTRUMENTS scroll", scroll.get_rotary_value(), scroll.get_button_status())

dds = DDSUnit(bus)
dds.set_freq_phase(1, 123456, 1, 90)
dds.output(1, 1)
raw = bus.readfrom_mem(0x31, 0x30, 6)
assert int.from_bytes(raw[:4], "big") & 0xfffffff == int(123456 * 268435456 / 10000000), raw
assert int.from_bytes(raw[4:], "big") & 0xfff == 512, raw
print("NATIVE_INSTRUMENTS dds", raw.hex())

relay = ACSSRUnit(bus)
relay.on()
assert relay.value() and relay.get_firmware_version() == 3
relay.set_address(0x52)
assert relay.value() and 0x50 not in bus.scan()
relay.off()
assert not relay.value()
print("NATIVE_INSTRUMENTS acssr", relay.get_firmware_version(), relay.value())

meter = KMeterISOUnit(bus)
assert meter.is_ready()
assert abs(meter.get_thermocouple_temperature() + 12.5) < 0.01
assert abs(meter.get_internal_temperature() - 30) < 0.01
print("NATIVE_INSTRUMENTS kmeter-iso-v11", meter.get_thermocouple_temperature(), meter.get_internal_temperature())
print("MATRIX_PASS")
