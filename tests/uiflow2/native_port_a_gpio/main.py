from machine import I2C, Pin
try:
    from hat import Servos8Hat
except ImportError:
    # CoreS3 does not freeze the HAT package. The probe supplies the unchanged
    # release/2.5.5 m5stack/libs/hat/servo8.py as a configuration string.
    driver = {}
    exec(MATRIX_CONFIG["servo8_source"], driver)
    Servos8Hat = driver["Servos8Hat"]
from unit import ColorUnit, DACUnit, DCSSRUnit, DLightUnit, EXTIO2Unit, EXTIOUnit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
color = ColorUnit(bus)
rgba = color.get_color_raw()
assert rgba == (1024, 234, 65, 1000), rgba
print("NATIVE_GPIO color", rgba)

dac = DACUnit(bus)
assert dac.get_raw_value() == 321
dac.set_raw_value(1234)
assert dac.get_raw_value() == 1234
print("NATIVE_GPIO dac", dac.get_raw_value())

relay = DCSSRUnit(bus)
relay.on()
assert relay.value() == 1
relay.off()
assert relay.value() == 0
print("NATIVE_GPIO dcssr", relay.value())

light = DLightUnit(bus)
lux = light.get_lux()
assert abs(lux - 520) < 1, lux
bus.writeto(0x23, b"\x00")
bus.writeto(0x23, b"\x07")
bus.writeto(0x23, b"\x10")
from time import sleep_ms
sleep_ms(200)
after_reset = light.get_lux()
assert abs(after_reset - 520) < 1, after_reset
print("NATIVE_GPIO dlight", lux, after_reset)

extio = EXTIOUnit(bus)
levels = extio.digit_read_port()
assert levels == 0x81, levels
print("NATIVE_GPIO extio", levels)

extio2 = EXTIO2Unit(bus)
assert extio2.read_input_pin(1) == 1 and extio2.read_adc12_pin(2) == 2048
extio2.set_address(0x46)
assert extio2.get_address() == 0x46 and 0x45 not in bus.scan()
print("NATIVE_GPIO extio2", extio2.read_input_pin(1), extio2.read_adc12_pin(2), extio2.get_address())

servo = Servos8Hat(bus)
servo.power_on()
servo.write_servo_angle(0, 73)
servo.write_servo_pulse(1, 1500)
sample = servo.read_servo_angle(0), servo.read_servo_pulse(1), servo.get_power_state()
assert sample == (73, 1500, 1), sample
print("NATIVE_GPIO servo8-hat", sample)
print("MATRIX_PASS")
