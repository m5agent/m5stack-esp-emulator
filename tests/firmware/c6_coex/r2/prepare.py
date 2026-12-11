#!/usr/bin/env python3
"""Prepare the R2 load app from the pinned ESP-IDF R1 example."""
import argparse
from pathlib import Path
import shutil
import subprocess

IDF_COMMIT = "b774170ff46c393eeb5e495ea37936038d3f4f4f"
HERE = Path(__file__).resolve().parent


def replace(path, old, new):
    source = path.read_text()
    if source.count(old) != 1:
        raise ValueError(f"expected one source match in {path}: {old!r}")
    path.write_text(source.replace(old, new))


def prepare(idf, output):
    actual = subprocess.check_output(["git", "-C", idf, "rev-parse", "HEAD"], text=True).strip()
    if actual != IDF_COMMIT:
        raise ValueError(f"expected ESP-IDF {IDF_COMMIT}, found {actual}")
    shutil.copytree(idf / "examples/bluetooth/nimble/bleprph_wifi_coex", output)
    main = output / "main"
    shutil.copyfile(HERE / "coex_load.c", main / "coex_load.c")
    defaults = (HERE.parent / "sdkconfig.defaults").read_text()
    (output / "sdkconfig.coex").write_text(defaults + "CONFIG_FREERTOS_HZ=1000\n")

    replace(main / "CMakeLists.txt", '"main.c" "gatt_svr.c"',
            '"main.c" "gatt_svr.c" "coex_load.c"')
    replace(main / "CMakeLists.txt", "PRIV_REQUIRES bt nvs_flash",
            "PRIV_REQUIRES bt nvs_flash esp_timer esp_driver_gpio esp_hw_support")
    replace(main / "gatt_svr.c", "static uint8_t gatt_svr_sec_test_static_val;",
            "extern uint16_t coex_notify_handle;\nstatic uint8_t gatt_svr_sec_test_static_val;")
    replace(main / "gatt_svr.c", "BLE_GATT_CHR_F_WRITE\n", """BLE_GATT_CHR_F_WRITE | BLE_GATT_CHR_F_NOTIFY,
                .val_handle = &coex_notify_handle
""")
    source = main / "main.c"
    replace(source, "static uint8_t own_addr_type;", """static uint8_t own_addr_type;
extern uint16_t coex_notify_handle;
void coex_fixture_init(void);
bool coex_fixture_switch(int64_t deadline);
void coex_fixture_subscription(uint16_t connection, uint16_t attribute, bool enabled);
void coex_fixture_start(bool wifi, bool ble);""")
    replace(source, "    case BLE_GAP_EVENT_SUBSCRIBE:\n", """    case BLE_GAP_EVENT_SUBSCRIBE:
        coex_fixture_subscription(event->subscribe.conn_handle, event->subscribe.attr_handle,
                                  event->subscribe.cur_notify);
""")
    replace(source, "    case BLE_GAP_EVENT_DISCONNECT:\n", """    case BLE_GAP_EVENT_DISCONNECT:
        coex_fixture_subscription(event->disconnect.conn.conn_handle, coex_notify_handle, false);
""")
    replace(source, "    wifi_init_sta();\n    do_ping_cmd();", """    coex_fixture_init();
    bool wifi = !coex_fixture_switch(1000000);
    bool ble = !coex_fixture_switch(1500000);
    printf("R2 mode wifi=%u ble=%u\\n", wifi, ble);
    if (wifi) {
        wifi_init_sta();
    }
    if (!ble) {
        coex_fixture_start(wifi, false);
        return;
    }
    (void)do_ping_cmd;""")
    replace(source, "    nimble_port_freertos_init(bleprph_host_task);",
            "    nimble_port_freertos_init(bleprph_host_task);\n    coex_fixture_start(wifi, true);")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("idf", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    prepare(args.idf.resolve(), args.output.resolve())
