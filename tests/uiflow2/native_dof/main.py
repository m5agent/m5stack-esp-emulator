from machine import I2C, Pin
from unit import DoF6Unit, DoF9Unit, DoF10Unit, PAHUBUnit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
for channel, driver, expected in (
    (0, DoF6Unit, {0x68}),
    (1, DoF9Unit, {0x69, 0x14}),
    (2, DoF10Unit, {0x68, 0x14, 0x76}),
):
    channel_bus = PAHUBUnit(bus, channel=channel)
    visible = set(channel_bus.scan())
    imu_address = 0x69 if channel == 1 else 0x68
    assert expected <= visible and (0x68 if channel == 1 else 0x69) not in visible
    unit = driver(channel_bus, addr=imu_address)
    accel, gyro = unit.get_accel(), unit.get_gyro()
    temperature = unit.get_temperature("imu") if channel else unit.get_temperature()
    assert abs(accel[0] - 2.45166) < 0.03
    assert abs(accel[2] - 9.80665) < 0.03
    assert abs(gyro[1] - 0.17453) < 0.01
    assert abs(temperature - 29.5) < 0.02
    magnetic = unit.get_mag() if channel else None
    if channel:
        assert all(abs(value - target) < 0.2 for value, target in zip(magnetic, (18.5, -12.25, -31)))
    pressure = unit.get_pressure() if channel == 2 else None
    if channel == 2:
        assert abs(pressure - 1002.5) < 0.02
        assert unit.get_temperature() == 29.5
    print("NATIVE_DOF", channel, accel, gyro, temperature, pressure, magnetic)
print("MATRIX_PASS")
