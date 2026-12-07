# UIFlow2 coder docs/unit/env.md:35 and :50
from machine import I2C, Pin
from unit import ENVUnit
bus = I2C(MATRIX_CONFIG["bus"], scl=Pin(MATRIX_CONFIG["scl"]),
          sda=Pin(MATRIX_CONFIG["sda"]), freq=100000)
sensor = ENVUnit(i2c=bus, type=3)
assert abs(sensor.read_temperature() - MATRIX_CONFIG["temperature_c"]) < 0.1
print("MATRIX_PASS")
