# 部署与运行时资产

最近核对：`2026-11-03`

## 结论

`.work/` 不随 Git 仓库发布，这是预期行为，不是 clone 缺文件。它是本机的
构建、工具链和运行时缓存，已被 `.gitignore` 排除。包含源码树和工具链的
开发缓存可能达到数十 GiB，包含
QEMU 构建树、ESP-IDF、Python 依赖、ROM/eFuse、参考固件和其他生成文件；
其中一部分是平台相关二进制或第三方资产，不适合作为普通源码提交。
部署只需所选后端声明的运行时资产，不必复制整台开发机的缓存。当前 inventory 为设备 33 台、Unit catalog 160（158 implemented/partial + 2 DEFER）、canonical 41 层链；动态数量以[自动项目快照](project-snapshot.md)为准。

部署前先确认目标模式：

| 模式 | 可用能力 | 必需资产 | 启动方式 |
| --- | --- | --- | --- |
| 目录/只读 API | 设备目录、`GET /api/v1/devices`、OpenAPI、静态文档 | 仓库源码、Python 3.10+ | `./start.sh` |
| 浏览器 C/QEMU | 已准入板型的固定示例、兼容镜像、浏览器本地记录 | 完整静态导出、HTTPS/Service Worker、浏览器；ROM/固件按需获取 | [Pages 构建与部署](pages-deployment.md) |
| 原生 Device Service | lease、烧录、串口、画面、输入、QOM、外设与网络测试 | 源码、匹配的原生后端/ROM/依赖和固件，推荐 Python 3.12+ | 准备运行时后运行 `./start.sh` |

`start.sh` 优先使用可用的兼容 `python3`，再尝试版本化解释器。可显式设置
`M5_PYTHON=/path/to/python3.12`；低于 3.10 会在打开浏览器前明确拒绝。
`M5_OPEN_BROWSER=0` 用于终端/验证模式，附加参数原样传给 `serve.py`。
运行时 Python 扩展仍必须匹配解释器 ABI；`M5_PYTHON_DEPS` 可选择独立依赖
目录，不能把打包的 CPython 3.13 扩展混用于 3.12。

只 clone 仓库属于第一种模式。设备目录仍会返回登记设备（当前数量见
[自动项目快照](project-snapshot.md)），但缺少运行时的 QEMU 设备
`backend_ready` 和 `creatable` 会是 `false`；创建会话会返回
`503 backend_not_ready`。

初代 Cardputer、PaperS3 和 PaperDIY 需要包含对应机器的新版 Xtensa QEMU。
Device Service 查询该二进制的机器清单后才开放创建会话。旧版显示
`backend_not_ready`，可用 `scripts/bootstrap-unit-runtime.py` 重建。

## 为什么不能提交 `.work/`

- 目录通常有数十 GiB，复制和升级都不适合走 Git。
- QEMU、`esp-emu` 和 Python 扩展与操作系统及 CPU 架构相关。
- QEMU、ROM/eFuse、Espressif 工具链、参考固件和生成镜像有各自的许可及
  再分发边界。
- 本地 `.work/` 可能包含调试版本、临时二进制或不可复现的中间产物。

公开仓库只发布源码、补丁、设备契约和可复现的测试入口。不要为了让 clone
“看起来完整”而提交 `.work/`。

## 只部署目录页

目标机只需要 Python 3：

```bash
git clone https://github.com/m5agent/m5stack-esp-emulator.git
cd m5stack-esp-emulator
python3 platform/tools/serve.py 8787
```

以下请求应返回 `200`：

```bash
curl -fsS http://127.0.0.1:8787/health
curl -fsS http://127.0.0.1:8787/platform/web/
curl -fsS http://127.0.0.1:8787/api/v1/devices
```

这个模式不执行固件，也不需要 `.work/`、ROM、eFuse 或参考固件。

## 部署 esp32sim 设备服务

