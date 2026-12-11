#!/usr/bin/env bash
# Build the replacement ESP-Hosted SDIO firmware for the 4 MiB A172 module.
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

idf.py create-project-from-example 'espressif/esp_hosted==2.12.9:slave'
cd slave
cat >> sdkconfig.defaults.esp32c6 <<'CONFIG'
CONFIG_ESP_SDIO_HOST_INTERFACE=y
# CONFIG_BT_ENABLED is not set
# CONFIG_ESP_HOSTED_CP_BT is not set
CONFIG_APP_REPRODUCIBLE_BUILD=y
CONFIG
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
grep -Fx '# CONFIG_BT_ENABLED is not set' sdkconfig
grep -Fx 'CONFIG_ESP_SDIO_HOST_INTERFACE=y' sdkconfig
grep -Fx 'CONFIG_ESPTOOLPY_FLASHSIZE_4MB=y' sdkconfig
grep -Fx 'CONFIG_APP_REPRODUCIBLE_BUILD=y' sdkconfig
ninja -C build -j4
(
    cd build
    python -m esptool --chip esp32c6 merge_bin --format raw -o "$out/corep4x-a172-2.12.9.bin" @flash_args
)
shasum -a 256 "$out/corep4x-a172-2.12.9.bin"
