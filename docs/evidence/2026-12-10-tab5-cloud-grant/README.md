# Tab5 云端授权在启动时被撤权的修复

**Virtual-device validation.** 平台基线 `6857cd75`，合并运行时
`7dfcf70e49b823fc0df33ba2ea5f3861b94b54bf`（fork PR #60 在 `cf572f7f` 上
rebase 后合并，标记 `m5-milestone-tab5-cloud-grant-20261211`；二进制 SHA-256
`8b23d5595d7f1a71b276f5bf36aad95bca078bc03d0151908067d724968024f2`，
P4 二进制 `7ca2be1278b76319b1c33e0fbeb12d4bc138fe6798a0f45104091172563080a6`，
service patch `61b52cbb`）。物理硬件、真实云端配对与云端下发程序为 NOT RUN。

## 根因

Tab5 的 C6 侧车镜像没有 factory 分区，只有 `ota_0`/`ota_1`，出厂 `otadata`
为擦除态。ESP-IDF v5.4.2 bootloader 在无 factory 且 otadata 无效时选择
`ota_0`，并由 `set_actual_ota_seq()` 擦除并写入 otadata 选择项
（`components/bootloader_support/src/bootloader_utility.c`）。C6 分区表把
otadata 放在 `0xd000`（`0xd000..0xf000`），而运行时
`Measurement::hosted_radio` 把 `(type=1, subtype=0)` 的 OTA 选择区也当作可执行
Flash 测量，于是这次合法启动写入立即撤掉 P4/C6 共享租约。P4 镜像本身没有
otadata 分区，启动期不写 Flash；撤权来自 C6 侧车，日志由持有 NAT 的 C6 链路
打印。

同一台机器、同一镜像，用修复前已发布运行时的 A/B（C6 资产只改 otadata 初始化）：

| 运行 | otadata | 串口/日志要点 |
| --- | --- | --- |
| A | 出厂（全 `0xff`） | `[c6] boot: Set actual ota_seq=1 in otadata[0]`、`[emu] cloud egress revoked: executable_flash_modified` |
| B | `ota_seq=1`、`ESP_OTA_IMG_VALID`、IDF CRC | 只输出 `Loaded app from partition at offset 0x10000`，无撤权 |

A/B 使用 `7d29ed94` 的发布 P4 二进制
`4898c6f20f6853a38b6f9500b7ac2f3ebf5ef8e555426bdfc1ae0d9b2aa4ebeb`，
同一 `--flash-image`（官方 `979fb10c…` 补零到 16 MiB）与同一 C6 资产。
另用带一行临时偏移日志的 `380d20b2` 诊断构建复现，写入范围为
`0xd000..0xe000`（扇区擦除），与分区表 otadata 区间重叠。

## 修复

- `esp-soc/src/net/flash_watch.rs`：`Measurement::hosted_radio` 不再测量
  OTA 选择分区，只测量启动区（bootloader + 分区表扇区）和全部应用槽。
  OTA 选择区只是启动状态：所有应用槽（含空闲槽）都已测量，选择其中任一个
  不会引入未测量的可执行字节，因此按硬件语义允许 bootloader 写入。
- `platform/tools/device_service_esp32sim.py`：`cloud_flash_measurements`
  同步只返回启动区和应用槽；API 文档与 gap register 写明该规则。
- 对启动区、分区表或任一应用槽的擦除/编程仍立即撤权，租约撤销不可恢复，
  复位重新测量；普通 VFS/NVS/PHY 写入保持授权。

## 设备验证

自有端口与状态目录的隔离 Device Service，`program_mode: "uiflow-live"`，
默认网络（省略 `network`）。Tab5 会话的实际镜像为补零基底加 VFS 启动合成：

| 会话 | 输入 / 基底 SHA-256 | 实际镜像 SHA-256 | 云状态 | 串口要点 |
| --- | --- | --- | --- | --- |
| Tab5 官方默认 | `979fb10c…` / `ac0e5824…` | `c6406f9f…` | `granted` | `TAB5_WIFI True`、`TAB5_DNS_VENDOR 104.208.113.224`、`TAB5_MQTT_REPLY 20020005` |
| Tab5 写空闲 OTA 槽 | `81ede1fa…`（测试专用） | `9c7e1478…` | `revoked: executable_flash_modified` | `TAB5_SLOT_INFO (0, 16, 16711680, 65536, 'ota_0', False)`、`TAB5_SLOT_WRITTEN` |
| CoreS3 官方默认 | `60441fe0…` / `9867ac7f…` | `e6dbb1cf…` | `granted` | `TAB5_WIFI True`、`TAB5_MQTT_REPLY 20020005` |
| CoreS3 写空闲 OTA 槽 | `0e2ee2ba…`（测试专用） | `f6855902…` | `revoked: executable_flash_modified` | `TAB5_SLOT_INFO (0, 16, 16711680, 65536, 'ota_0', False)`、`TAB5_SLOT_WRITTEN` |
| NanoC6 官方默认 | `7f702627…` / `ada8734d…` | `48071928…` | `granted` | `TAB5_WIFI True`、`TAB5_MQTT_REPLY 20020005` |

