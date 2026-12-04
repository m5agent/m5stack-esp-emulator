from machine import I2C, Pin

i2c = I2C(1, scl=Pin(1), sda=Pin(2), freq=100000)
kind = MATRIX_CONFIG["unit"]

if kind == "encoder-motor-driver":
    from unit import EncoderMotorDriverUnit

    unit = EncoderMotorDriverUnit(i2c)
    unit.set_encoder_count(-321)
    assert unit.read_encoder_count() == -321
    unit.set_motor_pwm_duty(-50)
    assert i2c.readfrom_mem(0x2F, 0x20, 1)[0] > 127
    unit.set_i2c_address(0x2E)
    assert unit.get_i2c_address() == 0x2E and 0x2F not in i2c.scan()
    print("ENCODER_MOTOR", unit.read_encoder_count(), unit.get_firmware_version())
elif kind == "encoder4-motor-driver":
    from unit import Encoder4MotorDriverUnit

    unit = Encoder4MotorDriverUnit(i2c)
    for channel in range(4):
        unit.set_encoder_count(channel, -100 - channel)
        assert unit.read_encoder_count(channel) == -100 - channel
    assert unit.get_position_pid(3) == (3, 1, 15)
    unit.enable_soft_start(3)
    assert unit.is_soft_start_enabled(3) and not unit.is_soft_start_enabled(0)
    unit.disable_soft_start(3)
    assert not unit.is_soft_start_enabled(3)
    unit.set_i2c_address(0x25)
    assert unit.get_i2c_address() == 0x25 and 0x24 not in i2c.scan()
    print("ENCODER4_MOTOR", unit.read_encoder_count(3), unit.get_firmware_version())
elif kind == "digi-clock":
    from unit import DigiClockUnit

    unit = DigiClockUnit(i2c)
    unit.clear()
    unit.set_string("12:34")
    unit.set_brightness(7)
    assert i2c.readfrom_mem(0x30, 0, 5) == bytes((6, 91, 1, 79, 102))
    assert unit.get_fw_version() == 1
    print("DIGI_CLOCK", unit.get_fw_version())
elif kind == "kmeter":
    from unit import KMeterUnit

    unit = KMeterUnit(i2c)
    try:
        unit.get_thermocouple_temperature()
    except AttributeError as error:
        assert "_TEMPERATURE_REG" in str(error)
        print("KMETER_STOCK_DRIVER_FAIL", error)

    import struct

    thermocouple, internal = struct.unpack(">hh", i2c.readfrom_mem(0x66, 0, 4))
    assert thermocouple / 16 == -12.25 and internal / 256 == 23.5
    assert i2c.readfrom_mem(0x66, 4, 4) == b"1\x85\x01\x00"
    i2c.writeto_mem(0x66, 0x0E, b"\x00\x0c")
    assert i2c.readfrom_mem(0x66, 0x0E, 2) == b"\x00\x0c"
    i2c.writeto_mem(0x66, 8, b"\x67\x98")
    assert i2c.readfrom_mem(0x67, 8, 1) == b"\x67" and 0x66 not in i2c.scan()
    print("KMETER_CONTROLLER", thermocouple / 16, internal / 256)
elif kind == "mini-bps-v11":
    from unit import BPSUnit

    unit = BPSUnit(i2c)
    temperature = unit.get_temperature()
    pressure = unit.get_pressure()
    assert abs(temperature - 25) < 0.25 and abs(pressure - 1013.25) < 1
    print("MINI_BPS_V11", temperature, pressure, unit.get_altitude())
else:
    raise ValueError(kind)

print("MATRIX_PASS")
