# UIFlow2 coder docs/system/wlan.ap.md:32 and :80
import time
import network
wlan = network.WLAN(network.AP_IF)
try:
    wlan.active(True)
    assert wlan.active()
    time.sleep_ms(500)
finally:
    wlan.active(False)
print("MATRIX_PASS")