准备 Python 3.12+、Git、稳定版 Rust 和锁定的
[Espressif ROM ELF 20260528](https://github.com/espressif/esp-rom-elfs/releases/tag/20260528)。
把需要的 ELF 放在同一目录，执行：

```sh
python3 scripts/bootstrap-esp32sim-runtime.py --rom-dir "$ESP32SIM_ROM_DIR"
```

Core P4X 使用 `--with-corep4x` 安装 P4 可执行文件和 ECO5 ROM。
同一安装需要 Tab5 时，`--with-tab5` 也会安装这两个资源。

Core P4X 的可选 A172 模块需要单独安装 C6 ROM 和锁定的 ESP-Hosted 2.12.9
SDIO 从机镜像。激活 ESP-IDF v5.5.5 后执行：

```sh
bash scripts/build-corep4x-a172.sh .work/a172-build
python3 scripts/bootstrap-esp32sim-runtime.py --rom-dir "$ESP32SIM_ROM_DIR" \
  --corep4x-a172-image .work/a172-build/corep4x-a172-2.12.9.bin
```

运行时证据记录 `image_origin=esp-hosted-rebuild`。创建会话时使用
`runtime_variant="a172"` 来安装模拟模块。

S3 板型使用 ESP32-S3 ROM。为经典 ESP32 加上 `--with-classic`，
为 NanoC6 和 Nesso N1 加上 `--with-c6`。CoreMatrix 使用
`--with-c61` 安装固定的 `esp32c61_rev100_rom.elf`。Tab5 还需要
`esp32p4_rev0_rom.elf`、`esp32p4_rev300_rom.elf` 和 `esp32c6_rev0_rom.elf`，
以及 [ESP-Hosted 2.0.13 SDIO 从机](https://components.espressif.com/components/espressif/esp_hosted/versions/2.0.13)
的固定构建。该构建使用 ESP-IDF 5.4.2 并禁用 C6 Bluetooth。使用
`--with-tab5` 下载默认 Wi-Fi 从机资产、M5Burner 官方 ESP-Hosted 2.12.6
以及 98TAB5 使用的官方 1.4.1 BLE 镜像。
[默认 Wi-Fi 从机发布](https://github.com/m5agent/esp32sim/releases/tag/m5-device-service-20261127)。省略 `ble` 的会话继续选用 2.0.13。
默认 BLE 会话使用启用 BLE modem sleep 的官方 2.12.6，由 P4 通过 SDIO RPC
启动控制器。98TAB5 1.3.0 用 `ble: {"sidecar_version": "1.4.1"}`。

离线安装可用 `--tab5-c6-build "$TAB5_C6_WLAN_BUILD"` 替代
`--with-tab5`，指向精确匹配的 bootloader、partition table、OTA data 与 app
构建目录。通过 `--tab5-c6-ble-image "$TAB5_C6_BLE_FLASH"` 安装本地官方
2.12.6，通过 `--tab5-c6-ble-factory-image "$TAB5_C6_BLE_FACTORY_FLASH"`
安装本地官方 1.4.1。镜像中的 Espressif 库仍适用各自条款。
[官方 2.12.6 镜像](https://m5burner-cdn.m5stack.com/firmware/56f899501ecd1b536a1fd17f95634b3f.bin)
· [官方 1.4.1 镜像来源](https://github.com/m5stack/M5Tab5-UserDemo/tree/fe8aa051beb9385468f7e46b909e764169df3f7a/platforms/tab5/wifi_c6_fw)。
关闭 BLE modem sleep 的重建镜像仅用于历史复验，当前服务只接纳锁定的两份官方 BLE 镜像。
[重建配方](../scripts/build-tab5-c6-ble.sh)

[运行资产锁](../scripts/esp32sim-runtime.lock.json)校验此版本使用的精确 ELF 和
C6 构建文件。ESP-IDF 构建时间会改变二进制摘要，因此资产目录必须匹配锁内
SHA-256。脚本校验并应用固定的原生 service 控制补丁，再构建并记录 Rust 可执行文件的 SHA-256。资源安装在
`.work/esp32sim-runtime`，可通过 `--output-dir` 安装到独立目录并以
`M5_ESP32SIM_RUNTIME_DIR` 指向它。启动前运行 `./start.sh` 的常规依赖检查，
再查询 `/api/v1/devices/{device_id}` 的分运行时就绪状态。

当前 Device Service 只创建 esp32sim 会话。请求旧运行时会在分配租约前返回 409。
Tab5 默认使用自动面板档案，按来宾首次支持的触控地址选择控制器。
调用示例与能力差异见[迁移指南](esp32sim-migration.md)。

## 历史 QEMU 设备服务部署

下文适用于复现按源码与运行时版本固定的历史会话。

工作台与固件审核可以连接不同的 Device Service。更新后应从审核服务的配置确认它实际使用的后端，再分别核对：

- 运行进程使用的源码提交、QEMU、ROM 及参考固件哈希。原生 Xtensa、C6 和浏览器 WASM 分别记录。
- `GET /api/v1/health` 的 worker 就绪状态，以及 `GET /api/v1/openapi.yaml` 的内容与部署提交一致。相同的 `v1` 路径仍可能提供不同的错误诊断。
- `GET /api/v1/devices` 的 `creatable` 和具体功能。Tab5 等部分建模设备能创建会话，应用、截图和外设仍需各自的证据。
- 以禁用提交的保存快照复审确认引导布局错误会在创建会话前拒绝，正常固件保留串口、画面和交互证据。若截图明确要求匹配 ELF，应记录证据不可用和实际观察时长。

原生 Device Service 与浏览器构建使用不同运行时。原生部署应选择下面两种
受控路径之一，不能假设 upstream
`M5StopWatch-QEMU` 的通用 release 已包含本仓库的全部板型和外设补丁。
`bootstrap_qemu_browser_runtime.py` 构建的是浏览器 WASM；
`scripts/bootstrap-unit-runtime.py` 是特定 Unit-enabled Xtensa 配方，均不代表
全部 S3/C6/P4/Linux 原生后端的一键 provisioning。按目标设备检查实际构建配方。

网络隔离和 pcap 还需要目标机具备 QEMU `filter-dump`，Linux worker 还需要
创建 private network namespace 的系统权限，以及 `iproute2`、`nftables`
和 `CAP_NET_ADMIN`/`CAP_SYS_ADMIN`。外部 IPv4 allowlist 要求
`net.ipv4.ip_forward=1`，外部 IPv6 allowlist 还要求
`net.ipv6.conf.all.forwarding=1`；每个 session 会创建临时 IPv4/IPv6
veth 路由和 `inet` NAT table，并在停止/失败时清理。依赖或规则安装失败会
fail-closed，不能用宿主网络继续启动。模块和证据入口见
[代码与验证入口地图](code-map.md)。

### 方案 A：恢复匹配的运行时包

从可信构建机准备一个与目标主机操作系统、CPU 架构和仓库 commit 匹配的
运行时包，保持本仓库的相对路径不变。至少检查：

```text
.work/M5StopWatch-QEMU/build/qemu/build/qemu-system-xtensa
.work/M5StopWatch-QEMU/build/qemu/pc-bios/
.work/M5StopWatch-QEMU/build/qemu-c6/build/qemu-system-riscv32
.work/M5StopWatch-QEMU/build/qemu-c6/pc-bios/
.work/bin/esp-emu
.work/py/
```

Tab5、网络和扩展测试还需要设备矩阵声明的 `esp-emu`、P4 ROM/eFuse、
`.work/esp-emu-versions/0.50.0/` 和 `.work/roms/`。参考固件位于
`platform/.cache/firmware/<device>/`，可通过
`python3 platform/tools/fetch_firmware.py <device>` 单独准备。

运维上建议把 `.work/` 做成版本化 runtime image 或归档，并记录生成它的
仓库 commit、主机架构、补丁清单、校验和及测试结果。不要直接把某台开发机
的 macOS arm64 目录复制到 Linux x86_64 主机。

历史 macOS arm64 包仅供复现其固定 source commit：

- Release：<https://github.com/m5agent/m5stack-esp-emulator/releases/tag/runtime-macos-arm64-2026.10.25>
- Asset：`m5stack-esp-emulator-runtime-macos-arm64-2026.10.25.tar.gz`
- SHA256：`735464198c5f7f3ffa930307c0e4cedb973ac48934b73d0092a3a4659831c7a9`
- Source commit：`10df26ece0b605a3a8bb36a3661b53494fdae9a0`
- 运行要求：macOS arm64 + Python 3.13

该包包含 xtensa/riscv32 QEMU、必要 ROM、`esp-emu 0.50.0`、Python 3.13
依赖和 runtime manifest，不包含 M5Stack 参考固件。参考固件仍按设备使用
`fetch_firmware.py` 获取，或通过 `/api/v1/artifacts` 上传匹配镜像。

该 release 的 source commit 早于 Core2 8 MiB PSRAM/DRAM1 MMU 补丁；运行
upper-bank `core2_psram_himem` 证据时必须用当前 commit 重新构建的
`qemu-system-xtensa`，不能继续复用这个旧 release 中的 Core2 二进制。

该历史包不能直接作为当前 main 的匹配运行时，也不覆盖 Linux/Windows 或
后续控制器修复。若复现旧结果，应在独立 checkout 中核对 source commit、
资产 SHA 和解释器 ABI，避免覆盖已有 `.work/`。当前部署应使用对应 commit
重新构建或经过目标 smoke test 的运行时包，源码重建路径见方案 B。

历史 QEMU Device Service 使用设备矩阵登记的可执行路径。复现时可用以下环境变量选择已核对的二进制。

| 环境变量 | 后端 |
| --- | --- |
| `M5_QEMU_XTENSA` | `qemu-esp32s3` 与 `qemu-esp32lx6` |
| `M5_QEMU_RISCV32` | `qemu-esp32c6` |
| `M5_QEMU_XTENSA_ROM_DIR` | 上述两个 Xtensa 后端共用的 `pc-bios`/ROM 目录 |
| `M5_QEMU_RISCV32_ROM_DIR` | `qemu-esp32c6` 的 `pc-bios`/ROM 目录 |

值可以是绝对路径，也可以是相对仓库根目录的路径。二进制与 ROM 目录必须
来自兼容的同一 QEMU 构建；ROM 目录还要包含目标 machine 所需的 machine
ROM。覆盖不替代 eFuse、参考固件或 target smoke test；主机架构不匹配时仍
必须拒绝启动。worker-local namespace fixture 会在 `--qemu-path` 时自动
设置 `M5_QEMU_XTENSA`。

### 方案 B：从固定源码和补丁重建

重建需要：

- Espressif QEMU 的固定 tag/commit 和 `patches/` 下适用于该 checkout 的
  补丁序列；
- `M5StopWatch-QEMU` 的构建脚本与 ROM/eFuse 资产；
- S3、C6 和 P4 对应的 `esp-emu` 版本；
- esptool、littlefs-python、Bumble 等 `.work/py` 依赖；
- 每台设备的参考 UIFlow2 固件。

Core2、Cardputer ADV 与 Nesso N1 UART 转储的可选 FreeRTOS 任务详情需要 `pyelftools`。将已验证的
包加入服务使用的 Python 依赖目录，并在冻结发布时一并保留。仓库默认依赖
路径的安装和导入检查如下。

```sh
python3 -m pip install --target .work/py pyelftools==0.33
PYTHONPATH=.work/py python3 -c 'import elftools; print(elftools.__version__)'
```

如果部署使用自定义 Python 依赖目录，使用该实际目录安装和检查。
缺少该包时保留崩溃任务的 PC/SP 与现有 ELF 符号解析。

不同补丁有明确的基线和顺序，见
`patches/qemu-m5stack-peripherals/README.md` 和各子目录 README。重建后必须
保留完整构建证据，并在目标架构上跑设备级 smoke test。不要把“已经 clone”
或某个单独后端的构建成功当成全部运行时已准备完成。

## 验证

服务启动后检查设备是否可创建：

```bash
curl -fsS 'http://127.0.0.1:8787/api/v1/devices?include_unsupported=1'
```

对目标设备确认：

```json
{
  "backend_ready": true,
  "creatable": true,
  "reference_available": true,
  "missing_runtime_files": []
}
```

最后创建一次独立 lease，验证应用就绪、串口和画面，而不是只看 `running`：

```bash
curl -sS -H 'Content-Type: application/json' \
  -d '{"device_id":"sticks3","ttl_seconds":60}' \
  http://127.0.0.1:8787/api/v1/sessions
```

测试完成前保存 evidence ZIP，再停止并保留历史（`purge=0`）；完整输入、
应用就绪和清理步骤见[虚拟设备功能测试流程](device-functional-test-workflow.md)。
Agent 应使用自己的端口、状态目录和 token，保留已有服务与无关会话。

## 常见错误

| 错误 | 含义 | 处理 |
| --- | --- | --- |
| `503 backend_not_ready` | QEMU/esp-emu 文件或指定机器缺失 | 查看响应的 `missing` 与错误消息，按本文运行时清单准备或重建 |
| `409 reference_firmware_missing` | 后端存在，但参考固件未缓存 | 运行 `fetch_firmware.py <device>` 或上传匹配固件 |
| 会话启动后立即退出 | 后端或固件不匹配 | 检查 session 日志、串口、固件芯片/板型及目标架构 |

只读目录部署没有运行时文件时仍可正常使用。若页面能打开但会话总是
`503`，应把它归类为“QEMU 运行时未 provision”，而不是 Git 仓库损坏。
