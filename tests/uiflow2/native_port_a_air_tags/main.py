from machine import I2C, Pin
from time import sleep_ms
from unit import CO2LUnit, CO2Unit, NFCUnit, PAHUBUnit, RFIDUnit, TMOSUnit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
for name, factory, channel, fixture in (
    ("co2", CO2Unit, 0, (660, -5.5, 41)),
    ("co2l", CO2LUnit, 1, (950, 27.2, 63)),
):
    port = PAHUBUnit(bus, channel=channel)
    device = factory(port)
    device.set_start_periodic_measurement()
    assert device.is_data_ready()
    ppm, driver_temp, humidity = device.co2, device.temperature, device.humidity
    assert ppm == fixture[0] and abs(humidity - fixture[2]) < 0.02
    port.writeto(0x62, b"\xec\x05")
    sleep_ms(1)
    words = port.readfrom(0x62, 9)
    wire_temp = -45 + 175 * int.from_bytes(words[3:5], "big") / 65535
    assert abs(wire_temp - fixture[1]) < 0.01
    assert abs(driver_temp - wire_temp) < 0.7
    print("NATIVE_AIR_TAGS", name, ppm, driver_temp, wire_temp, humidity)
    device.set_stop_periodic_measurement()

tmos = TMOSUnit(bus)
tmos.set_tmos_sensitivity(2208)
assert bus.readfrom_mem(0x5a, 0x1d, 1) == b"\x0a"
tmos.refresh_state()
states = tmos.get_presence_state(), tmos.get_motion_state(), tmos.get_tamb_shock_state()
assert states == (True, False, True), states
raw = tmos.get_tobject_raw_value(), tmos.get_tambient_raw_value()
assert raw == (3240, 2130), raw
print("NATIVE_AIR_TAGS tmos-pir", raw, states)

rfid2 = RFIDUnit(bus)
assert rfid2.is_new_card_present()
uid = bytes(rfid2.read_card_uid()[:7])
assert uid == b"\x04\x01\x02\x03\x04\x05\x06", uid
assert bytes(rfid2.read(4)) == bytes(16)
rfid2.write(4, bytearray(range(1, 17)))
block = bytes(rfid2.read(4))
assert block == bytes(range(1, 17)), block
print("NATIVE_AIR_TAGS rfid2", uid.hex(), block.hex())

nfc = NFCUnit(bus)
assert nfc.detect() is None
print("NATIVE_AIR_TAGS nfc", 0x50, "no-tag")
print("MATRIX_PASS")
