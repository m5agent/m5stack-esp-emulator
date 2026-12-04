# Native Port A Unit regression

Run the official UIFlow2 v2.5.5 base image for each board through the Device
Service live program bootstrap. The probe calls the stock Unit driver over
hardware I2C. Each attachment has its own session.

| Board | SDA | SCL |
| --- | ---: | ---: |
| Core2 | 32 | 33 |
| CoreS3 | 2 | 1 |

Use a provisioned runtime with `port-a-unit` and an isolated Device Service.
Set `service_url`, `token_file`, `firmware_dir`, and `scratch_dir` to the owned
service origin, token file, official image directory and writable scratch
directory. From the repository root run:

```sh
summary=docs/evidence/2026-12-04-native-port-a/summary.json
for board in core2 cores3; do
    case "$board" in core2) sda=32 scl=33 ;; cores3) sda=2 scl=1 ;; esac
    for model in joystick2 ncir2 4relay; do
        run_dir="$scratch_dir/$board-$model"
        jq --arg model "$model" --arg board "$board" \
          '[.cases[] | select(.device == $board and .unit == $model) |
            {id:"external", unit_id:.unit, port_id:"port-a", initial}]' \
          "$summary" > "$run_dir-assembly.json"
        jq -n --arg unit "$model" --argjson sda "$sda" --argjson scl "$scl" \
          '{unit:$unit, sda:$sda, scl:$scl}' > "$run_dir-config.json"
        python3 tests/uiflow2_interface_matrix/run.py \
          --url "$service_url" --token-file "$token_file" --device "$board" \
          --firmware "$firmware_dir/$board.bin" --runtime esp32sim \
          --probe tests/uiflow2/native_port_a/main.py \
          --probe-config "$run_dir-config.json" --assembly "$run_dir-assembly.json" \
          --out "$run_dir" --settle 2 || exit 1
    done
done
```

Each case must emit its model-specific value and `MATRIX_PASS`, collect its
evidence ZIP, and stop with `purge=0`. Read values and runtime hashes are in the
[validation summary](../../../docs/evidence/2026-12-04-native-port-a/summary.json).
