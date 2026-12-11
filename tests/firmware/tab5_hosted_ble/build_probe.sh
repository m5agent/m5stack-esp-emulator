#!/usr/bin/env bash
# Build Espressif's host-only NimBLE peripheral for the Tab5's P4.
set -euo pipefail
: "${IDF_PATH:?Activate ESP-IDF v5.5.5}"
out=${1:?Supply a new output directory}
test "$(git -C "$IDF_PATH" rev-parse HEAD)" = b774170ff46c393eeb5e495ea37936038d3f4f4f

mkdir "$out"
cd "$out"
out="$PWD"
idf.py create-project-from-example 'espressif/esp_hosted==2.12.6:host_nimble_bleprph_host_only_vhci'
cd host_nimble_bleprph_host_only_vhci
cat > main/idf_component.yml <<'MANIFEST'
dependencies:
  espressif/esp_hosted:
    version: "==2.12.6"
  espressif/esp_wifi_remote:
    version: "==1.6.5"
  nimble_peripheral_utils:
    path: ${IDF_PATH}/examples/bluetooth/nimble/common/nimble_peripheral_utils
MANIFEST
cat >> sdkconfig.defaults <<'CONFIG'

CONFIG_ESP32P4_SELECTS_REV_LESS_V3=y
CONFIG_ESP32P4_REV_MIN_100=y
CONFIG_ESPTOOLPY_FLASHSIZE_16MB=y
CONFIG_ESP32P4_TAB5_C6_BOARD=y
CONFIG_ESP_HOSTED_SDIO_RESET_ACTIVE_HIGH=y
CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG=y
CONFIG_APP_REPRODUCIBLE_BUILD=y
CONFIG
export SOURCE_DATE_EPOCH=1760000000 TZ=UTC
idf.py -DIDF_TARGET=esp32p4 -DCCACHE_ENABLE=0 reconfigure
grep -qx 'CONFIG_ESP_HOSTED_NIMBLE_HCI_VHCI=y' sdkconfig
grep -qx 'CONFIG_ESP_HOSTED_SDIO_HOST_INTERFACE=y' sdkconfig
grep -qx 'CONFIG_ESP_HOSTED_SDIO_GPIO_RESET_SLAVE=15' sdkconfig
grep -qx 'CONFIG_BT_CONTROLLER_DISABLED=y' sdkconfig
ninja -C build -j4
(
    cd build
    python -m esptool --chip esp32p4 merge_bin --format raw -o "$out/tab5-nimble-probe.bin" @flash_args
)
shasum -a 256 "$out/tab5-nimble-probe.bin"