Tab5 默认会话全程未出现 `cloud egress revoked`，五个会话启动时
`/sessions/{id}/network` 均为 `granted`。CoreS3 的写槽正控用同一形状的测试
镜像（缩短 `storage`、在 `0xff0000` 追加空 `ota_0`），确认平台侧测量在 S3
主控上仍包含全部应用槽。测试专用写槽镜像保留官方
启动区与 factory 应用字节，仅把 `storage` 缩短 64 KiB 并在 `0xff0000` 追加
一个空 `ota_0`（64 KiB）；该镜像摘要只写入本轮策略副本
（`M5_ESP32SIM_UIFLOW_CLOUD_POLICY`），未进入仓库登记表。来宾经
`esp32.Partition.writeblocks(0, …)` 写入 4 KiB 后服务立即返回 `revoked`。

五个会话均先取证再 `purge=0` 停止；逐会话镜像、运行时、串口标记与证据 ZIP
SHA-256 见 [summary.json](summary.json)。合并运行时上另跑一次直接
`esp32sim-p4` 会话（同一 `--flash-image`、同一 C6 资产、平台相同的两个测量区），
C6 日志仍出现 `boot: Set actual ota_seq=1 in otadata[0]`，且没有
`cloud egress revoked`，说明合法选择写入确实发生并被允许。

## 测试

- Rust：`esp-soc` 的 `flash_watch` 3 项、`esp32p4` 的
  `tab5_c6_boot_selection_keeps_the_shared_grant_until_p4_code_changes` 1 项通过；
  `cargo clippy --workspace --all-targets -- -D warnings` 与 wasm clippy
  （`--features jit-tests`）通过；`cargo test --release --workspace --
  --include-ignored --skip external_` 为 2331 passed / 0 failed（162 个测试
  二进制，8 个固定 ROM 含 S31）。
- 平台：全量 `2686` 项 `OK (skipped=11)`；`runtime_coverage`、
  `peripheral_catalog`、`qemu_profiles`、`project_snapshot` 四个 `--check`
  通过；`platform/tests` 的 Node contracts 通过；`check_pr_scope.py` PASS。
- 主机 Node v26 已移除 `--experimental-default-type=module`，平台套件改用
  Node v22.23.5；首次 cargo workspace 运行只因未取固定 ROM ELF 在
  `esp32/tests/camera_jpeg.rs` 失败，补齐 `tools/fetch-rom-elfs.sh` 的同哈希
  8 个 ROM 后全通过。

## 复现

1. 用 `scripts/bootstrap-esp32sim-runtime.py --source <fork checkout> --with-tab5
   --rom-dir <ROMS>` 从合并提交构建运行时，在自有端口/状态目录启动 Device
   Service，`M5_ESP32SIM_RUNTIME_DIR` 指向该安装；`uiflow-live` 合成需要
   `littlefs-python==0.19.0`（本轮用一次性 venv）。
2. 导入官方 Tab5 BIN，以 `program_mode: "uiflow-live"`、`base_firmware_id` 和
   `expected_base_sha256` 创建省略 `network` 的会话。等待 `running`，
   `POST /sessions/{id}/program` 下发
   `network.WLAN(network.STA_IF)` 和匿名 MQTT CONNECT 探针。
3. 断言 `/sessions/{id}/network` 的 `cloud_egress` 为 `granted`，串口收到
   `TAB5_MQTT_REPLY 20020005`；对测试专用镜像用 `esp32.Partition` 写
   `ota_0`，断言变为 `revoked: executable_flash_modified`。
4. 同法跑 CoreS3 与 NanoC6 官方默认会话，确认仍为 `granted`；再用 CoreS3
   写槽镜像确认 S3 主控的空闲应用槽写入同样撤权。
5. 取证后 `DELETE /sessions/{id}?purge=0`，停止自有服务，确认无遗留来宾进程。

## 边界

固件为 M5Burner 官方 v2.5.5 原件，未改动；测试专用 OTA 槽镜像仅用于撤权
正控。本轮未验证：物理 Tab5/C6、真实云端认证与云端下发、WebREPL 交互、
`machine.reset()` 后的 Tab5 重连与授权保持、P4 启动期写入（P4 无 otadata
分区，本不写入）。修复前运行时的失败记录保留在本文件与 git 历史中。
