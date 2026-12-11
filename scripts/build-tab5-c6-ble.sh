#!/usr/bin/env bash
# Build the ESP-Hosted 2.12.6 BLE sidecar for the emulator.
set -euo pipefail
: "${IDF_PATH:?Activate ESP-IDF v5.5.5}"
out=${1:?Supply a new output directory}
idf=$(cd "$IDF_PATH" && pwd)
test "$(git -C "$idf" rev-parse HEAD)" = b774170ff46c393eeb5e495ea37936038d3f4f4f
riscv32-esp-elf-gcc --version | grep 'esp-14.2.0_20260121'

mkdir -p "$(dirname "$out")"
mkdir "$out"
cd "$out"
out="$PWD"
# SDK builds embed a version string. Give this build a fixed string in an
# overlay, without changing the shared IDF checkout.
mkdir idf
for path in "$idf"/*; do
    case ${path##*/} in
        version.txt) ;;
        tools) cp -R "$path" idf/tools ;;
        *) ln -s "$path" "idf/${path##*/}" ;;
    esac
done
printf '%s\n' v5.5.5 > idf/version.txt
export IDF_PATH="$out/idf" SOURCE_DATE_EPOCH=1760000000 TZ=UTC

idf.py create-project-from-example 'espressif/esp_hosted==2.12.6:slave'
cd slave
python - <<'PY'
from pathlib import Path

p = Path("sdkconfig.defaults.esp32c6")
config = p.read_text()
sleep = "CONFIG_BT_LE_SLEEP_ENABLE=y"
assert config.splitlines().count(sleep) == 1
p.write_text(config.replace(sleep, "# CONFIG_BT_LE_SLEEP_ENABLE is not set") + """
CONFIG_ESP_SDIO_HOST_INTERFACE=y
CONFIG_ESP_HOSTED_CP_BT=y
CONFIG_APP_REPRODUCIBLE_BUILD=y
""")
PY
cat > main/idf_component.yml <<'YAML'
dependencies:
  cmd_system:
    path: ${IDF_PATH}/examples/system/console/advanced/components/cmd_system
  esp-qa/ping-cmd: "==1.0.0"
  esp-qa/wifi-cmd: "==0.2.12"
  espressif/iperf: "==0.1.4"
  espressif/iperf-cmd: "==0.1.4"
  espressif/mqtt: "==1.1.0"
YAML

idf.py -DIDF_TARGET=esp32c6 -DCCACHE_ENABLE=0 reconfigure
grep -Fx 'CONFIG_BT_ENABLED=y' sdkconfig
grep -Fx 'CONFIG_BT_CONTROLLER_ONLY=y' sdkconfig
grep -Fx '# CONFIG_BT_LE_SLEEP_ENABLE is not set' sdkconfig
grep -Fx 'CONFIG_BT_LE_HCI_INTERFACE_USE_RAM=y' sdkconfig
grep -Fx 'CONFIG_ESP_SDIO_HOST_INTERFACE=y' sdkconfig
grep -Fx 'CONFIG_APP_REPRODUCIBLE_BUILD=y' sdkconfig
ninja -C build -j4
(
    cd build
    python -m esptool --chip esp32c6 merge_bin --format raw -o "$out/tab5-c6-ble-2.12.6.bin" @flash_args
)
shasum -a 256 "$out/tab5-c6-ble-2.12.6.bin"
