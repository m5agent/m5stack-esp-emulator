from machine import I2C, Pin
from unit import Encoder8Unit, ExtEncoderUnit, PAHUBUnit, PBHUBUnit, Servos8Unit, Step16Unit, TimerPWRUnit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)

step = Step16Unit(bus)
assert step.get_encoder_value() == 13
step.set_led_brightness(42)
step.set_rgb_value(0x123456)
assert step.get_led_brightness() == 42
assert step.get_rgb_value() == (0x12, 0x34, 0x56)
step.set_addr(0x49)
assert step.get_addr() == 0x49 and 0x48 not in bus.scan()
print("NATIVE_CONTROLS step16", step.get_encoder_value(), step.get_addr(), step.get_rgb_value())

timer = TimerPWRUnit(bus)
assert not timer.get_button_status(0) and not timer.get_button_status(1)
assert timer.get_usb_voltage() == 5010 and timer.get_battery_voltage() == 3770
assert timer.is_charging()
timer.set_grove_output_status(True)
assert timer.get_grove_output_status()
timer.set_power_on_time(12, 34, 56)
assert bus.readfrom_mem(0x56, 0x30, 3) == bytes((12, 34, 56))
print("NATIVE_CONTROLS timerpwr", timer.get_usb_voltage(), timer.get_battery_voltage(), timer.is_charging())

for channel, label, version, analog in ((0, "pbhub", 1, 511), (1, "pbhub-v11", 2, 1023)):
    hub = PBHUBUnit(PAHUBUnit(bus, channel=channel))
    assert hub.read_status(0xfe) == version
    assert hub.digital_read(3, 0)
    assert hub.analog_read(3) == analog
    hub.pwm_write(3, 1, 80)
    assert hub.pwm_read(3, 1) == 80
    hub.set_rgb_led_num(3, 4)
    hub.set_rgb_color_pos(3, 2, 0x123456)
    if version == 2:
        hub.set_servo_angle(3, 0, 90)
        hub.set_servo_pulse(3, 1, 1500)
    print("NATIVE_CONTROLS", label, version, analog, hub.pwm_read(3, 1))

encoder = Encoder8Unit(bus)
assert encoder.get_counter_value(1) == -41
assert encoder.get_increment_value(1) == -41
assert encoder.get_increment_value(1) == 0
assert encoder.get_button_status(1) and encoder.get_switch_status()
encoder.set_counter_value(1, 102030)
assert encoder.get_counter_value(1) == 102030
encoder.reset_counter_value(1)
assert encoder.get_counter_value(1) == 0
print("NATIVE_CONTROLS 8encoder", encoder.get_counter_value(1), encoder.get_switch_status())

external = ExtEncoderUnit(bus)
assert external.get_perimeter() == 4294967295
assert external.get_pulse() == 2048
external.set_perimeter(310)
assert external.get_perimeter() == 310
external.reset_rotary_value()
assert external.get_rotary_value() == 8192
print("NATIVE_CONTROLS extencoder", external.get_perimeter(), external.get_pulse(), external.get_rotary_value())

servos = Servos8Unit(bus)
servos.set_mode(servos.SERVO_CTL_MODE, 0)
servos.set_servo_angle(76, 0)
servos.set_servo_pulse(1500, 0)
assert servos.get_servo_angle(0) == 76
assert bus.readfrom_mem(0x25, 0x60, 2) == bytes((0xdc, 0x05))
# UIFlow divides the hardware pulse register by ten on read.
assert servos.get_servo_pulse(0) == 150
assert servos.get_device_spec(0xfe) == 1
print("NATIVE_CONTROLS 8servos", servos.get_servo_angle(0), servos.get_servo_pulse(0))
print("MATRIX_PASS")
