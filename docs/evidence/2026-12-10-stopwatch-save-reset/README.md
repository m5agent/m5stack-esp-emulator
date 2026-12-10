# StopWatch 原版保存重启：根因与修复

Virtual-device validation。macOS arm64，Python 3.12、Node 20。对象是 StopWatch
Demo Plus V0.6-OPT 原版 merged 镜像，源 SHA-256
`606aac7831cb4ca2bd45fdac40f0755fc918d1c7772caeaafa7965ef72c64bac`，NVS 从全擦除开始。
会话经独立 Device Service、`stopwatch-open-softap-provisioning` 固定开放实验网络和私有
socketpair 执行；保存重启只在同一会话发一次 `POST /reset`。

## 根因

平台 `b5defab8…` 的 esp32sim `8c0f0431…`（二进制
`315a2ce5b25f31b577213d353c27edf6bfeb649cc8908bb3e01f6c9d7dc398ae`）上，五轮保存重启
只有 1 轮通过；独立复审 2/2 FAIL。失败轮在服务复位后的首次启动里，扫描找到 AP、
打印 `WifiStation: Found AP: …` 后触发：

```text
***ERROR*** A stack overflow in task sys_evt has been detected.
rst:0xc (RTC_SW_CPU_RST)
```

来宾要到 `RTC_SW_CPU_RST` 自启后才完成第三次 DORA 和 ARP。

诊断用运行时在 `sys_evt` 任务的 2816 字节栈底 `0x3fcc6288` 装观察点，捕捉第一个越界写：
最深的一次寄存器窗口溢出把返回地址 `0x80376c14` 写到 `0x3fcc62a0`，距栈底只剩 24 字节，
下一次调用（PHY 寄存器写 `rom_i2c_writeReg` + `ets_delay_us`，发生在
`esp_wifi_set_config`/`esp_wifi_connect` 的 STA 连接路径）越过 canary。相同链在通过的
轮次里也到达同一深度，是否溢出取决于计时器中断落在窗口溢出处的位置，因此表现为
同一镜像、同一输入下约 4/5 的偶发失败；冷启动连接（约 13.5 s）同样带这个余量风险。

两个复位模型缺陷：

1. 主机复位请求 `RST_POWERON` 时只锁存原因码，却保留内部 SRAM 和整个 RTC 域。
   ESP32-S3 TRM §7.1 / 表 7.1-1 的断电复位会丢失它们；来宾 Wi-Fi 驱动因此面对一个
   与自身断电视图不一致的保留状态。
2. 来宾重启后，中继里的接入点仍保留上一个会话的关联（`Associated`、旧 station MAC）
   和它的待发队列；新 station 应当像首次启动那样重新认证、关联。

## 修复

fork PR <https://github.com/m5agent/esp32sim/pull/56>，提交
`5e5eb596d1506bff3b87c4d524b8af9c0340c080`，平台按服务补丁构建出的二进制
`abc718de1eeb6c4782b56e19d85687f6b9c3ba011ac7c100d37c3d96484c8177`：

- `esp32s3/src/soc.rs`：原因码为 `RST_POWERON` 的复位按断电处理，清除 SRAM、PSRAM 和
  RTC 域；CPU/数字核复位照旧保留。
- `esp-soc/src/wifi.rs`：来宾重启保留接入点配置，但不保留已关联的 station 和它的队列。

## 结果

同一独立回放、同一镜像，验证运行时 `5e5eb596…` / `abc718de…`。平台锁随后重钉到
fork PR head `92fc06f5…`（只修正两个把数字核复位默认当成断电的测试）；该 head 在
本机重新构建为 `93d24852…`，与验证构建的 7,845,512 字节中仅 1,991 字节不同（Mach-O UUID、
DWARF 构建目录字符串与行表）；`__TEXT` 代码段逐字节一致。

| 用例 | 结果 | 说明 |
| --- | --- | --- |
| 冷启动配网 | 5/5 PASS | 每轮 2 次 DORA、4 条双向 TCP 流 |
| 保存重启 | 5/5 PASS | 每轮服务 reset 1 次、`reset_count=1`、`reset_reason=1`；复位后首启内 `WifiStation: Got IP:`，无 `stack overflow`/panic/额外 `RTC_SW_CPU_RST`；3 次 DORA、4 条双向 TCP 流 |
| StopWatch UIFlow2（显式 restricted） | 1/1 PASS | 466×466 帧、1 次 DORA |
| CoreS3 UIFlow2（显式 restricted） | 1/1 PASS | 320×240 帧、1 次 DORA |

