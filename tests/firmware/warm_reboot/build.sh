#!/usr/bin/env bash
set -euo pipefail
usage="usage: build.sh esp32s3|esp32|esp32c6 OUTPUT_DIR [8MB|16MB] [mwdt1-app] (with ESP-IDF v5.5.5 exported)"
target=${1:?$usage}
case "$target" in esp32s3|esp32|esp32c6) ;; *) echo "$usage" >&2; exit 2 ;; esac
test "$(git -C "${IDF_PATH:?$usage}" rev-parse HEAD)" = b774170ff46c393eeb5e495ea37936038d3f4f4f
test "$(git -C "$IDF_PATH" describe --tags --dirty --match 'v*.*')" = v5.5.5
out=${2:?$usage}
size=${3:-16MB}
case "$size" in 8MB|16MB) ;; *) echo "$usage" >&2; exit 2 ;; esac
src="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$out"
out="$(cd "$out" && pwd)"
defaults="$src/sdkconfig.defaults"
if [ "$size" != 16MB ]; then
    defaults="$out/flash.defaults"
    sed "s/FLASHSIZE_16MB/FLASHSIZE_$size/" "$src/sdkconfig.defaults" > "$defaults"
fi
probe=OFF
image="$out/warm-reboot-$target.bin"
if [ -n "${4:-}" ]; then
    if [ "$target:$4" != "esp32:mwdt1-app" ]; then echo "$usage" >&2; exit 2; fi
    sed 's/^CONFIG_ESP_INT_WDT=y$/CONFIG_ESP_INT_WDT=n/' "$defaults" > "$out/mwdt1.defaults"
    defaults="$out/mwdt1.defaults"
    probe=ON
    image="$out/core2-mwdt1-cpu-reset.bin"
fi
export SOURCE_DATE_EPOCH=1760000000
export CMAKE_BUILD_PARALLEL_LEVEL=4
export IDF_PY_BUILD_JOBS=4
idf.py -C "$src" -B "$out" -DIDF_TARGET="$target" -DSDKCONFIG="$out/sdkconfig" -DSDKCONFIG_DEFAULTS="$defaults" -DPROJECT_VER=1 -DMWDT1_CPU_PROBE="$probe" build
idf.py -C "$src" -B "$out" -DIDF_TARGET="$target" -DSDKCONFIG="$out/sdkconfig" -DSDKCONFIG_DEFAULTS="$defaults" -DPROJECT_VER=1 -DMWDT1_CPU_PROBE="$probe" merge-bin -o "$image"
shasum -a 256 "$image"
