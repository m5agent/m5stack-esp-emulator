# NanoC6 Wi-Fi and BLE coexistence

This fixture boots Espressif's unmodified
[`bleprph_wifi_coex` example](https://github.com/espressif/esp-idf/tree/b774170ff46c393eeb5e495ea37936038d3f4f4f/examples/bluetooth/nimble/bleprph_wifi_coex)
on the NanoC6 esp32sim board. Its Wi-Fi station joins the restricted WPA2
virtual AP and pings the native AP gateway `10.0.2.2` four times. A virtual BLE
central connects after the first ICMP reply, discovers the example's 128-bit
service and reads the one-byte static characteristic. The coexistence lease
keeps the link open through the ping totals. The runner checks the
guest's connection position relative to its ICMP replies and the central's
actual ATT Read Request/Response.

## Build

Use ESP-IDF v5.5.5 commit `b774170ff46c393eeb5e495ea37936038d3f4f4f`
with its pinned submodules, Espressif RISC-V GCC `esp-14.2.0_20260121`,
and the SDK's Python environment. The example is Apache-2.0. The SDK-linked
binary radio libraries retain their Espressif terms. Only the fixture
configuration, runner and derived evidence are tracked here.

From the platform repository root, with a fresh build directory and the
ESP-IDF environment activated:

```sh
mkdir -p .work/c6-coex
cp -R "$IDF_PATH/examples/bluetooth/nimble/bleprph_wifi_coex" .work/c6-coex/app
cp tests/firmware/c6_coex/sdkconfig.defaults .work/c6-coex/app/sdkconfig.coex
(
  cd .work/c6-coex/app
  python "$IDF_PATH/tools/idf.py" -DIDF_TARGET=esp32c6 \
    -DPROJECT_VER=nanoc6-coex-r1 \
    '-DSDKCONFIG_DEFAULTS=sdkconfig.defaults;sdkconfig.coex' reconfigure
  cmake --build build --parallel 4
  python -m esptool --chip esp32c6 merge_bin --format raw --fill-flash-size 4MB \
    -o merged.bin 0x0 build/bootloader/bootloader.bin \
    0x8000 build/partition_table/partition-table.bin 0x10000 build/bleprph_wifi_coex.bin
  shasum -a 256 merged.bin build/bleprph_wifi_coex.elf
)
```

The recorded merged image SHA-256 is
`eefdd3d44e238f3c95d776a7a4b4af94ac6cf573cc041184e0c99fc811d705ff`.
Its ELF SHA-256 is
`0ba1e0038bbd6a6618dc2df6e37a841d7b904363ed8e6fe8fe581ffb5429d344`.
See the [corrected gate receipt](../../../docs/evidence/2026-12-11-c6-wifi-ble-coex/summary.json)
for the runtime and session identities.

## Device Service replay

Provision the pinned native runtime as described in
[deployment](../../../docs/deployment.md). Start an isolated Device Service
with a dedicated state directory and token file, using a free loopback port
in 19100–19299:

```sh
M5_ESP32SIM_RUNTIME_DIR="$RUNTIME_DIR" python3 platform/tools/serve.py 19163 \
  --state-dir .work/c6-coex/service --api-token-file "$TOKEN_FILE"
```

With that service running:

```sh
for mode in coex no-ble no-wifi; do
  python3 tests/firmware/c6_coex/run_service.py \
    --base-url http://127.0.0.1:19163 --token-file "$TOKEN_FILE" \
    --image .work/c6-coex/app/merged.bin --elf .work/c6-coex/app/build/bleprph_wifi_coex.elf \
    --mode "$mode" --output ".work/c6-coex/$mode"
done
```

The R1 plan assumed a SoftAP subnet of `192.168.4.x`. The native virtual AP
currently leases `10.0.2.15` and announces router `10.0.2.2` in DHCP option 3.
The fixture now pings that router. The runner matches the serial `got ip`
to the assigned address in the same session's DHCP ACK. It requires ICMP
replies from the ACK's router and traffic in both directions between the
lease address and router in that capture. The earlier address-gate FAIL
remains recorded as a fixture criterion error.
[Historical and corrected receipts](../../../docs/evidence/2026-12-11-c6-wifi-ble-coex/README.md)

Each mode starts from a new lease and the same merged image. In `no-ble`,
the service skips enabling the BLE model. In `no-wifi`, an explicit null
network suppresses the default virtual AP and the guest runs its usual Wi-Fi
retry path. The runner captures serial and BLE events, requests the evidence
ZIP with the Ethernet pcap before stopping the lease, and retains history.
Each summary binds the result to the session, image, ELF, runtime binary and
ROM hashes. A failed case still emits a summary and exits nonzero.

## MMIO probe

Use the same image, ELF and runtime binary with the native CLI. The ELF
provides symbol addresses for attributing register accesses. This direct
diagnostic is a separate replay from the Device Service sessions.

```sh
cat > .work/c6-coex/central.script <<'SCRIPT'
2.0 ble connect
3.0 ble read-uuid 59462f12-9543-9999-12c8-58b459a2712d 5c3a659e-897e-45e1-b016-007107c96df7
6.0 ble disconnect
SCRIPT
"$RUNTIME_DIR/esp32sim" --chip esp32c6 --board m5stack-nanoc6 --boot rom \
  --rom "$RUNTIME_DIR/roms/esp32c6_rev0_rom.elf" \
  --flash-image .work/c6-coex/app/merged.bin \
  --elf .work/c6-coex/app/build/bleprph_wifi_coex.elf \
  --wifi ssid=esp32sim,psk=esp32sim-pass --net restricted \
  --pcap .work/c6-coex/probe.pcap --ble full --ble-observe --ble-scan \
  --script .work/c6-coex/central.script --console uart0 --max-seconds 9 \
  --log-periph --debug wifi,ble,mmio --no-dump \
  > .work/c6-coex/probe.serial 2> .work/c6-coex/probe.trace
```

`--log-periph` captures first accesses to generic blocks. The additional
`mmio` trace includes addresses inside dispatched blocks whose individual
offsets may use register RAM. The end-of-run IRQ report counts taken CPU
interrupts and lists their source mappings. Validation covers emulated
protocol traffic. Physical RF, shared-airtime behavior and browser WASM are
`NOT RUN`.
