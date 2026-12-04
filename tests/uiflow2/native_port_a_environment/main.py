from machine import I2C, Pin
from unit import BPSUnit, ENVUnit, PAHUBUnit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
bps = BPSUnit(PAHUBUnit(bus, address=0x77, channel=0))
temperature, pressure = bps.get_temperature(), bps.get_pressure()
assert abs(temperature - 24) < 0.1 and abs(pressure - 997) < 1, (temperature, pressure)
print("NATIVE_ENVIRONMENT bps", temperature, pressure)

fixtures = (
    # ENV-I is injected at -5.3 C. The wire sign is bit 7 of the decimal byte
    # (0x83 below), but the stock driver only inspects the integer byte and
    # returns +5.3 C, the same value this case records (uiflow_micropython #193).
    ("env", 5.3, 56.8, 995),
    ("env-ii", -5.25, 62.4, 996),
    ("env-iii", 27.25, 63.4, 997),
    ("env-iv", 28.25, 64.4, 998),
)
for channel, (name, t, h, p) in enumerate(fixtures, 1):
    port = PAHUBUnit(bus, address=0x77, channel=channel)
    env = ENVUnit(port, channel)
    sample = env.read_temperature(), env.read_humidity(), env.read_pressure()
    assert all(abs(a - b) < 0.2 for a, b in zip(sample, (t, h, p))), (name, sample)
    if name == "env":
        raw = port.readfrom_mem(0x5c, 0, 5)
        assert raw[2:4] == b"\x05\x83", raw
        print("DHT12_NEGATIVE", raw.hex(), sample[0])
    print("NATIVE_ENVIRONMENT", name, sample)
print("MATRIX_PASS")
