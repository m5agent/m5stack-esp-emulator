import M5
from errno import ENODEV
from machine import I2C, Pin
from time import sleep_ms


def require_nack(bus, address):
    try:
        # UIFlow2 uses i2c_master_probe for zero-byte writes.
        bus.writeto(address, b"")
    except OSError as error:
        # ESP-IDF 5.5's address-only probe returns ESP_ERR_NOT_FOUND on NACK.
        assert error.args[0] in (ENODEV, 0x105), (address, error)
        print("ADV_UNIT_NACK", hex(address), error.args[0])
    else:
        raise AssertionError(("unexpected ACK", address))


def joystick2(bus, expected):
    from unit import Joystick2Unit

    unit = Joystick2Unit(bus)
    x, y = unit.get_axis_position()
    actual = (x, y, unit.get_button_status())
    assert actual == tuple(expected), actual
    unit.fill_color_rgb(0x12, 0x34, 0x56)
    assert bus.readfrom_mem(0x63, 0x30, 3) == bytes((0x56, 0x34, 0x12))
    return actual


def env_iii(bus, expected):
    from unit import ENVUnit

    unit = ENVUnit(bus, type=3)
    actual = (unit.read_temperature(), unit.read_humidity(), unit.read_pressure())
    assert abs(actual[0] - expected[0]) <= 0.05, actual
    assert abs(actual[1] - expected[1]) <= 0.05, actual
    assert abs(actual[2] - expected[2]) <= 0.05, actual
    return actual


def tof4m(bus, expected):
    from unit import TOF4MUnit

    unit = TOF4MUnit(bus)
    unit.set_continuous_start_measurement()
    sleep_ms(80)
    assert unit.get_data_ready
    actual = unit.get_distance
    assert actual == expected, actual
    assert unit.get_model_info == (0xea, 0xcc, 0x10)
    unit.set_i2c_address(0x2a)
    assert bus.readfrom_mem(0x2a, 0x010f, 3, addrsize=16) == bytes((0xea, 0xcc, 0x10))
    require_nack(bus, 0x29)
    return actual


def cardkb(bus, expected):
    from unit import CardKBUnit

    unit = CardKBUnit(bus, mode=CardKBUnit.CardKB_I2C_MODE)
    key = unit.get_key()
    assert key == expected, key
    assert unit.get_key() is None
    assert unit.get_firmware_version() == 1
    return key


M5.begin()
bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
print("ADV_UNIT_BUS", M5.getBoard(), bus)
name = MATRIX_CONFIG["unit"]
for address in MATRIX_CONFIG["nack"]:
    require_nack(bus, address)
if name == "detached":
    result = "NACK"
else:
    probes = {"joystick2": joystick2, "env-iii": env_iii, "tof4m": tof4m, "cardkb": cardkb}
    result = probes[name](bus, MATRIX_CONFIG["expected"])
print("ADV_UNIT_RESULT", name, result)
display = M5.Lcd
display.setRotation(0)
display.setBrightness(255)
assert (display.width(), display.height()) == (240, 135)
display.fillScreen(0x17324A)
display.setTextColor(0xFFFFFF, 0x17324A)
display.setFont(display.FONTS.DejaVu18)
display.drawString(name, 16, 30)
display.drawString(str(result), 16, 69)
print("MATRIX_PASS")
