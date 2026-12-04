from machine import I2C, Pin
from unit import INA226Unit, PAHUBUnit, Servos8V2Unit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
servo = Servos8V2Unit(bus)
assert servo.get_firmware_version() == 1
assert servo.get_i2c_address() == 0x25
servo.set_channel_mode(0, servo.MODE_SERVO)
servo.set_servo_angle(0, 73)
assert servo.get_channel_mode(0) == servo.MODE_SERVO
assert servo.get_servo_angle(0) == 73
assert servo.get_dc_voltage() == 11800
servo.set_rgb_buffer(0, 0x124578)
assert servo.get_rgb_buffer(0) == 0x124578
print("NATIVE_SERVOS8_V2", servo.get_servo_angle(0), servo.get_dc_voltage(), servo.get_rgb_buffer(0))

for channel, kind, voltage, current in ((0, "1A", 5.5, 0.35), (1, "10A", 12.25, 1.25)):
    power = INA226Unit(PAHUBUnit(bus, channel=channel), type=kind)
    samples = (power.read_bus_voltage(), power.read_current(), power.read_power())
    assert abs(samples[0] - voltage) < 0.005
    assert abs(samples[1] - current) < 0.005
    assert abs(samples[2] - voltage * current) < 0.02
    print("NATIVE_INA226", kind, samples)
print("MATRIX_PASS")
