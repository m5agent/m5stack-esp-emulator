# UIFlow2 coder docs/system/m5ble.md:86, :98 and :140
import time
from m5ble import M5BLE
advertisement = False
def on_found(client, *args):
    global advertisement
    advertisement = True
device = M5BLE.Device("UIFlowMatrix")
try:
    device.client.on_server_found(on_found)
    device.client.scan(timeout=2000, connect_on_found=False,
                       target_name_prefix=MATRIX_CONFIG["peer_prefix"])
    time.sleep_ms(2500)
    assert advertisement
finally:
    device.deinit()
print("MATRIX_PASS")
