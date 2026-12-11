"""Guest-side binding probes. The runner supplies PEER and CERTIFICATE_HEX."""

import binascii
import json
import time


def emit(name, status, value):
    print("SDK_RESULT " + json.dumps({"api": name, "status": status, "value": value}))


def check(name, operation, expected, *, traceback=False):
    try:
        value = operation()
        emit(name, "PASS" if value == expected else "FAIL", value)
    except Exception as error:
        if traceback:
            import sys

            sys.print_exception(error)
        emit(name, "ERROR", [type(error).__name__, str(error)])


def rejected(operation, exception_type):
    try:
        operation()
    except exception_type:
        return True
    return False


def modbus_frames():
    from modbus.frame import ModbusRTUFrame, ModbusTCPFrame

    for direction, tcp_hex, rtu_hex in (
        ("request", "000100000006010300000002", "010300000002c40b"),
        ("response", "00010000000701030403e803e9", "01030403e803e9bb3d"),
        ("exception", "000100000003018302", "018302c0f1"),
    ):
        def transform():
            raw = binascii.unhexlify(tcp_hex)
            if direction == "request":
                tcp = ModbusTCPFrame(transaction_id=1, unit_id=1, func_code=3,
                                     register=0, length=2)
            else:
                tcp = ModbusTCPFrame.parse_frame(raw)
            return bytes(ModbusRTUFrame.transform_frame(tcp).get_frame()).hex()

        check("modbus.transform." + direction, transform, rtu_hex)
    request = bytes.fromhex("010300000002c40b")
    check("modbus.rtu.crc_valid", lambda: ModbusRTUFrame.parse_frame(request).length, 2)
    check("modbus.rtu.crc_bad",
          lambda: ModbusRTUFrame.parse_frame(request[:-1] + b"\x00") is None,
          True)


def modbus_rtu_async():
    import asyncio
    from machine import UART
    from modbus import ModbusRTUMaster

    if not UART_ACTIVE:
        emit("modbus.rtu.async", "NOT_RUN", "UART1 peer unavailable")
        return
    uart = UART(1, 9600, tx=UART_PINS[0], rx=UART_PINS[1])
    master = ModbusRTUMaster(uart=uart, en_pin=-1)
    try:
        check("modbus.rtu.async",
              lambda: asyncio.run(master.read_holding_registers_async(1, 0, 2, timeout=900)),
              [1000, 1001])
        check("modbus.rtu.async_bad_crc",
              lambda: asyncio.run(master.read_holding_registers_async(1, 8, 2, timeout=900)),
              [], traceback=True)
        check("modbus.rtu.async_after_bad_crc",
              lambda: asyncio.run(master.read_holding_registers_async(1, 24, 2, timeout=900)),
              [1000, 1001])
        started = time.ticks_ms()
        value = asyncio.run(master.read_holding_registers_async(1, 16, 2, timeout=400))
        elapsed = time.ticks_diff(time.ticks_ms(), started)
        emit("modbus.rtu.async_timeout", "PASS" if value == [] and 350 <= elapsed <= 2000 else "FAIL",
             [value, elapsed])
    finally:
        uart.deinit()


def ble_decode():
    import bluetooth
    from bleuart import ble_advertising
    from m5ble import m5ble

    # Complete 16-bit service list, followed by complete 32-bit service list.
    for module in (ble_advertising, m5ble):
        check(module.__name__ + ".uuid16",
              lambda: module.decode_services(bytes.fromhex("03030f18")) == [bluetooth.UUID(0x180F)],
              True)
        check(module.__name__ + ".uuid32",
              lambda: [bytes(uuid).hex() for uuid in module.decode_services(bytes.fromhex("050578563412"))],
              ["78563412"])
        check(module.__name__ + ".uuid_none", lambda: module.decode_services(b"\x02\x01\x06"), [])


