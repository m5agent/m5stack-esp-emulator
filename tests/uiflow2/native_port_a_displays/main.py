from machine import I2C, Pin
from unit import Glass2Unit, GlassUnit, LCDUnit, MiniOLEDUnit, OLEDUnit, PAHUBUnit

bus = I2C(0, sda=Pin(2), scl=Pin(1), freq=100000)
setups = (
    ("glass", GlassUnit, bus, 0x3d, (128, 64)),
    ("lcd", LCDUnit, bus, 0x3e, (135, 240)),
    ("glass2", Glass2Unit, PAHUBUnit(bus, channel=0), 0x3c, (128, 64)),
    ("mini-oled", MiniOLEDUnit, PAHUBUnit(bus, channel=1), 0x3c, (72, 40)),
    ("oled", OLEDUnit, PAHUBUnit(bus, channel=2), 0x3c, (64, 128)),
)
for name, factory, port, address, dimensions in setups:
    panel = factory(port, address)
    panel.setRotation(0)
    size = panel.width(), panel.height()
    assert size == dimensions or size == (dimensions[1], dimensions[0]), (name, size)
    panel.fillScreen(0)
    panel.fillRect(8, 8, 10, 8, 0xffffff)
    panel.drawPixel(14, 14, 0xff0000 if name == "lcd" else 0xffffff)
    if name == "glass":
        assert port.readfrom_mem(address, 0xd0, 1) == b"\x01"
        assert port.readfrom_mem(address, 0xd1, 1) == b"\x00"
    print("NATIVE_DISPLAYS", name, address, size)
print("MATRIX_PASS")
