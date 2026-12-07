# UIFlow2 coder docs/system/wlan.sta.md:32, :90 and :139
import network
wlan = network.WLAN(network.STA_IF)
try:
    wlan.active(True)
    assert any(item[0] == MATRIX_CONFIG["ssid"].encode() for item in wlan.scan())
finally:
    wlan.active(False)
print("MATRIX_PASS")