def ui():
    import M5
    import os
    try:
        import m5ui
        import lvgl as lv
    except ImportError as error:
        emit("m5ui.exports", "NOT_EXPORTED", str(error))
        return

    M5.begin()
    M5.Lcd.setBrightness(255)
    M5.Lcd.setRotation(0)
    m5ui.init()
    page = m5ui.M5Page(bg_c=0x000000)
    canvas = m5ui.M5Canvas(x=110, y=100, w=150, h=110, bg_c=0x000000, parent=page)
    image = m5ui.M5Image(os.getcwd() + "/sdk-fixture.png", x=280, y=130, parent=page)
    spin = m5ui.M5Spinbox(x=140, y=250, w=140, h=50, value=10, parent=page)
    page.screen_load()

    def triangle(vertices):
        canvas.begin_draw()
        try:
            canvas.draw_triangle(*vertices, bg_c=0x00FF00)
        finally:
            canvas.end_draw()
        return [canvas.get_px_color(60, 42), canvas.get_px_color(17, 16)]

    check("m5ui.canvas.triangle_degenerate", lambda: triangle((5, 5, 5, 5, 5, 5)), [0, 0])

    def scale(*values):
        image.set_scale(*values)
        return [image.get_scale_x(), image.get_scale_y()]

    check("m5ui.image.scale_two_axis", lambda: scale(1.0, 1.0), [256, 256])
    for _ in range(30):
        M5.update()
        time.sleep_ms(20)
    emit("m5ui.frame_baseline", "OBSERVED", [M5.Lcd.width(), M5.Lcd.height()])
    for _ in range(75):
        M5.update()
        time.sleep_ms(20)
    check("m5ui.canvas.triangle", lambda: triangle((20, 20, 110, 20, 60, 90)), [0x00FF00, 0])
    check("m5ui.image.scale_float", lambda: scale(1.5), [384, 384])
    check("m5ui.image.scale_bad_type", lambda: rejected(lambda: scale("bad"), (TypeError, ValueError)), True)

    def step():
        spin.set_step(5)
        spin._btn_inc.send_event(lv.EVENT.SHORT_CLICKED, None)
        return [spin._spinbox.get_step(), spin.get_value()]

    check("m5ui.spinbox.step", step, [5, 15])
    check("m5ui.spinbox.step_bad_type", lambda: rejected(lambda: spin.set_step(None), TypeError), True)
    for _ in range(30):
        M5.update()
        time.sleep_ms(20)
    emit("m5ui.frame_ready", "OBSERVED", [M5.Lcd.width(), M5.Lcd.height()])


def network_probe():
    import network

    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect("M5-API-SDK")
        for _ in range(160):
            if wlan.isconnected():
                break
            time.sleep_ms(100)
    emit("wifi.dhcp", "PASS" if wlan.isconnected() else "FAIL", wlan.isconnected())
    if not wlan.isconnected():
        return
    try:
        http()
    except Exception as error:
        emit("http.setup", "ERROR", [type(error).__name__, str(error)])
    try:
        modbus_async()
    except Exception as error:
        emit("modbus.async.setup", "ERROR", [type(error).__name__, str(error)])
    tls()


def http():
    import requests2

    form = {"a&": "中 +🚀"}
    encoded = "a%26=%E4%B8%AD+%2B%F0%9F%9A%80"
    check("requests2.urlencode", lambda: requests2.urlencode(form), encoded)
    check("requests2.urlencode_wrong_type",
          lambda: rejected(lambda: requests2.urlencode(["bad"]), TypeError), True)

    def post(path, **kwargs):
        result = requests2.post("http://" + PEER + ":19165" + path, timeout=5, **kwargs)
        try:
            return result.status_code
        finally:
            result.close()

    check("requests2.post.form", lambda: post("/form", data=requests2.urlencode(form),
          headers={"Content-Type": "application/x-www-form-urlencoded"}), 200)
    check("requests2.post.utf8", lambda: post("/utf8", data="中文🚀"), 200)
    check("requests2.post.not_found", lambda: post("/missing", data=b"x"), 404)


