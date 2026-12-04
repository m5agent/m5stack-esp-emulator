"""UIFlow2 v2.5.5 probe for one native Port A Unit per session."""
from machine import I2C, Pin

bus = I2C(0, sda=Pin(MATRIX_CONFIG["sda"]), scl=Pin(MATRIX_CONFIG["scl"]), freq=100000)
for kind in ("joystick2", "ncir2", "4relay"):
    if kind == "joystick2":
        from unit import Joystick2Unit

        unit = Joystick2Unit(bus)
        value = tuple(unit.get_axis_position())
        print("NATIVE_PORT_A joystick2", value, int(unit.get_button_status()))
        assert value == (1234, 2345)
    elif kind == "ncir2":
        from unit import NCIR2Unit

        unit = NCIR2Unit(bus)
        value = (unit.get_temperature_value, unit.get_chip_temperature)
        print("NATIVE_PORT_A ncir2", value)
        assert abs(value[0] - 31.25) < 0.01 and abs(value[1] - 24.5) < 0.01
    elif kind == "4relay":
        from unit import Relay4Unit

        unit = Relay4Unit(bus)
        unit.set_mode(1)
        mode = unit.get_mode()
        unit.set_mode(0)
        unit.set_relay_state(2, 1)
        states = tuple(int(unit.get_relay_state(i)) for i in range(1, 5))
        print("NATIVE_PORT_A 4relay", mode, states)
        assert mode == 1 and states == (0, 1, 0, 0)
    else:
        raise ValueError(kind)
print("MATRIX_PASS")
