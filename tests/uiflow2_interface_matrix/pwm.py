# UIFlow2 source micropython/docs/library/machine.PWM.rst:27, :66
import time
from machine import Pin, PWM
pwm = PWM(Pin(MATRIX_CONFIG["gpio"]), freq=1000, duty_u16=32768)
try:
    actual_freq = pwm.freq()
    assert abs(actual_freq - 1000) <= 10, actual_freq
    # LEDC applies a duty change at the next PWM cycle.
    time.sleep_ms(300)
    assert abs(pwm.duty_u16() - 32768) < 512
finally:
    pwm.deinit()
print("MATRIX_PASS")
