import math
from machine import I2C, Pin
from time import sleep_ms
from unit import ENVPROUnit, HeartUnit, IMUProUnit, IMUUnit, PAHUBUnit, ThermalUnit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
imu = IMUUnit(PAHUBUnit(bus, channel=0))
accel = imu.get_accelerometer()
assert abs(accel[0] + 4.903325) < 0.05, accel
print("NATIVE_MOTION mini-imu", accel)

pro = IMUProUnit(PAHUBUnit(bus, channel=1))
accel, mag, pressure = pro.get_accelerometer(), pro.get_magnetometer(), pro.get_pressure()
assert abs(accel[1] - 0.25) < 0.05 and abs(pressure - 987.5) < 1, (accel, mag, pressure)
assert abs(mag[0] - 30) < 5, mag
print("NATIVE_MOTION mini-imu-pro", accel, mag, pressure)

heart = HeartUnit(bus)
sleep_ms(220)
heart._max30100.update()
sample = heart.get_ir(), heart.get_red()
assert sample == (3200, 1600), (sample, bus.readfrom_mem(0x57, 2, 6))
print("NATIVE_MOTION heart", sample)

thermal = ThermalUnit(bus)
thermal.set_refresh_rate(3)
thermal.update_temperature_buffer()
frame = thermal.get_temperature_buffer()
assert len(frame) == 768 and all(math.isfinite(t) for t in frame)
assert 0 < min(frame) < max(frame) < 100, (min(frame), max(frame))
print("NATIVE_MOTION thermal", len(frame), min(frame), max(frame))

env = ENVPROUnit(bus)
sleep_ms(2200)
temperature, pressure = env.get_temperature(), env.get_pressure()
humidity, gas = env.get_humidity(), env.get_gas_resistance()
assert abs(temperature + 12.5) < 0.1 and abs(pressure - 990) < 0.1, (temperature, pressure)
assert abs(humidity - 63) < 0.1 and abs(gas - 82) < 0.1, (humidity, gas)
print("NATIVE_MOTION env-pro", temperature, humidity, pressure, gas)
print("MATRIX_PASS")
