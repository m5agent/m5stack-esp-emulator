"""Guest-side advertisement bytes and same-connection M5BLE binding checks."""

import bluetooth
import json
import time
from bleuart import ble_advertising
from m5ble import m5ble

SERVICE = "4fafc201-1fb5-459e-8fcc-c5c9c331914b"
CHARACTERISTIC = "beb5483e-36e1-4688-b7f5-ea07361b26a8"
UUID32 = bytes.fromhex("78563412")


def emit(api, status, value):
    print("SDK_RESULT " + json.dumps({"api": api, "status": status, "value": value}))


def lookup(name, server, index, expected=None):
    try:
        selected = server.get_client(index)
        valid = expected is not None and selected is expected and selected.connect_handle == expected.connect_handle
        emit(name, "PASS" if valid else "FAIL", selected.connect_handle)
    except IndexError as error:
        emit(name, "PASS" if expected is None else "ERROR", [type(error).__name__, str(error)])
    except Exception as error:
        emit(name, "ERROR", [type(error).__name__, str(error)])


disconnected = False


def connected(connection):
    server, client = connection
    emit("m5ble.Server.connect_callback", "OBSERVED", client.connect_handle)
    lookup("m5ble.Server.get_client", server, 0, client)
    lookup("m5ble.Server.get_client.out_of_range", server, 1)


def disconnected_callback(connection):
    global disconnected
    server, client = connection
    emit("m5ble.Server.disconnect_callback", "PASS" if not server.get_clients() else "FAIL",
         client.connect_handle)
    lookup("m5ble.Server.get_client.after_disconnect", server, 0)
    disconnected = True


device = m5ble.Device(name="M5SDKLINK")
try:
    server = device.server
    server.add_service(SERVICE, (server.create_characteristic(CHARACTERISTIC, read=True),))
    server.on_connected(connected)
    server.on_disconnected(disconnected_callback)
    payload = m5ble.advertising_payload(name="M5SDKLINK", services=[bluetooth.UUID(UUID32)])
    server._payload = payload
    for decoder in (ble_advertising, m5ble):
        api = decoder.__name__ + ".uuid32_advertised"
        try:
            decoded = [bytes(uuid).hex() for uuid in decoder.decode_services(payload)]
            emit(api, "PASS" if decoded == [UUID32.hex()] else "FAIL", decoded)
        except Exception as error:
            emit(api, "ERROR", [type(error).__name__, str(error)])
    server.start(interval_us=300000)
    device._ble.gatts_write(server._value_handles[0][0], b"SDK_BLE_VALUE")
    emit("m5ble.Server.AD_payload", "OBSERVED", bytes(payload).hex())
    deadline = time.ticks_add(time.ticks_ms(), 35000)
    while not disconnected and time.ticks_diff(deadline, time.ticks_ms()) > 0:
        time.sleep_ms(50)
    if disconnected:
        time.sleep_ms(700)
finally:
    device.deinit()

print("SDK_PROBE_DONE")
