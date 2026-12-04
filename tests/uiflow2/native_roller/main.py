from machine import I2C, Pin
from unit import PAHUBUnit, Roller485Unit, RollerCANUnit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
for channel, name, driver, product, speed in (
    (0, "roller485", Roller485Unit, 1, -101),
    (1, "roller485-lite", Roller485Unit, 1, -102),
    (2, "rollercan", RollerCANUnit, 2, -103),
    (3, "rollercan-lite", RollerCANUnit, 2, -104),
):
    port = PAHUBUnit(bus, channel=channel)
    unit = driver(port, mode=driver.I2C_MODE)
    assert unit.get_firmware_version() == 3
    assert port.readfrom_mem(0x64, 0xf4, 1) == bytes((product,))
    assert unit.get_motor_speed() == speed
    unit.set_motor_mode(2)
    unit.set_motor_speed(speed - 45)
    unit.set_motor_position(-111)
    assert unit.get_motor_mode() == 2
    assert unit.get_motor_speed() == speed - 45
    assert unit.get_motor_position() == -111
    assert unit.get_motor_speed_readback() == 0
    new_address = 0x65 + channel
    unit.set_i2c_address(new_address)
    assert unit.get_i2c_address() == new_address
    assert unit.get_motor_position() == -111
    try:
        port.readfrom_mem(0x64, 0xff, 1)
    except OSError:
        pass
    else:
        raise AssertionError("old Roller address still responds")
    print("NATIVE_ROLLER", name, product, unit.get_motor_speed(), unit.get_motor_position(), new_address)
print("MATRIX_PASS")