def modbus_async():
    import asyncio
    from modbus import ModbusTCPClient

    def invoke(method, register, value, readback=None):
        client = ModbusTCPClient(PEER, 19166)
        client.connect()
        client.sock.settimeout(5)
        try:
            start = time.ticks_ms()
            result = getattr(client, method)(1, register, value, timeout=400)
            if method.endswith("_async"):
                result = asyncio.run(result)
            if readback:
                reader, expected = readback
                if getattr(client, reader)(1, register, len(expected)) != expected:
                    raise ValueError("write readback differs")
            return result, time.ticks_diff(time.ticks_ms(), start)
        finally:
            client.disconnect()

    check("modbus.tcp.sync", lambda: invoke("read_holding_registers", 0, 2)[0], [1000, 1001])
    for name, expected in (
        ("read_coils", [False, True]), ("read_discrete_inputs", [False, True]),
        ("read_holding_registers", [1000, 1001]), ("read_input_registers", [1000, 1001]),
    ):
        check("modbus.tcp." + name + "_async", lambda: invoke(name + "_async", 0, 2)[0], expected)
    for name, value, result, reader, expected in (
        ("write_single_coil", True, True, "read_coils", [True]),
        ("write_single_register", 4321, 4321, "read_holding_registers", [4321]),
        ("write_multiple_coils", [True, False], 2, "read_coils", [True, False]),
        ("write_multiple_registers", [2101, 2102], 2, "read_holding_registers", [2101, 2102]),
    ):
        check("modbus.tcp." + name + "_async",
              lambda: invoke(name + "_async", 32, value, (reader, expected))[0], result)
    try:
        value, elapsed = invoke("read_holding_registers_async", 16, 2)
        status = "PASS" if value == [] and 350 <= elapsed <= 2000 else "FAIL"
        emit("modbus.tcp.async_timeout", status, [value, elapsed])
    except Exception as error:
        emit("modbus.tcp.async_timeout", "ERROR", [type(error).__name__, str(error)])


def tls():
    import machine
    import socket
    import ssl

    certificate = binascii.unhexlify(CERTIFICATE_HEX)

    def exchange(module_wrapper):
        sock = socket.socket()
        sock.settimeout(6)
        try:
            sock.connect((PEER, 19167))
            if module_wrapper:
                wrapped = ssl.wrap_socket(sock, cert_reqs=ssl.CERT_REQUIRED, cadata=certificate,
                                          server_hostname="m5-api.test")
            else:
                context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                context.verify_mode = ssl.CERT_REQUIRED
                context.load_verify_locations(cadata=certificate)
                wrapped = context.wrap_socket(sock, server_hostname="m5-api.test")
            try:
                wrapped.write(b"GET /binding HTTP/1.0\r\nHost: m5-api.test\r\n\r\n")
                return wrapped.read(49) == b"HTTP/1.0 200 OK\r\nContent-Length: 10\r\n\r\nSDK_TLS_OK"
            finally:
                wrapped.close()
        finally:
            sock.close()

    for year in (2026, 2036):
        machine.RTC().datetime((year, 1, 1, 3 if year == 2026 else 1, 12, 0, 0, 0))
        emit("tls.clock", "OBSERVED", [time.gmtime(0), time.time(), list(machine.RTC().datetime())])
        for name, wrapper in (("context", False), ("module", True)):
            api = "tls." + name + (".wrong_clock" if year == 2036 else ".correct_clock")
            if year == 2036:
                try:
                    emit(api, "FAIL", exchange(wrapper))
                except (OSError, ValueError) as error:
                    message = str(error)
                    valid = "certificate validity has expired" in message.lower()
                    emit(api, "PASS" if valid else "ERROR", [type(error).__name__, message])
            else:
                check(api, lambda: exchange(wrapper), True)


import os
import sys

emit("firmware.identity", "OBSERVED", [str(sys.implementation), str(os.uname())])
for name, probe in (("modbus.frames", modbus_frames), ("modbus.rtu", modbus_rtu_async), ("ble.decode", ble_decode),
                    ("m5ui", ui), ("network", network_probe)):
    print("SDK_CASE " + name)
    try:
        probe()
    except Exception as error:
        emit(name + ".setup", "ERROR", [type(error).__name__, str(error)])

print("SDK_PROBE_DONE")