起跑 1 分钟负载 3.5–5.4。此前 `8c0f0431…` 的对照为冷启动照常、保存重启 1/5。独立
探索还记录：只修断电域时保存重启 4/4 干净（一轮冷启动仍栈溢出）；加入中继会话状态
后 9/10 次复位后首启干净。

钉住的 head `92fc06f5…` 构建 `93d24852…` 上复跑同一组：保存重启 5/5，两款显式
restricted UIFlow2 1/1，冷启动 4/5——一轮冷启动在门户退出后的 STA 连接（`Found AP` 后）
仍因同一 2816 字节栈余量触发 `sys_evt` 栈溢出，并沿 `RTC_SW_CPU_RST` 进入重试循环。

独立复审在同一平台、同一镜像和同一受控服务上串行对比冷启动：base `8c0f0431…`
15/15（起跑负载 3.50–4.87），head `92fc06f5…` 15/15（3.40–4.49），每轮
16.6–17.7 秒，均只有一次 `POWERON`、无栈溢出。合并实现者的 1 次失败后，
head 合计 18/19。冷启动不执行主机 `RST_POWERON`，本次复位域和中继修改不在该
路径上，因此两次运行率无可测差异。该偶发失败保留：它不由此复位修复引入，但现有
证据只能说明来宾 `sys_evt` 栈（2816 字节）余量很小、失败取决于中断落点；中继帧
由主机线程按 wall clock 送达，时序并非周期精确，未取得真机数据前不能把比例归给
silicon 或纯固件。不修改来宾镜像或栈大小，也不把一次运行外推为冷启动全通过。
CoreS3 的 API-01 七种触发各两次全矩阵在同运行时 PASS；同固件主机复位后清除
RTC_NOINIT。C6 Nesso N1 的主机复位仍保留 RTC_NOINIT（`count=14`），作为既有的
跨芯片复位域缺口登记在运行时缺口表，不由本 PR 引入。

合并 fork 提交后的复验（运行时 `7d29ed94…` 构建，平台已变基到 #449）：同一原版
镜像冷启动 5/5、保存重启 5/5（单次服务 reset、`reset_count=1`、`reset_reason=1`，
无栈溢出或额外复位）。#449 已把裸默认网络改为 scoped cloud egress，因此 #447 的
restricted station 路径改为显式请求 `network={"profile":"esp32sim-sta","mode":"restricted"}`；
StopWatch 与 CoreS3 各 1/1，取得 1 次 DORA 和非空彩色帧。该镜像不在串口打印 IP，
此处以 PCAP DORA 与画面为准。

## fork 检查

在 fork head `92fc06f5…` 上运行 `cargo clippy --workspace --all-targets -- -D warnings`
和 wasm clippy（`--features jit-tests`）均通过；`cargo test --release --workspace --
--include-ignored --skip external_` 在补齐 `S31_ROM_ELF` 与 `tools/fetch-p4-firmware.sh`
的镜像后通过（102 个 crate 结果 OK，cosim 22/22）；缺这些下载资产时的失败不计为代码失败。
新增/修改的断电域、接入点会话状态和两条数字核复位测试均通过。

## 复现

```sh
CARGO_BUILD_JOBS=4 python3 scripts/bootstrap-esp32sim-runtime.py \
  --rom-dir "$ROM_DIR" --output-dir .work/esp32sim-runtime
python3 tests/network/stopwatch_provisioning/verify_reconnect.py \
  cold-evidence.zip evidence.zip
```

六次按键/触摸、门户 HTTP 阶段、`/reset` 后第二代夹具回执、复位后抓包区间与完整
USB/UART 串口由回放逐轮核对；服务 reset 事件来自两份 evidence manifest 的 timeline。

## 边界

NOT RUN：物理 StopWatch 与 RF、WPA2/外网、浏览器 WASM、退役 QEMU 组合、独立
managed Reviewer 的重新编排。本页不把一次运行外推到其它固件、板型或执行通道。
