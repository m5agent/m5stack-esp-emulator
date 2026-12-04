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
    glyphs = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    segments = (
        0x77, 0x7C, 0x39, 0x5E, 0x79, 0x71, 0x3D, 0x76, 0x0F, 0x0E, 0x75, 0x38,
        0x37, 0x54, 0x5C, 0x73, 0x67, 0x50, 0x49, 0x78, 0x3E, 0x1C, 0x7E, 0x64,
        0x6E, 0x5A, 0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x27, 0x7F, 0x6F,
    )
    for char, expected in zip(glyphs, segments):
        unit.set_char(char, 0)
        assert i2c.readfrom_mem(0x30, 0, 1)[0] == expected, char
    for offset in range(0, len(glyphs), 4):
        unit.set_string(glyphs[offset:offset + 4].lower())
        frame = i2c.readfrom_mem(0x30, 0, 5)
        assert frame[:2] + frame[3:] == bytes(segments[offset:offset + 4]), offset
    print("DIGI_CLOCK", unit.get_fw_version(), "ASCII_AND_STRING_GLYPHS", len(glyphs))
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
