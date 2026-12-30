# 验证证据台账

日期：`2026-12-30`

Unit 历史原始归档未迁入精简源码分支。下方外部链接固定到旧提交，记录中的
PASS 不代表本次检出重跑；材料、哈希和显式审计入口见[证据说明](evidence-retention.md)。

本文只记录带日期的验证结果和证据入口。它用于回答“这项结论是什么时候、
用什么路径验证的”，不定义当前能力，也不定义待办。当前能力以
[项目当前状态](project-status.md) 为准，未完成工作以
[项目 Backlog](project-backlog.md) 为准。

所有未明确标为 hardware validation 的结果都是 virtual-device validation。
一次 PASS 只覆盖对应 commit、固件 SHA、runtime/profile、设备和检查项；
不能把同 SoC 的另一台设备、另一个安全模式或物理 RF 行为自动视为通过。

## 2026-12-30 esp32sim 上游同步与 AtomS3R-CAM

Virtual-device validation。原生与浏览器锁定到
[同一版 esp32sim](https://github.com/m5agent/esp32sim/commit/ae609f38055f7944609a2bb8a48d1eac38beb343)。
本次分三批移植上游的指令与 UART 修复、JIT 与空闲调度、总线与外设模型，
并保留分支已有的设备接线与服务补丁。未调整固件预期输出。

[问题 #499](https://github.com/m5agent/m5stack-esp-emulator/issues/499)
使用 AtomS3R-CAM 与 AtomCamJanken v0.7.6 合并镜像。
原文件 SHA-256 为 `f2b72f338a43b0718ee51a773d20e7d9c631bd8985893a150c2b3d26816df6d6`，
运行时 Flash SHA-256 为 `6c20eb1d56e2ebbcb0393f04dc5aa8d5d6bb37fb0c92fe6ffe5b97ac2904f507`。

- 原生 Device Service 通过 `/api/v1` 上传、创建会话并读取串口。
  服务补丁 SHA-256 为 `61b52cbb5f44e96c5c2f48bd98604ccd788772c754342b9046899565e59cabc7`，
  S3 可执行文件 SHA-256 为 `f9eab1151c15a5d8067d0b372df51ef8899394bcef648d6cb3f764a1d5409a4a`。
  读取证据 ZIP 后以 `purge=0` 停止会话，释放 Flash。
- 独立导出站点使用 Chromium 内核浏览器 159.0.8154.113 的本地文件入口。
  WASM SHA-256 为 `ff9dd1e47d958895d7f05c6352283733b85ef6d0487b7a068b63514a7347d796`。
  启动后有 1 个运行时 Worker，收到相机数据。停止后 Worker 与 iframe 均为 0。

两条路径均通过嵌入 JPEG 自检，串口输出 `SELFTEST category: one, score: 0.999965`，
随后出现 `CAMERA_OK sensor_pid=0x9b`、`JANKEN ready` 与首条 `label=no_hand`。
本次观察窗口未复现 `PC=0x42111473` 的 LoadProhibited。未验证真人手势、
实际光学采集、长时间运行或物理时序。

## 2026-12-23 Device Service 会话所有权

Virtual-device validation。通过隔离 Device Service 创建 NanoC6 会话，
使用 esp32sim `3266dad3a5a506ff530ff2752d913a9bff5560ca` 与受限
`esp32sim-sta` profile。运行时二进制 SHA-256
`c4517222f758498ed5740b31dc1eb6f8cb77d05b122b5cf1ecdef7a716c70e1f`，
合并镜像 SHA-256
`99d980e58c49cdf5c807f75e92e3488d580b4284a636ddd40e7fb901539d3cd6`。
同一来宾的 UART 显示二阶段引导与 4/4 ICMP 回复。虚拟 BLE central
发起连接后，UART 报告 `connection established; status=0`，会话 QOM
查询成功。

两次 `SIGHUP` 完成凭据轮换。重叠期内原凭据仍能访问会话，替换凭据
看到空列表，读取、取证与停止返回 404。退役凭据返回 401。显式管理员
导出并检查证据 ZIP，再以 `purge=0` 停止并释放租约，活动租约从 1 降到 0。
替换凭据的 Workbench 恢复响应由 `pending` 变为 `released`，
两次均未返回会话 ID。真机、浏览器 WASM 和完整来宾矩阵为 **NOT RUN**。
问题背景见 [#480](https://github.com/m5agent/m5stack-esp-emulator/issues/480)。

复核修正沿用上述 NanoC6 固件与原生运行时。外来租约活跃且 worker 正在排空时，
普通控制凭据的创建请求返回 503，活动租约计数为 1，租约、归属与近期结果字段
为空。重复 Authorization 返回 400。隔离测试将 Preview 保留账本置为不可读，
POST Stop 与 DELETE purge 均返回 409，来宾继续运行。Chromium
159.0.8154.113 在输入独立管理员令牌后读取实际观察事件与同会话启动串口，
刷新页面后继续同步。管理员校验取证 ZIP 后通过 POST Stop 保留历史，活动租约
回到 0。升级前两代 Workbench 账本的保留行为由独立 HTTP 回归验证。完整观察页
多机矩阵为 **NOT RUN**。

认证服务的 Preview 托管会话归属由真实 DeviceService、PreviewService 与 HTTP
Handler 的主机回归覆盖（无来宾执行）：创建控制凭据可读取 Preview 分配后的
会话、Unit、程序、串口、设备状态与证据 ZIP，并在列表中看到；另一有效控制凭据
上述路由均返回 404 且列表不含该会话；管理员仍可读取与列出。Preview close
记录 before-close 证据并将会话停止为 `stopped` 且释放租约。新文档与实现一致，
无设备启动。

## 2026-12-14 Chain Captain UIFlow2 推送下载重启复核

Virtual-device validation。沿用下文官方 UIFlow2 v2.5.5 基底及同一
`uiflow-live` 编程镜像。原生板型为 `m5stack-chain-captain`，esp32sim
`859218adfb74993e9701f9709f66841b3b4401c9`，服务二进制 SHA-256
`b9c5fd2e2e1387a945bf91a9cb0c7df4a464cd923f86ec2b1d6e1479a6670136`。

开启后，来宾在 DNS 缓存到期时收到真实 IPv4 地址，匿名 `HEAD /` 回应
HTTP 403，审计记录 `allowlisted_sni`。同一来宾执行 `machine.reset()`，
运行时重启计数从 0 到 2，两条重启事件均记录 `enabled: true`。会话 GET
仍显示开启。等待新的 UART REPL 就绪标记后，首次 DNS 查询与 HTTPS
HEAD 再次得到真实地址及 HTTP 403，审计再次为 `allowlisted_sni`。
此后关闭，使用缓存公网地址的新连接以 `tuple_not_allowlisted` 被拒。
两次证据导出均通过 ZIP CRC，两会话均以 `purge=0` 停止。初次执行在
重启后过早提交探针，UART 等待超时。真实账号推送、推送脚本执行及
真机为 **NOT RUN**。

## 2026-12-14 Chain Captain UIFlow2 推送下载开关

Virtual-device validation。Chain Captain 官方 UIFlow2 v2.5.5 原始镜像 SHA-256
`d2e554a207dc8cac003af65d1084151760d3a84eedbd47febba3c7ef029f41c6`，
同一基底的 `uiflow-live` 编程镜像 SHA-256
`baa362fc71fc200df40233c900037acff0e8fa25601ac730f7bae1ca03d2928f`。
原生板型 `m5stack-chain-captain`，esp32sim
`fcdbc41a8f6ffb3573aed827a9cc97b7bac5ff83`，服务二进制 SHA-256
`6013950745e1cd30e3f1cf21d1a78dd208893b9027bff42307f062a604c7ba78`。

同一来宾先收到模拟 DNS 应答，下载连接被拒。会话所有者通过 API 开启后，
来宾在缓存到期前仍得到模拟地址。刷新 DNS 后，对下载域名的匿名 `HEAD /`
收到 HTTP 403，审计为 `allowlisted_sni`。同区域未登记域名和不匹配的 SNI
分别记录 `tuple_not_allowlisted` 和 `sni_mismatch`。关闭开关后，来宾用缓存
的公网地址新建连接仍被拒。独立新会话再次从关闭状态启动。开关变化各有时间戳，
非所有者收到 HTTP 403。两个证据 ZIP 通过 CRC 检查，两个会话均以
`purge=0` 停止。工作台在 1440 × 900 和 390 × 844 下显示开关和拒绝提示，
无横向溢出。账号真实推送、推送脚本执行及真机为 **NOT RUN**。

## 2026-12-14 Chain Captain UIFlow2 推送下载传输

Virtual-device validation。官方 M5Burner v2.5.5 补齐镜像 SHA-256
`8b8555186cd4051eefb87859c5f6ab97813a3ef114295911e62af5bac723c4cb`。
原版会话保留 `uiflow2.m5stack.com:1883` 的 `allowlisted_tuple` 事件。
同一官方基底的独立 `uiflow-live` 会话保留可执行 Flash 测量，编程镜像 SHA-256
`baa362fc71fc200df40233c900037acff0e8fa25601ac730f7bae1ca03d2928f`。
两次均使用 `m5stack-chain-captain`、esp32sim `cd2f488fe330289b8b7304c8a04d43da1fb08983`
及二进制 SHA-256 `500f1925eb4aa63bfd4d2e8e0ca30ec8602eaa14f261ee2537f0d71ec433e324`。

来宾将 `m5stack-cloud-project.oss-cn-shenzhen.aliyuncs.com` 解析为
`120.77.167.161`。TCP 443 事件为 `allowlisted_sni`，`sni: matched`。
来宾发出的匿名 `HEAD /` 收到 HTTP 403。未登记的同后缀主机收到模拟 DNS 地址，
443 连接被拒。连接该真实地址时，其他 SNI 和无 SNI 分别记录
`sni_mismatch` 和 `sni_missing`，端口 444 记录 `tuple_not_allowlisted`。
两次均先导出证据 ZIP，再以 `purge=0` 停止。账号真实推送、用户程序下载运行及真机为
**NOT RUN**。

## 2026-12-12 Chain Captain TCP 决策

Virtual-device validation 使用官方 UIFlow2 v2.5.5 补齐镜像
`8b8555186cd4051eefb87859c5f6ab97813a3ef114295911e62af5bac723c4cb` 和 esp32sim
`ee86c2d98a8afb1412ff0c2ca55642b6f4b875d4`，运行时二进制 SHA-256 为
`1585ef4f54d7620b9dc889a74c4ffbc2e4ffb3c331bec271a4134bb21918c16b`。
通过同一 MQTT fixture 分别下发配对主机、未登记域名与文档用 IPv4 字面量
的 HTTPS 探针。基线与候选各有九次来宾 TCP reset。候选保存九条拒绝和
一条 MQTT 允许，证据 ZIP 与会话事件一致。未登记域名与此前 SNTP 查询
共享模拟 DNS 地址，因此事件带两项 DNS 关联。IPv4 字面量无 DNS 关联。

一轮原版来宾连接真实 MQTT 并显示六位 Access Code。另一轮仅用临时运营者
策略精确授权测试 HTTPS 端点，下发合成 Run Once 程序，来宾产出
240×240 纯绿帧，SHA-256 为
`b22d181c7eeb68d9b83f5ef6469f1660faf577f031f841d1ca392336e3900903`。
实际厂商下载端点仍待真实下发取证。四个独立会话均已停止并释放 Flash。

### TCP 尾部计数复审

Virtual-device validation。复审基线的 36 次拒绝在快速导出和停止后只报告
32 次。候选 esp32sim `a58c738cd89fc35d02c182ca9cf70b7fed9abadf`，
二进制 SHA-256 为 `d9dbdc9a3d8914f6519748e37de7c471b5fdb59651a7d06a5f1a04b40db8fb06`。
同一独立串口探针分别走先导出再停机、直接停机两条路径。两次在停止前
都读到 `denied=32, omitted=0`，最终的会话历史及 ZIP 均为
`denied=36, omitted=4`，各保留 32 条明细。导出耗时 11.4 ms，
从完成标记到最终停机读取分别耗时 57.6 ms 和 35.9 ms。

独立取证分支复验使用已合并的 esp32sim
`ad62dde199648800aa0d767a124421e9a4401d35`，二进制 SHA-256 为
`611a2a2e297a7c9a10fc86d1ebc689de7f46ef82e346145b25624b556d44ca99`。
原版 Chain Captain 显示六位 Access Code，获准连接 MQTT 1883。
独立 ESP-IDF 夹具 `f4c699ac85094e456d28d35044bcab0a9611b0d4aef72ab52c2c7e9334a7630d`
对 TCP 443 的 36 次拒绝在证据 ZIP 及停机历史均为 36 次拒绝、4 条省略。
挂起及杀死自有运行时后，最后观测的 32 次拒绝仍可读，ZIP 和会话历史都记录
`tcp_egress_flush_failed` 及 `complete: false`。同一运行时上的 NanoC6 R1
通过 DHCP、四次 ICMP 往返及 BLE ATT 读取。所有会话均已停止并释放 Flash。

## 2026-12-12 Chain Captain 默认 UIFlow2 联网

Virtual-device validation。用相同 UIFlow2 v2.5.5 下载和同一隔离服务复现：
原版工作台选择「自动」时优先启动浏览器 WASM，未创建原生会话。240×240 来宾
屏幕显示 `Wi-Fi Offline` 和 `Service Offline`。原版工作台显式选择「服务运行」
时，原生 esp32sim 会话完成 DHCP、DNS 和 SNTP，屏幕显示 `Wi-Fi Connected`、
`Service Online` 及六位 Access Code。候选工作台以「自动」走同一原生路径复验。
AtomU 的 M5Burner v0.1（UIFlow2 v2.5.4）原先已取得 DHCP，但该镜像未登记而
无法获得云端授权。登记原件和补齐版的精确摘要后，默认会话完成关联、DHCP、DNS
和 SNTP。独立实时编程会话收到 MQTT CONNACK `20020005`，确认到达 broker。
证据按浏览器与原生两条路径分别绑定固件、运行时与帧 SHA。
[执行摘要](evidence/2026-12-12-captain-default-network/summary.json)。

## 2026-12-12 NanoC6 COEX R2 固定负载

Virtual-device validation。R1 使用原合并镜像及 runner 通过三组回归。
R2 使用 ESP-IDF v5.5.5 原生驱动，在同一来宾时间轴上记录 UDP、ATT、BLE
通知、Wi-Fi DMA 和 COEX 定时器。打开 COEX 时钟后，5,120 / 20,480 µs
装载得到 4,096 / 16,384 ticks，1 ms 后取消读回 `+08/+0C = 0/1`。
两个未取消样本均越过各自的预期到期时间，未观察到到期动作。
INTMTX 源 8 仍只见启动清零。共享占用和 grant/release 的语义保持开放。
独立复核在基线与候选上均重现来宾软件共存启用时 DMA 前的发送排队。
无中央连接和扫描的对照中，三个运行的 598 个 pcap 请求均收到回复，
缺失事务固定为末尾两笔。600 个请求进入 TX DMA 的独立验收为 FAIL。
固定 ELF 的 Wi-Fi 时片回调走 `ets_timer`，分时组首次回调早于组 0
的名义到期。固定负载回放将尾部两笔和来宾 RTT 的已知偏差标为
`EXPECTED-FAIL`，同时保留失败的单项检查。
第二次独立复核在分时组测得 29 次 ETS 单次告警从目标到 ISR
均为 0.75 µs，轮次间隔约 105 ms，软件回调至下一轮约 58.8 ms。
同序号 TX 位移 p95 为 50.123 ms，进入 DMA 后的 pcap RTT p95
为 0.336 ms。R2 保持 OPEN。
[载荷、精确执行身份、对照及早期失败](evidence/2026-12-12-c6-coex-r2/README.md)。

## 2026-12-11 CoreMatrix 原生 Wi-Fi STA

Virtual-device validation。官方 UIFlow2 v2.5.5 在默认 Device Service 会话经 C61
MAC、DMA 和 CLIC 中断关联虚拟 AP，完成四步 DHCP、来宾 DNS 和受控 SNTP。
`network: null` 时没有租约或捕获，来宾保存 NVS 后调用 `machine.reset()`，
由 LP_AON 触发 CPU 复位，来宾仍读回原值。后续默认会话
优先使用保存的 SSID。v2.5.4 离线点阵和 USB REPL、NanoC6 默认联网及 C6
Wi-Fi/BLE 共存对照均通过。另用锁定 ESP-IDF v5.5.5 STA ELF 验证 WPA2 与 DMA。
修复 LP_AON 完整地址匹配前的 `machine.reset()` 与直接寄存器写入超时回执均保留。
[固件、运行时、控制器、串口和抓包摘要](../tests/firmware/corematrix_backend_feasibility/native-station-summary.json) ·
[复现命令](../tests/firmware/corematrix_backend_feasibility/README.md#native-wi-fi-sta)。

独立复核在 `b13848b2` 重跑全部来宾与 C6 共存对照。目录共 45 款设备，
其中 43 款支持默认受限 STA。CoreMatrix 和 NanoC6 在虚拟 AP 与保存的 SSID
不匹配时均无 DHCP 租约，匹配后均完成四步 DHCP。已登记的 CoreMatrix v2.5.5
原版镜像另在云策略开启的会话取得 `granted`，同一来宾收到匿名 MQTT CONNACK
`20020005`。正式配对和云端下发待验。
[独立复测摘要](../tests/firmware/corematrix_backend_feasibility/native-station-independent-summary.json)。

## 2026-12-11 Cardputer-ADV PORT.CUSTOM Unit

**Virtual-device validation。** 官方 UIFlow2 v2.5.5 下载 SHA-256
`4aec480e7253d11447dec99df56e60e1d79133cf7fc5ca3424357a67e738a0e7`，运行时
`34b906aac13746f58440e2ad27d3a2b67a12da5c`，二进制
SHA-256 `73e4d539f14bfb5aa8bf14498a9d0f5b609f033dc06f3db2b4a64913deb7c9c6`。
官方驱动通过 I²C0、SDA G2/SCL G1 回读四种 Unit 的两组输入，共八个
挂载会话。错地址和另一个无 Unit 会话的五个默认地址均得到探测
NACK。四对面板帧的像素摘要随输入变化。九个会话的 ZIP 均在
`purge=0` 停机前取得，可变 Flash 均已释放。

首轮两个 CardKB 会话在错地址读返回 `OSError(259)` 后、扫描到
`0x5f` 的 ACK 探测完成时发生 `StoreProhibited` 并复位
（PC `0x4214edeb`，EXCVADDR `0x00200002`）。复验确认它由两层原因
叠加：原版 ESP-IDF v5.5.5 `i2c_master` 读 NACK 后保留
`contains_read`、`read_buf_pos`、`read_len_static`，而
`i2c_master_probe()` 只在栈上建立 START/STOP 两项 `i2c_ops`，接收
ISR 的 `else` 分支按下标越界取指针（上游 `83b6b876`，2026-10-09，
在启用中断前清除残留 raw 中断和读状态；v5.5.5 不含）；同时模型在
地址 NACK 时只置 `NACK_INT` 并中止命令队列，没有按 ESP32-S3 TRM
§27.4.9 生成控制器自发的 STOP，因此缺少该 STOP 的
`TRANS_COMPLETE`（§27.6），残留读状态才留到下一次探测。按 TRM 修正
模型后（fork `1f556777`），`readfrom(0x60, 1)` 后运行官方
`CardKBUnit` 的可重放会话通过：读到键码 65、版本 1，无 panic、无
复位，`purge=0` 释放 Flash。故首轮 FAIL 记为已关闭的运行时模型
缺口，不再作为原版固件在该路径必然失败的证据；上游 v5.5.5 缺陷与
迟到的 `TRANS_COMPLETE` 跨核竞态仍由上游提交记录，修补版固件与
真机重现为 NOT RUN。实体硬件、浏览器来宾和实时 Unit 输入为
NOT RUN。
[原版固件、I²C 收发、逐会话帧与模型缺口根因](evidence/2026-12-11-cardputer-adv-units/README.md)

## 2026-12-11 C6 BLE 路由与 RFPLL 电荷泵

Virtual-device validation。固定 NanoC6、原版 MeshCore Unit C6L、NanoC6
Wi-Fi/BLE 共存及 Tab5 官方 2.12.6 sidecar 的 C6 INTMTX 源 5/6/9/10
仅有清零写入。源 4 承载 BT MAC，源 7 承载低功耗 RTC。
CLI 加密重放的控制器在 `0x600A94C0[0]` 轮询 DMA 完成。
共存基线的 `rfpll_chgp_cal` 轮询 100 次超时。候选在来宾启动校准后
置模拟 I²C 从设备 `0x62:0x0E[7]`，首轮轮询完成，后续 ping/ATT 通过。
首个候选的 BLE-off ESP-Hosted 时序失败仍保留。
[路由判据、后续触发点及复现](evidence/2026-12-11-c6-ble-irq-routes/README.md)
· [执行摘要](evidence/2026-12-11-c6-ble-irq-routes/summary.json)

## 2026-12-11 Tab5 ISP 与 M5TabOS Camera

**Virtual-device validation。** esp_video 2.0.1 夹具使用 ESP-IDF v5.5.5 和
16 MiB 合并镜像 `b45d5a7ae8f8131357894eb883eec8abfb72208a633946b6e5acec790297cc22`。在 `8ddc8860` 上，
CSI 启动和 ISP 统计控制器返回成功，首个未返回的调用为
`esp_isp_gamma_configure`。35 秒内未发生 DW-GDMA 帧完成或来宾复位。
[夹具构建与运行](../tests/firmware/tab5_isp/README.md)

在 Tab5 auto 的 esp32sim `3f84855b0156b0f8b12d542885b71952d1b313fd` 上，P4 运行时
SHA-256 为 `9b562cda2a7e46618052809090de39599c5c1937fba7d3e9f78c43ddfba24c83`。两张图案各三帧
1600×1200 RGB565 通过完整缓冲区 CRC32 `b54da758` /
`31ca0836` 和独立 SHA-256 检查。来宾通过
`/dev/video20` 收到 AE、AWB、AF 和直方图，数值与当时的参考值一致。
独立复核发现其中 AF 参考沿用了 gamma 前取样与超限窗口，AWB 也会在未
重新触发时置位。AE 中央块均值为 117 和 138。

原版 M5TabOS 0.9.2 P4v1 镜像 `f880f4cfa22242ce5e9dcce486666c4fd458b751ad94d071151dbb32c432b99b` 在两次独立
会话中运行。Camera 打开后观察到 SCCB `0x0100=1`、连续的
143 / 143 笔 CSI DW-GDMA 帧完成，以及
`camera no ar (1600x1200, rotacao 3)`。PPA 旋转和镜像后的预览保留
四个亮度区块的相对位置，两次取证的 RGB 裁剪 SHA-256 分别为
`0cc5dbd098dea3dd92b4ab8649754fd0ebd19c2e9716bf1c9eba17bd54f303e4` 和
`fd05385cc4d2115e0f660ead0e9d27275170131576267279c0c85f6a361f1f33`。

原 CSI RAW8 旁路和零 BLOCK_TS／SHA IRQ 夹具各用两张图案复跑通过。
原版 UIFlow2 2.5.5 默认启动继续显示主页并报告 `cloud_egress=granted`。
所有会话均零复位，先下载证据再以 `purge=0` 停机，已核对租约和
可变 Flash 释放。实体相机、光学特性、WASM 来宾和长时采集为 NOT RUN。
[固件、运行时、逐帧摘要和清场证据](evidence/2026-12-11-tab5-isp/summary.json)

### 独立复核修订

**Virtual-device validation。** 平台 `40b0d66443cd30df539561998220a353bdbede68` 和运行时
`4857c1361cd48bc3a4abb4e94a3c8592b4b3172e`，P4 二进制 SHA-256
`d7995d3380fba4c9177325c942177c60fcc08d312e1217266ff1331e730020f9`。修订版 16 MiB 夹具
`a8cb1eaafb38d56cbd04c85b532b8e90bb3c9d2110d7bafbcaab702a64d5e2da` 的两张图案各通过三帧 RGB565 CRC32
`b54da758` / `31ca0836` 与逐帧 SHA-256。两次会话各读到
两个完整 V4L2 元数据缓冲区，锐化旁路 AF 的锐度／亮度为
`60416,61603840` 和
`55296,71827456`。定向 MMIO 测试确认清除
AWB 完成中断后保持使能或重复写 1 均不产生新统计，0→1 重新触发。

原版 M5TabOS 0.9.2 在两张图案上都写 SC2356 `0x0100=1`，CSI 分别
完成 141 和 142 帧，旋转镜像预览的亮度顺序吻合。
RAW8 夹具的两个 CRC32 为 `6ef5091c` /
`7c9f530f`。原版 UIFlow2 2.5.5 默认会话报告
`cloud_egress=granted`，官方 ESP-Hosted 2.12.6 同一连接两次读到
`00`，间隔来宾时间 60.300 秒。八个会话均在停机前取得 ZIP，
已核对成员摘要及停机后的租约和可变 Flash 释放。启用锐化时的 AF
数据面保留为[模型缺口](runtime-model-gap-register.md#tab5sc2356-csi-与原版-camera)。
[固件、预览与会话摘要](evidence/2026-12-11-tab5-isp/review-fix-summary.json)

## 2026-12-11 CoreS3 原生 GATT 与 StickS3 AirMouseS3 HID

Virtual-device validation。CoreS3 的 ESP-IDF v5.5.4 NimBLE 例程经原控制器广播、
连接并回送 ATT Read Response `Hello World says Neil`。StickS3 原版 AirMouseS3 v1.0
广播 HID UUID `0x1812`，虚拟中心完成服务与报告特征发现、CCCD 写入。按键前
零报告，BtnA 按下和松开分别收到 `01000000` 与 `00000000`。两条路径按独立
Device Service 会话执行。S3 配对、加密 ATT、IMU、物理 RF、真机和浏览器 WASM
待独立验收。[复现](../tests/firmware/s3_ble_link/README.md) ·
[CoreS3 摘要](evidence/2026-12-11-s3-ble-link/cores3-summary.json) ·
[StickS3 摘要](evidence/2026-12-11-s3-ble-link/sticks3-summary.json)。
独立复核重放两条路径，并在同一构建上复验 NanoC6 加密和共存、
Tab5 官方 ESP-Hosted 2.12.6 的 60.3 秒 GATT 长连接。
[独立复核摘要](evidence/2026-12-11-s3-ble-link/independent-review-summary.json)。

## 2026-12-11 UIFlow2 v2.5.5 原版 SDK 逐项复验

在专用 Device Service 上通过 esp32sim 执行 StopWatch 和 StickS3 归档
v2.5.5 原版。两台通过 TLS 正确时钟和证书过期负控、Modbus 同步与 RTU
寄存器读回及静默超时。StopWatch M5UI Image 单参数缩放和 Spinbox 步长
通过帧与值检查，Canvas 三角形未绘出。HTTP 保留原版表单和 UTF-8 缺陷，
Modbus 保留转换、八个 TCP async 和 RTU 错 CRC 异常，BLE 两个 UUID32 解码器
在原版仍失败。合并后的 S3 BLE 模型上 StickS3 已观察到实际广告、GATT 读回和
断开后恢复广播，实际回调句柄为 1，原版 `get_client(0)` 对 set 下标抛错。
同版本无补丁重建复现原版结果。两台候选通过 HTTP 线上字节、Modbus
三种转换与八个 TCP async 调用及超时、BLE UUID32，StopWatch 候选帧内
三角形转为绿色。StickS3 候选以实际连接句柄 1 取回客户端，越界及断开后
抛 IndexError。RTU async 坏 CRC 在两台候选仍抛 `NoneType.data`。
StopWatch 409 准入、Core2 固件缺件、初始夹具失败及全部会话身份见
[证据](evidence/2026-12-11-uiflow2-v255-sdk/README.md)。

同一日独立复核在平台 `57177407`（#471 后 main）锁定的 esp32sim `b34c768a`
（可执行 `15a74ae5`）上重跑 StopWatch 原版与候选、StickS3 候选及两板候选 BLE。
requests2 原版仍只交付 7/3 字节，候选为 30/10 字节且对端 SHA-256 一致；
Modbus TCP→RTU 候选三帧为 `010300000002c40b`、`01030403e803e9bb3d`、
`018302c0f1`；Canvas 三角形原版 `[0,0]`、候选 `[65280,0]`。两板候选均从
实际 UUID32 广告连接、读回 `53444b5f424c455f56414c5545` 并在断开后恢复广播，
`get_client(0)` 与回调句柄同为 1。RTU async 坏 CRC 在未修复候选仍抛
`NoneType.data`；另行应用 0027 重建的 StopWatch 候选返回空列表，随后有效
读回 `[1000,1001]`。全部会话先下载证据 ZIP 再以 `purge=0` 停止。
[复核摘要](evidence/2026-12-11-uiflow2-v255-sdk/independent-review-summary.json)。

## 2026-12-11 Tab5 官方 2.12.6 BLE modem sleep

Virtual-device validation。P4 NimBLE 探针经 SDIO 驱动官方 2.12.6 从机。
基线记录 67 次接收窗错过且未读出特征。C6 MAC 时间改为在 MODEM ETM
收到 RTC 边沿时锁存和恢复后，同一连接两次读回 `00`，间隔来宾时间
60.300 秒。候选记录 6 次错过，连接继续传输。会话报告
`image_origin=m5stack-official`、`ble_modem_sleep=true`。
[时序、复现及边界](evidence/2026-12-11-tab5-hosted-ble/modem-sleep.md)
· [固件、运行时及 ZIP SHA-256](evidence/2026-12-11-tab5-hosted-ble/modem-sleep-summary.json)

## 2026-12-11 Tab5 ESP-Hosted BLE

Virtual-device validation。原生 Device Service 经 P4↔C6 SDIO HCI
驱动 C6 控制器。关闭 BLE modem sleep 的固定 2.12.6 构建通过原版
控制器的 NimBLE 广播、虚拟中央连接与 GATT 读取 `00`。98TAB5 1.3.0
配官方 1.4.1 获得 HCI Reset 和 LE Scan Enable 成功应答，BLE HID
配对与输入尚未验证。UIFlow2 v2.5.5 默认云权限保持 `granted`，收到
MQTT CONNACK `20020005`。官方 2.12.6 的连接超时与早期 RTC
看门狗失败均保留。[复现和观测](evidence/2026-12-11-tab5-hosted-ble/README.md)
· [固件、运行时与会话 SHA-256](evidence/2026-12-11-tab5-hosted-ble/summary.json)

## 2026-12-11 CoreS3 UIFlow2 Access Code

Virtual-device validation。隔离 Device Service 执行平台 `70b8f574`、esp32sim
`67156ebf` 和原版 UIFlow2 v2.5.5。CoreS3 省略 `network`，提交
`uiflow_startup.mode=cloud` 和设备详情公布的固定参考镜像 SHA。启动只应用
会话 NVS，没有注入触摸、串口命令或应用代码。采样发现：

- `cloud_egress=granted`，运行时进程的公网 TCP socket 观察到 1883 和 80
  已建立。进入 running 后 6.45 秒时 Access Code 栏为空，9.66 秒的 320×240
  帧出现六位数字，54.46 秒时仍显示。原帧 SHA-256
  `9ce044a2265133095c32ffab619403a38cf5626444d13a1ea6bfbdcd43d02e17`。
- 同会话 UART0 仍报 `transport_ws: Error read data(-1)` 和
  `ESP_ERR_ESP_TLS_TCP_CLOSED_FIN`，其中 `tls_error_code=0`。
  WebREPL 稳定性为 FAIL。该错误来自 WebSocket 读到 TCP 关闭。
- NanoC6 和 Tab5 原版 v2.5.5 省略 `network` 启动均获 `granted`。
  NanoC6 授权 TCP 1883，Tab5 授权 TCP 1883 和 80。
  Tab5 只验证默认授权状态。
- CoreS3 和 NanoC6 的独立 `uiflow-live` 来宾负控已关联 AP，连接厂商
  TCP 1883 成功。对同一已钉住地址和另一个公网地址发起 TCP 443 连接，
  四次均返回 `ECONNRESET (104)`。

官方 tag `2.5.5` 的 NVS 设置 broker 主机 `uiflow2.m5stack.com`；
三份原版应用分区均含 `mqtt://uiflow2.m5stack.com:1883`。
CoreS3 的 Develop 页从 `M5Things.accesscode()` 更新配对码。
WebREPL 使用同一域名的明文 `ws://…/ws/realtime`（TCP 80）。
Tab5 的 EZData 另使用 `ezdata2.m5stack.com` 的 WSS 和 HTTPS。
默认配对白名单继续只授予 1883 和已编入 WebREPL 的 80。三个镜像还含
`URL_RUN` 标记，该路径的 HTTPS 下载目标来自云端消息。本轮未执行云端程序下行。
[官方 NVS](https://github.com/m5stack/uiflow-micropython/blob/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/m5stack/partition_nvs.csv#L2-L20) ·
[CoreS3 Develop 页](https://github.com/m5stack/uiflow-micropython/blob/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/m5stack/modules/startup/cores3/apps/dev.py#L167-L175) ·
[WebREPL URI](https://github.com/m5stack/uiflow-micropython/blob/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/m5stack/components/webrepl/webrepl.c#L27) ·
[Tab5 EZData](https://github.com/m5stack/uiflow-micropython/blob/a61a29409f09f1f4bebae05e15c4bd6dcc4956b6/m5stack/modules/startup/tab5/launcher/common/ezdata.py#L65-L78)。

所有会话在停机前下载证据 ZIP，以 `purge=0` 停机后租约为零。
账号绑定、云端下行程序执行、已绑定 WebREPL、物理硬件和浏览器来宾为 NOT RUN。
[固件、运行时、帧及 ZIP 的脱敏摘要](evidence/2026-12-11-cores3-uiflow2-access-code/summary.json)。

独立复核（平台 `f5f64f46`，同原版固件和运行时）。原版启动会话在首次读到
`running` 并读取网络状态后 9.39 秒拍到六位码。取证 ZIP 包含该会话的
320×240 屏幕帧和 UART0，运行时 PID 对固定厂商地址的 TCP 1883、80 均建立过连接。
NanoC6 原版省略 `network` 获准并建立 TCP 1883。其独立 `uiflow-live` 负控也能
连接厂商 1883，访问厂商固定地址和另一个公网地址的 TCP 443 均返回 `ECONNRESET`。

同固件、同策略另做一次私有运行时抓包。MQTT 收到 CONNACK 和六位码回包，同会话
屏幕显示六位码。8 条 WebREPL 连接都在 `uiflow2.m5stack.com:80` 的
`/ws/realtime` 收到 HTTP 101，随后均由对端方向先发 FIN，与 UART0 的 8 次
`ESP_ERR_ESP_TLS_TCP_CLOSED_FIN` 对应。28 秒窗口内 TCP 443 SYN 为零。
WebREPL 稳定性仍为 FAIL。原始帧和抓包留存于私有归档，四个复核会话结束后活动
租约为零。[独立复核脱敏摘要](evidence/2026-12-11-cores3-uiflow2-access-code/independent-review-summary.json)。

## 2026-12-11 Device Service SVC-04 退役路由收口

Virtual-device validation。隔离 Device Service 省略运行时启动 CoreS3、StickS3
与 NanoC6。CoreS3 原版 UIFlow2 云出站获准并显示 Access Code，WebSocket
仍观察到对端关闭。StickS3 同会话完成门户和 STA 配网。NanoC6 保持 Wi-Fi
收发时完成 BLE ATT 读取。旧字段负控全部在分配租约前返回 409。
[逐路径请求、哈希、验收与边界](evidence/2026-12-11-svc-04-routing/README.md)。

## 2026-12-11 Tab5 PPA 填充输出格式

Virtual-device validation。隔离 Device Service 在平台基线 `f8419d1c` 分别运行
esp32sim `505246cf` 和 `ad47a529`，均使用 `m5stack-tab5-auto`。
M5TabOS 0.9.2 与 UIFlow2 v2.5.5 各从新导入的原版 Flash 离线冷启。

- **M5TabOS 0.9.2**，固件 `f880f4cf…`。基线串口记录
  `preenchimento por PPA escreveu 0c18 em vez de 0863`，回退到 CPU。
  候选同一自检位置记录 `limpeza de tela por hardware (PPA) testada e funcionando`，
  无填充错误。15.904 秒到达离线 `Início`，`Ajustes` 触摸往返后的 720×1280
  主页 PNG 与本会话初次主页相同（`ce8ef0e2…`）。两轮各加载一次 P4 应用。
- **UIFlow2 v2.5.5**，固件 `979fb10c…`。基线与候选的原版启动菜单
  均为 `10513bfc…`，RGB 像素完全一致。候选复采期间面板扫描从 462 增至 533。
- **ESP-IDF v5.5.5 P4 ECO5 探针**，经 `ppa_do_fill` 写回并逐字节核对七组结果。
  M5TabOS 和琥珀色的 RGB565 分别为 `0863` 和 `fe80`，ARGB8888/RGB888 分别为
  `33 22 11 80` 和 `33 22 11`。两组 RGB→GRAY 系数下直接填充均为 `a1`，
  UYVY422 的四字节组为 `55 ff aa ff`。同一 USB Serial/JTAG 通道记录
  `PPA_PROBE_PASS`，并与运行时的 0 次后续复位核对。

两款固件均观察到 0 次后续复位及 0 次 panic。先下载同会话串口、帧及 QOM ZIP，
再以 `purge=0&retain_flash=0` 停机，历史可读且租约清零。物理 Tab5、原版
Tab5 浏览器 WASM 和完整外设矩阵为 `NOT RUN`。

独立评审合并后复跑：esp32sim #64 合并为 `67156ebf` 并打标签
`m5-milestone-tab5-ppa-fill-20261211`，平台锁复钉到该提交。在合并运行时
（P4 可执行文件 `dddfffa1…`）重跑同一原版 M5TabOS 0.9.2 与 UIFlow2 v2.5.5，
自检通过、16.236 秒到达主页、`Ajustes` 往返同像素、启动菜单仍为 `10513bfc…`、
0 次复位；合并前运行时（`d369d0da…`）复现 `0c18 em vez de 0863` 的 CPU 回退。
评审另按归档源码重建 ESP-IDF v5.5.5 ECO5 探针（`ae003e53…`），七组填充全部复现。
[复跑摘要](evidence/2026-12-11-tab5-ppa-fill/summary.json)
[固件、运行时、串口、触摸及帧摘要](evidence/2026-12-11-tab5-ppa-fill/summary.json) ·
[原版启动及上传复现](evidence/2026-12-11-tab5-stock-98tab5-m5tabos/README.md)

## 2026-12-11 Tab5 原版 98TAB5 与 M5TabOS 冷启动

Virtual-device validation。原生 Device Service 基线 `b389de28`，Tab5 自动面板
`m5stack-tab5-auto`、esp32sim `7dfcf70e`、P4 可执行文件 `970e9ec4…`。
独立会话均从 16 MiB 原版规范化 Flash 冷启，每次 1 次 P4 启动，0 次后续 P4
复位、0 次 panic。

- **98TAB5 1.3.0**，下载 `ea4fb088…`、规范化 `35c63632…`。无卡在 18.747 秒
  显示 `No system disk. Insert one and reset.`。无卡 State Save 在 39.582 秒显示
  `No SD card.`。附 32 MiB FAT16 的独立会话经
  USB F11 在 32.593 秒显示含 `HDD.NHD` 的 98TAB5 菜单。同一固件的独立
  合成 NHD 对照在 18.750 秒显示 `IDE MASTER OK`，覆盖实际 IDE 引导块读回。
- **M5TabOS 0.9.2**，下载 `f880f4cf…`、规范化 `92007109…`。串口记录
  `M5Tab5 ST touch FW version 03` 与 `M5tabOS 0.9.2 iniciado - boot concluido`。
  复跑在 15.001 秒显示离线主页和状态栏。两次触摸分别在 34.401 秒进入
  `Ajustes`、46.616 秒返回主页，同会话串口确认 Settings 打开与关闭。串口另记录
  PPA 填充自检不符后回退 CPU 清屏，属 [PPA 填充输出格式](runtime-model-gap-register.md#tab5ppa-填充输出格式)模型缺口。

同会话帧尺寸为 720 × 1280。先取得串口、帧和 QOM 的 ZIP，再以 `purge=0` 停机，
历史可读，虚拟 Flash 已释放。Camera、BLE、ESP-NOW、其他面板档案、浏览器和物理
Tab5 本轮为 `NOT RUN`。
[固件与运行时 SHA-256、完整帧哈希、输入与复现命令](evidence/2026-12-11-tab5-stock-98tab5-m5tabos/README.md)。

独立复验在同一平台提交和 esp32sim `7dfcf70e` 上另起 Device Service 实例重跑：
98TAB5 无卡在 18.663 秒得到同一 `166763d0…` 缺盘帧；M5TabOS 离线向导后约
16.0 秒进入主页，`Ajustes` 帧与上表同为 `cbf7604547d9…`，返回主页帧与进入前一致。
主页的 mesh 连线逐会话随机，像素哈希跨会话不固定；两轮均只加载一次 P4 应用、
无后续复位。

## 2026-12-11 NanoC6 Wi-Fi/BLE 共存 R1

Virtual-device validation。原轮按 SoftAP 子网假设要求 `192.168.4.2`，
实际 DHCP 分配 `10.0.2.15`。原判据 FAIL 保留，归因为夹具判据错误。
校正轮使用同会话 DHCP ACK 验证 UART0 租约和 router `10.0.2.2`。来宾
收到 ICMP seq 1，随后 BLE 连接并读到 ATT 值 `00`，在链路保持时继续收到
ICMP seq 2、3、4，再由中心断开。无 BLE、无 Wi-Fi 两路负控亦通过。
独立 CLI 记录共存定时器、优先级及中断访问。共享时隙、物理 RF 和浏览器
WASM 为 NOT RUN。
[镜像、ELF、会话、负控和寄存器证据](evidence/2026-12-11-c6-wifi-ble-coex/README.md)。

## 2026-12-11 Tab5 USB Host MSC 会话拔插

**Virtual-device validation.** 隔离 Device Service 通过
`usb_msc_image_artifact_id` 为 Tab5 绑定只读镜像。来宾记录
`MSC_ENUMERATED` 和 `MSC_READ_SECTOR_4_OK`。DWC2 记录
`ep=2 out 31/31` 和 `ep=1 in 512/512`。来宾读回的 512 字节与镜像第 4
扇区逐字节相等。发送 `usb-msc detach` 后来宾记录 `MSC_REMOVED`。
停机前取证，`purge=0` 后会话结束且已释放租约和 Flash。
[固件、镜像、运行时及证据 ZIP 的 SHA-256](evidence/2026-12-11-tab5-usb-msc/summary.json)。
独立评审在合并提交 `a9ba0e38` 的原生运行时上重跑同一探针与原版 Maker Fighter，
复现上述标记；另测只读镜像上的 `WRITE(10)` 只被 USB STALL 拒绝，未返回 SCSI
写保护 sense（`review_rerun.write_attempt`）。实体 USB、浏览器来宾与 USB device
模式为 `NOT RUN`。

## 2026-12-11 Tab5 动态 I2C

Virtual-device validation。独立 Device Service 以平台 `70b8f574`、esp32sim
`67156ebf`（P4 二进制 `d83eef09…`）及 `m5stack-tab5-auto` 运行三份
Arduino 夹具。上电基线、注入、应用串口与 HP I²C1 均绑定同一会话。

- `power-1` 加串口观测（`990c96f8…`）。设 7800 mV / 420 mA，来宾读
  `7799 mV / 419 mA`，INA226 总线寄存器读到 `1860` / `e51f`。
  PI4IOE `0x43`/`0x44` 输出寄存器写回 `7c`/`8b`，宿主状态吻合。
  热切换 `charging` 后，来宾读到 `CHG_STAT=0` 和 `1`。
- 原归档 `rtc-1`（`15b6a61f…`）从自行设置的 2021 年时间切换至
  `2026/10/22 01:02:03`，再走到 `01:02:04`。
- `imu-1` 加串口观测（`14cfade3…`），经 BMI270 读回
  加速度 `0.50,-0.25,0.75` g 与角速度 `125.00,-62.50,31.25` °/s。

第二轮以同一镜像与运行时复跑三例，串口及 I²C 字节断言均通过。先取证 ZIP 再保留历史停机，Flash 和租约释放。实体板卡、浏览器来宾、
传感器精度、电气、IP2326 模拟调节、RTC 唤醒及外设 IRQ 为 `NOT RUN`。
[复现及完整身份](evidence/2026-12-11-tab5-native-board-state/README.md)。

## 2026-12-11 Tab5 原生音频、SDMMC 与默认路由

Virtual-device validation。9 个独立 Device Service 来宾会话省略 `runtime`，
全部使用 esp32sim `f3e90f02…`（P4 二进制 `99ff798c…`）。
`speaker-1-corrected` `2db431bf…` 的 I2S0 左槽按顺序输出五音，
`mic-1` `89d1f4fd…` 的四槽 48 kHz 输入经录制与触摸回放后中位数
为 730 Hz。UserDemo V0.4 `62a86dd0…` 经 I2S1 捕获启动和 Music Test 的
48 kHz 双声道 PCM，PLAY 前 RMS 为 0，之后峰值窗为 4440 / 4963。
SPI 写入的 `WriteTest.txt` 经 SDMMC 槽位 0 精确读回，
探针 `7ce69887…` 记录 5 个 `CMD17`、2,768 B 读取。ESP-IDF 夹具
`eda85a58…` 还通过两个 FAT 文件的写入、卸载和卡镜像复用。
五个旧选项在分配前得到 409，停机后租约归零。实体硬件与浏览器来宾 NOT RUN。
fork #63 合并 #61 后 rebase。评审在合并提交 `10f35f29`（P4 二进制
`96760f6d…`，树与 rebase 头 `d77fc5fb` 相同）的独立服务上复跑 speaker、
mic、SDMMC、409 和默认 UIFlow2 云端会话，结果一致；平台锁已重绑到该合并提交。
[同固件 SHA、PCM、串口、控制器和 ZIP 证据](evidence/2026-12-11-tab5-audio-sd/README.md)。


## 2026-12-10 CoreS3 原厂启动菜单与 USB REPL

Virtual-device validation。官方 UIFlow2 v2.5.5 原 BIN `60441fe0…` 在原生
Device Service 两次冷启动均从 `DEVELOP` 经 FT5x06 进入 `APP. RUN`，选择
`RUN (ONCE)` 后收到 USB OTG CDC 的 `>>>`。同一会话的原固件输出
`CORE_S3_MENU_REPL 42`，保留 320 × 240 菜单画面、QOM、CDC 串口及停机前 ZIP。
旧 Device Service 菜单出帧但未能取得 REPL，定向 CLI 证明原运行时的 USB OTG
端点已可工作。该验收关闭 API-01 的原厂启动菜单子项。[精确前后身份与复现](evidence/2026-12-10-cores3-stock-repl/README.md)。

## 2026-12-10 ESP32-C6 Wi-Fi 与断电复位

Virtual-device validation。基线 `7d29ed94…` 上，NanoC6 官方 UIFlow2 v2.5.5
冷启得到 DHCP ACK，`machine.reset()` 后继续发出 probe request，但缺少新的关联
和 DHCP。候选 `0d4c09a9…` 在首个 `SW_CPU` 启动完成新的 auth、association 和
DHCP DISCOVER/OFFER、REQUEST/ACK。来宾两次报告 `isconnected() == True`，
`cloud_egress` 两次为 `granted`，匿名 CONNECT 两次收到真实 broker 的
`20020005`，带鉴权的云应用会话为 NOT RUN。Nesso N1 的官方 v2.5.5 默认网络
冷启也通过相同的关联、DHCP 和匿名 MQTT 探测。

Nesso N1 用既有 API-01 固件完成 14 次热复位，基线在主机 `RST_POWERON` 后
报告 `count=14 raw=1`。候选在同一固件上保持 14 次热复位，主机断电后首条
为 `WARM_BOOT count=0 raw=1 idf=1 store=00000000`。CoreS3 对照同样通过
14 次热复位与断电首启。Rust 回归验证带非零值的 HP/LP SRAM、STORE7 和 LP
计时器，以及 SRAM 解码缓存失效。所有会话先导出并核验证据 ZIP，再用
`purge=0` 停止。真机为 NOT RUN。
[运行时、ROM、镜像哈希、协议计数及 ZIP 摘要](evidence/2026-12-10-c6-reset-domains/summary.json)。

## 2026-12-10 StickS3 原版 Probe Sniffing 复验

**virtual-device validation。** 在独立 esp32sim Device Service 上按原版菜单进入 Probe Sniffing。合成 Probe Request 经 S3 RX DMA 递送后，原版 Evil-StickS3 v1.5.1-beta 的 USB Serial/JTAG 报告 `Found: m5-fixture-07`，同会话画面显示该 SSID。无注入对照的 RX 计数为零，结果列表保持空白。

基线 API 拒绝旧 monitor 夹具。首版原生夹具递送到 DMA 后应用没有回报，单独补长度字段仍失败，单独设置 word 0 bit 31 恢复嗅探回调。AirMouseS3 v1.0 原生启动可见，StickS3 的 BLE 准入仍阻断配对与报告。保留两条路径的独立固件、Flash、运行时、帧和清场记录。[同路径复现及各轮证据](evidence/2026-12-10-sticks3-monitor/summary.json)。

独立复审把 word 0 bit 31 改为按驱动语义建模：libpp `wDev_ProcessRxSucData` 仅在 `hal_sniffer_enable`（WDEV+0xe4 bit 15）开启且 bit 31 置位时进入 `wDev_SnifferRxData`，因此 S3 bus 在混杂接收期间为每帧加该位，关闭时保持清零。复审在合并运行时 `cf572f7f…`（二进制 `f0a6a48b…`）上重跑 2 次正控与 2 次无注入对照，同一运行时的 CoreS3 官方 UIFlow2 默认云端会话和 StopWatch 保存重启同时通过。[复审记录](evidence/2026-12-10-sticks3-monitor/summary.json)。

## 2026-12-10 原生 UIFlow2 云端出站

Virtual-device validation。CoreS3 和 NanoC6 的 UIFlow2 v2.5.5 实时编程会话通过
白名单解析并连通 MQTT，收到真实 broker 的匿名拒绝回复。CoreS3 的 TCP 80
连接成立，NanoC6 拒绝该端口。两款都拒绝宿主及未列入的公网目的地址，CoreS3
显式关闭返回 `DISABLED`。
[端点、固件与运行时身份、串口和复现](evidence/2026-12-10-native-uiflow-cloud/README.md)。

复审修复复测覆盖官方镜像哈希准入、篡改镜像的 `unrecognized_image`、
慢速 HTTPS 解析器的来宾 NXDOMAIN，以及 CoreS3 组装的 MQTT 回复。
[复审修复及逐会话哈希](evidence/2026-12-10-native-uiflow-cloud/README.md#复审修复与复测)。

授权绑定会话实际安装的可执行区（启动区、分区表、OTA 选择数据、全部应用槽）。
CoreS3 与 NanoC6 向空闲应用槽写入后立即转为 `revoked`，运行时复位已放行的 TCP
流，复位后保持 `revoked`；只写 VFS 的会话跨复位保持 `granted`。NanoC6 复位后
来宾未能重新关联虚拟 AP，其复位后来宾探针未验证。
[执行区写入撤权与逐会话哈希](evidence/2026-12-10-native-uiflow-cloud/README.md#执行区写入撤权与复位复测)。

第三次独立复核补齐经典 ESP32 与 C3 的映射加载器（`load_bytes` 经缓存 MMU 写
Flash）通知，并用两片各自单元回归证明授权撤销、复位复测与写回字节后的租约
闩锁。运行时合并提交 `c0c305c5e49be0c9373cfb7cb7ca08bc4396a620`（二进制
SHA-256 `03c5752dc7a3162236b69f385e1b8873e58ee48674f80473223a8bcddb4becba`）
上，CoreS3、NanoC6 与 Core2 的官方 UIFlow2 v2.5.5 默认会话均为 `granted` 并
收到匿名 MQTT `20020005`；CoreS3/NanoC6 写空闲应用槽后 `revoked`、已放行流
被复位、复位后仍 `revoked`，只写 VFS 的会话跨复位保持 `granted`。Core2 的
来宾级写入在官方镜像内 `abort()`，撤权前运行时同样复现，记为既有镜像行为；
NanoC6 复位后不重新关联虚拟 AP 也在撤权前运行时复现，登记为 C6 模型缺口。
[逐会话哈希、对照与 NOT RUN](evidence/2026-12-10-native-uiflow-cloud/README.md#第三次复核映射加载器写入与默认板型复测)。
## 2026-12-10 StopWatch 原版冷启动配网迁移至 esp32sim

同一份原版 Demo Plus V0.6-OPT、空 NVS。平台 `f3f88f2e…` 在来宾启动前
拒绝 10/10 次 `runtime=esp32sim` 门户请求，错误为 `invalid_network`。
平台接入已有双角色 Wi-Fi 中继后，使用同一 esp32sim 提交 `6647ee1b…`、
二进制 `03f4fa64…`、S3 ROM `c0ce0f33…`，冷启动串行 10/10 PASS。
启动时 1 分钟负载为 3.81–4.78。六个实际按键和触摸输入完成原应用导航，
每轮四个 HTTP 阶段、2 次 DORA 与 4 条双向 TCP 流均可见。
串口记录 `Config exit requested from web`、`Starting station` 和 `Got IP`，
画面显示 Connected，来宾应答 STA ARP。每轮先导出 ZIP，再以 `purge=0`
停机会话并确认释放 fixture。相对 `/exit` 完成的观测中位数为 DHCP 3.04 秒、
ARP 4.56 秒，轮询精度 0.5 秒。固件、协议断言和等待上限沿用原 case。
保存重启复验取得第三次 DORA，并以新抓包区间验证重新取址与 ARP。
同运行时的 UIFlow2 v2.5.5 默认模式取得非空彩色帧和 DORA。StopWatch 的
预配网 `review-sta`、Arduino Display 和 Quickstart Bargraph 三条对照均通过。

历史 `67e78237…` 是退役的 QEMU 组合二进制。两次 trace-off PARTIAL 与
trace-on 对照保留在[历史台账](#2026-11-23-原版-s3-watch-同来宾-wpa2-与只读-http)。
本轮在现行后端复验了原应用的同一配网流程，历史 QEMU 时序差异仍未归因。
[逐轮证据](evidence/2026-12-10-stopwatch-provisioning/summary.json)

## 2026-12-10 StopWatch 原版保存重启修复

Virtual-device validation。平台本分支，esp32sim `5e5eb596d1506bff3b87c4d524b8af9c0340c080`
（[fork PR #56](https://github.com/m5agent/esp32sim/pull/56)，按服务补丁构建的二进制
`abc718de1eeb6c4782b56e19d85687f6b9c3ba011ac7c100d37c3d96484c8177`），原版固件
`606aac7831cb4ca2bd45fdac40f0755fc918d1c7772caeaafa7965ef72c64bac`。
根因：请求 `RST_POWERON` 的主机复位只锁存原因码，却保留内部 SRAM 与整个 RTC 域，
来宾 Wi-Fi 驱动因此面对与断电视图不一致的保留状态；同一次复位后，中继的接入点
还保留上一会话的 station 关联与队列。保存重启后首启的 STA 连接走 PHY 寄存器写路径，
寄存器窗口溢出把栈写到 `0x3fcc62a0`，距 2816 字节 `sys_evt` 栈底仅 24 字节，下一次调用
越过 canary。修复后同一镜像冷启动 5/5、保存重启 5/5（服务 reset 1 次、
`reset_count=1`、`reset_reason=1`、复位后首启内取址，无 panic/栈溢出/额外
`RTC_SW_CPU_RST`）、StopWatch 与 CoreS3 默认 UIFlow2 各 1/1；起跑负载 3.49–5.71。
钉住的 fork head `92fc06f5…` 构建 `93d24852…` 复跑：保存重启 5/5、两款默认
UIFlow2 1/1，冷启动 4/5；一轮冷启动在门户退出后的 STA 连接仍触发同一 `sys_evt`
栈溢出并进入 `RTC_SW_CPU_RST` 重试循环，该失败保留。完整串口与堆栈观察见
[修复证据](evidence/2026-12-10-stopwatch-save-reset/README.md)，先前失败保留在下一节。

独立复审在同一平台、同一镜像和同一受控服务上串行对比冷启动：base `8c0f0431…`
15/15（起跑负载 3.50–4.87），head `92fc06f5…` 15/15（3.40–4.49），每轮
16.6–17.7 s，各只有一次 `POWERON`、无栈溢出；加上实现者 4/5 中的一次失败，
head 合计 18/19。冷启动不经过主机 `RST_POWERON`，本次复位域/中继修改不在该
路径上。CoreS3 的 API-01 七种触发各两次全矩阵 PASS；同固件主机复位后
`WARM_BOOT count=0 raw=1 store=0`，RTC_NOINIT 被清除。Nesso N1（C6）同一探针
得到 `count=14 raw=1`，即主机复位仍保留 RTC 域/NOINIT，登记为 RUNTIME-13
既有跨芯片缺口，不由本 PR 引入。

合并 fork 提交 `7d29ed945cec3066def4c1d7b05c6375e34c40d4`（tag
`m5-milestone-stopwatch-reset-20261210`，构建 `ae0f1c3d…`，平台已变基到 #449）
后同一原版镜像冷启动 5/5、保存重启 5/5。`#449` 已把裸默认网络改为 scoped cloud
egress；#447 的 restricted station 路径改为显式
`network={"profile":"esp32sim-sta","mode":"restricted"}`，StopWatch 与 CoreS3
各 1/1（1 次 DORA、非空彩色帧）。该镜像不在串口打印 IP，以 PCAP DORA 与画面为准。

## 2026-12-10 StopWatch 原版保存重启失败

Virtual-device validation。平台 `b5defab8855b05b85b0c121f5d4ee716e27d05ce`，
esp32sim `8c0f0431ec81017cfc0cfaf62835856c13fbe2e9`，二进制
`315a2ce5b25f31b577213d353c27edf6bfeb649cc8908bb3e01f6c9d7dc398ae`，
原版固件 SHA-256 `606aac7831cb4ca2bd45fdac40f0755fc918d1c7772caeaafa7965ef72c64bac`。
独立复审的两轮保存重启均为 FAIL。一次服务 reset 触发 `POWERON`，首轮
扫描找到 AP 后发生 `sys_evt` 栈溢出，随后来宾以 `RTC_SW_CPU_RST` 自启并
完成第三次 DORA 和 ARP。原验证在 `6647ee1b…` 上记录一次明确无崩溃的
保存重启完整串口，两个结果保留各自身份。
[独立复审](https://github.com/m5agent/agent-work-logs/blob/dc9ec9c00007e01a9737039a6980378c6db708f3/records/m5stack-esp-emulator/2026-12-10-stopwatch-provisioning/followups/2026-12-10-independent-review/report.md)
· [复现与严格串口门禁](../tests/network/stopwatch_provisioning/README.md)

## 2026-12-10 原生 Device Service 默认 Wi-Fi

Virtual-device validation。固定 esp32sim `6647ee1b0f923af638447b461299b08086451a7a`，
对比主服务 GET 目录和隔离服务的本地固件上传、组合、实时编程及 Preview。
在同一会话获取实际串口读回或 DHCP Discover/Offer/Request/ACK 的 Ethernet
PCAP，使用仅来宾可访问的 DNS 验证默认策略。关闭负控返回 `DISABLED`。
[逐设备主服务盘点、固件/运行时 SHA、正负控与复验步骤](evidence/2026-12-10-default-wifi/README.md)。

## 2026-12-10 NanoC6 BLE 链路加密与 ATT

Virtual-device validation。NanoC6 原 ESP-IDF v5.5.5 控制器经 ROM 启动，
运行时提交 `922b50e0df2d149fd010e7c66aa5c53f8a50d205`，Device Service
二进制 SHA-256 `39ea1000bb6ca620445b52ed94303a7fdb9e8958b73b55d6407563a6b5ce19a3`。
三条会话使用同一合并镜像
`f862f4a370b9a71d9e329ca64efc568aef9ea075908a0e9137cae44d259cdeb5`。

- 匹配 LTK 为 `PASS`。来宾输出 `server: test bond matched` 和
  `server: encryption status=0`。外设发明文 `LL_START_ENC_REQ`，双方以
  各自的计数器 0 交换加密的 `LL_START_ENC_RSP`。计数器 3 的加密 ATT 请求
  和响应均通过 MIC 校验，特征值为 `Hello World says Neil`。正常断开后重新广播。
- 错 LTK 负控为 `PASS`。同样命中来宾的 bond，但首个中心响应未通过来宾的
  CCM DMA MIC 校验。来宾以 `0x3D`（串口 `reason=573`）断开并重新广播。
  未出现加密成功标记或 ATT 值。
- 明文回归为 `PASS`。扫描、连接、ATT 读取与断开都通过。三个会话均先取得
  ZIP 再以 `purge=0` 停止，释放可写 Flash。

基线 `6647ee1b` 与镜像 `ceb47b49…` 仍复现 `LL_REJECT_IND 0x06`。
OpenSSL 独立校验了正例的四个加密空口 PDU 和负例的 MIC 拒绝。
物理 RF、真机、浏览器 WASM 和其他加密方式为 `NOT RUN`。
[证据](evidence/2026-12-10-c6-ble-encryption/summary.json) ·
[设备本地复现](../tests/firmware/nanoc6_ble_link/README.md)

## 2026-12-10 NanoC6 连接、GATT 读取与断开

Virtual-device validation。esp32sim `6cad989255cfd1eb461eb092c54541dadb297533`
（分支 `t3/c6-ble-connect`，base `dbd246c3`）在 NanoC6 上以 ROM 启动运行 ESP-IDF
v5.5.5 原控制器与 NimBLE GATT 服务器（合并镜像 `ceb47b49…`，`ble controller
commit:[4adb29e,7f63735]`）。Device Service 会话以 `{"ble":{"active_scan":true}}`
和 `connect`/`read-uuid`/`disconnect` 输入运行：主动扫描在 37/38/39 各 2 次交换
（T_IFS 150 µs）后，虚拟中心收到 1 个 CONNECT_IND，数据信道按 CSA #1
（`36→4→9→…`）跳频；来宾回 `LL_FEATURE_RSP`（opcode 9）与 `LL_VERSION_IND`
（opcode 12），并以 Find-By-Type-Value（0x07）、Read-By-Type（0x09）和 Read
（0x0b）应答，特征值 `48656c6c6f20576f726c642073617973204e65696c`
（"Hello World says Neil"）。`LL_TERMINATE_IND` 后来宾打印
`server: disconnected reason=531` 并重新广播。会话 ZIP `990af3d9…`，串口
`251012eb…`。同一交换在原生 CLI 上两次运行一致（各 70 行数据信道观测）。

加密为 `FAIL`/`NOT RUN`：来宾对 `LL_ENC_REQ` 回 `LL_REJECT_IND` reason
`0x06`（PIN or Key Missing），即使固件已预置固定 LTK 的 bond，也未出现
`LL_START_ENC_REQ/RSP` 或加密 ATT 读取；CCM 仍只到单元级。

非 BLE 对照：同一 C6 `hello_world`（IDF v5.5.5 构建）在 BLE 关闭下 7 组交替运行，
基线 `dbd246c3` 与分支 `6cad9892` 中位 user 0.74 s / 0.73 s、均值均 0.734 s，
指令数同为 1,600,000,000 周期、0 异常、1,010 次中断。

独立复审在合并提交 `6647ee1b`（`m5/main` `0e7f9e09` + 本 PR）上重跑同一会话：
同一合并镜像 `ceb47b49…`、同一 `{"ble":{"active_scan":true}}` 选项下连接、ATT 读取
（`Hello World says Neil`）、`reason=531` 断开和重新广播全部复现；默认（BLE 关闭）
会话串口与 `0e7f9e09` 逐字节相同（7173 字节，`30f1b61b…`），扫描观测 18 行不变。
本轮复审另修正两处小问题：ATT error（opcode 0x01）不再被重传守卫静默丢弃；
`LL_REJECT_EXT_IND` 更正为 `LL_REJECT_IND`（0x0d）。加密仍未通过。

物理 RF、WASM 和真机为 `NOT RUN`。[证据](evidence/2026-12-10-c6-ble-connection/summary.json) ·
[设备本地复现](../tests/firmware/nanoc6_ble_link/README.md)

## 2026-12-09 esp32sim MWDT APP reset delivery

Virtual-device validation. Runtime `8fb846c93105a47a3ab8e0ae12ec9fc96de0e40f` replayed 14 warm reboots
each on CoreS3 and Core2. With identical Core2 MWDT1 probe firmware the old
runtime latched APP cause `0x0b` with zero APP boot entries. The fixed runtime
executed the APP ROM boot address once on core 1 while PRO kept running.
Seven paired runs against fork main measured C6 hello +1.43%, S3
hello +4.37% and S3 Pocket Tank +0.39%, with serial
and instruction counts unchanged. The independent third review replayed the
probe and the CoreS3 matrix on its own service, then measured against fork main
`dbd246c3`: C6 hello 3 s `-3.18%`, C6 hello 30 s `-1.97%`, S3 hello 3 s
`+3.30%` (start-up; the 30 s figure includes two warm reboots) and S3 Pocket
Tank `+0.82%`. `esp32sim` merged as
`0e7f9e09789a585ebabf776c5a7d7d5dfc4b67e2`, the pin in this branch.
[Executable identities and receipts](evidence/2026-12-09-wdt-warm-reboot/delivery-followup.json)

## 2026-12-09 esp32sim WDT warm reboot review follow-up

Virtual-device validation. Final runtime `e75673f2098d4486bbf798d907e68fed179bdb54` replayed
56 warm reboots through four native Device Service sessions. The independent
Core2 MWDT1 firmware and a fresh build showed APP reset reason `0x0b` with
the PRO application still running. Seven paired C6 hello runs measured
-4.93% at 3 s and -4.35% at 30 s relative to current fork main, with
identical serial and instruction counts. S3 Pocket Tank measured +1.05%
to the first inference marker. The short S3 hello comparison measured
+1.84%. [SHA-bound serial, binaries and timing samples](evidence/2026-12-09-wdt-warm-reboot/review-followup.json)

## 2026-12-09 esp32sim WDT warm reboot

Virtual-device validation through four independent Device Service sessions.
CoreS3, AtomS3, Core2 and Nesso N1 each reached 15 ROM and bootloader entries
and logged RTC_NOINIT counts 0–14. Each repeated `esp_restart()`, software
system reset, TG0 MWDT, TWDT panic, IWDT panic, RWDT digital-core reset and
RWDT RTC-domain reset twice. Raw ROM causes and ESP-IDF reset reasons agreed
with the fixture. STORE7 retained its value through CPU and digital-core
resets and cleared on the RTC-domain reset. Every session stayed `running`
through its last application marker, supplied an evidence ZIP and stopped
with `purge=0`. The same CoreS3 firmware failed at the first TG0 MWDT action
on the former runtime after four software resets.

The stock image booted the Develop launcher. Its direct UART0 and USB
Serial/JTAG Raw REPL attempts timed out. The stock-only TWDT case is NOT RUN.
A separate `uiflow-live` replay used the official UIFlow2 v2.5.5 application
with a Device Service VFS bootstrap. Byte comparison outside that VFS
partition confirmed identical application and bootloader bytes. It completed
two task watchdog panics and two subsequent ROM boots in the same session.

[Reproduction](../tests/firmware/warm_reboot/README.md) ·
[SHA-bound evidence](evidence/2026-12-09-wdt-warm-reboot/summary.json)
## 2026-12-09 NanoC6 主动扫描与虚拟中心

Virtual-device validation。esp32sim `06183bc02e76a30c60ad548914f8a9e8070b7cec`（PR
[esp32sim#52](https://github.com/m5agent/esp32sim/pull/52)）在 NanoC6 上以 ROM 启动运行
ESP-IDF v5.5.5 原控制器与 NimBLE GATT 服务器（合并镜像
`6c2acc26…`，`ble controller commit:[4adb29e,7f63735]`）。`--ble full --ble-observe
--ble-scan` 下，虚拟中心在 4 秒内于信道 37 / 38 / 39 各完成 38 次
ADV_SCAN_IND → SCAN_REQ → SCAN_RSP 交换；SCAN_REQ 在广播起点后 446 µs（296 µs
空口时长 + 150 µs T_IFS），SCAN_RSP 在请求结束后 150 µs，AdvA 跨交换不变，
SCAN_RSP 载荷 `1309424c4520536572766572204578616d706c65` 与固件逐字节相符。
来宾无断言、无软件复位。

Device Service 以 `{"ble":{"active_scan":true}}` 选项接入同一运行时（二进制
`3f939eaa…`），会话回显该选项，`/input` 接受 `connect` 与 `read-uuid`，
`qom` 的 `/machine/soc/ble` 返回空口观测环。主动扫描经服务同样通过。

连接为 `FAIL`：来宾接受 CONNECT_IND 后立即在 `r_ble_lll_conn_insert_txbuf_ahead`
触发 `Load access fault`（MEPC `0x40809f68`，MTVAL `0x4`，链路状态 `+96` 的 TX
描述符头为空），首个 LL 控制 PDU 未发出，数据信道 0 个 PDU，GATT 读取未完成。
链路层 CCM 仅单元级：两分组加解密与独立 OpenSSL AES-CCM 向量一致，错密钥时
MIC 校验失败且不发布明文；加密链路端到端为 `NOT RUN`。

作为对照，同一 C6 `hello_world` 在 BLE 关闭下 7 组交替运行：基线 `ded278d7`
中位 user 1.99 s，本分支 2.00 s（+0.5%，噪声内），每次 4,800,000,000 周期一致。

物理 RF、WASM 和真机为 `NOT RUN`。[证据](evidence/2026-12-09-c6-ble-link-layer/summary.json) ·
[设备本地复现](../tests/firmware/nanoc6_ble_link/README.md)

## 2026-12-09 NanoC6 原控制器 BLE 广播

Virtual-device validation。esp32sim `3809a2ab396f490802ec4d58b4bb7ba3ea4cb265` 以无应用 ELF 的 ROM 启动方式运行
NanoC6 设备本地 ESP-IDF v5.5.5 夹具。串口报告 `ble controller commit:[4adb29e,7f63735]`
和 `advertiser: STARTED`。2 秒来宾时间内，CPU 收到 57 次单源 BT MAC
中断。被动接收端在信道 37 / 38 / 39 收到 19 / 19 / 19 个有效 ADV_SCAN_IND，
AdvA 与来宾一致，AD 内容逐字节相符。通过了单次启动、无校准超时及时间戳递增检查。
原版 MeshCore Unit C6L 在同一模式通过广播复验，三个信道计数 27 / 27 / 27。广播验收仅覆盖 BLE，串口仍有旧版 SPIFFS 挂载和 IDLE task WDT 移除报错。

旧运行时 2 秒内未产生广播 PDU；此前试跑的重启留在证据中。主动扫描、连接、CCM、物理硬件、
WASM 和 Device Service 均为 `NOT RUN`。[固件、ROM、运行时及对端摘要](evidence/2026-12-09-c6-ble-advertising/summary.json) ·
[设备本地复现](../tests/firmware/esp32c6_ble_advertising/README.md)

独立复验重新构建 esp32sim 合并提交 `ded278d7e2a1801c2f231a8798319a4672e0386f`，并以该提交作为平台 runtime pin。两份固件在相同 C6 ROM 和 CLI TX 观察模式复现三信道计数、AdvA、AD 载荷和 BT MAC 中断。第二次复验的哈希和结果见上方证据的 `independent_merge_replay`。

## 2026-12-09 NanoC6 original Zigbee light

Virtual-device validation on the original M5Burner NanoC6 light v1.0. The
Cooja coordinator completed ZDO IEEE address reads before and after
management leave. The light's guest-programmed MAC extended-address words and
association source matched the IEEE response. The same image joined, handled
On/Off/On, left with rejoin enabled, rejoined and handled Off with GPIO20
WS2812 output. The Device Service `nanoc6-zigbee` pair captured both leases before
stopping and released mutable Flash. The disconnected direct control scanned
without joining. Wi-Fi/BLE coexistence, browser-WASM and physical RF are
`NOT RUN`. [Reproduction](../tests/firmware/nanoc6_zigbee/README.md)
· [SHA-bound evidence](evidence/2026-12-09-nanoc6-zigbee/summary.json)
· [Independent replay on the merged runtime pin](evidence/2026-12-09-nanoc6-zigbee/independent-summary.json)

## 2026-12-07 Core P4X native Port A

Virtual-device validation through Device Service returned HTTP 200 for
`GET /api/v1/units?device_id=corep4x` and admitted Joystick2 on PORT.A. The
Core P4X Arduino Wire probe used hardware I²C0 on SDA GPIO18 and SCL GPIO16.
With no Unit attached, address `0x63` returned NACK. With Joystick2 attached,
the same firmware read `x=1234`, `y=-2345` and `button=0` (pressed).
Both sessions produced evidence ZIPs before stopping with `purge=0`.
Browser Unit execution, physical hardware, other Units and Grove power
switching were `NOT RUN`. [Reproduction](../tests/firmware/corep4x/README.md#native-port-a-joystick2)
[SHA-bound evidence](evidence/2026-12-07-corep4x-port-a/summary.json)

## 2026-12-07 Tab5 user-mode startup and UART2 configuration

Virtual-device validation on `m5stack-tab5-auto` with esp32sim
`95c8d62f933795a1c8ba2a5ebbee21b69f3c750c`. The three exact images in
[#423](https://github.com/m5agent/m5stack-esp-emulator/issues/423) ran past
their first U-mode system call. Errant Moving Map rendered the map, Jinxed
Writer drew its editor, and Spurious Dictionary Reader showed its empty-media
instructions. Both harts reported a 128-byte PMP granule. MeshCore-P4 1.0.1
([#419](https://github.com/m5agent/m5stack-esp-emulator/issues/419)) logged past
GPS UART setup, rendered the radio connection menu, and continued updating
its framebuffer. None of the four sessions reset. The [replay summary](evidence/2026-12-07-tab5-privilege-uart/summary.json)
binds the exact original and normalized Flash hashes to the runtime, serial
markers, frame digests and evidence receipt. Physical hardware, dictionary
lookup, keyboard editing, GPS fixes and RF transport were `NOT RUN`.

### 2026-12-07 Merged-base Tab5 replay

Virtual-device validation on `m5stack-tab5-auto` with esp32sim
`bd653f85a273037e9a4c283a0437d8df8aefac4e` replayed the same four merged BINs.
Errant updated its map, Jinxed drew its editor, and Spurious displayed the
StarDict setup instructions after its first U-mode system call. MeshCore-P4
passed GPS UART setup and reached the radio connection menu with six distinct
nonblank frames and 1,517 panel scans. All four sessions had zero panics and
zero resets. Evidence was collected before stopping each session.

Three alternating HamRadio cold boots per revision reached the same language
frame in a median of 3.259 s on `938b9cea` and 3.254 s on the new runtime
(-0.15%). The [replay summary](evidence/2026-12-07-tab5-privilege-uart/summary.json)
retains every timing sample, the slower intermediate variant, and the original
acceptance under `previous_runs`.

### 2026-12-07 Tab5 replay after the PaperDIY merge

Virtual-device validation with esp32sim `334b8fcb98963e692a5d05c775e2b76b053ed0df` on
`m5stack-tab5-auto` repeated the original four Tab5 cold boots after merging
the PaperDIY runtime and host updates. Errant updated its map, Jinxed drew
its editor, and Spurious showed its StarDict setup instructions. MeshCore-P4
passed GPS UART setup and reached the radio menu with 6 distinct nonblank
frames and 1,517 panel scans. All four sessions had zero resets and panics.

Three alternating HamRadio cold boots per runtime reached the same language
frame in a median of 3.277 s on `6cb7d18f` and 3.253 s on the new head
(-0.73%). The [replay summary](evidence/2026-12-07-tab5-privilege-uart/summary.json)
retains the firmware and runtime hashes, observations and both earlier runs.

## 2026-12-07：PaperDIY / PaperS3 的 EPDiy RGB 出帧

Virtual-device validation。esp32sim `03364af61329031e887eb508b89b079eae317c6b` 运行同一原版
EDC Book 3.2.1（`4d0d1cb8…412d`），PaperDIY 显示「最近阅读 / 快速入门指南」，
PaperS3 显示「A EDC Book v3.2.1 / 继续阅读」。PaperS3 的 UIFlow2 2.5.5 i80
回归显示 CODE INFORMATION。三个会话均在导出证据后执行 `purge=0`。
[总线、前后帧和身份摘要](evidence/2026-12-07-paper-lcdcam-rgb/README.md)。

## 2026-12-07 Unit C6L BLE AES 单块 DMA

Virtual-device validation of issue #415 with the MeshCore v1.19.0 Unit C6L
Companion BLE image (`db509a04…`, composed 16 MiB `6570eb6f…`). esp32sim
`e400f34b` models the BLE controller's AES-128 ECB single-block DMA engine at
`0x600A9400`; the same image now reads the controller's `DONE` at `+0xC4` and
no longer takes the `osi_assert_wrapper bt.c:451` path. In Device Service
session `f642d27e01c342bb88628b3de652b93e` about 20 s of wall time produced
`panic_count=0`, `reset_count=0` and only the `POWERON` reset report. The
console passes SPIFFS, `disableCore0WDT()` and the PHY `pll_cal` messages with
no assertion. BLE initialization then stops at the still-unmodelled baseband
(`0x600A2000`)/PHY blocks and the `BT_MAC`/`BT_BB`/`BLE_TIMER`/`BLE_SEC`
interrupt sources, so no advertising, connection or GATT result is claimed.
Physical Unit C6L, RF and the QEMU backend for this image are `NOT RUN`. The
[summary](evidence/2026-12-07-unit-c6l-ble-aes/summary.json) binds the
firmware, runtime, ROM, service patch, session, serial and frame hashes;
the 64×48 frame was captured but blank.

合并 PIE 基线后，`a7fa0bf7451376a6d5866e45c941409ee03a77ac`（同时包含
`d4de7619` 与 `e400f34b`）用同一镜像重跑：session
`2405220506ef4d8bbc680b74479d0c36`，`panic_count=0`、`reset_count=0`，
串口与帧哈希和首次运行一致。首次 `e400f34b` 会话保留在 summary 的
`previous_runs`，没有改写已记录的 commit。剩余基带、PHY、中断源与链路层
CCM 缺口登记为
[RUNTIME-11](runtime-model-gap-register.md#runtime-11c6-ble-基带phy中断与链路层-ccm415)。

## 2026-12-07：ESP32-S3 cache occupy 与 LX7 索引向量访问

Virtual-device validation。esp32sim `d4de76199b811c45c5f222b19810d62bb7ea5ba8`
（binary `f1676946…2d5f`，ROM `c0ce0f33…4cfd`）在独立 Device Service（端口 20871，
自有状态目录与 token）运行两台设备的原版固件；物理设备 `NOT RUN`。

- [#365](https://github.com/m5agent/m5stack-esp-emulator/issues/365)：Cardputer /
  FeiyuOS v0.7.7（源 BIN `4a3cc46a…07d7`，补 `0xFF` 到 8 MiB 后
  `8e6317bc…c8a`，任务 `job-1b87ad8974fb`）。会话
  `c8f202dee8484e8aaaf195a59544a24a`，观察 20 s：串口无
  `StoreProhibited`、无 `Rebooting`，出现应用 `{"event":"boot","heap":282832,…}`
  与后续 Wi-Fi 扫描事件；240×135 帧为非黑 UI（设置 · WiFi / 首次配置）。
  `Cache_Occupy_Addr` 的 16 KiB SRAM 背书由 esp32sim `88d850a4` 引入，已包含在
  本次 pin 中；旧审查运行时 `55fb180e` 没有它。
- [#426](https://github.com/m5agent/m5stack-esp-emulator/issues/426)：PaperDIY /
  EDC Book 3.2.1（`4d0d1cb8…412d`，任务 `job-53b23ff28679`）。会话
  `d0e7fc7026c7430b9367d0db59eca0d7`，观察 40 s：越过原 0.165 s 的
  `ee.ldxq.32`，串口无 `Unimplemented`、`panic_count=0`、`reboot_requests=0`，
  app 完成加载。本 pin 实现 `ee.ldxq.32` 与 `ee.stxq.32`（另见
  [运行时模型缺口](runtime-model-gap-register.md)）。首帧仍为白色：guest 以
  LCD_CAM RGB 模式输出 241×544 帧，PaperDIY/PaperS3 板级模型没有把它交给
  ET047TC1，显示为该固件的下一个模型缺口，未计入 #426 的关闭条件，另见 [#432](https://github.com/m5agent/m5stack-esp-emulator/issues/432)。
  [身份、会话与串口/帧哈希](evidence/2026-12-07-s3-cache-occupy-pie/README.md)。

## 2026-12-07 Core P4X exterior

- 虚拟设备外观验证（浏览器）。本地静态导出使用 Chromium 检查 C157 WebGL
  模型及关闭 WebGL 后的 DOM 外壳。模型使用官方 CAD，机身标称
  54 × 54 × 23.5 mm，居中 LCD 可视面积 43.2 × 43.2 mm。DOM
  机身与屏幕分别为 430 × 430 与 346 × 346 CSS px，电源键位于左侧。
- 同次导出检查 CoreS3、Tab5、Core2 和 AtomS3 的 WebGL 外壳。
  Core P4X 缺少参考照片资产，页面禁用照片切换按钮。
- 工作台运行时保留模型与平面触屏。Core P4X Touch 固件运行后，WebGL LCD
  显示与平面触屏相同序号的 480 × 480 客体帧。
- 电源键输出沿用模型控制事件。Core P4X 浏览器板型未实现客体电源键；
  本条记录覆盖外观，实物表面、内部结构和电源状态机未验证。
- 模型来源为 `m5stack-models` 的
  `ecd0481f876fcb26ea8bed25ef20a3f356962614`，由 vendor manifest 记录。

### 评审修订

- 模型固定到 `d1abae48bf3e9507f04376b2fc4c58cdb488c9cd`。官方 STL 的
  10,806 个装配三角面对应前边框、中框和后周框。底部开口内可见重建的
  PCB、M5-Bus、四个安装嵌件和端口外壳。后周框到达 Z = −11.75 mm。
- 静态工作台的照片按钮可见且禁用。3D 电源键保留固定外形，DOM 电源键禁用，
  两处显示“电源键暂未模拟”。DOM 玻璃实测 400 × 400 CSS px、圆角 24 px，
  有效屏幕实测 346 × 346 CSS px、圆角 2 px。
- Virtual-device validation。Chromium 158.0.8127.108 使用本地静态导出
  `c4517e0a718897462e04d7d3036567e56b0a960b0dbd62213920e30bc31a606b`、
  esp32sim WASM `8db166c9c3a9ac7baf7ee215c0246914bd99781e2fd5b8f7801ae513f9630644`
  和 Core P4X Touch 固件 `ed2f533f17c3e44d41d23457c1b55c8479ea77a8c4f75de3f185f21da9e26332`。
  Apple M4 Metal 的 3D 屏幕和禁用 WebGL 的 DOM 屏幕向 CST3530 分别发送
  `(238,239)` 和 `(240,240)` 的按下及释放，串口返回相同点击坐标。
  外壳和平面屏幕显示同序号的 480 × 480 客体帧，分别为 40 和 48。
  点击电源键没有 Worker 输入或错误提示。两次 Stop 后 Worker 和 iframe 均为 0。
  同次导出检查 C157 六视图以及 CoreS3、Tab5、Core2、AtomS3 外观。
  物理硬件和原生 Device Service 本轮 `NOT RUN`。

## 2026-12-06 Native Port A address reuse

Virtual-device validation of stock UIFlow2 v2.5.5 on Core2, StickC Plus2 and
AtomS3 with a DoF9 Unit at 0x68 on Port A. The Unit read its fixture values
while `M5.Imu` read the on-board peer (MPU6886 at G21/G22 on the two classic
boards, MPU6886 at G38/G39 on AtomS3) in the same session. The paired
esp32sim change proves the board peers are gated by their own `pins()` net and
the host now reserves only addresses that share the Port A GPIO pair. Session
ids, firmware hashes, runtime identity and the per-board pin table are in the
[summary](evidence/2026-12-06-native-port-a-address-reuse/summary.json). The
reservation map keeps Basic v2.7, M5GO v2.6, Fire v2.6 and the NanoC6 ENV III
variant; the AtomS3R stock image boot-looped in this lane, so AtomS3 is the
S3 proof.

## 2026-12-06 Classic ESP32 I2C peer clock

Virtual-device validation on stock UIFlow2 v2.5.5 images. The atom-lite
`unit.ThermalUnit.get_frame()` probe hung past its 30 s program budget because
the classic ESP32 controller never gave clocked peers the emulated transfer
time; the S3 controller already did. After passing the transfer time to
`I2c::synchronize_peers()` (esp32sim `fd5876de`), the same probe returned in
2.38 s and a 150-case attached-Unit sweep replay fell from 319.19 s
(4 sessions, 14 timeouts) to 8.25 s (1 session, 0 timeouts). core2 and cores3
were unchanged (21.49 → 21.51 s, 7.82 → 7.62 s). Firmware, Unit sets, runtime
hashes and per-board numbers are in the [summary](evidence/2026-12-06-classic-i2c-peer-clock/summary.json).

## 2026-12-05 CoreS3 final Port A I²C Units

Virtual-device validation exercised the stock UIFlow2 v2.5.5 firmware through
the native CoreS3 I2C controller. Encoder Motor Driver, Encoder4 Motor Driver,
DigiClock and Mini BPS v1.1 passed stock driver probes. Original KMeter passed
the raw register probe after its stock temperature method raised an
AttributeError. The session evidence hashes, observations and cleanup are in
the [summary](evidence/2026-12-05-native-port-a-final/summary.json). See the
[register sources](evidence/2026-12-05-native-port-a-final/register-sources.md)
for the Mini BPS address discrepancy and protocol limits. The [DigiClock
glyph replay](evidence/2026-12-05-native-port-a-final/digi-clock-glyphs.json)
binds the complete character-table probe to the follow-up runtime pin.

## 2026-12-04 Port A review follow-up

A focused re-run after the review fixes used the stock UIFlow2 v2.5.5 image on
CoreS3 through eight owned Device Service sessions (`purge=0`). It covers the
sensor, control, Roller, ENV, GPIO, air/tag and NFC tag-present paths, the
accepted PaHub child at the hub's own 0x70 upstream address, and the ENV-I
negative-temperature driver value.

- [Follow-up summary and per-session readbacks](evidence/2026-12-04-native-port-a-followup/summary.json)
- [NFC tag-present detect](evidence/2026-12-04-native-port-a-ranging/native-port-a-nfc-tag.json)

ENV-I injected at −5.3 °C reads back as +5.3 °C through the stock driver: the
DHT12 wire bytes are `38 08 05 83` with the sign in bit 7 of byte 3, and the
driver inspects only the integer byte (uiflow_micropython issue #193). A PaHub
child at the hub's own upstream address (ENV-III's QMP6988 and a 0x70 hub) is
rejected with 409 rather than modeled: the TCA9548A connects the upstream bus
to the selected channel, so both devices answer the same address. The error
names the conflict and asks for a different hub DIP address.

## 2026-12-04 CoreS3 native Roller and Port A controls

Stock UIFlow2 v2.5.5 ran four Roller variants on separate PaHub channels and
seven additional Unit models in a second native Device Service session.
Both sessions stopped with `purge=0` after evidence export. The summaries
bind each run to its base firmware, padded Flash, ROM and runtime hashes.

- [BPS and ENV I through IV](evidence/2026-12-04-native-port-a-environment/native-port-a-environment.json)
- [RFID, DAC2, TVOC, Ultrasonic-I2C, Gesture, ADC v1.1 and ADC](evidence/2026-12-04-native-port-a-environment/native-port-a-mixed.json)
- [Glass, Glass2, LCD, Mini OLED and OLED](evidence/2026-12-04-native-port-a-displays/native-port-a-displays.json)
- [Color, DAC, DCSSR, DLight, EXTIO, EXTIO2 and 8Servos HAT](evidence/2026-12-04-native-port-a-displays/native-port-a-gpio.json)
- [ToF, Mini ToF 90 and ToF4M](evidence/2026-12-04-native-port-a-ranging/native-port-a-ranging.json)
- [CO2, CO2L, TMOS PIR, RFID2 and NFC](evidence/2026-12-04-native-port-a-ranging/native-port-a-air-tags.json)
- [Mini IMU, Mini IMU Pro, Heart, Thermal and ENV Pro](evidence/2026-12-04-native-port-a-instruments/native-port-a-motion.json)
- [CardKB, original CardKB, Encoder, Scroll, DDS, ACSSR and KMeter ISO v1.1](evidence/2026-12-04-native-port-a-instruments/native-port-a-instruments.json)
- [RTC, AMeter, VMeter, Accel, AIN4-20mA, MQ and QRCode](evidence/2026-12-04-native-port-a-sensors/native-port-a-sensors.json)
- [HBridge, HBridge v1.1, Weight-I2C, Scales and Mini Scales](evidence/2026-12-04-native-port-a-sensors/native-port-a-actuators.json)
- [Roller485, Roller485 Lite, RollerCAN and RollerCAN Lite](evidence/2026-12-04-native-port-a-controls/native-roller.json)
- [Step16, TimerPWR, PbHub, PbHub v1.1, 8Encoder, ExtEncoder and 8Servos](evidence/2026-12-04-native-port-a-controls/native-port-a-controls.json)

The first 8Servos probe expected a 1500 µs pulse from the high-level getter
and failed. The hardware protocol defines the register in microseconds.
The stock driver writes 1500 but divides the register value by ten on read.
The replay checked both the raw 1500 and driver readback 150. TimerPWR idle
buttons read high per the vendor protocol and stock driver's active-low
test. Its separate wake and sleep registers retain independent values.
PbHub v1 uses the resistor-selected address and PbHub v1.1 accepts a register
address change. [8Servos protocol](https://docs.m5stack.com/en/unit/Unit_8Servos) ·
[TimerPWR protocol](https://docs.m5stack.com/en/unit/Unit_TimerPWR) ·
[PbHub](https://docs.m5stack.com/en/unit/pbhub) ·
[PbHub v1.1](https://docs.m5stack.com/en/unit/pbhub_1.1)

Roller CAN/RS485 transports, physical motor behavior, TimerPWR power
switching, physical encoder motion and servo waveforms were outside these
virtual-device checks.

## 2026-12-04 Native Port A model expansion

Virtual-device validation used official UIFlow2 v2.5.5 through isolated Device
Service sessions. The bounded summaries bind each probe to its firmware hash,
native binary hash, board GPIO route, serial readback and session stop.

- [ByteButton, ByteSwitch and Basic v2.7/Dial spot checks](evidence/2026-12-04-native-byte-unit/summary.json)
- [Thermal2](evidence/2026-12-04-native-thermal2/summary.json) and [BMM350](evidence/2026-12-04-native-bmm350/summary.json)
- [PaHub channel isolation](evidence/2026-12-04-native-pahub/summary.json) and [Nesso N1/Tab5 spot checks](evidence/2026-12-04-native-pahub/cross-chip.json)
- [DoF6, DoF9 and DoF10](evidence/2026-12-04-native-dof/summary.json)
- [Servos8 V2 and INA226](evidence/2026-12-04-native-servo-ina/summary.json)
- [BLDC Driver and AC Measure](evidence/2026-12-04-native-drive-ac/summary.json)
- [8Angle and CardKB2](evidence/2026-12-04-native-input-unit/summary.json)

The 16 MiB Basic v2.7 image was rejected against the 4 MiB board profile.
The spot check passed with the 4 MiB image after selecting the explicit Unit
peers for the Port A session. The initial 15-second DoF probe expired before
the third device finished initialization. The 45-second probe passed all three.

## 2026-12-04 Native Port A Units

Virtual-device validation passed 6/6 cases through isolated esp32sim Device
Service sessions. UIFlow2 v2.5.5 returned Joystick2 axes and button state,
NCIR2 object/chip temperatures, and Relay4 mode/channel readback on both Core2
and CoreS3. The [summary](evidence/2026-12-04-native-port-a/summary.json) records
firmware and native runtime hashes, fixture inputs, serial readback, evidence ZIP hashes and terminal session states.
Physical hardware and kinds outside these three Units were outside this run.

## 2026-12-05 Native Port A model fixes and board admission

Virtual-device validation on an agent-owned native Device Service
(`127.0.0.1:19791`, private state/token, `--max-program-revisions 4096`) with
esp32sim PR https://github.com/m5agent/esp32sim/pull/40 and the official
UIFlow2 v2.5.5 images. Board admission, Core2 Roller and stimulus sessions ran
on `44a37532fcd4d594ae7ff8bb82b66bda58f69dee` / binary
`28db5a3aac29e6e0700d0b95beefcc0de2f19bc1c04860190a671e3624c96c33`. The first
Unit ID/Thermal2 review pass ran on `56f0dfb9f63daacdb7432eec761c5e9e0ae2cf9d`
/ `eaa36d8169eeb9ce5caf37d5454f1dba1763531994f637dac3e07993f5810e5d`; the
TempKey/lowest-highest pass ran on `0ea719140b20d215781d9bdd3b6b701fcbf11393`
/ `a8bca2bce2b8ca61635dba0408e3b8df3738bea06956ab0f02d802cf2a2e378f`. The
[summary](evidence/2026-12-05-native-port-a-boards/summary.json) records the
runtime and session per section; ancestor sessions are not rewritten.

- **Board admission.** Atom Lite (`G26/G32`), AtomS3 (`G2/G1`) and StickC
  (`G32/G33` custom Grove) each ran Step16, DDS and Joystick2 through the stock
  UIFlow2 drivers. Guest readback was `7 72 800068db (1234, 2345)` on all
  three; the guest reached the units through the emulated I2C controller.
- **Core2 Roller.** Roller485 and RollerCAN were previously blocked because
  their runtime profiles only listed CoreS3. After adding Core2 admission the
  stock drivers read firmware 3, product id 1/2 and motor speed -101/-103, then
  round-tripped mode 2, speed -146/-148 and position -111.
- **Unit ID crypto.** CoreS3 `IDUnit` now returns the FIPS SHA-256 of `abc`,
  64-byte GEN_KEY/SIGN vectors, VERIFY that returns 0x01 for a tampered
  signature, 32-byte ECDH, and AES-128-ECB round-trip. SIGN/VERIFY require a
  NONCE-loaded TempKey and clear it after use, so a fresh device cannot use the
  zero default. AES-GFM is reported as unmodelled. Keys and AES use
  deterministic non-secret fixture material; this is not a secure element,
  AES-GCM or ECDSA-conformance claim.
- **Stimulus.** CoreS3 creation inputs now reach the driver: encoder count
  -1234, motor speed -42, input current 1.25 A, 5.0 V; Encoder4 counts
  10/20/30/40; MQ ADC 209/3350 and 900 mV sensor; HBridge ADC 128/2048 and
  -0.5 A; Joystick2 position (1234, 2345) and remapped 1162 after a deadzone.
- **Thermal2.** The most-different temperature stays at 0x74; 0x76/0x77 are
  the most-different pixel X/Y position, 0x78..0x7B the lowest temperature plus
  X/Y and 0x7C..0x7F the highest temperature plus X/Y (positions 0..31 / 0..23),
  all encoded like 0x74.

Limits: virtual-device only. Motor/gas/mechanical physics, real RF/power,
physical optics and electrical behavior remain NOT RUN. The UIFlow2
`IDUnit.randint(0, 0)` / `randrange(0, 0)` divide-by-zero and
`Joystick2Unit.get_adc_value` signed `<hh` decode remain driver issues; see the
host PR notes rather than model changes.

## 2026-12-04 UIFlow2 v2.5.5 API sweep invocation coverage

Virtual-device validation on an agent-owned native Device Service (isolated
port/state/token, `--max-program-revisions 4096`) with esp32sim commit
`dd2ea7e1ef2f80c773fc679d3a6a94c28dd762f4`, binary SHA-256
`0226f10c99275b72f5ce248233847c737a10c2397232e4874a6c375513dde768`, and the
official v2.5.5 images for CoreS3 (`60441fe0…`), Core2 and Atom Lite. The
phase-5 baseline used esp32sim `4b3dc9c5e5a5`; per-board firmware digests are
unchanged.

- The sweep probes the image surface before planning with the same resolver
  the run uses (`lv`→`lvgl`, dotted submodule import). A name is dropped as
  `not in this image` only when that resolver raises `ImportError` or
  `AttributeError`; any other exception leaves the module or path unfiltered
  and records the error. `dir()`/`_attrs` are a fast path, not proof of
  absence. I2C/UART/Chain/pin fixtures come from
  `platform/units/host-ports.json`; remaining blocks are classified as
  `needs peripheral model`, `needs bus fixture` or `invalid pin fixture`.
- CoreS3 re-run on the post-review harness: filtered plan `8,863`; `7,729`
  measured; `5,983` invoked (`67.5%` of plan, `77.4%` of measured; the
  executed non-chain scope is `5,980 / 8,270 = 72.3%`). `935` callables were
  dropped as not present in that image. The `chain` module (`593` rows) and
  the last `485` `unit` cases were NOT RUN in this pass; they are counted as
  not invoked in the plan share.
- Core2 and Atom Lite were measured only before the review; their earlier
  figures (`2,343 / 5,552` and `2,493 / 4,889`) came from the pre-review probe
  and are not carried forward as current.
- 2,797 cases still stop on an attached peer; 37 driver groups have an
  implemented host Unit model. This sweep does not attach `units`: the
  esp32sim lane admits one Port A I2C Unit limited to Joystick2, NCIR2 and
  4Relay, and the validation service used a rollout matching esp32sim
  `dd2ea7e1`, where Unit attachments were not admitted. The other models still
  cannot answer on this bus.
- The run used 6 s batch deadlines. Timeouts count as invocation, not as
  functional PASS. `hardware`/`hat` keep unfiltered after an import abort. No
  SPI fixture is built because no board catalog in this tree declares the
  pins. Not physical-hardware evidence.

## 2026-12-04 UIFlow2 v2.5.5 Canvas.drawArc and Power timeouts

Virtual-device validation on an agent-owned native Device Service with
esp32sim commit `4b3dc9c5e5a5`, binary SHA-256
`8dfcee61f414cfdf72caea15ebbbc4d744e662d8da9cb577bdd40665384f37ae`, and the
official v2.5.5 images for Core2 (`262ec17a…`), StickC Plus2 (`0186e475…`),
AtomS3R (`7f21a506…`), CoreS3 (`60441fe0…`) and StickS3 (`b6e024fe…`).

- `M5.Canvas.drawArc(1, 1, 1, 1, 1, 1)` returned None in fresh sessions on
  Core2, StickC Plus2, AtomS3R and CoreS3. The phase-4 panic came from the
  sweep's case order: `Canvas.delete()` ran first and freed the shared sprite.
  `gfx_delete` (`mpy_m5gfx.cpp:1388`) sets the object's LGFX pointer to null.
  Any later Canvas method then loads through that null pointer, and the guest
  panics with `LoadProhibited` and `EXCVADDR 0x00000004`. `drawCircle` shows
  the same panic after `delete()`. The emulator executed the firmware
  faithfully. The sweep now gives `delete` a disposable canvas, and all 65
  Canvas cases pass on Core2, StickC Plus2 and AtomS3R.
- `M5.Power.setChargeCurrent` and `setExtOutput` returned in isolated sessions
  and in Power-only and Speaker-plus-Power batches on CoreS3, Core2 and
  StickS3, with both the phase-4 and the current sweep revisions. No PMIC
  transaction stalls. The phase-4 timeouts were batch-level guest loss on the
  pre-#395 runner. The current runner re-runs a stalled case alone.

Physical panel output, charge current and PMIC electrical behavior were not
asserted.

## 2026-12-03 UIFlow2 v2.5.5 StamPLC and Cardputer stimulus

Virtual-device validation on native Device Service with esp32sim
`b04c6ca82ac4c8b8c761d69673498929816cdac1`. StamPLC read back all 16
high and low transitions across eight AW9523 channels. Cardputer and
Cardputer ADV recorded a 1,000 Hz fixture through `M5.Mic.record` at
16 kHz, each with a peak absolute sample of 24,200. See the
[work record](https://github.com/m5agent/agent-work-logs/blob/7b62bda01a0662b95fa02de7d75b9d02c638cc03/records/m5stack-esp-emulator/2026-12-03-uiflow-stimulus/README.md)
for firmware hashes and guest readbacks.

## 2026-12-03 UIFlow2 v2.5.5 Atom peripheral probes

Virtual-device validation on the native Device Service. The qualified runtime
SHA-256 was `17ca41ee3181fa0a296ecb548eb0c6d7a3cf5a772fa02c94f5fb8466f04a7151`.
The probes used the official firmware with a guest-filesystem overlay.

- AtomS3's GPIO5 PWM read 1000 Hz and duty 0 immediately after the update,
  then duty 32768 after the timer advanced. The interface probe passed when
  it sampled after its existing dwell.
- AtomS3R's LP5562 acknowledged at I²C address 0x30 and returned the three
  PWM values written by the guest. The firmware returned zero from
  `M5.Led.getCount()`, which counts registered M5Unified LED instances.
- AtomS3R-CAM and M12 both exposed a GPIO41 press and release. Their firmware
  reported board ID 144 and left `M5.BtnA` idle throughout both edges.
- M12 captured a 320×240 baseline JPEG supplied via
  `camera_image_artifact_id`. The guest returned 1,828 bytes with SHA-256
  `287a35eff56635f6c4253a3110e06c59fc1c47df358c95b2d56d5ad7351b0db6`,
  equal to the host fixture. CAM and StackChan use GC0308 raw-output sensors.
- On candidate runtime SHA-256
  `1d595bf960cbbf3f1723928023373db60c532736c23874b39347f34d13ebe729`,
  AtomS3 decoded a guest NeoPixel write on GPIO35 into one RMT update
  with RGB `[51, 34, 17]`. The firmware still reported zero registered
  `M5.Led` instances.

Physical hardware behavior was not run. Unmodeled camera optics and JPEG
encoding are outside these fixture results.

## 2026-12-03 UIFlow2 live program follow-up

Native Device Service virtual-device validation returned a fresh serial nonce
and rendered text on M5GO v2.6, Tab5 v2.5.4 and v2.5.5, PaperMono and PaperColor. The
original PaperMono script completed with the longer observation window.
PaperColor returned from `M5.begin()` and displayed text after the ED2208
controller cleared busy. Tab5 v2.5.5 previously timed out on USB Serial/JTAG.
Both Tab5 versions passed with the guest UART0 REPL.

[Exact firmware and runtime hashes, session metadata and frames](https://github.com/m5agent/agent-work-logs/blob/44327e4832180f13ab6903e769aaeb5fae023b76/records/m5stack-esp-emulator/2026-12-03-live-uiflow2-core-paper/followups/tab5-uart0/README.md)

## 2026-12-03 UIFlow2 v2.5.5 stock firmware startup

Native Device Service virtual-device validation covered the 44 catalog models.
34 reached the stock startup screen or MicroPython prompt. Five candidate
images remain partial and five models lack an unambiguous official package
in the reviewed sources. This establishes the stock boot gate for the catalog
updates. Interface and physical validation remain separate.

The [stock inventory and evidence summary](https://github.com/m5agent/agent-work-logs/blob/4bdc4a841e5700ff5e985413b5d292798f8fb931/records/m5stack-esp-emulator/2026-12-03-uiflow2-255-stock-inventory/followups/2026-12-03-official-release-cross-check/README.md)
bind the tested images to the runtime, per-model outputs and cleanup.

## 2026-12-02 Virtual-device validation, browser-WASM

These runs used the documentation site's locally exported esp32sim workbench.
They span the compact workbench implementation (`9574fd7c93283eed5614eb8294137fe0240af375`)
and its viewport, network, and status-message follow-ups through `cfdb69d2`.
Browser runtime source `d9b9e92bfc924aa2ac10ea540f516a3893fa96c8`,
WASM SHA-256 `25f6ff561be80e494aa8c245fa38d28207708a99e75c89215577b4d3b0e7ce8e`,
firmware archive `9803a2ebb182082470cf9bc8485822e93bfd5a8e`,
Chrome 158.0.8127.37. These are the recorded execution identities for the local
export. The rebased source has a newer runtime pin and uses the host contract gate.

**Phase 1 PASS.** Eight original examples, with controls on their three localized
routes. CDP observed one DedicatedWorker during execution and zero after each
iframe closed. Reset created a new Worker and client navigation removed the
iframe and left zero Workers.

| Device / example | Firmware SHA-256 | Observation |
| --- | --- | --- |
| cores3 / display | `44c7912db911b32efb994e43bbb4ff7164265111e6c5efcfa8867bd86e2ff4c8` | Live LCD pixels changed. |
| cores3 / touch | `a3b1a46231ade128d44c0f1394febcadcb236d86d68ab67008fc19ab4be48c27` | Touch changed guest pixels. Stop released the Worker with the iframe mounted. |
| cores3 / button | `58ea9e954d59f110737b02c776bfd290fe03f0e3d6dd51fc6a07607fcc16eb98` | Guest LCD frame. |
| cores3 / imu | `c56bf2ca6e37edfb2e1c1e02002a5a07d9ff0a301b8fbf9264f1819053bfefba` | Guest LCD frame. |
| cores3 / quickstart-bargraph | `5812186674963e0ba558e0ee8f65941cce49a7ab1b05a23c2b12046a5c7a1e58` | Guest LCD frame. |
| cardputer-adv / display | `67bbe34e0e965f6d0491668d45b8007f153ba80be6ab3f8ec2e31e0223ee7972` | Guest LCD frame. |
| cardputer-adv / keyboard | `ff5b8b152ba201852ded8684ca517bdf63ea155961ff99e9ff19fad11f4fcf78` | Typing a, b and Enter changed guest pixels. |
| cardputer-adv / button | `00bd60f455a211d68b397e7008ff3c212acb420a0869e2deea5ee6d8ee601e2e` | F12 produced guest UART press and release markers. |

**Phase 2 PASS, 24/24 after the targeted retry.** One smoke example per enumerated
device. The oracle was a nonblank guest frame, guest RGB output, or a guest UART
button marker after browser input. The first NanoC6 LED smoke used the RGB oracle
for a separate GPIO LED and failed. The follow-up scrolled the iframe into view
and verified real Space press/release in guest UART. The Tab5 candidate required
an ESP-Hosted C6 sidecar and was excluded from the final manifest.

| Device / example | Firmware SHA-256 |
| --- | --- |
| atom-echos3r / button | `c0c666a30bf166401b149826820b590af94b44513c8dd750fa58bb2d6cf6411f` |
| atom-lite / rgb | `002863666c861410a2ca43fec61811cee45c55b73314005734d5ee56f5edb3f6` |
| atom-matrix / rgb | `3636b82c2a742466081ea786fb7fa192889b65e8c9e3cf8e38ae553c2e3bab96` |
| atom-matrix-v11 / rgb | `54b86776080603d07ba2b5d948f3f20864338abc0cebe8027a289acf5924c9d7` |
| atoms3 / display | `e1b0b1e5eedbb105088a07b46e2fadfa1a7df64d428cf7d5d3889380b306d3ee` |
| atoms3-lite / lite_led | `74be402f6120241c5975250ca618ccb1a8678269f508c1b224a3793c104ecd69` |
| atoms3r / display | `94973de851ba9ba1c5fe6a00fac73dd3541d9e66f6f47ee7bfad2f6ec696cc55` |
| atoms3u / rgb_led | `4598d11854762aa2d2239fe8be84de42ce986e97c43ee257bb29af8cc8e0ec3f` |
| basic-v27 / display | `6bd906a0804663ac96ad0d9a6afa3b60107abe4f27030c3e67c4a6ea6026a56e` |
| cardputer / display | `bace5348fc88939903b37b2327a7b0bf539d4788e720646a000503dad910e8a5` |
| core2 / display | `f75c7cb023042badaaeacd29c5e4a3ee725020f5c0d66ceabadce4015d98d6d4` |
| dial / display | `23901efd1b0a5254e9caedf801249785dd5845b853b6c96eed426b699604a29c` |
| nanoc6 / button | `ac568cc422f53259cba4d57bcd0e1633ae3e9dde3ec733c47f1ea211c0871fb9` |
| nesso-n1 / display | `1c32bb0880f5810b2d229fbdbf31356bd45cf6de3c0fb7263be5b4a7627a47cb` |
| papercolor / display | `e4a5b443d96bf5e347300a622c9cfc03a9610c63a4e629d31edbb83ca591650c` |
| paperdiy / display-1 | `28d0a82f1f9cfe95141463a96342abc3f931c5cf574dfa0b33e7a9ef46bb7627` |
| papermono / display-1 | `ae936e626d1fa6563e3a328263f300f148eba9b00a3b63634d6acd7db0f91dbf` |
| papers3 / imu | `ad53e1fd6f86f390476e22f0803860748540d4c76bcbf761f34f5969403c7998` |
| stackchan / display | `5e4b5ea08b398396f7d1accec14df2e4f5c711ee3f73476e247a51b870603215` |
| stamplc / button | `c45085189c9e8e70d6cdbe1fbbad73af50b1c9ff42dd2cd10a2a31f3079e2a9a` |
| stickc-plus-se / display | `96277973d6280e5e1fabf52badf0d4579eb1919c69e2d191270b19bcce3f888b` |
| stickc-plus2 / display | `675c04ecc3ec3cfce6b42841506f3f08f71cdade248d34096cb2a792f015d1e7` |
| sticks3 / display | `a01ac25a1df0cdda4f15c546e625fba53ac5f54beeefcd1738b19a0cca062c78` |
| stopwatch / display | `9fa714f4ef1833334510f684104730ec534273f9d3d2c3ea386eb9f2b0a09fca` |

**Iframe fit PASS.** At a 1440 px viewport, iframe document scroll/client
heights in CSS px were 388/388 (CoreS3), 295/295 (Cardputer-ADV),
and 493/493 (StickC Plus2). The initial CoreS3 viewport overflowed.
The fitted run kept the canvas within the viewport.

**Modeled Wi-Fi and SNTP PASS.** Nine firmware identities showed DHCP ACK,
DNS reply, and SNTP request/reply in the browser packet tap, plus RTC framebuffer
readback. Seven second-resolution readings were within 3.507 s of host time
(3.5 s rounded). PaperColor and PaperMono displayed minute-resolution values
and emitted serial sync markers. Their displayed offsets below reflect that
resolution and provide no second-level accuracy measurement.

| Device / example | Firmware SHA-256 | Displayed minus host time | Display resolution |
| --- | --- | ---: | ---: |
| cores3/rtc | `70e500981e57fef904e8c941865fffee9d2dcf0045fa4a9255acaa516f0d68c0` | -1.512 s | 1 s |
| dial/rtc | `99c2732bcb2d109f4dece63576b4cb13c95b272c3f364ea570959cf22e58bcb3` | -0.636 s | 1 s |
| core2/rtc | `79f24ead838b6195dee63b1acda88b8e5f56c61bd0c8af874e40818b667e81f0` | -1.715 s | 1 s |
| papers3/rtc | `558f632ef63e60efaac440ef8ac5c7fdffc46446a68002ed19c424428bf116a9` | -3.507 s | 1 s |
| papercolor/rtc-2 | `ac6f85e6861accd3d74936c567bcc4d215da674ed98dc13c4831fc1623b08e6c` | -39.799 s | 60 s |
| papermono/rtc-2 | `1022cf0ded2ac16addd2d9f8bfa37264068ddd34208b3a8cc150e9f0d3e5ae99` | -50.644 s | 60 s |
| stopwatch/rtc-2 | `ce53d33b70ae855099bb520e001515c88af651a7066dc1b2bdad55b64fd659ed` | -2.239 s | 1 s |
| stackchan/rtc | `049c07bd57ba654ca78dccae3f3310e20ffade2240b87bcb2580a50b539a1244` | -1.768 s | 1 s |
| stickc-plus2/rtc | `37ad3745c6437bd5426440ce1cbc0c17007f2536a186ac8b1421238828c21abc` | -1.898 s | 1 s |

The early CoreS3 serial-only oracle missed a sketch-level sync marker.
The packet and frame checks passed, including an untapped follow-up.
Core2 first hit an OCR line-wrap error, then passed on rerun. CoreS3 RTC
through the full-workbench link retained the fixture and verified a −1.932 s
offset, compared with −1.798 s in that follow-up's iframe.
An unlisted device/firmware combination and deliberately mismatched image
both blocked guest startup. RTC iframe closure left zero Workers.

**Four-minute performance.** With same-origin session replay active, CoreS3
Touch reached 765.6 MB renderer JS heap and 9.6 rAF/s at 60 s.
Disabling replay removed the sustained listener and heap growth. The iframe
also deduplicates status and resize messages.

| Case | rAF/s at 240 s | Renderer JS heap (MB) | Guest seconds per wall second |
| --- | ---: | ---: | ---: |
| CoreS3 Touch | 60.0 | 35.4 | 1.000 |
| CoreS3 RTC | 55.5 | 36.2 | 1.000 |
| Cardputer-ADV Keyboard | 60.0 | 37.1 | 1.000 |

**NOT RUN.** Physical hardware, a separate LAN client, hosted Pages deployment
of compact mode, and full device/example catalog coverage. No native guest
matrix or fresh browser guest matrix ran for the rebase. The recorded guest
results apply to the pinned local export above.

## 2026-12-01 PaperS3 FastEPD refresh

Virtual-device validation exercised the FastEPD panel path on fork PR #3
head `84f3c642bb48e98cee8711a27e156ce1969622de`, with the same tree as
the pinned merge commit `aafa4dfa7da9e36e9deacdbf2683b47d7d4588c9`. The replay executable SHA-256
was `764d8bac547cc6ef429beabf0596cb270267cc8e97d7c94528bbbf4f2d3703ee`.
PaperS3 passed 9/9 with 19 byte-identical baseline PNG pairs. PaperDIY
passed 6/6 with 16 byte-identical pairs. Rust tests passed 358 esp-soc
and 336 esp32s3, including all four independent review suites.

DeskFolio 2.1.0 (composed image SHA-256
`d9fb632c7af8dff19a5a5b52198f882a1d21b75cb91270c91b45c8750d0fac30`)
and 2.2.0 (merged image SHA-256
`cc626c86a537cbe7175e187d2a6f344f9b24ffbd81666c62dc70b55aadfb916b`)
showed the language picker. A tap at (270, 465) advanced each guest to
Wi-Fi setup. Both panel publication counters advanced from one to two.
Both isolated sessions were stopped with `purge=0`.

## 2026-12-01 esp32sim guest CPU progress

Virtual-device validation used the native Device Service pin
`30539bf1a48bb1406716517ec763de9928da6fc1` with the guest-progress overlay.
The esp32sim binary SHA-256 was
`e82b7546c8c030b65ae6540c29eed0557c8d63511cb573fd513857aaee6159df`.
The ESP32-S3 ROM SHA-256 was
`c0ce0f338d1de1bdc6efbef1591779a2a42c1ab7d759d3c6ae8ae63a7dd34cfd`.

| Device and executed display firmware SHA-256 | Retired instructions across three samples | Interval | Delta |
| --- | ---: | ---: | ---: |
| CoreS3 `44c7912db911b32efb994e43bbb4ff7164265111e6c5efcfa8867bd86e2ff4c8` | 98,435,131 → 146,735,585 → 195,036,091 | 2.210 s | +96,600,960 |
| Cardputer-ADV `b7ac8a5a71938f5432c59f0baa00836f766c92b6dbf7e417fed15c0bd9e227a9` | 79,836,975 → 142,629,967 → 195,762,554 | 2.120 s | +115,925,579 |

Both examples rendered changing multicolor frames. The reviewer progress
predicate passed on both sessions. An API reset reported count 0 → 1 and
reason null → 1 (POWERON), with per-core counts preserved. Cardputer-ADV's
normalized image is the archived 4 MiB image followed by 4 MiB of erased
Flash bytes. Each lease exported evidence before stop and reached stopped
history with `purge=0`. Application-initiated reset, QEMU and physical
hardware were outside this live check.

## 2026-12-01 CoreMatrix esp32sim 候选

官方 v2.5.4 的原始镜像通过 ESP32-C61 ROM 启动。隔离 Device Service 使用板型
`m5stack-corematrix`，逐项比对 36 像素启动画面、216 字节 USB REPL 输出、
12 像素绘制、九次 A/B/C 状态及 PM1 GPIO，并通过同一控制台复现教程的 38 像素 “Hi”。
先导出证据 ZIP，再释放租约和 Flash。

本地 Chromium 的 esp32sim 和 QEMU-WASM 回放使用同一固件、REPL 程序和输入。
36 像素启动画面、九个交互帧和教程 “Hi” 的 RGB565 哈希逐项匹配，点阵纹理比对覆盖全部
256 像素。Chromium 观察到 esp32sim 工作线程退出。独立探针识别 8 MiB Quad PSRAM 池，
并对其中申请的 7 MiB 逐字写读。原版 Arduino 程序在虚拟设备中触发 PM1 定时断电、三秒
定时重启及物理电源键对应的虚拟输入重启。原版 UIFlow2 另通过 BMI270 至 PM1 中断和唤醒。
真机测量与正式 HTTPS 验证未运行。

[Device Service 摘要](../tests/firmware/corematrix_backend_feasibility/native-stock-summary.json)

## 2026-12-01 Tab5 原生播放审查

原版 UserDemo `2d30fa8918bac1e8d09b59eb2fc72ea40500d097efa4812e241ac875ee86e781`
的两次原生播放区域及两次立体声审查均为 `SIM_VERIFIED`。原触摸保持
120 ms，分别等待 GT911 输入回执及实际刷新。两份先前的原生录音显示，
播放发生于采集的第三秒。审查通过精确画面、同会话 PCM、既有 RMS 门限与
停机封存共同判定。两次省略运行时的 Tab5 watcher 会话选择 esp32sim，
验证串口、画面、QOM、Flash、证据和正常停止。
[同固件成对验证](https://github.com/m5agent/agent-work-logs/blob/2d555d6115dc55b1172e0861b460f0a557a837d1/records/m5stack-esp-emulator/2026-12-01-native-tab5-review-playback/report.md)

## 2026-12-01 PaperColor 与 StackChan 默认运行时

原生 esp32sim `95b970d526e7335188c3ea237819f7c7e1bcb089` 的隔离
Device Service 上，PaperColor 复跑组合 Wi-Fi、HTTP、BLE 和按键后的
电子纸刷新。探针把 UART0 移到未使用的 Grove 引脚，并合并一次绘制的
画面操作。StackChan 原 guest 读回 BMI270 AUX 的 Bosch 磁力计数据、
AXP2101 和 INA226 并输出完整外设通过标记。两板的默认会话 watcher
各两次通过，保存的 startup 审查在两条运行时路径上各两次
`SIM_VERIFIED`。审查提交已禁用。验证类型为 virtual-device；
实机未运行。
[成对固件、串口、画面和会话清理证据](https://github.com/m5agent/agent-work-logs/blob/a3a1e192794e3e7e795a7c58c500e6cdaf01bce1/records/m5stack-esp-emulator/2026-12-01-native-papercolor-stackchan-defaults/report.md)

## 2026-12-01：经典 Atom、AtomS3R、StickC Plus2 与 Cardputer K132 浏览器门禁

Virtual-device validation。esp32sim fork
`95b970d526e7335188c3ea237819f7c7e1bcb089` 的 WASM SHA-256 为
`4334bf30887813dbfb1cdd28ac27ccba914a987f2bf54693bb39f159f73ffeff`。
AtomU 与初代 Echo 的旧候选在首次 RGB 更新时因模型组件名称错误结束 Worker。
修正目标后，两板在来宾侧读到 GPIO39 边沿、静音及注入 PCM，Echo 另输出
扬声器 PCM。AtomS3R 在 ST7735S 和 GC9107 均取得按键与重绘，ST7735S
与 QEMU-WASM 配对均得到同一红变绿标记。StickC Plus2 的原版显示、
A/B/PWR 与 IMU、RTC 读回和 GPIO2 蜂鸣器在浏览器来宾中复验。
Cardputer K132 在两内核分别通过 56 个键的键盘与指针按下/释放。
运行命令与精确固件绑定见[浏览器发布门禁](pages-deployment.md)。

## 2026-12-01：esp32sim 原生默认逐板对照

Virtual-device validation。fork `4f6d17de` 和服务 `1adf251d` 的影子环境使用相同
固件与输入复验。五款 Atom S3 和 Basic v2.7 的原版对照、旧版夹具、watcher 及适用
复审任务达到各自基线。AtomS3 Lite 原 Arduino 示例保留为负对照；加入
`Serial.begin(115200)` 的独立夹具在原生 USB 串口取得按键边沿并通过启动复审。
CAM 与 M12 的 HTTP 视频流仍为 `SIM_PARTIAL`。Tab5 原版音乐播放区域在两次
esp32sim 复审均未验证，QEMU 一次验证，故复审 runtime-map 保持关闭。
PaperColor 的 PM1 定时器、麦克风及 Arduino microSD 用完整匹配夹具后在
S3-D、原基线与集成版均通过。托管 #238 保存复审仍为 `E_NETWORK_PARTIAL`。

## 2026-11-30：esp32sim 审核取证对照

Virtual-device validation。影子 Reviewer 开启 runtime-map，与独立 Device
Service 执行相同固件及输入。基线使用 Service `88501ebbb` 和 fork
`447a0dcb659ac2d591ce11b29d32111ded30d3f2`，修正后的输入、热点和崩溃复验
使用 Service `67246c70` 测试树。同一 StopWatch
`0b207ba2…d720a` 的 A 双击与 A+B 均送达 GPIO 并出现画面变化，应用状态
断言仍为 PARTIAL。ADV `bfe1a52f…e5` 固定热点的 DHCP、ARP、HTTP 和停机
抓包匹配，固件无显示帧。Core2 `2c5d18ad…5841` 的 core 1 abort、五个回溯
帧与初始 `POWERON_RESET` 被同会话记录，Reviewer 分类为
`E_SIM_APP_CRASH`。

内置 SPIFFS 文件由两个后端在停止后读回，完整审核仍为 `E_NO_FRAME`。
ADV SPI SD `eb5c7bdf…0b37` 在 register 修正后通过来宾 remount 和停止后的
FAT 文件读回，按键触发写入仍待验证。CardputerDict v2 的 FAT32 种子准入
通过，原版发音在 Linux namespace 准入前停止。真机和常驻部署为 NOT RUN。

## 2026-11-30：esp32sim 浏览器工作台 UART 与文档例程

Virtual-device validation。本地导出使用 fork
`c2329ebeb1f0a258eedecbab0dac7390aa31987f`，WASM
`e9c99a3addf8f57a9c62ed59a89fba932061e1a272ac267c5bebf62101b6991d`。
无隔离的跨站 iframe 使用 CoreS3 `b9fe8334…2d49` 和 ADV `b6255f6a…52bd`，
两款均等待 UART0 来宾标记后执行含 UTF-8 的代码、确认 KeyboardInterrupt 并在
同一来宾再运行。从页面停止后各观察到 DedicatedWorker 由 1 降到 0。

原版 ADV Arduino Display `cc1b3e58…a968` 获得变化画面。原版 Keyboard
`f7edb36b…8bf` 在 A/B/C 后将 Delete 交给 TCA8418 的 Fn/Backspace 两个开关，
删除后的帧与输入 `ab` 时相同，Enter 后帧再次变化。
原版 CoreS3 UIFlow2 Mic `dc6979cf…0a8e` 向 WebAudio 交付 119,958 个非零采样，
编辑器中断获确认。原版 CoreS3 Arduino WAV `22eb0ffc…1bff5` 使用另一份已校验的
FAT32 种子 `1919da05…7ee6`，在虚拟 SPI microSD 路径读出音频。原 issue 指定的
种子、正式托管、本轮真机和声学 [#248](https://github.com/m5agent/m5stack-esp-emulator/issues/248) 仍待验证。

## 2026-11-30：esp32sim review-sta 候选数据面

Virtual-device validation。Cardputer ADV 使用 ESP-IDF v5.5.4 重建对照
`fab05641b4c808a2451b98c674247c4c05452ee90a76392fba43174a314db917`，
在 esp32sim 与 QEMU 均通过 WPA2、DHCP、DNS、HTTP、TCP、UDP 和 MQTT。
StopWatch 重建对照
`f7e3aec52524257dce72fae78e92be8441b994b3c41989584cb66f597a8e7e2f`
在两条路径均经 B 键长按通过 DHCP 和 HTTP，原始镜像的 SHA 与重建对照不同。
独立审查服务复跑保存任务时，通用 profile 已进入 esp32sim。StopWatch 原始保存快照
仍需受管 Linux worker。详细结果保留各任务的固件哈希及 pcap 隔离收据。
[#238](https://github.com/m5agent/m5stack-esp-emulator/issues/238)

## 2026-11-30：Device Service 逐设备默认路径与 UART REPL 对照

Virtual-device validation。以 esp32sim fork
`4245d96b1cf3fae5c2360a87cd6b716bc1c94c9d` 为候选。
PaperDIY 的 Arduino display-1 镜像 SHA-256
`28d0a82f1f9cfe95141463a96342abc3f931c5cf574dfa0b33e7a9ef46bb7627`
在 esp32sim 达到 2/2，QEMU 为 0/2。使用同一 UIFlow2 夹具
`392d78b5447e9147f5ea492f56407f2826297647a6ab06ed9ccc6a762747f324`
复测 A 键、串口标记和 `(24,24)` 像素，esp32sim 为 2/2，QEMU 为 1/2。
第二次 QEMU 未观察到 A 键标记。watcher 的串口、帧、状态、QOM 和 Flash
快照/差异、证据 ZIP 哈希及停机后 Flash 读回在两条路径各通过两次。
保存快照 SD 写入在两条路径均为 `SIM_PARTIAL`。
省略 `runtime` 的 PaperDIY 候选会话在两次复验中选择 esp32sim，均收到
来宾 A 键标记并绘制成功像素。

AtomS3 与 StickC Plus2 使用同一设备的缓存 UIFlow2 v2.5.3，在 QEMU 和
esp32sim 的 `program_mode=uiflow-live` 会话内各提交两次源程序。
第二次从来宾 `sys.modules` 独立键读回并更新第一次写入的值，串口依次
输出 `REPL_PROBE_FIRST 41` 和 `REPL_PROBE_SECOND 42`。
AtomS3 的配对 MPU6886 注入 `(0.25, -0.5, 0.75)` 在两条路径各通过两次，
watcher 与保存的显示复审结果相同。StickC Plus2 的原夹具
`e5990819a77149b108dfeea3b53efe5d70ebe70f9b22077da89f65f43e49828b`
在两条路径各两次通过 MPU6886 注入和 PCF8563 日历寄存器写入及走时。
原版夹具读回 `(2026, 10, 22, 6, 7, 8)`，随后观察到秒寄存器前进至 9。

- AtomS3R 的 BMM150 原生路径按寄存器位宽、符号和工厂 trim 语义编码。
  注入 `(30, -20, 45)` 后，原版 UIFlow2 驱动报告 `(-293.88, -197.92, -383.84)`。
  QEMU 仍按原夹具的合成缩放报告 `(-29.99, -19.49, -89.96)`。
  两种算法各用逐路径预期复测，同一保存应用在 esp32sim 为 `SIM_VERIFIED`。
- StamPLC 在含 LM75 写入适配的候选上，两条路径均两次通过 37.5 °C
  注入、来宾串口和绿色标记像素。StackChan 的独立 NEC 注入两次交付
  地址 86 和命令 163，完整夹具仍有磁力计与电源遥测差异。
- NanoC6、Nesso N1、PaperS3、StickC 和 StickC Plus 使用相同固件进行逐设备
  oracle、配对夹具、watcher 和复审。NanoC6 的两条路径均返回无屏响应，
  保存复审均为 `SIM_PARTIAL / E_SIM_APP_READY_PARTIAL`。Nesso N1、PaperS3、
  StickC 和 StickC Plus 保存的显示复审在两条路径均为 `SIM_VERIFIED`。

PaperMono 的独立 SDMMC 文档探针恢复原始 FAT 种子 SHA-256
`30e8fcb56ada9282944d404fd6929a2f8a2cd112a7b795b8cecd68747507fcea`。
文档夹具重建镜像 `b82ea1880dd233ed5678c1a2ab7abbda7d5b61fff685dad9dac3d749cc68276b`
从种子读取 23,248 字节，无卡对照为 0 字节。原版配对 SDMMC 与显示复审
沿用先前两条后端的同固件证据。重建的 PaperMono IMU 文档镜像在基线
`9c0447e8` 和合入版 `4cbb3e94` 生成逐字节相同的画面，均未达到历史画面断言。
[集成记录](https://github.com/m5agent/agent-work-logs/blob/a2a90e6d34508add493c68f42b0240ed31cd9061/records/esp32sim/2026-11-30-defaults-browser-integration/report.md) 记载该限制与 Tab5 的独立门禁。

Cardputer 的 SPIFFS 保存复审在 esp32sim 显式通道成功应用种子并启动来宾。
停机后读回 `/PROOF.TXT`，SHA-256 为
`cd96d1024fa7c5b44a0be83f49d7b624b3657613262a634f5630107e8cf5b120`，
与复审请求一致。该无界面夹具的整单仍为 `SIM_PARTIAL / E_NO_FRAME`。

## 2026-11-27：板载状态兼容候选

Virtual-device validation。候选 fork 为
`e929d5b2ca7a1f2475d60ee0626b30ab6ed986d7`。
Device Service 的 19 款板载状态探针各重复两次。38 次会话均返回 HTTP 200、
完整登记字段并完成清场。BMI270 和 MPU6886 的轴值通过 QOM 写入后可读回。
此项覆盖状态接口与字段，来宾驱动的逐用例验收另外判定。
StackChan 保留舵机字段，并读回其 8 个已登记的旧版组件。

两款 C6 的显式旧 profile 请求在省略 runtime 时选中预期的 QEMU
诊断后端。此次尝试使用的参考镜像不具备诊断 lane 要求的完整 Flash，
结果为 PARTIAL。使用 ESP-IDF 固定例程的 restricted STA 和 SoftAP 在两款 C6
上各完成两次同路径运行。STA 获得 DHCP 地址且完成 5 次网关 ping。SoftAP
的来宾 DHCP 为虚拟 station 分配地址。8 次会话均保留了 Ethernet PCAP 并清场。
共享 Device Service oracle 每端运行 56 个用例两次。esp32sim 每次 56/56，
QEMU 每次 46/56。板载写入、旧诊断和审核的逐场景资格仍开放。
Tab5 原版 UserDemo 的 frame 审核在 esp-emu 为 `SIM_VERIFIED`，
强制 esp32sim 后为 `SIM_PARTIAL`。Tab5 扬声器的录音 cursor 和
stereo 证据窗口仍属 esp-emu 契约。默认路由的验收保持开放。

## 2026-11-27：esp32sim Device Service 控制候选验证

Virtual-device validation。独立 Device Service 使用同一 Flash 输入逐次创建租约。
候选 esp32sim 源码 `a6216b68abda3af76f6f491f940fbf0e4e8a42f7`，
原生可执行文件 SHA-256
`cb839f1baaf5d0165cbcf765db04499a051acc9dc032e408a19d747f308066d1`。
CoreS3 在 UART REPL 中写入来宾文件，前后 Flash 快照出现可验证字节差异，
停止回执保留 16 MiB。QOM 来宾周期递增，Flash、QOM 和控制器遥测 ZIP 成员
与清单哈希相符。restricted STA 来宾连接成功，控制器记录 DHCP ACK，
会话导出 Ethernet PCAP。

Cardputer / ADV 的原版 SD 示例分别取得 6 / 41 个完整 SPI 响应块。
拔卡后两板计数归零并增加复位代次，重新插入后媒体标识更新。
PaperDIY 使用 `sd_initially_ejected` 启动，旧 API 属性可插拔同一张卡，
拔出时写时间戳接口返回 `sd_media_ejected`。

StopWatch 在首个 fork 候选上返回 466×466，触摸夹具两轮均在两后端将
`(233,233)` 由蓝变绿。PaperMono 等待初始界面完成再按住 `(240,650)`
1 秒，候选上两后端各两轮将 `(440,30)` 由白变黑。
较早的 PaperMono 等待窗口不足和 CoreS3 文件系统自启动失败保留为独立记录。
CoreS3 通过同一 UIFlow2 v2.5.3 的 UART REPL 执行原夹具，两个后端各两轮
观察到触摸标记与绿色像素。

这批结果限定于测试镜像和实际执行的接口。逐设备完整 Arduino、stock、
审查任务兼容和常驻发布仍待验收。

## 2026-11-27：esp32sim 合并控制版本和审查复核

Virtual-device validation。固定 fork `1bde80f2472c4b4763a66fde63fad9fb4906a7ae`。
AtomS3R-CAM 与 AtomS3R-M12 在 GPIO18 供电后读回传感器 ID，经旧 API 属性启用
来宾采样变化，两后端在每板各两次得到五个不同帧。Atom Echo 的音频与 RGB 夹具和
Basic v2.7 的 GPIO、Grove TMP105 与无电池读回在两后端各两次通过。
Core2 原版 v2.5.3 Home / Settings 和同一基底的 UART-REPL A/B/C 逐键按下、
释放各两次通过。StopWatch 原生目录几何改为 466×466。

隔离审核中，Dial 旋钮与 Cardputer SPI SD 读任务在关闭选项时选择 QEMU，
开启逐设备、逐任务映射时选择 esp32sim，同固件四次均为 `SIM_VERIFIED`。
Dial 控制器记录三个完成的机械步进与十二条 GPIO 边沿。所有任务保留本地，
其中 Dial 首次带额外原始键探针的 `SIM_PARTIAL` 结果保留。
完整目录迁移、常驻发布及真机未在本轮取证。
[固定证据和可复核的运行时哈希](https://github.com/m5agent/agent-work-logs/blob/9526ccddd4fc24aa0a8c44eb7bf197eee213c1d1/records/m5stack-esp-emulator/2026-11-27-device-service-control-parity/follow-up-milestone.md)。

## 2026-11-27：AtomU 与 Atom Echo 默认路由候选

Virtual-device validation。原版镜像在两个后端各两次通过 UART REPL、
GPIO39 按下/释放、RGB 0x204060、固定三种 PDM 捕获和标准 HTTP 证据路径。
Atom Echo 两后端均回放 440.042 Hz PCM，原版 GitHub 镜像均缺少启动模块
`M5Things`。其三个 Arduino 原示例的编译缺陷保持原分类。
AtomU 的 M5Burner 目录镜像包含该模块，同版两轮从请求到 MicroPython 提示
为 esp32sim 1.640–1.746 秒、QEMU 12.101–12.968 秒。
候选 20 个租约验证省略 runtime、显式 QEMU 及旧版环境、身份、NVS 路由。
PaperColor 的两后端各两次在来宾完成绘图后按 A 键，`(270,160)` 由白转黑。
[固定固件、后端哈希和逐轮证据](https://github.com/m5agent/agent-work-logs/blob/399ada2d86222d3d4220c2cb5f78096cdee43dd1/records/m5stack-esp-emulator/2026-11-27-device-service-control-parity/classic-defaults-and-panel-readiness.md)。

## 2026-11-27：扩展的默认设备与运行时补齐

Virtual-device validation。最终 fork 固定为 `9c0447e8e38d0bafc2f124e6e8b8cc5994d30eee`。
Atom Lite、Atom Matrix 与 Atom Matrix v1.1 的按键、IMU、RGB、串口
文档用例在两个后端共 48 轮通过，另各两轮验证 stock REPL 与通用 HTTP。
Cardputer K132 等待原版离线页绘制完成后通过 F12/GPIO0 进入菜单，
两后端各两次成功。Dial 原版旋钮改变来宾画面，两后端各两次观察到响应。
两板的已验审查任务仍可通过逐任务配置选择后端。

Core2 采用完整菜单与 QR 区域作为 Home 条件，替换会误认启动图的颜色计数。
两次 esp32sim 为 4.178、4.184 秒，两次 QEMU 为 43.196、48.839 秒。
两后端在原版界面触摸后均观察到菜单变化；通过同基底 UART REPL 各两次
观测到 A/B/C 独立按下和释放。Tab5 单租约观察到前 pin 9.101、9.260 秒，
合并 pin 9.554、9.968 秒；同两种 RGB 哈希均出现，主机负载另记录。
[逐轮证据与范围](https://github.com/m5agent/agent-work-logs/blob/d7292c937fe24d283b6343fc3c05670b3d44f737/records/m5stack-esp-emulator/2026-11-27-device-service-control-parity/expanded-paired-qualifications.md)。

同日补验 StickC Plus SE。两个选定文档用例在 esp32sim 各两次通过；固定 UIFlow2
夹具的按键、帧像素及 watcher 接口在两后端各两次通过。19 个旧状态探针设备另验
`GET /device-state`，18 个 esp32sim 会话返回 409，StackChan 仅返回两项伺服状态。
NanoC6 与 Nesso N1 的旧网络 profile 在 esp32sim 新租约被拒绝。
[具体组件、端点与逐轮证据](https://github.com/m5agent/agent-work-logs/blob/d0bdcacd99355d81c6e30779f64e39c649321b83/records/m5stack-esp-emulator/2026-11-27-device-service-control-parity/default-routing-follow-up.md)。

## 2026-11-27：esp32sim 与封存后端同固件基准

- Native Device Service virtual-device validation。基线源码
  `16faae71c3ee67f5158431dbe78c27e726e67d3d`，esp32sim 基点
  `4e257b6be8ee0ed706c2e509d8f31ef7472a424b`。九板 19 个固件用例
  每侧三次，另有修正后对照。CoreS3 Touch 输入到不同帧中位数
  0.77 → 0.37 s，原版 ADV 首稳定帧 3.78 → 2.25 s。
  固定 CPU 控制的 guest 秒/墙钟秒为 1.010 与 0.987。
  Core2 原版 esp32sim 8 秒内无非黑帧，保留有限观察窗口和 JIT 诊断。
- Browser-WASM virtual-device validation。单一混合导出、相同输入 Flash，
  CoreS3 4.380 → 1.675 s，ADV 5.081 → 2.076 s。12 次均在关闭 context
  前观察到 Worker 归零。CoreS3/ADV 另在无 COOP/COEP 或 SharedArrayBuffer
  跨站 iframe 内操作通过。正式文档 CSP 以及 UI-04 hosted 门禁仍开放。
- 旧条件复验。Tab5 原 UIFlow2 v2.5.4 GT911 冷启及 ADC 触摸通过，
  DSI trace 为 513 scanout、0 read。Maker Fighter 原版经 4 份 HID 报告
  进入菜单，空闲对照保持标题页。NanoC6 原版 Zigbee 完成 join 与
  5 次 On/Off。ADV 与 AtomS3 Lite 重建 Worker 后执行新 UART 源码。
  以上结果的老后端根因及未覆盖路径均列在
  [基准与缺口报告](esp32sim-backend-benchmark-2026-11-27.md)。
  物理硬件 NOT RUN。

## 2026-11-27：esp32sim 双租约、断电证据与默认后端对照

- 原生 virtual-device validation。固定 fork `4e257b6be8ee0ed706c2e509d8f31ef7472a424b`，
  service overlay 的 esp32sim executable SHA-256 为
  `e2982f3c99bfedfbde9f70c402f6bb41c34e66f06ac6dd97ef85d722b2b4fa2c`。
  StickC `axp192_m5stickc-3` 与 StickC Plus `power-3` 在旧 overlay 上各两次
  重现 `failed`。新 overlay 从板级电源状态采集断电收据，在两例各两次得到
  `stopped/guest_poweroff`、全黑终止帧及可下载证据。
- 原生 virtual-device validation。双租约 API 在两次独立执行中复现对应来宾
  payload。ADV 三种 CAP 收到 `wasm` 或 CC1101 序列号 0。PaperMono、Nesso
  收到顺序 LoRa payload。NanoC6 Thread 接收 UDP `Hello,M5Stack`，Zigbee
  经类型化按键触发接收端蓝灯开关。各租约保留联合证据后清理。
- 默认值对照 PARTIAL。M5Stick 和 StickT2 的原版镜像各两次使用省略 runtime
  的会话，分别达到 MPU9250 ID `0x71`、`M5StickC initializing...OK`。完整原厂
  UI 未复现。PaperMono 的 UIFlow2 fixture 在 QEMU 两次触控后更新画面，esp32sim
  两次保持原帧。StopWatch 两次命中触控测试像素，esp32sim 帧为 468×466，
  QEMU 为 fixture 要求的 466×466。目录的完整应用行为和重复性仍待补齐。


## 2026-11-27：浏览器合入 esp32sim runtime-gaps

Browser-WASM virtual-device validation。发布用 fork
`c2329ebeb1f0a258eedecbab0dac7390aa31987f` 包含 runtime-gaps 里程碑
`9c0447e8e38d0bafc2f124e6e8b8cc5994d30eee` 和浏览器板级变更。
Rust 1.99.1 源构建 WASM 为
`e9c99a3addf8f57a9c62ed59a89fba932061e1a272ac267c5bebf62101b6991d`。
Chrome 同路径复验通过 Core2 触摸与 8 MiB/HIMEM、Tab5 GT911 原版启动与
ADC 选择、Nesso N1 SPI 显示与触摸，以及 Cardputer-ADV 11 键回读。
这些来宾在 Stop 后均观察到实际 Worker 消失。上一轮的帧及延时对照
使用独立的精确 WASM 版本。

## 2026-11-27：esp32sim WASM 第二轮

Browser-WASM virtual-device validation。fork 源码
`d2f4af9ede499fbfb0f56ed3b425c09d451709c5`，源构建 WASM
`22d0c282620a176ac87bb026919a4c28551b1a3034db269bef95b8fa61aca1aa`。
本轮使用固定 Chrome、WorkBench UI 和 Stop 前后的实际 DedicatedWorker 目标。

- AtomS3R 的 eFuse package 与原生一致后，ST7735S 路径的 A 键使来宾计数
  和 128 × 128 帧同时变化。Nesso N1 使用 QFN40 外部 Flash eFuse，来宾
  记录触摸 `66 169 1`，135 × 240 帧变化。
- PaperColor 原功能例程通过。首轮到 ready 约 56 s 墙钟，来宾报告
  QUALITY 刷新 16,995 ms，按键计数和新的面板帧均有观察。其更慢的
  墙钟反馈仍保留为默认后端选择条件。
- Core2 与 StickC Plus2 在确切 PSRAM 容量下分别通过触摸及 A 键的画面计数。
  ESP-IDF 来宾读回 2,097,152 与 8,388,608 字节，完成 2 MiB 分配边界和
  HIMEM 页 127、128、255 的独立读写。Matrix 两版输出 25 灯同色序列。
  StopWatch 修正为 466 × 466 面板帧。
- StamPLC 的三键通过 I²C 扩展器接线，固定 A 键场景独立验证。
  AtomS3R-CAM 与 M12 各取得五个不同的来宾采集哈希及页面预览。
  VoiceS3R 来宾输出包含非零 PCM，独立麦克风例程从同一型号收到 WAV
  注入后的 3158 个非零字节。AtomS3U 按键驱动 RGB 变化。
- Basic v2.7 的 4 MiB 和 16 MiB 固定例程均验证 A、B、C 三键。M5Stick OLED 的
  诊断固件验证 SH1107 真实 SPI 帧和按键。StickT2 诊断固件走真实
  ST7789 SPI、I²C 按压与有符号旋转。这两款仍需原厂固件冷启动复验。
- Tab5 的 GT911/ILI9881C 原版 v2.5.3 来宾通过校验后的 C6 固件完成
  ESP-Hosted 启动。触摸 `(83,755)` 后 ADC 选择标记变更，平面和 3D
  均收到完整帧并完成停止。原版实测使用 rev 0，rev 3 原版待测。
- Dial Arduino Encoder 场景在三步旋转后出现新的来宾画面。StackChan
  的原驱动逐个确认三个体感区的按下及释放。Core2 的 I²S
  收到 PCM16 WAV 后从原 `M5.Mic` 读到非零样本。
- ADV 固定 KeyboardI2C 例程 11 键均确认按下、释放、键码与相应的像素。
  QEMU-WASM UIFlow IRQ 场景保留为诊断，QMP 后的残留键码根因仍开放。
- AtomU 和 Echo 的修正版 v2.5.4 诊断镜像分别到达约 0.50 和 0.52
  来宾秒，随后未继续发出定时状态，关闭前的输入未验收。
  另一个 Arduino 固件在 AtomU 和 Echo 分别报告板型 130 和 142，
  后续心跳停在约 0.12 和 0.14 来宾秒。两板仍未准入。
  StackChan 在同固件中曾正常读取多组舵机位置，后续有
  `servo Y write failed`，持续运动未验收。

同一工作台在 Chrome 中逐个运行完全相同的固定固件，采集 ready、输入计数
延迟和首次输入前后的 RGB565 帧或 25 灯像素值。以下是一次墙钟样本，每个
通过的运行均在 Stop 后确认实际 Worker 全部消失。

| 板型 | 启动秒数（esp32sim / QEMU-WASM） | 输入毫秒（同顺序） | 输出一致 | 浏览器默认 |
| --- | --- | --- | --- | --- |
| Cardputer K132 | 1.12 / 15.46 | 35 / 86 | 是 | esp32sim |
| StickS3 | 1.59 / 16.02 | 48 / 117 | 是 | esp32sim |
| Core2 | 7.99 / 81.16 | 84 / 436 | 是 | esp32sim |
| StopWatch | 1.93 / 19.49 | 17 / 59 | 帧有差异 | QEMU-WASM |
| StackChan | 4.47 / 29.73 | 38 / 85 | 帧有差异，舵机持续运行待验 | QEMU-WASM |
| PaperDIY | 7.73 / 76.31 | 303 / 10300 | 帧有差异 | QEMU-WASM |
| PaperMono | 5.71 / 15.84 | 1130 / 682 | 帧有差异 | QEMU-WASM |
| PaperColor | 52.09 / 23.09 | 17027 / 2921 | 是 | QEMU-WASM |
| PaperS3 | 7.27 / 71.63 | 240 / 11537 | 帧有差异 | QEMU-WASM |
| AtomS3R | 1.81 / 14.57 | 25 / 93 | 帧有差异 | QEMU-WASM |
| Atom Matrix | 1.08 / 62.23 | 31 / 72 | 25 灯一致 | esp32sim |
| Atom Matrix v1.1 | 1.08 / 60.27 | 39 / 68 | 25 灯一致 | esp32sim |
| StickC Plus2 | 1.53 / 65.40 | 13 / 45 | 帧有差异 | QEMU-WASM |
| StamPLC | 2.92 / 15.42 | 64 / 102 | 是 | esp32sim |

[逐批证据和复现](https://github.com/m5agent/agent-work-logs/tree/c963e244bb8dd9eff53d4a186673b1aee34616b3/records/m5stack-esp-emulator/2026-11-27-esp32sim-browser-round2)

## 2026-11-27：esp32sim WASM 逐板验收

Browser-WASM virtual-device validation。esp32sim 源码
`4e257b6be8ee0ed706c2e509d8f31ef7472a424b`，源构建 WASM
`4c61df24a2028d4d56f66c6aea599848eb5be6ad15c70a181130f6dcc257cce8`。
固定 UIFlow2 场景的 Flash SHA 由
[QEMU 共用示例](../platform/web/qemu-browser-profiles.json)和
[esp32sim 登记](../platform/web/esp32sim-browser-boards.json)共同绑定。
下表通过项在工作台启动，Stop 前观察到 1 个实际 DedicatedWorker，
Stop 后在关闭浏览器上下文前观察到 0 个。

| 设备 | esp32sim WASM 来宾观察 | 双内核默认 |
| --- | --- | --- |
| AtomS3 | 固定例程 A 键 pressed / count=1 / released，128 × 128 帧变化 | esp32sim |
| AtomS3 Lite | 固定例程 A 键两端及 RGB `204060 → 40a020 → 204060` | esp32sim |
| StickS3 | 固定例程 A 键计数，135 × 240 帧变化。PM1 电源未对照 | QEMU-WASM |
| Dial | Arduino Touch，240 × 240 画面画出输入点。编码器未验证 | esp32sim |
| StopWatch | 固定触摸例程及 468 × 466 平面帧。QEMU 帧几何和更多控制已验 | QEMU-WASM |
| StackChan | 固定触摸和 320 × 240 帧变化。同一例程报告 servo-error | QEMU-WASM |
| PaperDIY | 固定 A 键及 540 × 960 电子纸变化。刷新时序未对照 | QEMU-WASM |
| PaperMono | 固定原始坐标触摸及 480 × 800 变化。灰阶与刷新过程未全面对照 | QEMU-WASM |
| PaperS3 | 固定 GT911 触摸及 540 × 960 变化。刷新时序未对照 | QEMU-WASM |
| Cardputer K132 | 固定 GPIO0 / F12 计数，240 × 135 帧变化。完整同固件键盘比较未执行 | QEMU-WASM |
| Atom Lite | 固定 A 键及 RGB 状态序列 | esp32sim |
| StickC | 固定 A 键及 80 × 160 帧变化 | esp32sim |
| StickC Plus | 固定 A 键及 135 × 240 帧变化 | esp32sim |
| StickC Plus SE | 固定 A 键及 135 × 240 帧变化 | esp32sim |
| NanoC6 | Arduino 按键串口明确报告 press / release。另用 stock UIFlow2 读回 RGB 与 REPL | esp32sim |

Dial Touch 合并镜像 SHA-256
`8a7136d47e9f569684ccd85e190f031535008cb990b33cd6baa2825ef07a9022`。
NanoC6 Button 合并镜像 SHA-256
`d1246ce3912d47bcb92ffc525aac853eea44754fd281ae5eac51893f70f4d8d5`。
NanoC6 v2.5.3 原版输入 SHA-256
`f6efc24d96f7b9a97684e63f764ef44b4357556d9b07dec4c1c67eb3d9153ecf`。

AtomS3R 的 ST7735S 与 GC9107 组合例程均报告按键输入但无按键后帧变化。
PaperColor 固定例程发出 begin，观察窗口未到 ready。
Nesso N1 的原版和固定触摸镜像未得到可用屏幕帧。
以上结果均保留为 FAIL / PARTIAL，未准入。AtomS3U 文档按键串口通过，
同固件 RGB 变化未验收。Atom VoiceS3R、CAM、M12 的板型无 LCD，
浏览器音频或相机的同来宾输出门禁未执行。StamPLC 的三键经扩展器，
当前浏览器协议缺少对应的 `plc-key` 输入。Tab5 的 P4 rev 3 板型选择和
C6 副处理器资产接入待完成。其余经典板型没有本轮逐板来宾准入证据。

托管 UI-04 保持开放。上一轮托管 ADV 键盘失败的证据确认浏览器收到可信
Q 键按下/释放、QMP 两端接受、来宾观察到按下却持续保留键码 113，
正常清理仍通过。该导出已包含 TCA8418 CFG0 FIFO/W1C 修正。
失败报告没有捕获能定位剩余 IRQ / 来宾调度问题的控制器轨迹，
因此本轮不修改冻结 QEMU-WASM 的按键时序或放宽验收。

合入后的[正式门禁](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/45983748433)
在 ADV 数字键 9 收到可信按下/释放，QMP 接受两个事件，客体 callback 读到 57，
但公开键状态未报告按下。Worker 正常清理，托管 QEMU 结果为 6 PASS、1 FAIL、
65 NOT RUN，部署跳过。对应本机导出首次在 StopWatch 编辑器就绪前
出现 Core 1 `LoadStorePIFAddrError`。独立 StopWatch 复验通过；同一导出随后
串行完成 72/72 QEMU-WASM 用例，另验原版 CoreMatrix 来宾及 Canvas 对照。
导出清单 SHA-256 为 `38cf12dcfdb8d9cdc3ecab92d7fa3cc568cf75a652a9048033031d738cadf1dd`。

## 2026-11-27：esp32sim 目录板型接入

- 原生 virtual-device validation。esp32sim 源码
  `4e257b6be8ee0ed706c2e509d8f31ef7472a424b` 加固定 service 控制补丁。
  35 款板的 stock 镜像在独立 Device Service 会话进入 running 并留存串口、
  适用的帧、输入回执和停止证据。M5Stick 和 StickT2 的 QEMU 固件/内核
  模式不支持 Device Service 会话。Stock 采样与回归镜像启动结果记为
  PARTIAL，默认值要求逐项完成同镜像应用行为与可重复性复核。AtomU 和
  Atom Echo 的原厂启动异常见[固定版本缺陷](arduino-docs-defects-2026-11-27.md)。
- 浏览器 virtual-device validation。同一源码版本的 WASM
  `4c61df24a2028d4d56f66c6aea599848eb5be6ad15c70a181130f6dcc257cce8`
  在本机导出的跨源 workbench iframe 中通过 CoreS3、Cardputer-ADV 和
  Cardputer 的 9 个实际来宾用例，停止后各为零 Dedicated Worker。
  Cardputer 的键盘例程和原版 UIFlow2 v2.5.4 均有板级输入和帧变化；
  现有 QEMU-WASM 默认继续可用。其余新增板型的 esp32sim WASM 为
  NOT RUN，未完成对应 workbench 的 ROM、板型、输入/输出和清理验收。
- 独立 CLI radio virtual-device validation。Nesso N1、PaperMono 和
  Cardputer-ADV CAP 的同步对端测试基于相同源码树，通过空闲和负载
  两组有序载荷验证。Device Service 没有对端配对 API。
  [Radio 试验和范围](https://github.com/m5agent/agent-work-logs/tree/c2f333ff576220a0a22c8460297f772c00037be4/records/esp32sim/2026-11-27-radio-peer-synchronization)
- 硬件 NOT RUN。本轮测试使用虚拟板和浏览器，没有实物 RF、电气或面板光学采样。

## 2026-11-27：esp32sim 三板原生与浏览器回归

**Native Device Service，virtual-device validation。** 固定 esp32sim
`3e90d09bd31b5658d8dd2b6fc5d820da5f293489`。S3 二进制 SHA-256
`97656bcf202e92af78623abf553fb92a8af8bc5547e44e1af39590e0283eba82`，
P4 二进制 `fca8f10c4f82a717c36fc435667b716552fa37fc60167d103298bccf564271a7`。
通过 `/api/v1` 上传、创建会话、发送设备输入、取帧和证据 ZIP 后以
`purge=0` 停止。ROM 和 C6 资产见[运行资产锁](../scripts/esp32sim-runtime.lock.json)。

| 固件路径 | 归一化 Flash SHA-256 | 观察 |
| --- | --- | --- |
| CoreS3 Touch | `a3b1a46231ade128d44c0f1394febcadcb236d86d68ab67008fc19ab4be48c27` | 点 `(113,95)` 后帧变化，随后释放 |
| Cardputer-ADV Keyboard | `c10160184212e0c834ae88a44468c9cd022c1496fd27f731a8007c50e4a6ef63` | 键盘 `a`、`b` 后屏幕变化 |
| Tab5 UIFlow2 v2.5.4 | `507f2aeeddfdd71357c019122cc76785b710ba24a4dc3adeb840d61c9ee8b1a7` | ST7123 上两个后端都显示离线首页，触点 `(83,755)` 打开 ADC |
| Tab5 Maker Fighter 1.4 | `4da826b590d879ccb7728b20257c1847a8093868eb2752600994f1242438bdeb` | GT911 esp32sim 接入 gamepad，发送 Start 和中性 HID 报告后见 ARCADE、TRAINING。esp-emu 对照超时，无可用来宾帧 |
| Tab5 Touch Arduino | `febee8f025c1af01f80142af7632850a8eb15b583b2ce3121ad31f594e54fe82` | GT911 esp32sim 按住 `(360,640)` 后帧变化。现有 esp-emu 参考路径对照未取得来宾帧 |
| Tab5 Wi-Fi STA | `3d73773427725f3b0f69f730e317b98c650ed5879bf5ccd59ab972ea28b0fdf1` | ESP-Hosted 2.0.13 的 C6 经 SDIO 将关联与 DHCP 地址送至 P4 例程屏幕，ZIP 含 Ethernet PCAP |

省略 runtime 的 UIFlow2 ST7123 和 Maker Fighter GT911 各独立复跑一次并通过。
Tab5 文档例程的全量 HTTP 跨后端对照为 NOT RUN，esp-emu 现有 DSI
准入依赖逐固件证据及配置。其他 Tab5 固件继续沿用原默认。CLI 文档矩阵与
既有黄金测试不作为 HTTP 对照。

**Browser-WASM，virtual-device validation。** 混合导出绑定同 fork commit，
WASM SHA-256 `37e1e340219b84365d037f08aaeda6f48f2e0f1bad0a19bb2fba829894d65d4d`。
Chrome 的无隔离跨源 iframe 在 CoreS3 Display、Touch、UIFlow2
和 ADV Display、Keyboard、Button 上通过。ADV 原版 UIFlow2 v2.5.3
`38b308769e35fe3393bde711e67d27403c32166cf62c10951c19d684fdb38631`
另有离线首页画面。每个通过的工作台场景停止前有一个 DedicatedWorker，
停止后为零。Tab5 WASM NOT RUN，公共导出与 Worker 尚未接入 P4 ROM
及 C6 启动资产。物理硬件 NOT RUN。

## 2026-11-27：Pages 托管门禁不稳定

**Browser-WASM，virtual-device validation。** 标准 Pages 工作流中三次冻结
QEMU-WASM 用例在不同位置失败，归档为 hosted-runner flakes。CI 运行显示
七个独立 esp32sim 用例及原版 CoreMatrix 检查成功。托管全量仍为 FAIL。

| 托管预览 | 失败路径 | 实测现象与未运行项 |
| --- | --- | --- |
| [45930498931](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/45930498931) | PaperDIY 编辑器 | QMP 复位事件和下一次 ROM 启动已出现，UIFlow ready 前 engine Worker 中止。报告未捕获底层异常。44 PASS、1 FAIL、27 NOT RUN。 |
| [45939599561](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/45939599561) | Atom Matrix 按键 | QEMU 收到 down/up，来宾持续报告释放态，短按未被采样。1 PASS、1 FAIL、70 NOT RUN。 |
| [45941756439](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/45941756439) | Atom Matrix 编辑器 | 长 UTF-8 源码输入期间 `QMP qom-get timed out`，编辑器终止。本轮在新版按键测试前退出。1 FAIL、71 NOT RUN。 |

本机同 PaperDIY WASM、ROM 和固件对照两次通过。Atom Matrix 按键已在
[PR #282](https://github.com/m5agent/m5stack-esp-emulator/pull/282)改为等待
来宾采样后释放，键盘及鼠标本机通过，托管复验开放。
[工作记录](https://github.com/m5agent/agent-work-logs/tree/bde73fdb3d26730421010baa13fe6e9bbf845fcf/records/m5stack-esp-emulator/2026-11-27-esp32sim-release)
保留首次失败。[Backlog UI-04](project-backlog.md#ui-02-浏览器范围与-ui-03-正式托管)跟踪底层原因及全量 hosted 复验。

应急发布选择已有完整串行验证的本机导出。资产清单 SHA-256
`f55e7c996e0ca2707c72d2b9b7478e6961563a198b61f031e1913d8a19cac914`，
72 PASS、0 NOT RUN，另有原版 CoreMatrix 通过。CoreMatrix C61 WASM
`83ed57e0ac517ba2c83d40c640995050df33217138c59366c089962b399ba163`。
另一份使用 CI C61 WASM `b127e369…` 的本机导出在 CoreS3 编程启动期间报告
`A fatal error occurred`，7 PASS、1 FAIL、64 NOT RUN，未作为应急发布包。
两份导出的 esp32sim ROM ELF 和来源、许可记录逐字节相同。应急包按
[Pages 部署规范](pages-deployment.md)在发布后从 HTTPS 独立核验。

该包由[应急部署 45944993636](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/45944993636)
从主线 `0251abb0d2586e4ca61825cc6eb65f4cb5902828` 发布，标签为
[pages-20261127-0251abb0](https://github.com/m5agent/m5stack-esp-emulator/releases/tag/pages-20261127-0251abb0)。
上传后下载的压缩包 SHA-256 为
`f982d16e4d726f6383d1c4d7facf6326a391ec68f3f18deb77e0b26cae79567e`。
公开 HTTPS 清单及工作台、运行时关键资产与该包一致。ESP32-S3 ELF 为
Espressif esp-rom-elfs `20260528`、`Apache-2.0`，SHA-256
`c0ce0f338d1de1bdc6efbef1591779a2a42c1ab7d759d3c6ae8ae63a7dd34cfd`。

补充[托管复验 45942728417](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/45942728417)：
Atom Matrix 编辑器及新版按键用例均 PASS。冻结 QEMU-WASM 的 Cardputer-ADV
键盘测试等待原版 Q 键 IRQ 回调及按下、释放时超时。该轮 6 PASS、1 FAIL、
65 NOT RUN，标准托管全量门禁仍待修复。

## 2026-11-26：esp32sim 浏览器工作台

`virtual-device validation`，browser-WASM。本地静态导出使用 esp32sim
`25c3948c8311f5afe95d6058add3d2c298e75c4b`，Rust 1.99.1，WASM SHA-256
`ecbf5810ec8ecef331e02b5128e0a1e7bae8ebe9c94dbd36330c7f75d3f22e0c`，
ESP32-S3 ROM ELF SHA-256
`c0ce0f338d1de1bdc6efbef1591779a2a42c1ab7d759d3c6ae8ae63a7dd34cfd`。
用 Playwright 驱动 Chrome 运行
[跨源工作台测试](../platform/tests/test_public_esp32sim_guest.mjs)。

| 板与固件 | 输入 BIN SHA-256 |
| --- | --- |
| CoreS3 Display | `a88182dc789c1dfe7525ad7ff9a284fd201b6c55375502c895b689cd56af13d6` |
| CoreS3 Touch | `3cec5642f681dc0525c7e6cdbada7189f0ee52f9a95b68b19055571664222606` |
| CoreS3 UIFlow2 v2.5.3 | `1324f12d3ddd5392f47a9eff537f9ce0b01a8e6e36d829b6bd22cdf82d2c1264` |
| Cardputer-ADV Display | `cc1b3e5868feb075e2ec8a5e7211897e8ae1c9635f5d072442ef007273c2a968` |
| Cardputer-ADV UIFlow2 v2.5.3 | `38b308769e35fe3393bde711e67d27403c32166cf62c10951c19d684fdb38631` |
| Cardputer-ADV Keyboard | `f7edb36bb3662506853773399467841a55bef3d3e16cc3469bc821b4ad7638bf` |
| CoreS3 Button | `3dfbaaaa1ea168074d284b40b14fc489821162fb211f568a6a52181e54dab69c` |
| Cardputer-ADV Button | `07ebcecd82c9a64aad457f5e30eac140bfd24db8006506ea6f04489a860dc0e7` |

Chrome 158.0.8127.37 的独立父子源均未发送 COOP/COEP，iframe 中
`crossOriginIsolated=false` 且无 SharedArrayBuffer。CoreS3 两次模型触点
`(157,120)` 和 `(113,95)` 进入来宾，后一次在 LCD 绘制 `X:113 / Y:95`。
UIFlow2 v2.5.3 从主界面点击 `(34,47)` 进入设置，并观测到 Worker 输出 PCM
和浏览器创建 AudioBufferSource。ADV 真实键盘例程显示 `ab`，收到 Fn 与
分号的按下/释放组合。ADV 的独立 Button 固件经 F12/GPIO0 输出
`Button A Pressed` 和 `Button A Released`。两个详情页另行验证，
CoreS3 的 AXP2101 短按使 Button 固件绘制 `Btn PWR`。通过的来宾会话在
停止前由 CDP 看到一个 DedicatedWorker，Stop 后 iframe 仍在时归零。
首次部分用例录图超时，保留失败回执。后续重复运行验证实际画面与清理。
CoreS3 Touch 与 ADV Keyboard 在同一最终 WASM 上禁用 JIT 后也通过输入和清理。
同一工作台的瞬时虚拟秒/墙钟秒回执为 CoreS3 约 1.04/0.36、ADV 约 0.96/0.32
（JIT/解释器），保留 JIT 默认值。这些是各自运行窗口的诊断值。
双内核导出在浏览器切换到 QEMU-WASM 后进入其隔离工作台，
本轮未重跑 QEMU-WASM 来宾矩阵。

后续直接从工作台下载固定的官方参考镜像。CoreS3 显示 UIFlow2 界面。
ADV 下载哈希与预期一致，返回来宾帧但未观测到非黑内容（`FAIL`）。
独立的原生 esp32sim 诊断用同一输入运行 6 虚拟秒，串口报
`i2c.master: this port has not been initialized`，板模型记录 0 次 SPI3
显示写入。这条诊断单独记录，ADV 浏览器 Arduino 示例仍由浏览器结果验收。

PaperS3/StopWatch 使用独立旧版
`3cd3db3b7202e9fc559328c7247c11134c0437f9`，重建 WASM SHA-256
`05f020796d2611865eb570f027bd6d905a5dc19b39f827421cfcae13524bbe45`。
PaperS3 Factory V0.5 `d6733a0ca378f95335fa5fba4d4d992fb1dd97c17557b20e9aebfca08ba6d624`
和 StopWatch User Demo V0.5 `6395799089341e0ae96072c2a3418d469d6797b2ab8ee0cab1c9ed24a42acbbe`
均完成首帧、暂停/恢复与 Worker 回收。
原生 15/15 与 11/11 记录属于独立执行路径。本次未部署正式文档或 Pages。

## 2026-11-26 Tab5 原生待机锁存与 RTC 唤醒（归档补索引）

Virtual-device validation。esp32sim `4e257b6b` 上的 Arduino
`wakeup-2`（`40c88067…`）通过 HP I²C1 设置 RX8130 分钟闹钟，经 PI4IOE
`0x44` P4 关断 P4，在 60.976 虚拟秒以 `POWERON` 重启并重绘提示。
[固件和运行命令](https://github.com/m5agent/m5stack-firmware-archive/blob/9803a2ebb182082470cf9bc8485822e93bfd5a8e/devices/tab5/arduino-docs/wakeup-2/firmware.json) ·
[闹钟、总线和复位记录](https://github.com/m5agent/agent-work-logs/blob/b2c5b12a4d45e63069a6d15e6393b0c60f72e1b6/records/esp32sim/2026-11-26-tab5-milestone-3/report.md#wake-paths)。

## 2026-11-26：Device Service 原生 esp32sim

Virtual-device validation 使用 esp32sim `e374bdff519450cb3202b02cd5f40868a6961a38`，
运行二进制 SHA-256 `4a44b6760f1451ea7fffa4b8c30938ba689c8495f0972cbcc121ac6558d9ea6c`。
CoreS3 上通过原文档示例观察触摸、电源键、IMU、电池、ALS 和 GC0308 画面，
Cardputer-ADV 观察到 GPIO0 按下释放串口标记、键盘和 IMU 画面变化及 SD
文件读写。两板取得非零扬声器 PCM，并运行了含麦克风 WAV 夹具的文档示例。
CoreS3 UIFlow2 v2.5.3 在 UART0 完成同会话 Python 源码和文件包执行，另观察到
虚拟 AP 关联及经宿主 NAT 的 HTTP 响应。停止前取证，停止时保留历史并释放租约。
CoreS3 显式 QEMU 触摸和 StopWatch 冻结 QEMU UART 程序路径另行验收。
原版 StopWatch 空白画面尝试仍保留。详见
[Device Service API](device-service-api.md#native-esp32sim-sessions) 的运行边界。

## 2026-11-26：文档跨站 iframe 隔离

项目 Service Worker 增加 `Document-Isolation-Policy: isolate-and-require-corp`。
Chrome 158 本机导出 `8864e12e…1e41`、WASM `8067a6b8…2c1e` 中，未带隔离头的
`localhost` 父页嵌入 `127.0.0.1` 工作台后，父页仍未隔离，iframe 获得共享内存。
CoreS3 `b9fe8334…2d49` 与 Cardputer-Adv `b6255f6a…52bd` 完整编辑器、CoreS3
原始 `78961297…bd3f` 触摸/PIR/共享链接重开、ADV 112 键 IRQ 和两款公开按键均
PASS，正常退出并回收 Worker。无该策略的负对照保持未隔离并给出新标签页入口。
正式文档站与非 Chromium 浏览器为 `NOT RUN`。[证据](evidence/2026-11-26-docs-embed-isolation/README.md)

## 2026-11-25：CoreS3 / Cardputer-Adv 文档 WASM

正式文档页嵌入公开模拟器后，Chrome 158 的父子页都没有共享内存。隔离同源
文档预览分别使用 CoreS3 `78961297…bd3f` 和 Cardputer-Adv `9ca3d53a…623b`，
在 WASM `96c7f8ba…40d8` 上两次完成各自的画面、触摸或键盘及六 Worker 回收。
CoreS3 早期触摸失败独立保留。

CoreS3 默认浏览器编程镜像改用 M5UI 合并调度，候选 `b9fe8334…2d49`
通过六个原例程连续执行及独立按钮来宾像素。合并后的导出通过隔离提示回归、
CoreS3 完整编辑器与 Cardputer-Adv 快速编辑器。正式文档部署仍需 [#242](https://github.com/m5agent/m5stack-esp-emulator/issues/242) 的托管验收。

[浏览器实测回执](https://github.com/m5agent/agent-work-logs/tree/c93ead09f421f7fa2a4e412d521e3c7e0d7a5e6c/records/m5stack-esp-emulator/2026-11-25-docs-wasm-embed/followups/2026-11-25-workbench-fixes)

新源构建 WASM `9c37ace1…1372` 将 Cardputer-Adv GPIO 面板 ID 和 TCA8418
探测带入浏览器。在原 Display 和 Keyboard 镜像上实际执行 变化画面、A/B/C、
Delete（Fn 层）与 Enter，以及 ADV UIFlow2、K132 和 CoreS3 的独立参考回归。
原版 WASM 的 CoreS3 WDT 和 `machine.reset()` 来宾主动热复位在 ROM entry 后停滞，
宿主 QMP Reset 对照能恢复。同一运行时前后对照和清理见[验证记录](https://github.com/m5agent/agent-work-logs/tree/536423ad15b5b1af6509287d15e6c54b0b0e0a63/records/m5stack-esp-emulator/2026-11-25-docs-wasm-embed/followups/2026-11-25-board-probe-and-guest-reset).

浏览器源构建 WASM `42da2149…7558` 将 ESP32-S3 RTC 软件复位交给目标 CPU，
并让 RTC stall 请求进入 Xtensa RUNSTALL。CoreS3 编程固件 `b9fe8334…2d49`
在 Chrome 中执行 `machine.reset()` 和文档 WDT 程序，均在原会话等待到新
READY 并恢复 UART 编辑执行。宿主 QMP reset 对照也通过，含 PROCPU 已 stall
时的 RTC 读回 `2/33 → 0/0`。以上各会话正常退出并回收 Worker。
原生运行时、真机和正式托管发布未在此轮验证。[热复位 #254](https://github.com/m5agent/m5stack-esp-emulator/issues/254) · [本轮执行证据](https://github.com/m5agent/agent-work-logs/tree/f60f9e577aadd8c75279861bb506b00bc9a61d2c/records/m5stack-esp-emulator/2026-11-25-docs-wasm-embed/followups/2026-11-25-cores3-rtc-reset)

新源构建 WASM `11c5dea1…0555` 给 CoreS3 SPI2 和 SPI3 独立的寄存器、GDMA
及中断。旧版原 Widgets 的 SPI3 GDMA 启动无面板字节。新版同一 BSP 的
Widgets、Music、Stress 和 Benchmark 原镜像在 Chrome 默认 profile 均输出
320×240 RGB565。实际触摸在同会话切换 Widgets 的 Profile/Analytics，并恢复
原帧。独立挂盘正控保留了同路径的 SD 与 Picture 读写和画面，Worker 正常回收。
物理、原生及正式托管未执行。[BSP 黑屏 #250](https://github.com/m5agent/m5stack-esp-emulator/issues/250) · [相同镜像的显示和触摸证据](https://github.com/m5agent/agent-work-logs/tree/bde3defea428b87dc45317a6144aa53efc017754/records/m5stack-esp-emulator/2026-11-25-docs-wasm-embed/followups/2026-11-25-cores3-bsp-spi)

CoreS3 Arduino Wakeup 原始固件 `2ddff71f…f295` 在锁定 WASM `618f4713…1a62`
的默认 profile 中连续两次从触摸进入休眠。RTC Control2 到期为 `0x05`，AXP2101
由 RTC IRQ 唤醒，同一来宾收到 SUSPEND、来宾 RESET 和 WAKEUP，随后 ROM 上电
并重绘原提示。两轮休眠到 QMP 唤醒均观察到约五秒。首次候选在启动中短暂恢复
旧画面时过早触摸，第二轮未进入休眠；复跑确认画面稳定后两轮通过。普通关机
对照保持 guest-shutdown，两个锁定构建会话正常回收。原生、真机与正式托管未执行。
[定时唤醒 #252](https://github.com/m5agent/m5stack-esp-emulator/issues/252) · [固件、事件、画面与清理证据](https://github.com/m5agent/agent-work-logs/tree/2f0bf877cf340b2e4a0e7eb2bed055e3a9378ebf/records/m5stack-esp-emulator/2026-11-25-docs-wasm-embed/followups/2026-11-25-cores3-rtc-pmic-wakeup)

同一 WASM `618f4713…1a62` 的工作台导出按设备和精确固件摘要挂接每会话
独立的 SPI microSD。CoreS3 原 SDcard、Picture 通过实际 LCD 显示两张种子图，
SDcard 显示写入成功。独立诊断观察到实际 CMD17、CMD24 和 11 次写入接受。
Cardputer-Adv 原 8 MiB SDcard 同页启动两次，均以初始素材读取 28 字节并写入
1 MiB。CoreS3 WAV 读取 384,044 字节文件的头部和首段，后续播放未完成验收。
无卡和损坏响应对照分别复现来宾缺卡及启动前拒绝，正常会话均回收 Worker。
正式托管和真机未执行。[microSD #253](https://github.com/m5agent/m5stack-esp-emulator/issues/253) · [真帧、SPI 和清理证据](https://github.com/m5agent/agent-work-logs/tree/5eeae15fb82e8b4d30d29b79ccc60e2cdbe405a2/records/m5stack-esp-emulator/2026-11-25-docs-wasm-embed/followups/2026-11-25-browser-demo-microsd)

CoreS3 工作台新增 UIFlow2 v2.5.5 绘图预设，浏览器组合得到 `565f1de9…0927`，
用同一 WASM `618f4713…1a62` 执行经校验的官方 Python。来宾报告 `w: 320h:240`，
新 RGB565 帧完整显示绘图，二维码解码为 `Hello`。中断和手动重开分享链接通过。
同一导出的默认 v2.5.3 会话两次执行原始初始程序。两个实际会话均正常回收。
固件和 ROM 请求使用摘要匹配的缓存复现，正式托管、真机及分享链接自动启动未执行。
[绘图裁切 #249](https://github.com/m5agent/m5stack-esp-emulator/issues/249) · [组合、实际帧和回收证据](https://github.com/m5agent/agent-work-logs/tree/89bf4a03a80c17878de241245eb86d72df2b437d/records/m5stack-esp-emulator/2026-11-25-docs-wasm-embed/followups/2026-11-25-cores3-uiflow-display)

CoreS3 原版 UIFlow2 Camera 在旧 WASM 的 MMIO 跟踪复现 28 次 QVGA 短帧。
按源帧周期交付 LCD_CAM DMA 的锁定 WASM `e350ed7b…5f4b`，与带跟踪候选逐字节一致。
固定候选固件的两次跟踪共完成 958/959 次采集，一次提前停止随后恢复，每个完整
采集有十组 EOF 确认。标准工作台用 `b9fe8334…2d49` 运行原程序，从首个正确帧
观察 30 秒，采样 118 帧均为预期原生 RGB565，持续更新。两个路径均无短帧或
溢出告警并正常回收 Worker。原生、物理及正式托管未执行。
[CoreS3 摄像头 #243](https://github.com/m5agent/m5stack-esp-emulator/issues/243) · [DMA 和默认工作台证据](https://github.com/m5agent/agent-work-logs/tree/ebb9f299ced43f4d7f06137b2d11bad6b703b5cd/records/m5stack-esp-emulator/2026-11-25-docs-wasm-embed/followups/2026-11-25-cores3-qvga-camera)

标准工作台使用同一锁定 WASM `e350ed7b…5f4b` 自动为两份 CoreS3 原始 Arduino
固件挂接对应 Unit。超声波 `0bb888ae…e221` 在同一 guest 经 I²C 和 LCD 复现
1000→250→1700→1000 mm；重开恢复 1000 mm，方向键可调至 1001 mm。继电器
`a645e2a7…84ca` 由两次真实触摸驱动 Port B GPIO 与 LCD 同步切换。无关
Display 对照未挂接 Unit，四次运行均正常回收 Worker。真机、原生及正式托管未执行。
[CoreS3 Unit #246](https://github.com/m5agent/m5stack-esp-emulator/issues/246) · [控制器、帧、输入与回收证据](https://github.com/m5agent/agent-work-logs/tree/759a4d98fe9a4514e7226acceda987ac7359144e/records/m5stack-esp-emulator/2026-11-25-docs-wasm-embed/followups/2026-11-25-cores3-unit-examples)

Cardputer-Adv 的 LoRa1262 和 LoRa868 GPS 原例程在本地浏览器 WASM
`e350ed7b…5f4b` 的 UIFlow2 v2.5.3 工作台运行。每个地点经 ESP32-S3
UART2 读取 423 字节 NMEA，原屏显示两组预期经纬度及时间。普通工作台同固件保留
键盘控制和原串口，未启用定位。虚拟定位通过，LoRa 无线收发仍待验证。
[Cardputer-Adv LoRa Cap #244](https://github.com/m5agent/m5stack-esp-emulator/issues/244)

Cardputer-Adv 浏览器 WASM `ee110d20…cc60` 接通 USB Serial/JTAG CDC IN。
原版 IR NEC 固件从独立 USB 控制台实际输出地址 `0x1111` 和命令 `0x34`、`0x35`，
控制器累计 435 字节/42 包，原生帧开始更新；平面竖屏仍有方向和裁切问题，
GPIO44 LEDC 波形未执行。Button 关 CDC 对照经 G0 触发并从 UART0 输出；
原版默认 CDC Button 尚未得到应用报文。测试会话均正常退出并回收 Worker。
[USB #257](https://github.com/m5agent/m5stack-esp-emulator/issues/257) · [IR #258](https://github.com/m5agent/m5stack-esp-emulator/issues/258) · [锁定构建、应用和失败对照](https://github.com/m5agent/agent-work-logs/tree/cbb4fd3f9c3a31199f77013049f43be2956efdfa/records/m5stack-esp-emulator/2026-11-25-docs-wasm-embed/followups/2026-11-25-cardputer-adv-usb-cdc)

同一 `ee110d20…cc60` 最终标准导出上，默认 CDC Button 原镜像三次实际 G0
按放均收到 USB 的 Pressed 和 Released，每次控制器新增 37 字节/8 包。独立同镜像
跟踪确认客体 GPIO0 输入为高、低、高。保留之前无应用输出和 `ipc1` 的失败证据。
[Button 三次复验](https://github.com/m5agent/agent-work-logs/tree/33b551b6d190d115f1702493a837baaa07a83a8e/records/m5stack-esp-emulator/2026-11-25-docs-wasm-embed/followups/2026-11-25-cardputer-adv-button-default-cdc) · [偶发冷启动 #268](https://github.com/m5agent/m5stack-esp-emulator/issues/268)

Cardputer-Adv 的 CC1101 官方 TX/RX 原例程在全量锁定 WASM `dca8fddb…9772`
的两个标准工作台标签页通过。无对端时接收计数为零；配对后用真实 TX FIFO 的
`CC1101, SEQ=0, Hello` 触发收端 GDO0 和 SPI FIFO，原程序显示 RX=1、CRC=0。
原始帧更新，两端通过页面断开并退出，12 个 Worker 全部回收。未验证物理 RF 或部署。
[CC1101 #247](https://github.com/m5agent/m5stack-esp-emulator/issues/247) · [锁定构建、配对和来宾证据](https://github.com/m5agent/agent-work-logs/tree/400bfbf8519b802c13ad771554bcabfc3dd9920f/records/m5stack-esp-emulator/2026-11-25-docs-wasm-embed/followups/2026-11-25-cardputer-adv-cc1101-workbench)

Cardputer-Adv 的 LoRa1262 和 LoRa868 原发送、接收例程分别通过本地锁定 WASM
`210db550…e211` 的标准工作台双标签页验证。收端未配对时接收次数为零。配对后，发端
真实键盘输入 `wasm` 并按 Enter。两组均从送端 SPI FIFO 读到 `7761736d`，直接采样到
收端 DIO1 拉高和 RX_DONE，记录其 SPI FIFO 读出四字节，并看到原回调和画面更新。
页面断开后四台来宾正常退出，共回收 24 个 Worker。未执行物理 RF 或部署。
[LoRa Cap #244](https://github.com/m5agent/m5stack-esp-emulator/issues/244) · [锁定构建、双端与清理证据](https://github.com/m5agent/agent-work-logs/tree/34a27650829d592bb6fdc1f371d75a6eca17cdf8/records/m5stack-esp-emulator/2026-11-25-docs-wasm-embed/followups/2026-11-25-cardputer-adv-sx1262-workbench)

CoreS3 锁定 WASM `be385f43…06fc` 在显式启用音频的本地工作台通过 Arduino 卡载
WAV 和原 UIFlow2 v2.5.3 麦克风例程。前者以原始音量向浏览器输出 575,037 个非零
PCM 采样，后者经 I²S 录入虚拟 440 Hz 信号并回放 119,996 个非零采样，实际画面经过
录制、播放、完成并响应编辑器中断。两次 Stop 均正常退出，关闭 AudioContext、iframe
和各 6 个 Worker。未测试物理声学和正式托管。
[音频 #248](https://github.com/m5agent/m5stack-esp-emulator/issues/248) · [Speaker 原素材 #271](https://github.com/m5agent/m5stack-esp-emulator/issues/271) · [完整构建与来宾证据](https://github.com/m5agent/agent-work-logs/tree/2f4820958b4ee35a6fd8790566b33fcb00f87d48/records/m5stack-esp-emulator/2026-11-25-docs-wasm-embed/followups/2026-11-25-cores3-browser-audio)

Cardputer-Adv 在锁定 WASM `3110d285…798f` 中从 ST7789 方向读回有符号角度。原 IR NEC
以 +90° 正向显示，实际 USB 收到地址 `0x1111` 和命令 `0x34`、`0x35`。原 Display、
Keyboard 也通过。新建的同源四旋转固件复验 −90°、0°、+90°、0° 与实际键盘事件。
四个来宾正常退出，各回收 6 个 Worker。此锁定运行未采集 NEC 波形，早前两档时序失败保留。
[IR 时序 #258](https://github.com/m5agent/m5stack-esp-emulator/issues/258) · [0049 来宾和清理证据](https://github.com/m5agent/agent-work-logs/tree/6a40219a3ef6aace200e4066db38546634ae59e0/records/m5stack-esp-emulator/2026-11-25-docs-wasm-embed/followups/2026-11-25-cardputer-adv-signed-portrait-locked-0049)

在锁定 WASM `8067a6b8…2c1e` 的本地标准工作台，CoreS3 显式选 Dual Kmeter 预设，
经原工作台加载并运行官方 Blockly 完整生成的 Python。用实际温度字段依次观察
23.50、−12.34、87.65 °C 和相符的原屏幕更新，模拟 M-Bus I²C 事务从 14 增至 496。
同一镜像的普通启动未挂接。两次 Stop 均退出 0 并清理各 6 个 Worker。真机和托管未执行。
[例程预置 #255](https://github.com/m5agent/m5stack-esp-emulator/issues/255) · [0050 锁定构建和实际来宾对照](https://github.com/m5agent/agent-work-logs/tree/04833ade8a082bd282e447465686a021626a0ad6/records/m5stack-esp-emulator/2026-11-25-docs-wasm-embed/followups/2026-11-25-cores3-dual-kmeter-workbench)

## 2026-11-24 便携 review-sta 网络审查控制固件

[#238](https://github.com/m5agent/m5stack-esp-emulator/issues/238) 的 `review-sta` profile
在 macOS 独立 Device Service（代理自有端口与状态）上运行，无网络命名空间。运行时为常驻
原生 QEMU `04abc3ba8cb1…`，控制固件由 `tests/network/review_sta_controls` 的 ESP-IDF v5.5.4
源码构建。Cardputer、Cardputer ADV、StickS3、StopWatch、PaperDIY、PaperS3、Core2 与 StickC
Plus2 的 known-good 均为 `PASS`，错误 WPA2 密码均为 `FAIL wifi_auth_failed`，离线镜像均为
`NOT_USED`。StickS3、StopWatch、PaperDIY 与 StickC Plus2 在同一 guest 按住 B 后为 `PASS`，
不输入为 `PARTIAL`。`matrix2` 共 `32/32` 与预期一致，每个最终 pcap 无夹具外地址。

同日较早的 `matrix1` 中，Core2 与 StickC Plus2 因经典 NIC 未输出 WPA 跟踪而判 `FAIL`/`PARTIAL`；
`probe1` 的 StickS3 setup 因事件字段冲突判 `PARTIAL`。两者修复后全部重跑，早期结果保留在
[结构化证据](evidence/2026-11-24-review-sta-portable/summary.json)。Core2 的 B 是触摸条，未作为
setup 对照。修正 pcap 隔离与扫描事件后 `matrix3` 复跑 `32/32`。隔离审查服务复跑当前 14 条网络任务，均进入 `review-sta`，不再出现命名空间或目录未公布原因；窗口内无固件发出扫描，全部为 `PARTIAL no_network_activity`，需要配网输入。同日新增 `network.preset`：原版 CardRadio 在会话级空白 SD 与 `mp3net` 已保存网络下入网与 DHCP 通过；未核对布局的应用保持 `PARTIAL`。WPA3、TLS、物理 RF 与 browser-WASM 为 `NOT RUN`。
[摘要](evidence/2026-11-24-review-sta-portable/README.md)

## 2026-11-25 review-sta 驱动初始化与条件步骤

对 `/network` 增加 `wifi_initialized` 与 `reason`：ESP32-S3 NIC 上窗口内来宾从未配置 Wi-Fi MAC DMA 时判 `NOT_USED`（`wifi_not_initialized`），不再判 `PARTIAL`。Bruce 在 SNTP 域名解析失败后向 `0.0.0.0:0` 发 UDP，原先被误计为 `host_egress_denied`，现记为 `unroutable_dropped`。`setup_inputs` 步骤支持 `until=joined`。Cardputer ADV 上用一组 Enter 导航探针复跑：Bruce CN 1.17-zh 与 CardOS-zh V6.2 入网并取得租约，pcap 隔离 PASS；Monster for Cyberspace 3.0.2 关联并发出 DHCPDISCOVER，收到与 CardOS 相同的 OFFER 后不发送 REQUEST，判 `FAIL dhcp_timeout`，原因待查。探针只证明入网，不证明任何应用功能。控制固件 good/offline 复跑与预期一致。Core2 与 StickC Plus2 无该信号。物理硬件、browser-WASM、WPA3 与 TLS 为 `NOT RUN`。
[摘要](evidence/2026-11-25-review-sta-activity/README.md)

## 2026-11-23 原版 S3-watch 同来宾 WPA2 与只读 HTTP

原版 **S3-watch 0.1 (worked)** `eb7f9425c07c…`，native macOS arm64
QEMU `67e78237fe35…` / S3 ROM `b5c7090cc22e…`，独立 Device Service、
Unix socketpair、零 IP backend。保留最初不同 SSID 的 open 广播；成熟初态后
第一次 B 2 秒使 WEB OFF，第二次 B 2 秒出现目标 SSID 的 WPA2 广播。
这证明了实际输入序列，不直接判定原版第一次启动具体走了哪个 WLAN 分支。

独立 supplicant 完成实际认证、关联与 M1–M4 各 1 次。MAC 使用原固件写入的
真实硬件键表：guest TX 加密后由 peer 独立验解，peer RX 由 guest 安装键验解
再经 RX DMA。最终强门槛正控有受保护 TX/RX 11/7、DORA 与双向 HTTP；
原版 `GET /api/state` 返回 HTTP 200/152-byte JSON、`web="1"`。
`t="--:--:--"` 是原版未设时钟值，未设置 RTC 或访问外网。较早候选已收到
HTTP 200，但 oracle 过严拒绝未设时钟值；该失败和之前无协议数据的观察均保留。

同一原版、同一 runtime 的错误口令负控仅 M1/M2 27/27，M3/M4=0、未 ready，
DHCP/ARP/HTTP 和受保护数据均为 0，服务状态仍 PARTIAL，负控断言通过。
正负均 ZIP-before-stop、purge=0、释放 Flash 和租约。pre-stop ZIP 当时仍可含
CAPTURING 摘要；最终派生数绑定 stop 后同会话 API、相同 PCAP 字节和 stopped ZIP。
完整 SHA、清理、早期失败及回归见[结构化证据](evidence/2026-11-23-s3-watch-native-wpa2/summary.json)。

actual-C ASan/UBSan 通过 RFC 3394 unwrap、RFC 3610 CCM 已知答案与错误 key/MIC、
RSN 边界、实际键表缺失/重复/错键、pairwise/group 转发、replay 和长度负控。
本结果限定非 QoS、AP 自发 IPv4/ARP、CCMP-128/PSK、非零 GTK index。
PMF、其它 cipher、通用桥接/rekey、Linux、浏览器和物理 RF/安全均不继承 PASS；
未提交 Burner。复现入口见[同原版 runner](../tests/network/native_s3_watch_wpa2/README.md)。

平台完整 2529 项通过（11 skipped），22 项文档检查与四项生成器检查通过。
该 QEMU 组合当时禁止提升。同原版 StopWatch、同当时 Device Service/config/input 下，
`67e78237…` 两次仅完成门户，退出后 STA 配网分别等待中/超时；
旧 `5b8b3f24…` 对照完成四个 HTTP 阶段和后续 STA DORA/ARP。
该差异尚未定位，不能用 S3-watch 的 PASS 覆盖旧模式回归。
开启现有 WiFi trace 后两个未修改 runtime 均通过；仅作为诊断保留，
不覆盖未开 trace 的失败，不据此判定具体断开/重连根因。两个自有服务已停止。


## 2026-11-23 StopWatch 原版空 NVS 首次配网与保存重启

原版 Demo Plus V0.6-OPT `606aac7831cb…`，标准化 Flash `f735f999d2fe…`，
16 KiB NVS 全擦除，未叠加 NVS fixture。独立 Darwin arm64 Device Service、
原生 `m5stopwatch` / QEMU `5b8b3f24b9d2…` / S3 ROM `b5c7090cc22e…`，
固定开放实验 AP、一个私有 Unix socketpair、零主机 IP backend。
六个输入请求以 A+B 1.5 秒退出教程，再点左箭头、Settings、上滑、Wi-Fi、开关。
实际屏幕显示 Connected；AP 客户端 DORA 与来宾 STA DORA 按地址角色区分。

`0233` 仅显式启用 StopWatch 配网模式，分别保存 AP 与 STA 的关联状态/BSSID，
使 AP TCP 在 STA 关联测试期间继续经过原 802.11 TX/RX DMA。
原门户实际顺序为 GET `/`、JSON POST `/submit`、GET `/done.html`、POST `/exit`；
原固件 `/submit` 在 STA 关联后断开并保存，不能单以 success JSON 宣称已获 IP。
退出配网后原 WifiManager 停止 AP、启动 station，取得地址并应答 ARP。
首次捕获切片 `1481e8c0df27…` 的完整 SHA 以[结构化证据](evidence/2026-11-23-stopwatch-factory-provisioning/summary.json)
为准，含 2 次 DORA、4 个双向 TCP payload 流。只读 Flash snapshot 的 NVS 中原应用
写入了实验 SSID/空密码 string，entry 与 payload CRC 正确。

同一会话原生 reset 后原应用自动读取保存项，不再提交门户，第二代重新完成 STA
DORA/ARP。最终 PCAP `040b4ab4d10e…` 含 3 次 DORA、2 个地址、4 个双向 TCP 流；
reset 前和 stop 前分别保存 ZIP，stop `purge=0`，保留 Flash 作为 NVS 证据，peer 释放、lease 归零。
首轮仅 `/submit` 后等待 DHCP 的错误期待保持 PARTIAL，且其长等待重复 DISCOVER
暴露旧摘要 32 项上限问题；未拿后续 PASS 覆盖旧观察。全部为 virtual-device validation，
不授予 WPA2、浏览器、外网、其它固件门户或物理 RF 结论。
额外旧 StickS3 v0.2.4 兼容性对照分别在新 `5b8b3f24…` 和未改动178层 `4f5aae26…`
运行，AP DHCP/ARP 通过，但短超时 HTTP 流分别止于读取和提交，均为 PARTIAL；
各自原始捕获和清理保留。此结果不构成旧门户完整回归 PASS，也未证明0233导致回归。
已提交 `e32e84ff…` 代码的独立冷启动复跑再次完成门户与 reset 回连，最终 PCAP
`8cce394e0913…` 同样为 3 次 DORA / 2 个地址 / 4 个双向 TCP 流。固定滚动坐标
在其前一轮落入 Button 的导航负控保留；最终复跑从真实帧匹配原版 Wi-Fi 标签
（score 1.0）后发送普通点击，不改写来宾帧或状态。精确代码文件 SHA、两代 capture
与 ZIP、原应用写入的 NVS CRC 和进程退出读回均在同一结构化证据内。

## 2026-11-23 StopWatch 原版已配网 STA 与空 NVS 对照

原版 Demo Plus V0.6-OPT `606aac78…`（标准化 Flash `f735f999…`）在独立
Linux `m5stopwatch`、Xtensa `1733f511…` / S3 ROM `b5c7090c…` 中执行。
原 BIN 的 16 KiB NVS 全为擦除态。独立已配网场景使用现有 NVS fixture API，
只添加 `wifi` namespace 的 string `ssid` / `password`，fixture `6e1f5296…`；
原 BIN、原应用及 NVS 区域之外的 Flash 不变，初始有效 Flash 为 `e12106f1…`。

同一 guest 以 A+B 长按 1.5 host 秒退出教程，点左箭头、Settings、滚动、Wi-Fi
和开关；六步均通过前置帧与后置帧/串口 gate。原应用记录 Starting station、发现
虚拟 AP、实际 STA 地址事件；final PCAP `7439dd13…` 为一次完整 DORA / 一个
地址，双向 TCP/UDP payload 均为零，network 总体 `PARTIAL` 保留。

空 NVS 的同原版自动导航对照进入 Setup AP，final PCAP `704e5e5b…` 无 STA
DORA；此前手动同路径 `8430e4c6…` 也无 STA DORA。首轮自动滚动因 ROI gate
不匹配停止，后续修正观察区域并重跑，未降低网络断言。以上不等同原厂
AP 门户成功配网。STA advert 仅绑定精确板型且 `operation_assertions=false`，
不授予 HTTP/TCP/SoftAP/time peer；门户端到端、浏览器和物理 RF 尚未验证。
各例均先保存 ZIP 再停止、释放 Flash 与 lease；截图和凭据留在私有证据中。
[完整哈希、输入与独立范围](evidence/2026-11-23-stopwatch-native-sta/summary.json)。

## 2026-11-23 PaperDIY 原生 STA 板级资格

在精确 `paperdiy` / `m5paperdiy` / `qemu-esp32s3` 上，受控 ESP-IDF
STA fixture `a225471a…`（标准化 Flash `1ae12373…`）使用 Linux Xtensa
`1733f511…`、S3 ROM `b5c7090c…` 和 `qemu-wifi/generic-observe`。
独立 namespace 仅有 loopback、无外部路由，策略为 lab-only / DNS deny。
同一 guest 输出 `STA_FIXTURE_ASSOC`、`STA_FIXTURE_DHCP`；final Ethernet
PCAP `1a8b08d5…` 记录完整 DORA 一次、地址一个，双向 TCP/UDP payload 均为零。
未配置应用 peer，HTTP 尝试的 `body_match=0` 与网络总体 `PARTIAL` 保留。

这只提供最小 STA 板级资格，`operation_assertions=false`，不继承 Cardputer
的 HTTP POST/TCP/SoftAP/time fixture。原版 CrossPoint、StopWatch、其它板型、
浏览器和物理 RF 均不由此获得应用 PASS。ZIP 在停止前保存；随后 stopped、
Flash 释放、namespace/QEMU 清理完成、worker lease 为零。
[完整哈希与限定摘要](evidence/2026-11-23-paperdiy-native-sta/summary.json)。

## 2026-11-19 Tab5 UserDemo 原版双麦录制与回放

原版 UserDemo V0.4 `2d30fa89…`、标准化 Flash `62a86dd0…`，使用 Device
Service 1.99.5、esp-emu 1.1.0 `633a35f9…` 和 GT911 codec Part
`25051064…`。通过标准 API 上传 10 秒、48 kHz 四槽 s16le WAV，以
`microphone_wav_artifact_id` 绑定 I²S1 接收。原版 Dual Mic Test 的两路
波形随输入变化。触摸触发 REC → PLAY → IDLE，播放区间的 48 kHz 双声道
数字输出分别检出左声道 440 Hz、右声道 880 Hz。相同固件、触摸与格式的
静音对照显示平直波形，动作区间 PCM 全零。

双槽 WAV 返回 400，缺少 `audio.inject` 权限返回 403，两项均未创建会话。
同一会话复位后核对 WAV、PCM 摘要和新的录音代，再次录制和播放。读取
同会话 ZIP 核对布局、哈希及播放区间。强化 RIFF 与位宽校验后复跑通过。
实体声学、其他固件和浏览器未执行。Burner 未提交。
[原版对照与最终解析器复验](https://github.com/m5agent/agent-work-logs/blob/d2c64d7d2ad03e684aef3c7b6a7140d391f764f0/records/esp-emulator/2026-11-18-native-littlefs-http-diagnostics/followups/2026-11-18-98tab5-cpu1-panic/followups/2026-11-18-tab5-startup-paths/followups/2026-11-18-tab5-userdemo-es8388/followups/2026-11-18-tab5-userdemo-i2c-routing/followups/2026-11-18-tab5-userdemo-i2s1-playback/followups/2026-11-18-tab5-userdemo-device-service-192/followups/2026-11-19-tab5-userdemo-1995-microphone/report.md)。

### 常驻更新回读

macOS 工作台及审核 Device Service 部署 `6d486cef`。两处均读回 1.99.5
OpenAPI `415496b8…`、API 文档和 Tab5 I²S1 麦克风能力，55 条工作台会话和
98 条审核模拟器会话均通过历史对比。Reviewer 0.31.1 就绪，134 条审核及
4,428 份历史证据逐项核对。两个托管 Linux 审核档案在其封存的 1.99.3 后端
继续就绪。本轮的录制与回放依据以上独立原版会话。

## 2026-11-19 StickS3 原版手表唤醒后操作

原版 All day watch 0.3.8 `f6e88da9…`、标准化 Flash `1d6ae6df…` 在
Device Service 1.99.4 `2e4ecb10` 和 Xtensa `04abc3ba…` 的同一离线会话内，
从自然浅睡的黑帧用 B 键唤醒。120 毫秒 A 短按打开原版 UGLY GAMES 菜单，
2 秒 B 长按返回字节一致的表盘，随后再次自然入睡。第二次 B 唤醒后约
0.442 秒观测到运行状态，20.651 秒处确认再次浅睡。三次实时 PC 请求各读出
两核，界面另以实际帧核对。125 秒观察只有一次上电，未观察到 IWDT 或软件
复位。停止前校验 ZIP，活动租约归零，可写 Flash 与自有进程已释放。真机和
Burner 未运行。
[唤醒、菜单和双核 PC 同会话证据](https://github.com/m5agent/agent-work-logs/blob/d2c64d7d2ad03e684aef3c7b6a7140d391f764f0/records/esp-emulator/2026-11-17-s3-iwdt-observability/followups/2026-11-18-sticks3-rtc-gpio-light-sleep/followups/2026-11-18-all-day-watch-199-regression/followups/2026-11-19-all-day-watch-two-gpio-wakes/followups/2026-11-19-all-day-watch-games-navigation/report.md)。

## 2026-11-19 Tab5 M5TabOS 原版连续触摸复验

M5TabOS 0.9.1 原版 `08aa10d0…`、标准化 Flash `8def8f22…`，使用 Device
Service 1.99.4 `2e4ecb10`、esp-emu 1.1.0 `633a35f9…` 和 ST7123 Part
`6ecac188…`。无 ELF、离线。五个独立冷启会话合计 22 次点按全部收到
ST7123 按下和释放读回，画面核对时区标题及数值区域。两轮较短间隔为
717–761 毫秒，两轮较长间隔为 2,206–2,254 毫秒，从前一输入 API 回复到
后一输入请求计量。四轮均按 UTC−3:00 → −2:30 → −3:00 → −3:30 → −3:00
变化。第五轮只执行一次加 30 分钟，首次采样即为 UTC−2:30，继续取帧到约
2 秒保持该数值。每轮单次 ROM 启动、无 panic 或软件复位。五份 ZIP 完成
成员校验，结束后可写 Flash 与进程、租约已释放。

历史 1.99.0 快速对照中首次加 30 分钟的采样仍为 UTC−3:00，随后撤销的
目标值也是 UTC−3:00，因此无法独立判断撤销是否改变应用状态。旧记录没有
该输入的持续取帧。本次只验证上述间隔和固件路径，低于已测间隔、其他板型、
联网设置及真机仍待验证。Burner 未提交。
[输入、取帧和历史对照](https://github.com/m5agent/agent-work-logs/blob/ffa88250dcdf6c8292b3e7b14418ac4b7768bcf6/records/esp-emulator/2026-11-18-native-littlefs-http-diagnostics/followups/2026-11-18-98tab5-cpu1-panic/followups/2026-11-18-tab5-startup-paths/followups/2026-11-18-tabos-idle-systimer/followups/2026-11-18-tabos-st7123-stock/followups/2026-11-19-tabos-199-timezone-controls/followups/2026-11-19-tabos-1994-cadence/report.md)。

## 2026-11-19 Tab5 98TAB5 原版指令批量对照

原版 98TAB5 1.3.0 `ea4fb088…`、标准化 Flash `35c63632…`，固定 Device
Service 1.99.4 `2e4ecb10`、esp-emu 1.1.0 `633a35f9…` 及 GT911/ILI9881C。
三次各 50 秒的无卡冷启都从 `0x10000` 加载原版应用，DSI 连接后均无
完整帧。默认和显式 50,000 指令批量各软件复位 26 次，完整 UART 全部
122,376 字节相同。仅 P4 显式降到 5,000 后软件复位 56 次，前两轮的全部
UART 字节是该轮前缀。C6 使用默认值，每轮均无调试连接和 ELF，ZIP 与
清理通过。此次对照的无卡冷启为 FAIL，有盘、输入及真机未运行。Burner 未提交。
[三次原版串口和清理对照](https://github.com/m5agent/agent-work-logs/blob/ffa88250dcdf6c8292b3e7b14418ac4b7768bcf6/records/esp-emulator/2026-11-18-native-littlefs-http-diagnostics/followups/2026-11-18-98tab5-cpu1-panic/followups/2026-11-19-98tab5-1994-instruction-batch/report.md)。

## 2026-11-19 UIFlow2 WebREPL 断开方向回放

用 CoreS3 原版 `5847a2bc…`、尾部补齐 `480ca4a2…`、原生 Xtensa
`5ce7d9f5…` 产生的三份留存抓包，分别通过隔离 Device Service 1.99.3
`2a7f979c` 和 1.99.4 `a1066b0d` 的会话查询，并在 Chromium 历史页读取。
抓包 SHA 分别为 `3db861ec…`、`daf94a11…` 和 `af166eb9…`。

未绑定记录的最近一次断开为对端先发 TCP FIN。已登记记录完成 5 次文本
心跳，设备发起的控制帧 Ping/Pong 往返为零，设备先发 TCP FIN 时
仍有 4 个设备 Ping 未匹配到 Pong。重连记录中，当前连接计数与上一条
连接的关闭方向和未回应 Ping 分开显示。旧字段与 HTTP 读取行为保持兼容，
新字段在 API 和 Chromium 一致。此轮为原始虚拟设备证据回放，隔离服务
和浏览器均已退出，无活动租约。
[三份抓包、API 回读与 Chromium 验证](https://github.com/m5agent/agent-work-logs/blob/6b9273681772d6c9ca2a826d632bb72a603d4b99/records/esp-emulator/2026-11-14-uiflow-cloud-websocket/followups/2026-11-19-webrepl-close-observation/report.md)。

同日主机匿名探测得到有效 HTTP 101，随后收到一条应用错误消息和 TCP EOF。
该探测只覆盖匿名入口。当前云端已登记通道的复验需可安全使用的独立测试身份
或 staging，服务端 Pong 修复仍待验收。Burner 未提交。

### 常驻更新与读回

macOS 工作台及审核 Device Service 已部署 `2e4ecb10`，两处 OpenAPI 字节
与 1.99.4 一致，工作台诊断模块与发布提交一致。两处分别保留 55 和 98 个历史
会话，已验证原生运行时及相关资产。Reviewer 0.31.1 就绪，核对 134 条历史
审核和 4,428 个证据及历史尝试文件，活动租约及待对账创建均为零。专用 Linux
Worker 保留封存版 1.99.3，既有 Core2 与 ADV 档案继续就绪。常驻取证覆盖
API、页面资产和历史读回，应用行为证据来自上面的隔离回放。

## 2026-11-19 AtomS3 原版实体键与时长

同一原版 Spirit Level 1.0.0 在原生 AtomS3 上收到实际 GPIO41 边沿。
固定 +0.75 g 输入由来宾通过 MPU6886 读回，无按压时保持 +36.9°。
短按依次切换 BUBBLE、TUBE、ANGLE 并返回。旧 API 的配对请求目标为 600
毫秒，实际边沿间隔 611.131 毫秒，看到 `ZERO SET` 和 −0.0°。
首轮脚本曾把负号零误判为未归零，保留原始记录和独立的像素核验。

Device Service 1.99.3 的按键请求各自发出一次，旧原生运行时可执行文件
`04abc3ba…` 沿用。600 和 610 毫秒均有 GPIO41 按下和释放，倾角保持 +36.9°。
700 毫秒归零，保持校准时的倾角读 −0.0°，回正读 −36.9°。2200 毫秒
观察到 `ZERO SET`，另一次 2350 毫秒观察到 `ZERO RESET`。复位后回正的
画面恢复到原始基线。保留各次时长、实际边沿、画面和同会话 ZIP。断电
持久性、真机及浏览器未验。Burner 未提交。
[实际按键与时长对照记录](https://github.com/m5agent/agent-work-logs/tree/7e9a2c948b12c26cba272cba10279199002196e4/records/esp-emulator/2026-11-18-atoms3-m5unified-display-init/followups/2026-11-19-atoms3-235-f12-paired-baseline/followups/2026-11-19-atoms3-235-native-gpio-candidate/followups/2026-11-19-atoms3-235-reviewer-029-standard/followups/2026-11-19-atoms3-spirit-gpio41-hold-timing)。

隔离 Reviewer 0.29.1 用同一原版保存快照执行。启动和画面检查通过，
实际按键请求为单击及 600、2200 毫秒长按，分别记录完整的 GPIO41 边沿。
标准审核仍为 `SIM_PARTIAL / E_INTERACTION_CLAIM_PARTIAL`，按键回执和
画面变化未提升为归零或复位断言。核对同一应用字节、同会话 ZIP、停止历史、
Flash 释放和零活动租约。平台回归 2,494 项中跳过 10 项。
[保存快照的按键投递与来宾证据](https://github.com/m5agent/agent-work-logs/tree/573c2f1cfdad463abc30c68866e8fd71c4e5a471/records/esp-emulator/2026-11-18-atoms3-m5unified-display-init/followups/2026-11-19-atoms3-235-f12-paired-baseline/followups/2026-11-19-atoms3-235-native-gpio-candidate/followups/2026-11-19-atoms3-235-reviewer-029-standard/followups/2026-11-19-atoms3-spirit-reviewer-0291-typed-delivery)。

### 原版校准与清除状态的冷启动复验

同一原版在 Device Service 1.99.3（`2a7f979c`）的三个独立 AtomS3
来宾执行归零、清除和读回。来宾一以 MPU6886 的 +0.75 g 倾角得到
+36.9°，无按压对照读数不变。700 毫秒按键归零后，先保存同会话 ZIP，
再普通停止、读取保留的完整 Flash 并释放。运行时和停机读回逐字节一致。

来宾二通过普通固件导入使用这份完整 Flash，启动后未按键。平放和相同
倾角分别显示 −36.9° 和 −0.0°。发出 2350 毫秒按键复位后，平放恢复 +0.0°，
相同倾角恢复 +36.9°。再次按相同顺序保存和停止。来宾三独立导入清除
后的镜像，未按键即读到同样的清除状态。

独立检查验证 NVS 页、条目和应用偏移 blob 的 CRC。校准和清除的停机
镜像仅 NVS 内 82 字节不同，首个偏移分别是 36.8699° 和 0°，完整 OTA0
与原版逐字节一致。三个来宾退出，全部可写 Flash 与租约释放。这是
virtual-device validation，物理断电、浏览器和新的 Reviewer 判定未运行。
Burner 未提交。
[三次冷启动、停机导出及 NVS 读回](https://github.com/m5agent/agent-work-logs/tree/f964a5632933ceef050f93cf534f1f3e41508aaf/records/esp-emulator/2026-11-18-atoms3-m5unified-display-init/followups/2026-11-19-atoms3-235-f12-paired-baseline/followups/2026-11-19-atoms3-235-native-gpio-candidate/followups/2026-11-19-atoms3-235-reviewer-029-standard/followups/2026-11-19-atoms3-spirit-reviewer-0291-typed-delivery/followups/2026-11-19-atoms3-typed-input-resident/followups/2026-11-19-atoms3-spirit-cold-nvs)。

### 原版来宾的长按采样

同一原版和原生运行时以被动观察器记录 GPIO41 输入寄存器、来宾毫秒值
及应用释放分支实际比较的无符号时长。约 276 万次来宾毫秒写入与 GPIO
读取配对。五次原版请求的比较值分别为 588、597、690、2188、2340 毫秒，
对应请求 600、610、700、2200、2350 毫秒及保持读数、保持读数、归零、
归零、复位。五次试验的去抖计入约 10 毫秒，并按最后一次按住采样结算。

同组无观察器对照的五张结果帧与观察轮逐字节一致。另一次无观察器在 610
毫秒归零，临界结果随来宾采样时序变化。保存原版身份、按键、原生与
来宾计时、实际画面和 ZIP，全部会话已结束。新的标准 Reviewer 流程和
物理按键未执行。Burner 未提交。
[来宾采样、释放比较值及无观察器对照](https://github.com/m5agent/agent-work-logs/tree/00860c1d0c4ab0c1a61429434357a9fc020041f8/records/esp-emulator/2026-11-18-atoms3-m5unified-display-init/followups/2026-11-19-atoms3-235-f12-paired-baseline/followups/2026-11-19-atoms3-235-native-gpio-candidate/followups/2026-11-19-atoms3-235-reviewer-029-standard/followups/2026-11-19-atoms3-spirit-gpio41-hold-timing/followups/2026-11-19-atoms3-spirit-level-guest-clock)。

### 常驻服务和 API 回读

工作台和审核后端已由 `2a7f979c` 提供 Device Service 1.99.3，
两处均读回该版本的 OpenAPI，保留 55 和 98 条设备历史。Reviewer
`3a45e3d` 用系统 Python 3.9.6 启动，API 0.29.1 就绪并连到本机
Darwin 后端，130 条审核历史及抽样 ZIP 通过回读。上面的原版执行
来自同代码和原生二进制的隔离会话。常驻验收核对启动、API 和原有证据。
Burner 未提交。
[两套常驻服务、审核进程及历史证据回读](https://github.com/m5agent/agent-work-logs/tree/e2fa44a27d67661454813ac5202f863d6f3fdc60/records/esp-emulator/2026-11-18-atoms3-m5unified-display-init/followups/2026-11-19-atoms3-235-f12-paired-baseline/followups/2026-11-19-atoms3-235-native-gpio-candidate/followups/2026-11-19-atoms3-235-reviewer-029-standard/followups/2026-11-19-atoms3-spirit-reviewer-0291-typed-delivery/followups/2026-11-19-atoms3-typed-input-resident)。

## 2026-11-19 AtomS3 原版面板探测

独立 Device Service 1.99.2（`f12b15fb`）分别导入 Spirit Level、Motion Face 和
Pocket Clock 原版。旧原生运行时 `38549673…` 上三款各观察 60 秒和 30 张全黑帧，
持续读 MPU6886，未产生硬件显示 SPI 传输或面板命令。同板官方 UIFlow2 正对照
正常出帧。Spirit 首轮观察脚本曾误要求可选的 UART 应用偏移日志，原始回执保留
`REVIEW`，解码帧、原版身份和总线观测均可独立复核。
[三份原版与官方正对照基线](https://github.com/m5agent/agent-work-logs/blob/75d8c6886b66bdc5e4e0203e4ce55e0c22f7bfb3/records/esp-emulator/2026-11-18-atoms3-m5unified-display-init/followups/2026-11-19-atoms3-235-f12-paired-baseline/README.md)。

原生补丁 `0232` 将 C123 面板接到 GPIO 三线探测。候选 `04abc3ba…` 以同样的
会话入口启动三份未改动的原版。面板先收到 GPIO 上的 `0x04`，再经 GP-SPI
收到 `SWRESET`、`SLPOUT` 和像素写入。Spirit 的 LEVEL/BUBBLE、Motion 的 CAT、
Pocket 的启动界面分别在会话进入 `running` 后约 2.07、2.06、2.04 秒采到。
两次相反的 0.75 g 输入经过来宾 MPU6886 读回，Spirit 界面显示 −36.9° 和
+36.9°，Motion 的角色画面变化。Pocket 进入 Wi-Fi 设置页，配网未执行。
官方 UIFlow2 正对照读回与旧运行时字节相同的画面。会话 ZIP、停止后的历史及
租约和可写 Flash 释放均已核对。物理面板、浏览器和 AtomS3 USB CDC 未验。
显式 GC9107 路径也用 Spirit 原版验收，观察到该面板的 FE/EF/B0 初始化与
同样的 BUBBLE 姿态响应。Motion 和 Pocket 的本轮结果限默认 ST7735S。
全量平台回归共 2,492 项，跳过 10 项。Burner 未提交。
[原版、输入、面板变体及同会话清理记录](https://github.com/m5agent/agent-work-logs/blob/5f89d48f7bceccfcd54baaf57f29b8296e7df4a1/records/esp-emulator/2026-11-18-atoms3-m5unified-display-init/followups/2026-11-19-atoms3-235-f12-paired-baseline/followups/2026-11-19-atoms3-235-native-gpio-candidate/README.md)。

### 原版复审与常驻交付

隔离 Reviewer 0.29 用相同原版保存快照复审 Spirit Level。历史 `/wait` 的 HTTP
408 变为 HTTP 200 且 `ready=true`，`boot_and_ui` 为 PASS。约 60 秒观察
采到 13 帧，并保留实际 BUBBLE 画面及同会话 ZIP。综合结果仍为
`SIM_PARTIAL / E_INTERACTION_CLAIM_PARTIAL`。作者要求按住屏幕 0.6 秒后归零，
审核解析为触摸长按。这块板由 GPIO41 实体按键接收屏幕按压，实际长按归零未验。
[原版保存快照审核和就绪证据](https://github.com/m5agent/agent-work-logs/tree/f61d29042c7bee5ff2ed16719fae510218237bfa/records/esp-emulator/2026-11-18-atoms3-m5unified-display-init/followups/2026-11-19-atoms3-235-f12-paired-baseline/followups/2026-11-19-atoms3-235-native-gpio-candidate/followups/2026-11-19-atoms3-235-reviewer-029-standard)。

两套常驻 Device Service 已切换至 `c25fdfc9` 和同一签名候选运行时。工作台与
审核后端分别保留 55 和 98 条历史会话，均返回精确的 OpenAPI 1.99.2。
Reviewer 0.29 恢复就绪，130 条审核历史和抽查证据保持一致。常驻回读核对
运行时签名和启动绑定，原版来宾测试来自独立同版本运行时。
[#235 原生显示问题](https://github.com/m5agent/m5stack-esp-emulator/issues/235)已按原版出帧证据关闭。
Burner 未提交。
[常驻签名、两处 API 回读及历史保留回执](https://github.com/m5agent/agent-work-logs/tree/8f5e28e909dc4299c2f5569a8c84373d05b6c360/records/esp-emulator/2026-11-18-atoms3-m5unified-display-init/followups/2026-11-19-atoms3-235-f12-paired-baseline/followups/2026-11-19-atoms3-235-native-gpio-candidate/followups/2026-11-19-atoms3-235-native-resident)。

## 2026-11-19 Cardputer ADV Flash 容量结构化归因

原版 16 MiB 合并 BIN 在 Device Service 1.99.1（`c9ec0f27`）的组合和导入
接口均返回 `409 firmware_flash_contract_mismatch`。从旧库存尝试创建会话
也在分配租约前被拒绝。Reviewer 0.28 保留 `E_STATIC` 和文字结论，
详情读不到结构化容量。

Reviewer 0.29（`69386c6`）经系统 Python 3.9.6 对同一原版走标准保存快照。
详情和证据中的 `static_effective.admission` 绑定原 BIN SHA、目标板型及
组合阶段，记录 `firmware_target_incompatible`，读取设备 8,388,608 字节、
需求 16,777,216 字节和两个原始容量依据。任务保持 `failed / E_STATIC`，
无来宾或租约。官方 8 MiB UIFlow2 正对照通过同一 Device Service 普通会话，
取得实际 240×135 非黑画面，已核对 ZIP 并释放 Flash 和租约。Burner 未提交。
[原版拒绝、结构化回执和官方正对照](https://github.com/m5agent/agent-work-logs/blob/4dd757e4c041a3e981a334989cc1cc604de79474/records/m5stack-esp-emulator/2026-11-17-cardputer-adv-16mb-flash-intake/followups/2026-11-18-cardputer-adv-flash-capacity-current/followups/2026-11-19-cardputer-adv-structured-flash-admission/README.md)。

### 本机更新与问题关闭

审核主分支和本机 Reviewer 已更新为 0.29.0，系统 Python 3.9.6 启动后
`/api/ready` 返回 HTTP 200。130 条审核历史和抽查证据 ZIP 核对一致。
两处 Device Service 返回精确的 OpenAPI 1.99.1。[#234](https://github.com/m5agent/m5stack-esp-emulator/issues/234)
已按原问题的准入条件验收并关闭。
[常驻回读、历史镜像复验及关闭状态](https://github.com/m5agent/agent-work-logs/blob/6821f1ddb645cf0f9a065f118290b6a7f75599b6/records/m5stack-esp-emulator/2026-11-17-cardputer-adv-16mb-flash-intake/followups/2026-11-18-cardputer-adv-flash-capacity-current/followups/2026-11-19-cardputer-adv-structured-flash-admission/followups/2026-11-19-reviewer-029-structured-flash-admission-resident/README.md)。

## 2026-11-19 Reviewer 磁盘容量归因与同任务恢复

同一份 Cardputer ADV MP3 Player v1.0.0 原版 BIN `c5918ff9…` 通过标准
`/snapshots` 在独立 Device Service 1.99.3（`2a7f979c`）复审。仅在隔离实例
提高实际磁盘预留，源 BIN 上传在存储分配前返回 `507 storage_exhausted`。
Reviewer 0.31.0 返回 `service_error / SIM_PARTIAL / E_INTERNAL`。0.31.1
返回 `E_SIM_STORAGE_EXHAUSTED`，详情和 `emulator-failure.json` 保留
`artifact_upload`、可用和所需字节以及保留空间，固件功能标记为未评估。
两次拒绝均未写入原版制品，也未分配来宾。

使用同一原版另对组合和会话请求设置针对性的隔离预留。两个请求都经过真实的
Device Service 磁盘守卫，返回 `507 storage_exhausted`。Reviewer 分别记录
`firmware_composition` 和 `session_admission`。后者经原 Worker 对账为
`not_created`，两个对照均无来宾、活动租约或待对账记录。

恢复普通预留并挂载同一份 FAT32 夹具，通过 `/retry` 重跑同一子任务。原父任务、
BIN 及之前的失败证据通过读回。来宾的按键使 SPI SD 新增 54 个完整读取块。
原生运行时 `04abc3ba…` 的同会话 ZIP 含 1,651,712 字节 PCM，两个播放断言
窗口实测 522.792 Hz 和 522.582 Hz。终态为 `done / SIM_VERIFIED`，可写 Flash、
活动租约和待对账创建均已释放。此轮为 virtual-device validation，真机未执行。
Burner 未提交。
[原版三阶段拒绝与同任务恢复记录](https://github.com/m5agent/agent-work-logs/blob/e028a347a3779cd4d756499ba818fef2168ae2ce/records/firmware-review-service/2026-11-09-cardputer-adv-mp3-startup/followups/2026-11-19-storage-admission-507/report.md)。

### 常驻更新与读回

审核主分支和常驻 Reviewer 同步为 `883ccf08`，OpenAPI 为 0.31.1。两个
Darwin Device Service 及专用第 1 代 Linux Worker 都读回同一份 1.99.3 OpenAPI。
Core2 和 ADV 两个现有档案继续就绪，两个停止会话的证据逐项核对一致。134 条
历史审核、2 条独立快照和 4,428 个证据及历史尝试文件完好。常驻验收核对
就绪、进程与留存历史，三阶段拒绝和同任务恢复来自隔离实例。

## 2026-11-19 Linux 网关闭合 stdin 复验

同一无网卡 Linux VZ、原版 CardputerDict 0.6.4、同一份 FAT32 字典及同一 Reviewer
做标准保存快照对照。基线 `1939e398` 的外层网关在 FD 0 关闭时取得保护 FD 0，
内层因不合法的交接描述符拒绝启动。审核返回 `service_error / E_SIM_STARTUP_FAILED`，
证据包含失败路径的资源回收。

候选 `4216d548` 仍从相同的关闭 stdin 条件启动，仅把需要交接的低位描述符复制到
标准流以上。真实内层取得不同的合法 FD 并通过已有身份及许可校验。拒绝对照保留
校时、阻断发音连接。放行轮完成可信 TLS、10,605 字节 MP3 缓存及 84,992 字节 PCM，
审核返回 `done / SIM_VERIFIED`。两轮同会话 ZIP、PCAP、Flash、租约和隔离网络清理
均已核对。Burner 未提交，常驻 Linux 接入未验证。
[关闭 stdin 的原版对照证据](https://github.com/m5agent/agent-work-logs/blob/def9dc0370258483b4ead5cff64c7cc3c2ebf6b4/records/esp-emulator/2026-11-18-native-review-data-plane/followups/2026-11-19-linux-gateway-closed-stdin/README.md)。

### 本机常驻更新

macOS 工作台和审核后端均更新为 Device Service `981fdcdf`。两个实例正常接收租约，
读回同一份 OpenAPI 1.99.0 文档，并核对原有 153 条会话和各自的运行时。Reviewer
`f0101b6` 重连 macOS 后端后，就绪检查返回 HTTP 200，129 条审核记录与抽查证据保持一致。
Linux 网关的放行和拒绝证据来自独立虚拟机，常驻 Linux 路由未运行。Burner 未提交。
[本机切换与独立回读](https://github.com/m5agent/agent-work-logs/blob/0364fb870dfbe0a844a7e500627069d2f8846dae/records/esp-emulator/2026-11-18-native-review-data-plane/followups/2026-11-19-linux-gateway-closed-stdin/followups/2026-11-19-resident-199-gateway-low-fd/README.md)。

## 2026-11-19 CardputerDict ADV 原版标准发音复审

同一原版 ADV 0.5.0 在旧 Reviewer 两种保存快照模式均于创建会话前返回
`E_CARDPUTER_PRONUNCIATION_INCOMPATIBLE`。早期候选可以建会话，输入接口均确认，
但没有 DHCP 或 DNS 流量。加入词典页就绪检查后仍复现。对照板载键盘与实际
界面确认 ADV 的 Fn 使用 `compose`，旧输入序列套用了初代 `menu`。

最终候选 Reviewer `e7e32f19` 绑定板型、原版及规范化 Flash，先从新帧确认原版
词典页，再用 ADV 的 Fn。隔离 Linux VZ 中，标准保存快照放行轮完成了
`done / SIM_VERIFIED`、可信 TLS、10,605 字节 SD 缓存和 84,992 字节数码 PCM。
拒绝对照完成校时，发音连接、缓存和 PCM 均受限，返回
`E_CARDPUTER_PRONUNCIATION_POLICY_DENIED`。同一候选的初代 Cardputer 0.6.4 正常通过。
三轮均已核对成对 ZIP 的 PCAP，实测三次校时及两次可信 TLS，与宿主逐字节匹配。
停止后可写 Flash 和租约均释放，Burner 未提交。
[原版 ADV 放行、拒绝与初代兼容证据](https://github.com/m5agent/agent-work-logs/blob/090bc391d75dcecc69880a26ba800ba8a8785811/records/esp-emulator/2026-11-17-cardputerdict-tab5-coordinates/followups/2026-11-18-cardputerdict-adv050-lookup/followups/2026-11-18-cardputerdict-adv050-https-audio/followups/2026-11-19-cardputerdict-adv050-standard-pronunciation/README.md)。

首次本机切换在系统 Python 3.9.6 导入类型注解时失败。自动回滚恢复了 Reviewer
0.27，129 条审核历史与抽查证据再次匹配。修订 `37d7675` 使用延迟求值的注解，
已用同一个系统解释器在独立 macOS 服务验证实际 `/api/ready` 返回 HTTP 200，
以及 301 项审核服务测试。该精确源码再次通过隔离 Linux 的 ADV 放行、拒绝和初代放行，
两轮播放分别取得 84,992 字节一致 PCM。随后本机成功切换至 Reviewer 0.28.0，
重新核验 129 条历史、抽查 ZIP、两个 Device Service 角色及其 OpenAPI 1.99.0。
本机仍通过 macOS Worker 提供服务，常驻 Linux 路由待验。Burner 未提交。
[Python 3.9 回滚、精确 Linux 复验与本机 0.28 回读](https://github.com/m5agent/agent-work-logs/blob/679b5cbaa2ef1dccf17c2fea7b1477d3b9388235/records/esp-emulator/2026-11-17-cardputerdict-tab5-coordinates/followups/2026-11-18-cardputerdict-adv050-lookup/followups/2026-11-18-cardputerdict-adv050-https-audio/followups/2026-11-19-cardputerdict-adv050-standard-pronunciation/followups/2026-11-19-reviewer-028-adv-resident-python39/README.md)。

## 2026-11-19 macOS Reviewer 接入隔离 Linux 的 ADV 原版复审

macOS 系统 Python 3.9.6 运行 Reviewer 0.28.0（`37d7675`），经仅绑定回环的
认证 Virtio VSOCK 接入无网卡 Linux 来宾的 Device Service 1.99.1（`c9ec0f27`）。
错误或缺失认证返回 401，超出试验路由或固件范围的请求返回 403。
首轮在提交审核前因取证脚本的名称冲突中止，证据已保留。修订脚本在相同服务
和原版 CardputerDict ADV 0.5.0 上执行两次标准保存快照干跑。

放行轮返回 `done / SIM_VERIFIED`，通过可信 TLS 下载，取得 10,605 字节
SD 缓存与 84,992 字节 I²S PCM。拒绝轮完成 DNS 和校时，目标 HTTPS
端口不在许可范围内，返回 `E_CARDPUTER_PRONUNCIATION_POLICY_DENIED`，
没有缓存或播放。两轮审核与 Device Service 的 ZIP 中 PCAP 和 PCM
逐字节对照一致，宿主和来宾匹配两次校时与一次 TLS 事务。两轮租约归零，
已核对可写 Flash、QEMU、网关、桥接监听和虚拟机释放。常驻路由仍为 macOS，
Linux 持久卷和故障恢复需在实际部署中验证。Burner 未提交。
[两次标准复审与跨系统证据](https://github.com/m5agent/agent-work-logs/blob/95ce5f45d12c7d8ba57bac2c25c340a2d401fc11/records/esp-emulator/2026-11-17-cardputerdict-tab5-coordinates/followups/2026-11-18-cardputerdict-adv050-lookup/followups/2026-11-18-cardputerdict-adv050-https-audio/followups/2026-11-19-cardputerdict-adv050-standard-pronunciation/followups/2026-11-19-reviewer-028-adv-resident-python39/followups/2026-11-19-cardputerdict-adv050-macos-reviewer-linux-worker/README.md)。

## 2026-11-19 macOS Reviewer 与 Linux 同卷冷启动

macOS 系统 Python 3.9.6 的 Reviewer 0.28.0（`37d7675`）经同一个认证 VSOCK
入口连接 Device Service 1.99.1（`c9ec0f27`）。两次无网卡 Linux 来宾启动复用
同一个独占状态卷。三个 Reviewer 进程依次使用同一 SQLite 和后端地址，Worker
身份保持一致，代次依次为 1、2、3。

第一轮原版 CardputerDict ADV 审核持有真实 QEMU、可写 Flash、已交接网关和
创建日志。终止独立 Reviewer 后，宿主确认旧虚拟机停止并撤销其桥接与出站代理。
后继来宾在无停机回执时拒绝回收，原审核返回 `E_SERVICE_RESTART`，重试返回
HTTP 409，旧租约、Flash 和 PCAP 保留。提供独立控制器的只读回执后，旧租约、
Flash 和待处理创建意图被释放。历史日志与 PCAP 逐字节一致。

同一原版的保存快照重试返回 `done / SIM_VERIFIED`，取得 10,605 字节
MP3 缓存、84,992 字节 PCM，并匹配两次校时和一次 TLS 事务。独立重读四份
证据 ZIP 和退出回执后确认两轮来宾资源与桥接均释放。初次取证脚本问题单独保留。
本轮为隔离演练。常驻路由、宿主断电和 Reviewer 0.29 的同卷路径待验，Burner 未提交。
[冷启动拒绝、授权恢复及原版重试](https://github.com/m5agent/agent-work-logs/blob/e9d18d4c1a78323d1060ae47cf39b0d3d01cd52a/records/esp-emulator/2026-11-17-cardputerdict-tab5-coordinates/followups/2026-11-18-cardputerdict-adv050-lookup/followups/2026-11-18-cardputerdict-adv050-https-audio/followups/2026-11-19-cardputerdict-adv050-standard-pronunciation/followups/2026-11-19-reviewer-028-adv-resident-python39/followups/2026-11-19-cardputerdict-adv050-macos-reviewer-linux-worker/followups/2026-11-19-cardputerdict-adv050-cross-host-cold-recovery/README.md)。

### Reviewer 0.29 同卷复验

以系统 Python 3.9.6 实际运行本机已发布的 Reviewer 0.29.0（`69386c6`），连接
隔离 Linux Device Service 1.99.1（`c9ec0f27`）。两次启动复用同一独占状态卷和
认证后端地址，Worker 代次依次为 1、2、3。标准复审依次返回 202、409、202。
无回执轮保留旧租约、Flash、创建意图与 PCAP。只读停机回执获准后释放旧资源，
旧 PCAP 和日志内容一致。同一原版重试返回 `SIM_VERIFIED`，取得 10,605 字节 MP3
与 84,992 字节 PCM。两台虚拟机、各转发进程及 Reviewer 都已退出，租约归零。
本机常驻仍连接 macOS Worker。生产 Linux 路由及宿主断电待验。Burner 未提交。
[Reviewer 0.29 同卷冷恢复证据](https://github.com/m5agent/agent-work-logs/blob/58d8a7e4af85547619812ce8905ae9d3351e68aa/records/esp-emulator/2026-11-17-cardputerdict-tab5-coordinates/followups/2026-11-18-cardputerdict-adv050-lookup/followups/2026-11-18-cardputerdict-adv050-https-audio/followups/2026-11-19-cardputerdict-adv050-standard-pronunciation/followups/2026-11-19-reviewer-028-adv-resident-python39/followups/2026-11-19-cardputerdict-adv050-macos-reviewer-linux-worker/followups/2026-11-19-cardputerdict-adv050-cross-host-cold-recovery/followups/2026-11-19-reviewer-029-cross-host-cold-recovery/README.md)。

## 2026-11-19 常驻 Linux 的 Core2 独立复审

在常驻 Reviewer 0.31.0（`1151dda0`）只开启 `core2_2048`。配置变化前后
核对同一个专用第 1 代 Linux Worker；Reviewer 重启后主后端和 Linux 就绪端点
都返回 HTTP 200。macOS 主后端与两个 Device Service 进程保持原身份，OpenAPI
仍为 1.99.3。

从历史原版 `41db3680` 通过标准 `/snapshots` 发出一次 HTTP POST，返回 202，
子任务实际绑定常驻 Linux 会话并读回组合 Flash `cd13c9bc`。13 个样本覆盖
60.058 秒，七次有效移动覆盖上下左右，终态为 `done / SIM_VERIFIED`。首个
右移动前的两份基线帧都显示棋盘已无合法右移，按规则跳过，后续右移实测成功。
严格的八次有效移动检查记录为 `PARTIAL`。

131 条既有审核和 2,818 个证据文件在审核前后核对一致，源任务的 126 条事件
与 377 个文件也逐项一致。子任务保留独立证据，释放可写 Flash，活动租约与
待对账创建归零。常驻 Linux 入口继续就绪。此轮为 virtual-device validation，
设备测试中心未识别出已确认型号的 Core2，真机同 BIN 对照未执行。Burner 未提交。
[首次常驻 Core2 原版独立复审证据](https://github.com/m5agent/agent-work-logs/blob/0c5f6a50a9858051c2f5b9483d89b67ba447d093/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-19-reviewer-linux-snapshot-routing/followups/2026-11-19-installed-linux-worker-component/followups/2026-11-19-independent-saved-snapshot-clone/followups/2026-11-19-resident-core2-snapshot-canary/report.md)。

## 2026-11-19 常驻 Linux 的 CardputerDict ADV 独立复审

常驻 Reviewer 0.31.0（`1151dda0`）在同一个第 1 代 Linux Worker 上保留
`core2_2048`，并启用 `cardputer_adv_pronunciation`。主后端继续使用 macOS。
从 CardputerDict ADV 0.5.0 原任务通过标准 `/snapshots` 发出一次 POST，返回
HTTP 202。子任务以 `qemu-wifi` 运行于常驻 Linux，终态为 `done / SIM_VERIFIED`。
保存的原版 BIN `21b7a88e…`、组合 Flash `f517333f…` 与证据中的应用区一致。
Device Service 1.99.3（`2a7f979c`）使用原生 Xtensa 运行时 `1733f511…`。

同一会话在约 60.13 秒采集 13 个画面样本，并向来宾投递 18 步按键。数据面核对
DHCP、受控 DNS、SNTP 回复及 HTTPS/TLS 请求和回包。64 MiB FAT32 种子原先无
`hello.mp3`，停机后读得 10,605 字节缓存 `af59cee7…`。84,992 字节的
来宾扬声器 PCM `9be659af…` 在 API、审核专用 ZIP 与 Device Service ZIP
逐字节一致，独立读取到有符号 16 位峰值 7,051。

133 条历史审核和 2,858 个历史证据文件核对一致。源任务和 Core2 已有证据
继续可读，子任务的可写 Flash 已释放，活动租约和待对账创建归零。两个常驻
Linux 档案及 macOS 主后端就绪，三处 Device Service 返回同一版本的 OpenAPI。
这是 virtual-device validation。物理声学、真机及常驻拒绝对照留待分别验收。
Burner 未提交。
[原版发音、会话取证和常驻读回](https://github.com/m5agent/agent-work-logs/blob/b30b8535e1fdd462b83ee46e96ecb197476843d6/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-19-reviewer-linux-snapshot-routing/followups/2026-11-19-installed-linux-worker-component/followups/2026-11-19-independent-saved-snapshot-clone/followups/2026-11-19-resident-adv-snapshot-canary/report.md)。

## 2026-11-19 Reviewer 独立保存快照复审

以 Reviewer 0.31.0（`1151dda0`）和 Device Service 1.99.3（`2a7f979c`）经
已安装的第 3 代 Linux Worker，从一条真实原版 Core2 2048 终态生成独立
dry-run。首次 `POST /api/reviews/{job_id}/snapshots` 返回 HTTP 202 并新建一条
子任务。相同请求重放返回原子任务且新增入队数为零，同键改用另一组合法输入
返回 HTTP 409。重启隔离 Reviewer 后同键仍返回原子任务。

父任务的数据库行、17 条事件、49 个文件和原终态 Device 证据不变，原版本的
日常待审查询继续指向父任务。子任务绑定独立原生会话，核对了原版 `41db3680`、
组合 Flash `cd13c9bc` 和两份证据 ZIP。60.042 秒内覆盖四向共八次有效滑动，
结果为 `SIM_VERIFIED`。无新 macOS 主后端会话，子任务 Flash 已释放，无待对账
创建或活动租约。试点正常停机卸载。此轮为 virtual-device validation，Burner 未提交。

同一提交已进入 Reviewer 主线并装到常驻服务。升级回读保持原 SQLite 和 131 条
审核、批次、事件摘要及历史证据，新增关系表与待对账创建均为空。Reviewer
0.31.0 和 macOS 主后端就绪，Linux 就绪端点返回 `503 not_configured`。
工作台与审核后端的 Device Service OpenAPI 读回仍为 1.99.3。
[独立快照与原版 Core2 复审证据](https://github.com/m5agent/agent-work-logs/blob/dfcda24c90e76a544c1cf0a926d209c8889cb233/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-19-reviewer-linux-snapshot-routing/followups/2026-11-19-installed-linux-worker-component/followups/2026-11-19-independent-saved-snapshot-clone/report.md)。

## 2026-11-19 可重复安装的 macOS Linux 审核 Worker

从仓库中的 Swift 源码构建并签名 ARM64 VZ 运行器（`30ec2214`）。安装命令封存
已具备资格的 Linux 来宾输入、宿主控制器和运行器。两个新安装的不可变清单逐字节
一致（`b55a26ae`），分别生成新私有令牌和空结果卷。第二份只验证安装和预检。

首份安装通过认证启动，Reviewer 0.30.0（`b9426a2d`）经 Device Service 1.99.3
（`2a7f979c`）运行原版 Core2 2048 保存快照，应用与组合 Flash 摘要分别为
`41db3680` 和 `cd13c9bc`。13 个样本覆盖约 60 秒，八次有效滑动通过四个方向，
终态为 `done / SIM_VERIFIED`。原版 ZIP、审查创建绑定及原生终态证据均已核对，
macOS 主入口没有新会话，可写 Flash 已释放，租约归零。

首次正常停止后的紧接重启被本机端口预检误拒。已无监听，TCP 连接仍在
`TIME_WAIT`，旧预检未沿用桥接进程的 `SO_REUSEADDR`。修正后用原安装和原卷
启动第 2 代，同一 Worker 和历史会话可读，七个证据成员逐字节一致。两个代次
均有正常停机回执，试点 LaunchAgent 已卸载。本轮为 virtual-device validation，
常驻 Linux 分流尚待部署，Burner 未提交。
[安装、原版审核及重启证据](https://github.com/m5agent/agent-work-logs/blob/cfce482ec3234e7f30dd0fc1e4600856fed6e857/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-19-reviewer-linux-snapshot-routing/followups/2026-11-19-installed-linux-worker-component/report.md)。

## 2026-11-19 Linux 运行器意外退出与审核保护

在独立空卷上，Reviewer 0.30.0（`b9426a2d`）经认证的受监督 Linux Worker
和 Device Service 1.99.3（`2a7f979c`）运行原版 Core2 2048 保存快照。
故障前只有一个活动租约及一个已绑定的创建意图。已保存包含八个成员的原生
证据 ZIP，核对了可辨识棋盘、串口、`41db3680` 原版应用和 `cd13c9bc` 组合 Flash。

通过 `SIGKILL` 只终止该试点的 VZ 运行器。控制器将原卷隔离，撤下入口，
转发进程和监听均退出。宿主卷锁解除，但普通启动预检拒绝相同卷。没有正常
停机、强制停机回调或可信冷恢复回执。临时 LaunchAgent 已卸载，前一试点的
停机证据未变。

以同一 SQLite、入口及 Worker 绑定重启 Reviewer。Linux 就绪返回
`503 worker_unavailable`，待恢复原因是 `device_service_unavailable`，
重试返回 HTTP 409。原任务为 `service_error / SIM_PARTIAL / E_SERVICE_RESTART`，
原创建意图及证据保留，无新任务、无主后端请求。隔离卷仍保留旧租约条目，
16 MiB 可写 Flash 与故障前证据逐字节一致。资源释放与可信冷恢复待验证。
本轮为 virtual-device validation，
宿主断电未执行，Burner 未提交。
[运行器退出和审核保护证据](https://github.com/m5agent/agent-work-logs/blob/2176f8f59fe71c28bc4d6afcbbad7d9b6e07ec4e/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-19-reviewer-linux-snapshot-routing/followups/2026-11-19-routed-adv-and-create-recovery/followups/2026-11-19-core2-active-runner-exit/report.md)。

## 2026-11-19 托管 Linux 创建回复丢失恢复

第 4 代受监督 Linux Worker 通过 Device Service 1.99.3（`2a7f979c`）为
Reviewer 0.30.0（`b9426a2d`）创建原版 Core2 2048 会话。私有故障代理完整接收
HTTP 202，向 Reviewer 交付零字节。SQLite 留下绑定到该入口及 Worker 的创建
意图，会话 ID 尚未写入。来宾已运行，取回 2048 棋盘、串口和精确原版 Flash。

仅终止并重启隔离 Reviewer，保留同一 SQLite 和 Linux Worker，关闭新分流准入。
启动恢复通过认证 `reconcile-create` 找到同一会话，核对后停止并释放 Flash。
停止前后 ZIP 的棋盘帧和串口一致，五条此前的会话历史均保留。原审核保持
`service_error / SIM_PARTIAL / E_SERVICE_RESTART`，未创建重复会话，主后端调用
数和活动租约均为零。本轮未发起第二次复审，Linux 内核和宿主机持续运行。

两个第 4 代审核完成后，试点正常关机并卸载临时 LaunchAgent。持久卷保留六条
已停止会话。常驻 Reviewer 0.30.0 的主后端就绪，Linux 入口仍返回
`503 not_configured`。工作台和 Reviewer 的 Device Service OpenAPI 均与
1.99.3 一致。两轮均为 virtual-device validation，Burner 未提交。

## 2026-11-19 Reviewer 0.30 的 Linux ADV 原版分流

Reviewer 0.30.0（`b9426a2d`）经第 4 代受监督 Linux Worker 的认证入口，
以 Device Service 1.99.3（`2a7f979c`）执行 CardputerDict ADV 0.5.0 原版
（`21b7a88e`）保存快照 dry-run。标准重试接口返回 HTTP 202，实际创建记录
绑定到该 Linux Worker，macOS 主入口没有新会话。原版应用与 OTA 字节核对一致。

18 个实际输入步骤和 13 个样本覆盖约 60 秒，审核为 `done / SIM_VERIFIED`。
宿主与 Linux 转发日志的 SNTP 和 TLS 流量字节数与摘要一致，来宾 PCAP
独立确认了协议活动。SD 缓存读回 10,605 字节，三条证据下载路径返回相同的
84,992 字节 PCM。会话停止后，可写 Flash 已释放，待处理创建和活动租约归零。
清空 `admit` 后以同一 SQLite 重启，保存的一条审核、21 条事件和证据读回一致。
此轮为 virtual-device validation，Burner 未提交。
[原版 ADV 分流及 Core2 创建恢复取证](https://github.com/m5agent/agent-work-logs/blob/a791b691ff7c05811aef9b469a96eaa01daaecdc/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-19-reviewer-linux-snapshot-routing/followups/2026-11-19-routed-adv-and-create-recovery/report.md)。

## 2026-11-19 Reviewer 的 Linux 保存快照分流

Reviewer 0.30.0（`b9426a2d`）以系统 Python 3.9.6 启动一个独立审核进程，
连接两个不同的认证 Device Service 入口。主入口为 macOS，同版 1.99.3 的
Linux Worker 仅接收显式启用的原版 Core2 2048 保存快照。标准重试 API 返回
HTTP 202，实际会话创建记录绑定到 Linux Worker。原版应用字节核对一致，
八次有效滑动覆盖四个方向。两份证据 ZIP 校验通过，macOS 主入口没有新会话，
Linux 会话停止后保留历史、释放可写 Flash 并归零租约。

使用同一 SQLite 重启 Reviewer，原任务和 17 条事件逐项一致。关闭准入和测试
Linux 入口不可达时，主后端 `/api/ready` 均保持就绪，独立 Linux 就绪接口返回
503。恢复原批准入口后返回 200。本轮未在活动租约中切断第二入口。可配置的 ADV
分流在[第 4 代托管试点](#2026-11-19-reviewer-030-的-linux-adv-原版分流)随后独立复验。
Burner 未提交。

常驻 Reviewer 已更新到 0.30.0。主后端继续使用 macOS，`/api/ready` 返回 200，
Linux 独立接口返回 `503 not_configured`。更新前后 131 条审核及 SQLite 摘要
一致，抽查最早和最近的旧证据 ZIP 字节一致。工作台和审核后端的 Device Service
OpenAPI 均回读为 1.99.3。三个托管测试 Worker 代次已正常停机，临时入口已卸载。
[原版分流、创建绑定和就绪隔离证据](https://github.com/m5agent/agent-work-logs/blob/34a39d9d3bdde715f43eb2277765842ee4217c9f/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-19-reviewer-linux-snapshot-routing/report.md)。

## 2026-11-19 LaunchAgent 下的 ADV 原版发音复验

同一个 Linux Worker、持久卷和认证入口从第二代恢复到第三代。仅宿主转发
进程切换到已校验的 Python 3.13.15。Reviewer 0.29.2（`88ca2e3c`）经
Device Service 1.99.3（`2a7f979c`）执行 CardputerDict ADV 0.5.0
原版（`21b7a88e`）的标准保存快照 dry-run。原始应用分区与组合 Flash 已核对。

复验完成 DHCP、受控 DNS、SNTP 和可信 HTTPS。宿主和 Linux 转发日志中的
SNTP 请求、应答及 TLS 密文字节计数和摘要逐项一致。SD 缓存读回 10,605 字节，
三份独立导出的证据归档包含逐字节一致的 84,992 字节 PCM。原版结果为
`done / SIM_VERIFIED`，会话正常停止、可写 Flash 释放、活动租约归零。
保留第二代 Python 3.9 导入失败以及校时无回复的 `SIM_PARTIAL`。本轮为
virtual-device validation，未提交 Burner。
[同原版转发故障与复验](https://github.com/m5agent/agent-work-logs/blob/4985746c28f59a50fc9c2707ad9cf932f5c58ca9/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-19-linux-launchd-active-drain/followups/2026-11-19-adv-host-relay-python313/report.md)。

## 2026-11-19 LaunchAgent 下的 Linux 审核排空

在 macOS 用户 LaunchAgent 中运行隔离 Linux ARM64 Worker。首个托管进程中
Linux 确实启动，但宿主桥接未处理系统 Python 3.9 的 `socket.timeout`，认证入口
提前退出。该代未创建审核会话，核对零租约后取得原生正常停机回执。原隔离卷的
不确定状态和日志保留，普通启动仍禁止。修正后两个实际 Socket 对照通过。

新测试卷使用相同的签名 VZ 运行器和 Device Service 1.99.3（`2a7f979c`）。
Reviewer 0.29.2（`88ca2e3c`）开始原版 Core2 2048 审核，创建意图和租约已
绑定到原版会话。向实际 LaunchAgent 发送 `SIGTERM` 时有一个活动租约。后端
拒绝新建会话并返回 `503 worker_stopping`，现有会话状态和证据 ZIP 仍可认证
读取。原版标准 dry-run 完成 `SIM_VERIFIED`，已验证 Device Service 正常退出、
虚拟机正常关机、卷锁及桥接端口释放。运行期观察器在关闭连接时遇到瞬时断开，
最终停机状态由 LaunchAgent、VZ 和持久卷回执复验。

同一 LaunchAgent 目标重新启动后，宿主进程和 Linux 启动身份改变，Worker
身份、持久卷和认证入口一致。Reviewer 保持运行，从同一 SQLite 和 Device API
读回原任务、会话及证据。停机前与重启后的 ZIP 中七个载荷文件逐项一致，
无待处理创建意图、重复会话或活动租约。原版四向共八次有效移动。

第二代另跑同版 Reviewer 的原版 CardputerDict ADV。应用启动、DHCP 与获准
DNS 都有同会话证据，校时 UDP 请求没有回复。宿主转发进程使用系统 Python
3.9 导入 `dataclass(slots=True)` 时失败，HTTPS、SD 缓存和 PCM 未验证。
此轮保留 `SIM_PARTIAL`。修订候选显式使用已校验的 Python 3.13.15 执行转发，
隔离导入测试通过。工作盘低于现有来宾启动预留，修订后的原版端到端复验未运行。

两代 Worker 均正常停机，两个审核会话保留，临时 LaunchAgent 已卸载。
常驻 Reviewer 0.29.2 仍就绪并连接 macOS Worker，两个 Device Service 角色的
OpenAPI 1.99.3 已回读。正式路由切换、系统重启与未计划中断未验。未提交 Burner。
[活动排空、同卷读回及 ADV 失败对照](https://github.com/m5agent/agent-work-logs/blob/6db33a77280f0039824f300e4f7a6a2da6c79797/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-19-linux-launchd-active-drain/report.md)。

## 2026-11-19 Core2 2048 棋盘底色识别

此前 Linux Worker 保留的原版 2048 Game 1.0 第八次向下拖动取得两张逐字节
一致的截图。Reviewer 0.29.1 的三个固定采样点都落在白色 `16` 字形笔画上，
导致稳定棋盘被误报为 `board_postcondition_unavailable`。原审核结论和证据保留。

Reviewer 0.29.2（`88ca2e3c`）改为每格从数字上、下各采三个底色像素。六点须
为同一种已知颜色，两张新截图须读出相同棋盘，再核对方向、合并及一次新增棋子。
实际发布候选代码回放 54 张原始 PNG，三轮四向均通过。上述失败帧识别出
合并后的 `16` 和合法新增的 `4`，未知颜色、底色不一致、两帧棋盘不同仍拒绝。
系统 Python 3.9.6 的 306 项 Reviewer 测试通过。OpenAPI 0.29.2 更新上述断言说明。

以同一发布候选和 Device Service 1.99.3（`2a7f979c`）在隔离 macOS 原生
Core2 会话复审原版。匹配引导组件与原应用 SHA-256 不变。应用就绪后在 60 秒
窗口取得 13 次画面采样，独立核验八次合法移动覆盖四向，返回 `SIM_VERIFIED`。
该轮最高棋子为 `8`，字形 `16` 由先前原始画面回放覆盖。停机前保存证据 ZIP，
停机后会话历史保留、可写 Flash 释放、租约归零。未提交 Burner。

常驻 Reviewer 更新到 0.29.2，`/api/ready` 返回就绪。更新前后 131 条审核及
SQLite 批次、事件和任务摘要一致，抽验最早和最近的证据 ZIP 字节一致。
审核后端仍为 macOS Device Service，工作台及审核后端提供的 OpenAPI 同为 1.99.3。

实机对照未运行。测试台未发现可用的实体 Core2 或触摸执行装置。
[原始帧对照及原版复审证据](https://github.com/m5agent/agent-work-logs/tree/da9b7869d1bea1a8a32dfe02a317b2baab0ebc99/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-19-linux-managed-worker-two-originals/followups/2026-11-19-core2-2048-glyph-overlap)。

## 2026-11-19 Linux 受监督审核 Worker 重启

使用 Reviewer 0.29.1（`3a45e3dd`）和 Device Service 1.99.3（`2a7f979c`），
在隔离的无网卡 Linux ARM64 虚拟机上执行两份原版的标准保存快照干跑。
CardputerDict ADV 0.5.0（`21b7a88e`）取得可信 HTTPS、10,605 字节 MP3
缓存及 84,992 字节 I²S PCM。随后来宾在同一持久卷上正常停启，Worker 身份一致、
代次递增，上一代 Device Service 注册表为 `drained`。重启期间宿主桥接保持
监听，以 HTTP 503 报告未就绪。
Core2 2048 1.0（`41db3680`）按原版应用和匹配的引导组件组合，在重启后确认
上、下、左、右共八次有效棋盘变化。两个任务均为 `done / SIM_VERIFIED`。
独立 Reviewer 正常重启后，从原 SQLite 读回两条审核、36 条事件和相同证据清单。

首个测试卷的第二次关机读到截断的 virtiofs 命令 JSON，未取得正常停机回执。
控制器确认隔离虚拟机已强制停止并封存测试卷，后续普通启动被拒绝。
修订候选改用每代独立的关机指令。另建测试卷后再次通过原版 ADV 审核，随后
确认 Device Service 正常退出、虚拟机正常下电、监听关闭及独占锁释放。
第二个宿主监督进程接回同卷和同一个回环入口，Worker 身份不变、代次递增。
从 API 重新下载上一次 ADV 会话，15 个 ZIP 载荷文件的长度和 SHA-256 全部一致。
第二轮 Core2 原版的八次拖动均由控制器接受，上下左右各至少有一次棋盘变化
通过审核断言。最后一次向下拖动的两张新截图完全一致，但原审核器的三个采样点
均落在白色数字 `16` 上，无法识别这一格的底色。原记录保留七次确认和
`SIM_PARTIAL / E_CORE2_2048_MOVES_PARTIAL`。
同配置标准重试通过八次有效移动，保存首轮全部 41 个证据文件。Reviewer 再次
正常重启后读回两条审核及 52 条事件。两代 Device Service 都以零租约正常退出，
都取得虚拟机正常停机回执。最终确认桥接监听关闭、持久卷独占锁释放。

常驻 Reviewer 0.29.1 就绪，仍使用 macOS Worker。工作台和审核后端对外提供的
Device Service OpenAPI 均与 1.99.3 发布合同逐字节一致。同卷活跃故障恢复、
系统重启和常驻路由切换仍需按部署路径验收。
本轮为 virtual-device validation，真机和 Burner 未运行。
[同卷重启、两份原版及失败对照](https://github.com/m5agent/agent-work-logs/tree/a325a930fb3c8a2afcd6bb084384f38383de3be6/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-19-linux-managed-worker-two-originals)。

## 2026-11-19 Linux 控制器的持久卷独占

在隔离 Linux VZ 的同一原版审核租约存活期间，第二个控制器以同路径或别名抢占持久卷
均先于启机被拒。宿主拒绝重用旧虚拟机身份与把停机回执移到另一卷。后继 Linux
在启动服务前拒绝可写恢复卷上的匹配回执及指回该卷的符号链接，原历史、网关记录、
抓包和可写 Flash 的字节均未改变。

同一后继来宾无回执时返回 409，宿主独立只读回执可终结原会话并重跑同一
CardputerDict 原版至 `SIM_VERIFIED`。保留旧 PCAP，取得实测 MP3 及 PCM，
所有测试租约释放。生产路由和跨宿主卷独占未执行。Burner 未提交。
[卷独占、回执拒绝及同原版复验](https://github.com/m5agent/agent-work-logs/blob/dc478cbfde28bfef3a7c0301c5c0f6d4552abb76/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-19-linux-active-cold-gateway-recovery/followups/2026-11-19-linux-active-cold-gateway-controller-receipt/followups/2026-11-19-linux-controller-volume-exclusivity/README.md)。

## 2026-11-19 Tab5 M5TabOS 原版时区与页面往返

同一原版 M5TabOS 0.9.1 在 Device Service 1.99 及 ST7123 的离线原生会话中，
八次输入均收到按下和释放确认，实际画面显示时区分别变更到 UTC−2:30、
UTC−3:30，再复原到 UTC−3:00。应用前进到地区网络设置页，选择不使用互联网，
随后返回原时区画面。保存同会话串口、已核验的 ZIP 及精确区域摘要。
较短间隔的首次对照中，第一个加号在控制器确认后仍未看到数值更新，
随后撤销的状态转换无法独立判定。两轮均完成清理，Burner 未提交。
后续结果分别见[连续触摸复验](#2026-11-19-tab5-m5tabos-原版连续触摸复验)
和[原版设置跨重启](#2026-11-19-tab5-m5tabos-原版设置跨重启)。
[原版按键、页面和漏响应对照](https://github.com/m5agent/agent-work-logs/blob/a85da77011371917a11ddcfd2a2ed16e875a5d8e/records/esp-emulator/2026-11-18-native-littlefs-http-diagnostics/followups/2026-11-18-98tab5-cpu1-panic/followups/2026-11-18-tab5-startup-paths/followups/2026-11-18-tabos-idle-systimer/followups/2026-11-18-tabos-st7123-stock/followups/2026-11-19-tabos-199-timezone-controls/README.md)。

## 2026-11-19 Core2 原版 2048 四向标准复审

同一份仅应用 BIN 经过 Reviewer 0.28.0 的保存快照干跑，使用本机常驻版
Device Service 1.99.0 的配套原生 QEMU，返回 `done / SIM_VERIFIED`。
16 张实际画面证实八次合法滑动，上下左右各两次。每次均核对整张棋盘及
唯一新增格。按分区偏移回读确认原应用字节完整。无效滑动参数在排队和
分配租约前被拒绝。已保留同会话 ZIP，测试租约和可写 Flash 已释放。
同一 BIN 的真机对照待有可用 Core2 和触摸装置。Burner 未提交。
[原版、棋盘回执与清理证据](https://github.com/m5agent/agent-work-logs/blob/26a3b6e7aa712c38c45ef8c554c625673151cb58/records/esp-emulator/2026-11-18-native-review-data-plane/followups/2026-11-18-reviewer-027-worker-readiness/followups/2026-11-18-reviewer-027-core2-resident/followups/2026-11-19-core2-2048-reviewer-028/README.md)。

## 2026-11-19 Tab5 M5TabOS 原版设置跨重启

同一原版 M5TabOS 0.9.1 在 ST7123 离线原生会话完成向导，选择 UTC−2:30，
关闭 Wi-Fi 和 Mesh。Device Service 1.99.0 复位后回到原欢迎页，24 KiB
NVS 仍与原版一致。1.99.1 `76e734f5` 在相同 esp-emu 1.1.0（`633a35f9`）
环境将 P4 的修改保存到会话专用 Flash，再启动 P4 和 C6。标准
`POST /api/v1/sessions/{id}/reset` 回到应用主页，设置与 Mesh 页画面和
复位前相同。NVS 有 910 字节变化。停机保留 Flash 再读回 16 MiB，证实
复位后作出的时区修改也已保存，应用字节保持原样，测试租约已释放。
另用同一原版和独立租约模拟 P4 异常退出。标准复位返回
`409 tab5_flash_save_failed`，没有拉起替代进程，终态 ZIP 和租约释放均已核验。
本轮范围是已准入的原生 DSI 后端。联网、其他板型与真机待验。Burner 未提交。
[原版设置、NVS 及正常停机证据](https://github.com/m5agent/agent-work-logs/blob/f304c67f0ba1c68bc3a92b3f103f5fede9d85034/records/esp-emulator/2026-11-18-native-littlefs-http-diagnostics/followups/2026-11-18-98tab5-cpu1-panic/followups/2026-11-18-tab5-startup-paths/followups/2026-11-18-tabos-idle-systimer/followups/2026-11-18-tabos-st7123-stock/followups/2026-11-19-tabos-199-timezone-controls/followups/2026-11-19-tabos-offline-flash-retention/README.md)。
[强制终止 P4 的独立对照](https://github.com/m5agent/agent-work-logs/blob/b9837d1523dee11bf503a40c9845cfa59a6f6a06/records/esp-emulator/2026-11-18-native-littlefs-http-diagnostics/followups/2026-11-18-98tab5-cpu1-panic/followups/2026-11-18-tab5-startup-paths/followups/2026-11-18-tabos-idle-systimer/followups/2026-11-18-tabos-st7123-stock/followups/2026-11-19-tabos-199-timezone-controls/followups/2026-11-19-tabos-offline-flash-retention/followups/2026-11-19-tabos-p4-reset-save-fence/README.md)。

### 本机常驻更新

两个 Device Service 角色已更新至 `c9ec0f27`，均返回 HTTP 200 和精确的
OpenAPI 1.99.1。两个实例分别保留 55 和 98 条会话历史。Reviewer 0.28
重连 macOS 后端后恢复就绪，130 条审核历史及抽查证据保持一致。
Tab5 原版的成功和异常路径来自独立原生会话。Burner 未提交。
[切换回读及历史保留](https://github.com/m5agent/agent-work-logs/blob/a2a6f0696f4b14d8eebe5d1981d2bc920d15b515/records/esp-emulator/2026-11-18-native-littlefs-http-diagnostics/followups/2026-11-18-98tab5-cpu1-panic/followups/2026-11-18-tab5-startup-paths/followups/2026-11-18-tabos-idle-systimer/followups/2026-11-18-tabos-st7123-stock/followups/2026-11-19-tabos-199-timezone-controls/followups/2026-11-19-tabos-offline-flash-retention/followups/2026-11-19-resident-1991-tab5-retained-reset/README.md)。

## 2026-11-19 Tab5 原版 CarPlay 板型探测复验

CarPlay 1.0.0 原版（`4f3bb118…`）经 Device Service 1.99.1（`c9ec0f27`）
使用 esp-emu 1.1.0 和原生 GT911 Part 普通冷启动。没有申请 ELF 或调试器。
2.328 秒记录第一张 720×1280 主页，之后三次取帧一致。空白点击保持主页，
按钮点击打开清除配对确认框。两次触摸各有 13 条控制器报告被来宾确认，
确认框未提交。22.419 秒观察只出现一次启动，串口和运行日志均无旧版
BSP 断言、非法指令或软件复位。保留同会话 ZIP，P4/C6、租约和 Flash 已释放。
原版板型探测和首帧通过验收，[#227](https://github.com/m5agent/m5stack-esp-emulator/issues/227) 已关闭。
USB/iPhone、其他板型和真机另验。Burner 未提交。
[同会话原版主页、输入与退出证据](https://github.com/m5agent/agent-work-logs/blob/8380223b0970e80e3c91d6a23f7a4de589cb7c71/records/esp-emulator/2026-11-17-tab5-st7123-gt911-gestures/followups/2026-11-18-tab5-227-carplay-199/followups/2026-11-19-tab5-227-carplay-1991/README.md)。

## 2026-11-19 Tab5 原版 DSI 重连

原版 M5TabOS 0.9.1 在 esp-emu 1.1.0 与 ST7123 上运行。仅断开 Device Service
1.99.1 的显示 socket 后，公开取帧持续返回 409。独立客户端按同一协议重新挂接
VC0，取得同一个来宾的完整欢迎页。实际点击将画面切到时区页，原接口仍返回 409。

1.99.2（`b221c876`）在同一原版会话分别于欢迎页和时区页切断显示连接。
两次间隔均有实际 409，随后取回完整的 720×1280 新帧，测得约 0.66 秒和 0.67 秒。
实际 ST7123 输入先打开时区页，再显示 UTC−2:30。P4、C6 和会话身份保持相同。
串口只有一次启动，五份 ZIP 成员及清理已校验，租约与可写 Flash 释放。
先前的一轮候选未在断线前取到完整帧，原因未归属。无数据且连接保持的情形、高压
丢失稀疏差分和真机仍待验证。Burner 未提交。
[基线、候选与两次断线回执](https://github.com/m5agent/agent-work-logs/blob/2edd6a65904a1ed1ec7be37d93794aae4440e574/records/esp-emulator/2026-11-18-native-littlefs-http-diagnostics/followups/2026-11-18-98tab5-cpu1-panic/followups/2026-11-18-tab5-startup-paths/followups/2026-11-18-tabos-idle-systimer/followups/2026-11-18-tabos-st7123-stock/followups/2026-11-19-tabos-199-timezone-controls/followups/2026-11-19-tabos-offline-flash-retention/followups/2026-11-19-resident-1991-tab5-retained-reset/followups/2026-11-19-tab5-dsi-reconnect-1992/README.md)。

### 本机 1.99.2 回读

工作台和审核后端更新为 Device Service `f12b15fb`，两处均返回 HTTP 200 和
精确的 OpenAPI 1.99.2。分别核对原有 55 和 98 条会话。Reviewer 0.29 重连后
返回就绪，130 条审核历史和抽查证据保持一致。全量平台回归共 2,492 项，跳过 10 项。
DSI 功能测试使用独立原版会话。Burner 未提交。
[双服务上线及历史保留回执](https://github.com/m5agent/agent-work-logs/blob/73beb4b6fe9acd966f9d835deb99dc92526ac836/records/esp-emulator/2026-11-18-native-littlefs-http-diagnostics/followups/2026-11-18-98tab5-cpu1-panic/followups/2026-11-18-tab5-startup-paths/followups/2026-11-18-tabos-idle-systimer/followups/2026-11-18-tabos-st7123-stock/followups/2026-11-19-tabos-199-timezone-controls/followups/2026-11-19-tabos-offline-flash-retention/followups/2026-11-19-resident-1991-tab5-retained-reset/followups/2026-11-19-tab5-dsi-reconnect-1992/followups/2026-11-19-resident-1992-tab5-dsi-reconnect/README.md)。

## 2026-11-19 PaperColor 原版启动互斥锁断言

同一 PaperColor 原厂 BIN 在独立普通冷启动未接收宿主 USB 请求，仍发生
`xTaskPriorityDisinherit` 断言与重启。独立只读任务观测确认断言当时为
`app_mgr` 执行，锁持有者 `LedStatusIndica` 在另一核运行。另一观测的任务
名称解析不完整，该轮只采用串口和清理证据。三个同会话 ZIP 及租约归零均已核对。
完整锁操作顺序和同 BIN 真机仍待验证。Burner 未提交。
[无 USB 请求对照与任务观测](https://github.com/m5agent/agent-work-logs/blob/329e0b9e0f2754ea9e12a72e9b0577e2470048e8/records/esp-emulator/2026-11-13-community-firmware-issues/followups/2026-11-19-papercolor-original-msc-bulk-read/followups/2026-11-19-papercolor-no-host-usb-mutex/README.md)。

## 2026-11-19 Dial 原版 8 ms 漏选

原版 Arduino R1F30 在 Device Service 1.99 的独立原生会话执行真实旋钮注入，
显式 8 ms 的选曲断言为 19/20，35 ms 对照为 20/20。独立只读指令观测
运行时为 18/20 和 20/20。两次观测失败各交付了全部 64 个 Gray 相位。
第 14 和第 4 相位在数毫秒的 GPIO 轮询空档中都没有被原应用读取。以同轮原版
实际读取的 GPIO 值重放，其状态表均累积 +60，实际 UART 选择轨 7，预期轨 1。
另一次未采到单个相位时仍累积 +64，UART 正确选择轨 1。
两轮保留原 BIN、同会话 ZIP 与实际输入回执，租约已释放。同初始曲目和方向的
六次独立 35 ms 对照也通过。空档的调度来源和真机仍待验证。
[原版 8 ms GPIO 回读与 UART 对照](https://github.com/m5agent/agent-work-logs/blob/6f7f2576483ce64a52f15b30cfb51af26330762a/records/esp-emulator/2026-11-18-native-littlefs-http-diagnostics/followups/2026-11-18-dial-encoder-track-review/followups/2026-11-18-dial-199-original-cadence/followups/2026-11-19-dial-8ms-original-phase-readback/README.md)。

### 控制宿主轮询的原版对照

同一 R1F30 固件在 Device Service 1.99.1（`c9ec0f27`）上，每次重建相同起始
曲目并投递同一旋钮序列，只改变旋转期间频繁查询或静默等待。8 ms 每组 12/12，
35 ms 每组 2/2。全部 28 次交付 64 个边沿并收到正确的 UART 选曲命令。
本轮未复现旧漏读，无法确定宿主查询对偶发漏选的影响。ZIP 已校验，Flash 和租约
已释放。Burner 未提交。
[同固件轮询对照证据](https://github.com/m5agent/agent-work-logs/blob/9115a83906399f9fef288dae964ffb7d53702d7f/records/esp-emulator/2026-11-18-native-littlefs-http-diagnostics/followups/2026-11-18-dial-encoder-track-review/followups/2026-11-18-dial-199-original-cadence/followups/2026-11-19-dial-8ms-original-phase-readback/followups/2026-11-19-dial-8ms-host-query-crossover/README.md)。

## 2026-11-19 CoreMatrix 原版浏览器外部堆

在本机导出的 C61 浏览器 WASM（`83ed57e0…`）上传官方 CoreMatrix UIFlow2
v2.5.4 原版（`0bfbe5a4…`），实测启动点阵和同一会话的 USB Raw REPL。
来宾返回 179,624 字节 `HEAP_DATA` 总容量，按 `MALLOC_CAP_SPIRAM` 查询返回空列表。
32 KiB 缓冲区八个间隔位置和尾部写读通过。1 MiB 分配返回 `MemoryError`，
点阵与会话继续工作。正常退出后五个实际 Worker 全部关闭，iframe 已移除。
本轮未验收 8 MiB PSRAM、原生 Device Service 或真机。
[同原版浏览器堆与退出证据](https://github.com/m5agent/agent-work-logs/blob/322a177a9b50670780725072e7405f51879acf88/records/esp-emulator/2026-11-09-four-controller-wasm/followups/2026-11-19-corematrix-c61-stock-browser-memory/README.md)。

## 2026-11-19 Linux 活动审核冷启动恢复

在隔离的无网卡 Linux VZ 中，保存快照方式审核同一原版 CardputerDict。旧来宾
持有真实 QEMU、已提交交接的命名网关、可写 Flash 和一条活跃租约。宿主确认旧虚拟机
强制停止后，以同一持久卷、审核后端地址和认证配置启动新虚拟机，并核对不同的 Linux
启动身份和前进的 Worker 代次。原审核返回 `service_error / SIM_PARTIAL / E_SERVICE_RESTART`。

新来宾看不到旧内核网关对象。Device Service 拒绝跨内核作用域回收，旧会话保持
`stopping`，一条租约和可写 Flash 继续保留。历史证据 ZIP 可下载并通过完整性检查，
其中保留中断前的 PCAP。同原版保存快照重试返回 HTTP 409，恢复事件报告
`device_service_recovery_unconfirmed`。冷启动回收目标为 FAIL，原版发音本轮未重跑。
隔离虚拟机和本轮创建的网络资源已清理，Burner 未提交。
[同后端冷启动复现及证据读回](https://github.com/m5agent/agent-work-logs/blob/a08c13b053a9c02be882056d9dae93ddb4a93397/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-19-linux-active-cold-gateway-recovery/README.md)。

### 可信停机回执与同原版重试

Device Service `97339c11` 在独立无网卡 Linux VZ 使用同一持久卷和认证后端。
宿主确认旧虚拟机停止后，新内核内先启动无回执对照。旧会话仍有一条租约及可写
Flash，Reviewer 返回 HTTP 409。随后在同一个新内核启动带匹配只读回执的服务。
旧会话以中断状态收尾，释放租约与可写 Flash，两个原始网关日志逐字节保留，
旧 PCAP 在磁盘和前后证据包一致。

同一原版 CardputerDict 标准保存快照重试返回 HTTP 202，终态为
`done / SIM_VERIFIED`。独立测到校时和可信 TLS、10,605 字节 SD 上的 MP3 缓存，
以及 ZIP 与 API 中一致的 84,992 字节 PCM。新会话完成清理，租约为零。Burner 未提交。
常驻 Linux 控制器和物理硬件另待验收。
[真实停机回执、旧证据和同原版重试](https://github.com/m5agent/agent-work-logs/blob/3996f5ceb00fc380d8bd925689d5f571130047e6/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-19-linux-active-cold-gateway-recovery/followups/2026-11-19-linux-active-cold-gateway-controller-receipt/README.md)。

### Linux 冷恢复修复后的本机回读

两套 macOS Device Service 更新为 `9837c3f8`，各自正常接收租约并提供字节相同的
OpenAPI 1.99.0。两套实例合计保留 153 条会话。Reviewer `f0101b6` 重连后就绪检查
返回 HTTP 200，129 条审核记录与抽查证据核对一致。本机两套服务均使用原生
macOS 默认配置。Linux 冷恢复结果来自前述独立验证。Burner 未提交。
[本机切换与独立回读](https://github.com/m5agent/agent-work-logs/blob/0b0fdaac80e283cf9c4c935c55d41243c609b738/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-19-linux-active-cold-gateway-recovery/followups/2026-11-19-linux-active-cold-gateway-controller-receipt/followups/2026-11-19-resident-199-gateway-cold-recovery/README.md)。

## 2026-11-19 PaperColor 原厂固件 USB MSC 块读取

在 Device Service `981fdcdf` 管理的离线 PaperColor 会话中，实际 DWC2 Buffer DMA 端点
完成 EP0 枚举、INQUIRY 和 READ CAPACITY。READ CAPACITY 返回最大 LBA 1519，
每块 4,096 字节。两个独立来宾分别从 LBA0、LBA1 完成 READ(10)，返回与原版
`storage` 分区对应区块逐字节一致的数据以及 tag 匹配、status 和 residue 均为零的 CSW。
首次较慢查询也读到完整 LBA0 数据，但固件重启前没有取得 CSW，保留为失败对照。
没有发送 READ 的独立对照也复现 `xTaskPriorityDisinherit` 断言和重启。
读取通过限于两个已完成命令，长时间稳定性和写入仍待验证。所有会话均停止，Burner 未提交。
[原厂 LBA0/LBA1 读回与失败对照](https://github.com/m5agent/agent-work-logs/blob/3a5b474142081081807a2f2d2a6c956954155d67/records/esp-emulator/2026-11-13-community-firmware-issues/followups/2026-11-19-papercolor-original-msc-bulk-read/README.md)。

## 2026-11-19 StickS3 原版手表两次浅睡唤醒

同一原版 All day watch 0.3.8 在 Device Service `981fdcdf` 的同一会话通过两次 B 键唤醒。
两次均在约 0.43 秒读到 QMP `running`，并恢复 135 × 240 非黑画面。
每轮前 14 次新截屏均在运行时取得且有非黑像素。最后一帧分别在第 20.817 和
20.795 秒取得，前后均读到 QMP `suspended`，画面全黑。第二次唤醒后观察
至少 75.919 秒，只有一次上电，未见 IWDT 或软件复位。证据 ZIP 和清单通过，
租约与可写 Flash 已释放。其他唤醒源、实体背光和 Burner 未运行。
[同原版双唤醒取证](https://github.com/m5agent/agent-work-logs/blob/a831d510985ced7517e38343e731e7cd274d141e/records/esp-emulator/2026-11-17-s3-iwdt-observability/followups/2026-11-18-sticks3-rtc-gpio-light-sleep/followups/2026-11-18-all-day-watch-199-regression/followups/2026-11-19-all-day-watch-two-gpio-wakes/README.md)。

## 2026-11-19 NC1020 原版存档跨 Worker 读回

Device Service 1.99 运行同一原版 NC1020、含 ROM/NOR 的 Flash 和既有 FAT32 存档。
第一台 Worker 通过实际 SPI 单块读恢复状态，语义 G0 按键触发保存并推进写戳。
停止后导出 SD，第二台 Worker 以该卡和同一份含 ROM/NOR 的 Flash 启动并恢复
`/sd/nc1020.state`。停止后导出的 FAT 清单保留同一 99,384 字节文件及 SHA-256。
两轮保留原版分区与会话历史，释放可写 Flash 和租约。

两轮均未取得完整测试图案。各自出现稳定但不完整的非黑帧，串口心跳仍继续。
本轮确认显示缺口仍可复现，未定位这两轮的 SPI 锁状态或验证真机。Burner 未提交。
[原版跨 Worker 存档证据](https://github.com/m5agent/agent-work-logs/blob/5cd144aa2ad647b4efaf4aef6a0ef117754255ca/records/esp-emulator/2026-11-18-native-integrated-guest-validation/followups/2026-11-18-nc1020-restored-187/followups/2026-11-19-nc1020-199-cold-restore/README.md)。

### 当前运行时的原版停刷与重建对照

另在同一 Device Service 1.99、原生运行时及原始 FAT32 上开始三次新会话。前两次使用
原版，三张挂起观察前的画面均不符合预期测试图案，应用心跳继续。LCD 任务两次均在等
SPI 锁信号量，锁处于无持有者的状态。一次没有完成队列项，另一次保留了入队的完成项。
采用上游 SPI 锁修订的既有独立重建对照三张图案均匹配，LCD 任务正常回到等待显示
帧队列。三次均读回同一 99,384 字节存档并释放租约。终态快照未记录两次原版的具体
指令交错，实体对照和修复后发布的原版仍待验收。
[同卡双原版与既有重建对照](https://github.com/m5agent/agent-work-logs/blob/b898518d8cdf779433d1d9ff1cd6503b54cdc8e7/records/esp-emulator/2026-11-18-native-integrated-guest-validation/followups/2026-11-18-nc1020-restored-187/followups/2026-11-19-nc1020-199-cold-restore/followups/2026-11-19-nc1020-199-spi-wait/README.md)。

## 2026-11-19 StickS3 原版配网标准审核

Device Service 1.99 和 Reviewer `f0101b6` 经标准保存快照入口执行同一原版 StickS3。
审核报告的 `ap_provisioning` 通过。终态 ZIP 的独立 PCAP 重组核对两次 HTTP 200，
按时序先经 SoftAP 获取首页，再提交配网表单，随后同一来宾取得 STA DHCP 租约与 ARP。
停机 Flash 读回显示 4,344 字节 NVS 变化，原应用在 `0x10000` 的字节一致。缺少启动基底
元数据的早期对照在会话前拒绝。整体保持 `SIM_PARTIAL / E_NETWORK_PARTIAL`，
云端未运行。租约、Flash 和临时对端已释放，Burner 未提交。
[标准审核与独立抓包证据](https://github.com/m5agent/agent-work-logs/blob/26ad73fb99ca6920689b78d0b30caf0c596a26ed/records/esp-emulator/2026-11-18-native-review-data-plane/followups/2026-11-19-sticks3-reviewer-199-original-portal/README.md)。

## 2026-11-18 审核就绪 API 与 Linux 持久卷冷启动

- 无网卡 Linux ARM64 使用两条固定地址和协议的 Virtio VSOCK 转发，原版
  CardputerDict 0.6.4 用内置 CA 完成可信 HTTPS。FAT32 新缓存为 10,605 字节，
  PCM 为 84,992 字节，证据 ZIP 和音频 API 逐字节一致。拒绝对照仍有匹配 SNTP，
  来宾发出 443 请求后无响应，没有发音缓存或 PCM。两轮均释放 Flash、隔离资源和租约。
  一次启动准备失败保留为基础设施对照。独立复现确认关闭标准输入可使保护描述符
  取得 FD 0 并触发同一校验，首轮未采样实际描述符。后续运行用 `/dev/null` 保留
  标准输入。关闭 stdin 的后续修复见[同原版复验](#2026-11-19-linux-网关闭合-stdin-复验)。
  [可信 HTTPS 放行与拒绝证据](https://github.com/m5agent/agent-work-logs/blob/8d28b4852997636a99166d91ac10273a74c14dce/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-18-linux-vz-cardputerdict-trusted-https/README.md)。
- 在无网卡的 Linux ARM64 客体中，用 Virtio VSOCK 读取真实 Device Service 1.99
  的 `GET /api/v1/worker`。宿主监听仅绑定环回。缺失或错误的 Bearer 返回 401，
  正确凭证返回 200，Worker 可接收租约。桥接拒绝其他路由和写请求，试验前后租约均为零，
  服务、监听和虚拟机均已退出。此轮尚未通过桥接执行固件或切换常驻审核流量。
  [无网卡就绪链路证据](https://github.com/m5agent/agent-work-logs/blob/aaaf7bcbe4d1ac40c57646524be3b9f93f77fb5f/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-18-linux-vz-worker-vsock/README.md)。
- 随后在隔离宿主运行 Reviewer `f0101b6`，经受控 Virtio VSOCK 请求真实 Linux
  Device Service 1.99。原版 Core2 2048 的标准保存快照重试创建一个无网络 QEMU 会话，
  四向棋盘变化通过，证据 ZIP 校验通过。停止后会话可读、可写 Flash 已释放、租约为零，
  Reviewer 恢复记录清空，宿主监听和虚拟机均已退出。常驻路由和外部网络仍待验收。
  [原版 Core2 标准干跑证据](https://github.com/m5agent/agent-work-logs/blob/43c1329b6ee97b84944760090f0371960dd3fe9b/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-18-linux-vz-reviewer-core2/README.md)。
- Reviewer OpenAPI 0.27（`a2d468b989139450ab95929597622bfa2074b7c3`）通过
  配置的 Device Service 1.99（`a729e24b1e4724b783ab2d59eec689cfdfeb24b3`）
  查询真实 Worker。接收租约和恢复接收时返回 HTTP 200，暂停接收或后端不可达时返回 503。
  旧健康检查继续报告进程状态。原版 Core2 2048 的保存快照复审通过四向棋盘变化断言，
  同会话证据 ZIP 的校验和与 Flash、租约释放均已核对。
  常驻 macOS Reviewer 更新后再次核对 API 版本、Worker 就绪、125 条审核记录及抽查证据，
  两个 Device Service 角色与切换前一致。
  [就绪接口回执](https://github.com/m5agent/agent-work-logs/blob/fa5a484e49eecb7b5f2d03afd8f44f271bcd9bef/records/esp-emulator/2026-11-18-native-review-data-plane/followups/2026-11-18-reviewer-027-worker-readiness/README.md) ·
  [同原版干跑与常驻回读](https://github.com/m5agent/agent-work-logs/blob/2711763a7de9c4459bf9f0b9c285bda3627b74fc/records/esp-emulator/2026-11-18-native-review-data-plane/followups/2026-11-18-reviewer-027-worker-readiness/followups/2026-11-18-reviewer-027-core2-resident/README.md)。
- 独立 Linux ARM64 试点固定同版 Device Service 和 Reviewer 0.26.0
  （`a295e0173a0e3157c120de8ba6fcec128aa665c1`）。两次独立启动使用同一持久卷。
  第二次启动在重试前核对旧审核与停止的会话、原始证据 ZIP 和重新导出的 PCAP，
  Worker 保持身份且代次前进。随后对同一原版 CardputerDict 0.6.4 走标准保存快照复审，
  产生独立会话并完成 QEMU、临时网络、可写 Flash 和租约清理。两轮均观察到 SNTP
  和 TLS ClientHello。隔离对端未提供可信证书，HTTPS 发音和 PCM 保持 PARTIAL。
  [冷启动对照回执](https://github.com/m5agent/agent-work-logs/blob/a09965c00edd23aa563ce60413f94e32e7b44a7c/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/followups/2026-11-18-linux-durable-reviewer-cold-pair/README.md) ·
  [磁盘保护中断对照](https://github.com/m5agent/agent-work-logs/blob/fa5a484e49eecb7b5f2d03afd8f44f271bcd9bef/records/esp-emulator/2026-11-18-linux-durable-reviewer-pilot/README.md)。

隔离试点覆盖正常关闭后冷启动。常驻 Linux 路由和活动中断恢复仍待验证。两条路径均未提交 Burner。

## 2026-11-18 XIAOZHI 目标受理

用已保存的原版 v1.1 发布元数据，通过实际 Reviewer 审核 API 复现了默认路径和 DSH
配置不可用对照。此前 DSH 配置错误会覆盖不支持目标。Reviewer
`f0101b6bb0926a69ef2f8477ae81e991338391f5` 在基本内容检查通过后先判断板型，
两次均返回 `manual_review / E_NO_SIM_PROFILE`，回执为 `unsupported_target / model_admission`，
固件为 `NOT EVALUATED`。没有下载 BIN 或启动会话。既有违规内容拒绝保持原路径。

同版另以原版 Core2 2048 做保存快照干跑，验证四向棋盘变化、同会话证据和租约释放。
常驻 Reviewer 更新后读到就绪的 macOS Worker，原有 126 条记录、统计和抽查证据保持一致。
本轮未提交 Burner。
[准入、原版回归与常驻回读证据](https://github.com/m5agent/agent-work-logs/blob/7858d77937dff02c5e179e01dadd9065a4b632f3/records/esp-emulator/2026-11-18-native-review-data-plane/followups/2026-11-18-reviewer-027-worker-readiness/followups/2026-11-18-xiaozhi-unsupported-intake/README.md)。

## 2026-11-18 Reviewer 创建中断恢复

同一轮虚拟设备验证固定 Device Service 1.95.0（`5b4b664272cab0a419257327baf42b26b12d79f6`）和 Reviewer 0.25.0（`0f732ea5c62596c0137e8ca0cd3a32e7aa3c3988`）。

- Linux ARM64 的 Cardputer ADV STA 在活动会话期间仅终止 Reviewer，Device Service 继续运行。旧版对照需手动清理仍存活的会话。新版恢复准确绑定的会话并释放其租约、可写 Flash 和网络命名空间，原 PCAP 得以保留。同一固件的标准保存快照复审启动新会话，STA 断言通过，审核结论仍为 `manual_review / E_NO_FRAME`。
- macOS ARM64 的 Core2 验证了成功创建但回复丢失后的回收、原请求迟到时的拦截，以及相同固件的另一活动会话保持可用。标准重试另有独立对照。两条路径均完成隔离环境清理，未提交 Burner。

Reviewer 与 Device Service 同时中断、生产常驻 Linux worker 和真机属于后续验收范围。[创建恢复 API](device-service-api.md#recover-an-interrupted-reviewer-session-create) · [已归档的两个隔离结果](https://github.com/m5agent/agent-work-logs/blob/4220deb264b0961235315673cc28f7332025d387/records/esp-emulator/2026-11-18-native-review-data-plane/followups/2026-11-18-reviewer-active-create-recovery/README.md)

## 2026-11-18 StickS3 分频内部 RTC 慢钟

同版 ESP-IDF 两个配置分别选择默认 RC_SLOW 和 RC_FAST_D256。旧原生后端的
D256 计数约 31.2 kHz，但 Timer Group 校准约 68.4 kHz，500 ms 定时浅睡实际
约 1.08 秒。原生层 `0231` 对齐两处速率。同一 D256 镜像在新后端同时通过
原始 RTC 计数与独立 QMP 唤醒区间校验。默认慢钟旧、新结果保持通过。
另复验了原版 All day watch 的 GPIO 浅睡与唤醒，以及旧探针的定时深睡。
外部慢钟和物理振荡器仍未验证。[同固件对照](../tests/firmware/sticks3_rtc_slowclk/summary.json)
冻结 Device Service 1.94 另完成分频内部慢钟的两次独立定时深睡回放。每轮先定时唤醒两次，随后在同一会话经 HTTP 复位再完成两次。RTC 选择器在挂起期间读回 `2`，650 和 1,500 ms 请求的 QMP 样本最大值分别约 661 和 1,511 ms。RTC 数据和时间保留，数字域普通内存重新初始化。[深睡证据](https://github.com/m5agent/agent-work-logs/blob/122ba36b10b565de62db2fc089beb00943b45dc5/records/esp-emulator/2026-11-18-sticks3-rtc-deep-sleep/followups/2026-11-18-sticks3-d256-deep-sleep/README.md)

## 2026-11-18 Tab5 原版音乐保存快照复审

官方 UserDemo V0.4 在相同板型和原生 I²S1 路径做两轮保存快照复审。两轮均核对实际触摸和画面。点击播放后，提示音区间之后的一秒双声道 PCM 超过阈值。仅打开 Music Test 的对照只在短提示音阶段有信号，测量区间低于阈值。保留了隔离环境缺文件、运行中 WAV 占位判断失败和短提示音误判三次早期对照。两轮释放租约及可写 Flash，未提交 Burner。远端联网和实机声输出未验证。[完整路径与有界摘要](evidence/2026-11-18-tab5-stock-frame-comparison/userdemo-reviewer-speaker-summary.json)

[#188 同原版](https://github.com/m5agent/agent-work-logs/blob/2299e79d00a8ef37bd83b2cd69f1631fd3d99ce9/records/esp-emulator/2026-11-14-p4-v1-originals/followups/2026-11-18-tab5-uiflow254-v110-part-gap/followups/2026-11-18-tab5-bmi270-transport/followups/2026-11-18-tab5-bmi270-native-part/followups/2026-11-18-tab5-gt911-dsi-panel-read/README.md)在 GT911 面板命令 `0x00` 读取 1 字节 `00` 后进入未识别分支。两种观测窗口均无完整帧。[#226 同原版](https://github.com/m5agent/agent-work-logs/blob/923679586152244e76f3992e5305962bf9043ec6/records/esp-emulator/2026-11-14-p4-v1-originals/followups/2026-11-18-maker-fighter-dwc-self-check/followups/2026-11-18-maker-fighter-host-setup/README.md)已核对 USB Host 初始化和客户端注册返回成功，根端口上电但未连接外设。枚举和传输待验证。

## 2026-11-18 Tab5 保存快照复审的 SDMMC 写入

ST7123 板型的 ESP-IDF 探针在保存快照复审中收到中心触摸和松手，通过
SDMMC 写入并读回两个 FAT16 文件。复审记录了输入前的稳定时间戳、输入后的
增量和停机后的文件哈希。Arduventure 1.0.0 原版接受触摸，卡镜像与时间戳
保持不变。对旧 Device Service 的复审保留 SD 挂载，写入断言为 `NOT RUN`。
零输入 API 复位轮换介质身份，卡镜像 inode、哈希和时间戳保持一致。
[虚拟设备和收据](../tests/firmware/tab5_sdmmc_action/summary.json)

## 2026-11-18 Tab5 会话 SDMMC 槽位 0

ESP-IDF 板级探针经原生 1.1.0 的 Device Service 挂载 FAT16，在来宾写入并读回
两个文件。停机后导出了修改后的镜像，新会话挂载该导出并再次读写。原始镜像
哈希保持一致。缺介质未挂载，未准入固件和旧后端在分配租约前拒绝。
另用原生控制器确认 48 MiB 容量及附加的 512 B 余量不可见。
[会话与容量证据](../tests/firmware/tab5_sdmmc/README.md)

## 2026-11-18 Tab5 三份原版启动分流

98TAB5 原版在约 64 秒的正常运行中记录 33 次软件复位和零完整帧。
只读定位确认进入应用和 ROM 交接时 Flash 内容正确。故障当次随后读到
全零并跳到 `0x0`。两轮诊断记录到 CPU0 的 ROM 缓存维护及 Cache error。
分段停止后继续的一轮获得持续的无启动盘画面，正常冷启动仍待修复。
[同原版负控、诊断和完整帧摘要](evidence/2026-11-18-tab5-stock-frame-comparison/98tab5-cache-window-summary.json)

M5TabOS 在 1.1.0 越过早期旧 CSR，75 秒内无复位、无完整帧，只读快照
观察到两核都停在 `wfi` 后。官方 UserDemo V0.4 的 CPU0 请求暂停
CPU1，状态位未确认。保留此前同原版 60 秒审核中的一次 LP 看门狗复位。
[原版与寄存器证据](evidence/2026-11-18-tab5-stock-frame-comparison/tab5-startup-paths-summary.json)

## 2026-11-18 Tab5 原版磁盘和 P4 暂停状态

98TAB5 原版经只读诊断实际挂载 FAT16，并把合成的 `/HDD.NHD` 作为 IDE 磁盘
打开。普通有盘、无盘冷启动各复位 16 次，均无完整帧。合成磁盘未含操作系统。
[六轮会话与读盘证据](evidence/2026-11-18-tab5-stock-frame-comparison/98tab5-synthetic-hdd-recognition-summary.json)

独立 P4 探针在 CPU1 忙循环时观察到 stalled 状态，CPU1 已在 WFI 时该状态位
保持零。两条路径均能暂停和恢复 CPU1。此结果仅覆盖探针和 1.1.0 后端。
[对照探针、寄存器与恢复心跳](https://github.com/m5agent/agent-work-logs/tree/dd539076a653c42f574b348bb677f7804a321ac7/records/esp-emulator/2026-11-18-native-littlefs-http-diagnostics/followups/2026-11-18-98tab5-cpu1-panic/followups/2026-11-18-tab5-startup-paths/followups/2026-11-18-tab5-pmu-wfi-control)

UserDemo V0.4 的同源码 ESP-IDF 5.4.2 对照在匹配 ELF 的诊断中确认两份构建
均触发 ES8388 初始化断言。基线随后的 panic 卡在 CPU1 暂停确认，
上游 WFI 改动的普通会话反复软件复位，均无完整帧。发布 BIN 独立保留。
[发布 BIN、构建产物和对照](evidence/2026-11-18-tab5-stock-frame-comparison/userdemo-wfi-source-ab-summary.json)

M5TabOS 0.9.1 原版仍无完整帧。只读观测确认采样处为 FreeRTOS
双核空闲任务，两个 SYSTIMER ISR 计数和调度 tick 均持续增长。
[同原版采样和会话证据](evidence/2026-11-18-tab5-stock-frame-comparison/m5tabos-idle-systimer-summary.json)

## 2026-11-18 Tab5 UserDemo 原版显示和 I²S1 会话证据

原版在具备 codec 控制的 GT911 配置中正常启动。两次触摸获来宾确认，播放后
`audio.pcm` 读取的双声道帧与同一停止会话 ZIP 一致。音乐页空闲对照在动作
窗口内为静音。CarPlay 使用原 GT911 Part，原版前后画面哈希保持一致。
[原版、Part 与播放对照](evidence/2026-11-18-tab5-stock-frame-comparison/userdemo-native-speaker-summary.json)

## 2026-11-18 M5TabOS 原版 ST7123 取帧与触摸

同一 M5TabOS 0.9.1 原版在 GT911 配置完成系统初始化后仍未激活视频。
ST7123 的完整 Part 和识别控制均出帧。无调试器的完整 Part 会话
核对 GPIO23、I²C 的按压与释放和欢迎页到时区页的两个实际画面。
[原版、板型对照与 ZIP 摘要](evidence/2026-11-18-tab5-stock-frame-comparison/m5tabos-stock-board-touch-summary.json)

## 2026-11-18 StickS3 原生 RTC 定时深睡

同一 ESP-IDF 探针在旧运行时写入深睡请求并到达 RTC 比较门限，CPU 随后停在
panic 路径。新运行时经同一 Device Service 完成两轮定时深睡、数字域复位及
RTC 数据和时间保留。显式 API 复位恢复上电原因和初始 RTC 时间，来宾再完成
两轮。原版 All day watch 0.3.8 另验证了浅睡及 B 键唤醒。
[同会话结果和验证范围](../tests/firmware/sticks3_rtc_deep_sleep/summary.json)

## 2026-11-18 原版网络与复位定位

- 隔离 Linux ARM64 三代冷容器保留了已完成审核、ZIP 与 PCAP。两轮原生
  STA 夹具的 DHCP、DNS 和应用数据面通过。第三代缺隔离权限时返回
  `503 network_isolation_unavailable` 且没有新租约。活动来宾迁移及常驻
  Linux worker 未执行。[冷启动和拒绝收据](https://github.com/m5agent/agent-work-logs/blob/74a37ab4c356d6656b60bf13d146a9bd1feca31b/records/esp-emulator/2026-11-18-native-review-data-plane/followups/2026-11-18-linux-worker-idle-restart/evidence/linux-worker-idle-restart-summary.json)
- CardputerDict ADV 0.5.0 原版通过 `Fn+W` 保存 Wi-Fi，随后 `Fn+P`
  完成 HTTPS 朗读。留存 10,605 字节缓存 MP3 和 66,048 字节非零
  PCM。此轮为 Device Service 直测，ADV 的 Reviewer 未运行。
  [原版、串口取证和网络回执](https://github.com/m5agent/agent-work-logs/blob/74a37ab4c356d6656b60bf13d146a9bd1feca31b/records/esp-emulator/2026-11-17-cardputerdict-tab5-coordinates/followups/2026-11-18-cardputerdict-adv050-lookup/followups/2026-11-18-cardputerdict-adv050-https-audio/evidence/adv050-https-audio-summary.json)
- Nesso 原版四组 UART1 对照中，有效应答消除超时，错误校验对照触发
  四次校验错误，四轮均有一次软件复位。真实 PN532Killer 标签读取未执行。
  [原版和对端数据](https://github.com/m5agent/agent-work-logs/blob/74a37ab4c356d6656b60bf13d146a9bd1feca31b/records/esp-emulator/2026-11-13-community-firmware-issues/followups/2026-11-18-nesso-rfid-current-paired/followups/2026-11-18-nesso-rfid-uart1/evidence/nesso-rfid-uart1-summary.json)
- 98TAB5 在固定原版的两种 GT911 路由均复位 18 次且无完整帧。三轮只读
  调试将转储失败前的异常定位到 CPU1。ROM 交接读到非零入口，随后记录
  指令访问异常（保存的 PC 为 0）。下一步定位入口后的具体路径。
  [两组板级对照和三轮调试](https://github.com/m5agent/agent-work-logs/blob/74a37ab4c356d6656b60bf13d146a9bd1feca31b/records/esp-emulator/2026-11-18-native-littlefs-http-diagnostics/followups/2026-11-18-98tab5-cpu1-panic/README.md)

## 2026-11-18 Core2 原版 2048 四向审核复验

原版 2048 Game 1.0 的保存快照在 Reviewer 0.21.0 和 Device Service
1.89.0 得到 `SIM_VERIFIED`。独立棋盘解析核对每个动作的移动、合并和新增块，
向左、右、上、下各两次均通过。虚拟 Flash 中的应用字节逐字节一致。
实体 Core2 和浏览器未执行，Burner 提交为零。
[原版、实际 QEMU 与棋盘回执](../tests/firmware/evidence-2026-11-18-core2-2048-current-review.json)

## 2026-11-18 Nesso N1 原版 RFID 的当前 TWDT 与横屏复验

150 秒无追踪基线出现一次非请求重启。首次中断诊断确认两次 UART1 超时
均按约 1 秒返回。当固件尝试以 90 秒再次初始化 TWDT 时返回 `0x103`，
有效超时仍是 5 秒。达到 5,002 个来宾 tick 时 `loopTask` 已喂狗，
被加入的 `IDLE` 尚未喂狗。按帧的方向元数据转换为 240×135 后，欢迎页
与历史横屏 PNG 字节相同。实际 PN532 读卡和实体测试未执行。
[精确原版与首故障证据](../tests/firmware/esp32c6_mwdt_clock/current-main-rfid-summary.json)

## 2026-11-18 Tab5 UIFlow2 v2.5.4 原版面板识别与触摸对照

Device Service 1.96.0 源码 `a7dbd9808a09bc507b657995dba079b8075badcf`，
esp-emu 1.1.0 `633a35f993300a765634ed78a2dbcfd5ffcd5c3f2f354a2dddabeb6108240828`。
原版 `94b6b43c02a95cfac1e7c70a6166ad669f308d0d16389c272de5ca7c2d45ef37`
规范化为 `507f2aeeddfdd71357c019122cc76785b710ba24a4dc3adeb840d61c9ee8b1a7`，
执行后应用分区仍逐字节相同。GT911／ILI9881C 普通冷启动 20 秒无完整帧，
406 字节串口与 1.92.0 的同固件普通冷启动相同。只读断点观察原版读取
`0x00`、`0x01`、`0x02` 得到 `00 00 00`，第一字节要求 `0x98`，
第一条件满足时才比较第二字节 `0x81`。ST7123 有 11 个完整帧样本，
10 个非黑，点按面板坐标 `(83,308)` 得到两个控制器报告及两个确认，
实际页面进入 I²C Scan。所有记录均为 virtual-device validation，证据
ZIP 完整，Flash 和租约释放。云配对、浏览器、实体设备及非零面板响应正对照
未执行，Burner 未提交。归档机器回执 SHA-256 `736f862cfac93ecc2b369917d424a04f6f2e280abdc48452df2905e25a06b16a`。
[原版对照](https://github.com/m5agent/agent-work-logs/blob/6a4fd8c724d6f9b215e900e21fd9787aeaf15900/records/esp-emulator/2026-11-14-p4-v1-originals/followups/2026-11-18-tab5-uiflow254-196-board-compare/README.md) · [机器摘要](https://github.com/m5agent/agent-work-logs/blob/6a4fd8c724d6f9b215e900e21fd9787aeaf15900/records/esp-emulator/2026-11-14-p4-v1-originals/followups/2026-11-18-tab5-uiflow254-196-board-compare/evidence/uiflow254-tab5-board-id.summary.json)

1.99 再次复现 GT911 无完整帧。独立只读追踪在原版发出 DCS `0x00` 后证明
接收 FIFO 标为有数据，来宾读出零，驱动返回成功和字节 `0x00`。相同原版在 ST7123
配置上正常显示，控制器点按进入 I²C Scan。GT911 面板仍需后端提供同步 DSI 读回。
[当前 DSI FIFO 与板型对照](https://github.com/m5agent/agent-work-logs/blob/e1169639ca094b24e4addc6499802291f9cca1ee/records/esp-emulator/2026-11-14-p4-v1-originals/followups/2026-11-18-tab5-uiflow254-199-dsi-rx-fifo/README.md)。

## 2026-11-18 Tab5 原版 BMI270 正式 Part 与离线交互

新的 GT911 和 ST7123 模块在同一官方 1.1.0 后端完成原版标准配置写入
和来宾状态读回。原版 UIFlow2 v2.5.4 在 ST7123 可从离线主页进入
I²C Scan。Arduventure 的速度 1× 到 2× 与 CarPlay 的原版菜单各有同
会话的控制器回读和帧证据。原版 UIFlow2 的 GT911 配置仍未检测到面板。
真机、联网和云端配对未执行，Burner 提交为零。
[两个 Part 与四条原版记录](evidence/2026-11-18-tab5-stock-frame-comparison/uiflow254-native-bmi270-qualification.json) ·
[从最终服务源码归档复验](evidence/2026-11-18-tab5-stock-frame-comparison/uiflow254-native-bmi270-service-summary.json)

## 2026-11-18 Tab5 原版 BMI270 配置及 ST7123 离线主页

两款诊断 Part 通过实际 I²C 路径收到原版从 `0x5e` 发来的完整配置。
GT911 拒绝对照仍能运行并记录实际负载。初始化放行后，原版读到
`0x21` 就绪，GT911 仍报没有检测到面板。ST7123 使用同一原版镜像
取得 V2.5.4 离线主页，108 秒窗口有 54 个非黑样本，完整主页帧有
628 种颜色。触摸、联网、配对及正式 Part 交付均未执行。
[同原版传输及帧回执](evidence/2026-11-18-tab5-stock-frame-comparison/uiflow254-bmi270-diagnostic-summary.json)

## 2026-11-18 Tab5 UIFlow2 v2.5.4 原版在 esp-emu 1.1.0 的阻断

GT911 和 ST7123 配置均在单次启动后停在 I²C Part，端口 1 地址
`0x68` 的 8,205 字节请求超出 1,024 字节缓冲。GT911 没有可用帧，
ST7123 只有黑帧，两次均未获得 MicroPython 启动。旧 CSR 证据保留，
新运行的请求长度来源仍待核验。[两份同固件 ZIP 摘要](evidence/2026-11-18-tab5-stock-frame-comparison/uiflow254-v110-summary.json)

## 2026-11-18 CardputerDict 原版 HTTPS 朗读

初代 Cardputer 的原版 0.6.4 在独立 Linux namespace 下经实体键位语义
触发联网朗读。同会话取证包括 SNTP、TLS、实际写入的 MP3 和默认
I2S PCM。对照只修改发音端口授权，观察到 TCP/443 请求及零缓存。
两轮都清理了租约、命名空间和临时 NAT。早期 1.88 准入拒绝和
候选清理失败保留。[同固件复验](evidence/2026-11-18-cardputerdict-https/README.md)

Reviewer 0.21.0 的保存快照 dry-run 取得同会话的 10,605 字节 MP3 和
84,992 字节 PCM。端口拒绝对照与环境准入对照分别返回
`POLICY_DENIED` 与 `PARTIAL`。两次实际启动均清理租约及网络资源。
[原版审核回执](evidence/2026-11-18-cardputerdict-https/reviewer-saved-snapshot-summary.json)

## 2026-11-18 StickS3 RTC 定时与 GPIO 混合浅睡

当前发布基线在同一 ESP-IDF 100 ms／220 ms BIN 上首轮出现 CPU0 IWDT。
最终候选四次保留原阈值并通过，其中三次独立冷启动，一次与两个独立会话并行。
混合测试由 B 键提前结束 2 秒睡眠，随后等到新 3 秒阈值。按住 B 的拒绝对照保留实际拒绝原因和 W1C 清除。
独立常醒探针验证了主 RTC 比较和中断位。管理暂停的宿主等待未计入来宾睡眠，
睡眠中复位清除旧阈值且重启后的同一来宾能重新定时唤醒。
常用 HTTP reset 接口也在同一挂起会话触发了重启和新定时唤醒，保留原来宾进程。
原版 All day watch 再次经普通 B 按钮唤醒，随后 65 秒内无 IWDT 或软件复位。
[固件、运行时与同会话复验](../tests/firmware/sticks3_rtc_sleep/README.md)

## 2026-11-18 StickS3 原版 All day watch 数字 GPIO 浅睡

同一原版 All day watch 0.3.8 在现有原生运行时的长按对照取得 IWDT 第 0 阶段，快速释放对照没有同类记录。
独立寄存器观测确认原版将 GPIO11、GPIO12 设置为低电平唤醒，来宾 CPU1 发起 GPIO 浅睡请求后进入 RTC 完成轮询。
最终候选经 B 键恢复，观察 65.098 秒，保留一个上电启动、出帧和零看门狗记录。
独立 ESP-IDF 探针验证了无输入挂起、B 键唤醒、B 已按下时的拒绝和拒绝原因 W1C 清除。
Device Service 1.87 在隔离服务中断后接回原挂起会话和 QEMU 进程，经语义 B 键唤醒，同一来宾仍为一次启动。
同 SDK 的定时唤醒基线仍阻塞在 RTC 完成轮询。慢时钟跨睡眠耗时、深睡和真机继续开放。
[复现条件与精确证据](../tests/firmware/sticks3_rtc_sleep/README.md)

Device Service 1.99 在同一原版重放此前的四次快按和长按，确认 QMP 挂起后可用 B 键在 0.439 秒恢复并取得新的非黑画面。
唤醒后 65.117 秒内未观测到看门狗或软件复位。后续归档帧有黑画面，显示持续性和其他唤醒模式仍待验证。
[1.99 同原版复验](https://github.com/m5agent/agent-work-logs/blob/a55516d2b59fea0c42044e56ad57f1fa62eb4f8f/records/esp-emulator/2026-11-17-s3-iwdt-observability/followups/2026-11-18-sticks3-rtc-gpio-light-sleep/followups/2026-11-18-all-day-watch-199-regression/README.md)

## 2026-11-18 Cardputer 和 ADV 原生 STA 固定 POST 与 TCP

同一个 ESP-IDF 探针在隔离 Linux namespace 的两款板型均通过固定 POST 和二进制 TCP。
两个单字节错误回复对照各自只触发对应应用断言失败。两款板型的传输均已观测，对端与终态 pcap 的正文摘要相符。
旧探针在前后两版 Reviewer 均保持 GET、DNS、UDP 结果。缺少 namespace 能力的 worker 返回 503，租约分配为零。
六个已启动会话全部释放。无界面探针的整项审核保留 `E_NO_FRAME`，任意 HTTPS 和云端协议为 `NOT RUN`。
[固定源码、镜像与同会话证据](../tests/network/native_sta_peers/local-streams-saved-review-summary.json)

## 2026-11-18 Cardputer 和 ADV 原生 SPI SD 读取统计

使用同一 ESP-IDF 夹具和 FAT32 镜像，初代 Cardputer 和 ADV 各接受 16 条 CMD17 并完整返回 16 个块。
ADV 的多块夹具增加一条 CMD18 和两个块，来宾核对 MBR 和空扇区。无卡 ADV 报挂载超时并返回零计数。
初代在同进程复位后统计代次由 1 增至 2。旧原生运行时仍可挂载，统计接口返回 `409 sd_read_stats_unsupported`。
五次设备会话均关闭，租约归零，全程未启用 SPI SD 跟踪。
[固定来源与同会话证据](../tests/firmware/spi_sd_media/read-stats-summary.json)

## 2026-11-18 CardputerDict ADV 0.5.0 原版词库读取

独立的原生 Device Service 会话运行同一个原版 `21b7a88e…`。完整 FAT32 词库的
查询画面显示 `zorbax` 和 `MINT CACHE 7319`。缺正文、无卡均未显示该释义。
三个会话的 SPI CMD17 读取分别为 128、79、0，均与各自 ZIP 的控制器日志匹配。
原版 Flash 字节保持一致，停止后释放 Flash 和租约。
[原版、帧与会话证据](evidence/2026-11-17-cardputerdict-stock/adv-0.5.0-summary.json)

## 2026-11-18 Dial 原版旋钮交付和选曲对照

[原版两次冷启动](evidence/2026-11-18-dial-fast-rotary/uninstrumented-original-summary.json)使用同一未修改 BIN
和未加诊断的 `7e63fc22…` 原生运行时。36 次旋转均交付规定相位，35 ms 选曲 18/18，
5 ms 选曲 14/18。每次选择均与同一会话对应的新增 N9301 UART 命令核对。
[固定版 SDK 和原版启动路径](evidence/2026-11-18-dial-fast-rotary/README.md#无取样追踪的原版复验)
确认 GPIO40/41 的中断注册未执行，原版进入轮询。实体旋钮未验证。
[公开 R1F27 重建对照](evidence/2026-11-18-dial-fast-rotary/rebuilt-r1f27-summary.json)的两份构建各通过
5 ms 和 35 ms 整圈 6/6，以及短转不换曲 2/2。修订构建链接 GPIO40/41 ISR，原版 R1F30
不在这组构建验收范围。

Device Service 1.99 下，原版 R1F30 用默认 35 ms 完成对照。未插桩运行的 5 ms
测试中，一次漏选仍收到了全部 64 个边沿，轨号保持不变。另一份固定原生二进制只读
追踪同一原版，从全部 64 个边沿中定位两个约 5.07 ms 的相位，来宾读取均完全跳过。
按实际 GPIO 采样值重算的轨号与该轮 N9301 UART 命令一致。本轮两种运行时的 8 ms
测试均通过，早先的 8 ms 漏选仍未在同一组追踪中复现。实体旋钮未验证。
[两份运行时的原版证据](https://github.com/m5agent/agent-work-logs/blob/cd0ec7beedff6d9541dd3fdf26bd5e1937d4add5/records/esp-emulator/2026-11-18-native-littlefs-http-diagnostics/followups/2026-11-18-dial-encoder-track-review/followups/2026-11-18-dial-199-original-cadence/README.md)。

## 2026-11-18 Tab5 取帧准入和完整观察窗口

[原版对照及审查摘要](evidence/2026-11-18-tab5-stock-frame-comparison/frame-admission-summary.json)绑定 CarPlay 1.0.0 与官方 UserDemo V0.4 的原 BIN、
执行 Flash 和实际 DSI 配置。CarPlay 审核采样先记录连接中无完整帧，再在 60 秒观察内
确认 12 次 PNG，最终 720×1280、48 色。启用共享缓存的请求返回 409，普通原生帧仍可读。
UserDemo 未准入对照保留 `E_EVIDENCE_UNAVAILABLE` 和 60 秒串口观察。
同一原版准入 DSI 后没有完整帧，60 秒长窗记录到一次 `CHIP_LP_WDT_RESET`。最终候选再次取得
同一 ROM 复位记录并报告 `E_SIM_WATCHDOG_RESET`，保留 13 次已连接但无完整帧的采样。复位根因待确认。

## 2026-11-18 内部文件系统原始与停机清单

[ADV 的 ESP-IDF 6.1.1 LittleFS 三会话](../tests/firmware/littlefs_partition/source-inventory-summary.json)通过真实 VFS
读取夹具、写入目标文件、卸载与重新挂载。原始清单只有 `FIXTURE.TXT`，首次停机清单新增
`PROOF.TXT`。重启同一隔离服务后仍能分别读回。导出的 1 MiB 分区在新来宾读到
已有文件，使用原始夹具的独立对照报告无该文件。三个会话的导出均与对应运行期证据中
的分区一致，完整释放 Flash 和租约。缺省查询仍返回原形状，空白和重复的
`include_source` 取值返回 400。

[保存快照的内部文件断言](../tests/firmware/littlefs_partition/reviewer-output-summary.json)在 ADV 的 ESP-IDF 6.1.1 LittleFS
和初代 Cardputer 的 ESP-IDF 5.5.4 SPIFFS 上复用普通审核入口。两个新建文件通过。
预期哈希错误、目标不存在及预置内容被改写后的错误哈希分别失败，源和停机均为预期内容的
预置对照为 PARTIAL。六次结果均由来宾串口、原始及停机清单和审核回执交叉核对。
探针未绘制应用画面，整机审核保留 E_NO_FRAME。会话保留证据并释放 Flash 和租约。

## 2026-11-18 All day watch 留存 IWDT 与 RTC 源码对照

[原版 0.3.8 留存证据与只读审核回放](../tests/firmware/crash_diagnostics/watch-retained-rtc-timing-summary.json)
核对了原始 BIN、规范化 Flash、M5StickS3 历史运行时和三个会话 ZIP。两次长输入均报告 CPU1 IWDT。
最后一对 SYSTIMER 告警分别距 IWDT 0.003 ms 和 1.519 ms，两路确认均已超过 300 ms。
快速释放对照的观察窗口没有记录 panic。审核 API 0.14 读回同会话证据，保留独立的时序和未归因结论，
并拒绝错配固件的收据。两次异常位置均对应 RTC 睡眠完成轮询，审计的 QEMU RTC 源码缺少唤醒或拒绝完成状态。
匹配 ELF 不可用。新版原版复跑、模型修正后的原版对照和真机均为 `NOT RUN`。

## 2026-11-18 保存快照的本地 STA 应用断言

[隔离 Linux 三板及负对照](../tests/network/native_sta_peers/saved-sta-operation-summary.json)
通过真实保存快照队列完成同会话 DHCP、DNS、HTTP 和 UDP。ADV 只改回复最后一字节，
保留双向流量，来宾拒绝数据且应用断言为 `FAIL`。缺 Linux 命名空间能力时，原生
准入失败后仍完成离线板级观察，STA 断言为 `PARTIAL`。Core2 另核对了保存的
历史网络设置与当前显式隔离计划。局部网络、画面就绪和云端应用分别取证。

## 2026-11-18 保存快照的原生隔离热点

[同会话审核和最终抓包](../tests/network/native_open_softap/saved-review-summary.json)
绑定 Cardputer、ADV 和 StickS3 的固定本地 DHCP、ARP 和 HTTP 响应。StickS3 正面
A 键通过 GPIO11 检查后启动热点，侧面 B 键被来宾忽略，前置检查保留为部分验证。
Headless 夹具的画面未就绪，与局部网络结论分别记录。同一原版 Assistant 的回归
覆盖门户表单、STA DHCP 和 ARP。

## 2026-11-18 NC1020 ESP-IDF SPI 锁修订重建对照

按发布者源码及原配置重建，仅引入上游 SPI 总线锁的两处执行逻辑变更。
同一原生 1.87、恢复态和 FAT32 夹具中，四次重建版均得到完整画面，
三次独立原版对照中只有一次完整。七次都恢复同一 99,384 字节存档，
执行 407 次 SD 单块读，并保留匹配的应用、ROM、NOR 和会话 ZIP。
结果覆盖该重建版及该组存档，原发布包仍保留，真机未执行。
[重建身份与原版对照](../tests/firmware/cardputer_k132_stock/nc1020-esp-idf-lock-backport-summary.json)

## 2026-11-18 NC1020 原版 SPI 锁交接指令对照

同一份原版恢复态在 1.87 的三轮有界双核取证中有两轮停刷、一轮全帧。
其中一轮 CPU1 成功登记锁请求后阻塞，CPU0 清除待处理位，读到
保持请求而持有者为空，结束 ISR 时未向匹配的信号量发出唤醒。正常对照
选出持有者后发出了唤醒。另一轮停刷的结果队列为空，未确认同一先后顺序。
1.89 独立的单次无追踪回放取得完整画面。
[实际双核指令与锁值](../tests/firmware/cardputer_k132_stock/nc1020-dual-core-spi-cas-summary.json) ·
[上游 ESP-IDF SPI 锁逻辑变更](https://github.com/espressif/esp-idf/commit/2521f3887a78559496c0d2599b0f368ddc24e02b)

## 2026-11-18 NC1020 原版停刷任务现场

相同的 K132 原版 Flash、FAT32 及 G0 存档在四轮都恢复成功。三轮
停刷时，LCD 任务等待无可用令牌的 SPI 总线锁信号量，SPI 结果队列
各已保存一个完成结果。完整画面的一轮等待正常帧队列，SPI 总线
无待处理结果。画面稳定后读取的两次状态一致，共有 392,992 字节
原版可执行代码与参考构建在同一地址逐字节匹配。跨核锁交接时序
与实体画面仍待验证。[停刷对照和原版地址绑定](../tests/firmware/cardputer_k132_stock/nc1020-guest-spi-wait-summary.json)

## 2026-11-18 NC1020 同 Flash 显示对照与跨服务恢复

[原版与 SDK 探针证据](../tests/firmware/cardputer_k132_stock/nc1020-storage-and-display-summary.json)
固定同一原版、SD 种子、应用和最终 Flash 字节。两次正常时序的冷启动分别取得完整
图案和 61.59% 图案，两轮均有 G0 存档。新服务以已导入 ROM/NOR 的 Flash 和
导出的 99,384 字节状态文件恢复到应用循环，帧中仅有部分图案。独立 SDK 探针观测到 SPI
完成已入队及跨核总线锁等待，原版编译进了对应的旧版驱动交接路径。

## 2026-11-18 Dial 原版保存快照 PCM 审核

[独立服务 dry-run](evidence/2026-11-17-dial-audioplayer/review-playback-summary.json)
用相同描述和原版 R1F30。旋钮顺时针一格，取证从轨 1 转为轨 2，两个窗口匹配
524 Hz WAV 的样本。改预期为 1318 Hz 得到断言失败，关闭音频读权限得到取证不完整。

## 2026-11-18 Tab5 转储状态回放

[保留的原版串口和 ZIP 回放](../tests/firmware/crash_diagnostics/stock-write-report-summary.json)
识别 98TAB5 的 31 次写入失败与后续“已保存”冲突。CarPlay、M5TabOS 原分类
保持一致。只读回放核对分类和 ZIP，未重新启动来宾。

## 2026-11-18 Dial 原版 Unit AudioPlayer WAV

[原版与旧版后端对照](evidence/2026-11-17-dial-audioplayer/wav-playback-summary.json)
验证真实 UART 选曲 1→4→2 后的同会话 PCM、暂停、恢复、停止及短曲全盘循环。
各读取窗口匹配原始 WAV 解码 PCM 和证据 ZIP。错误 WAV 400，缺少本地模型 409。

## 2026-11-18 审核的 SD 写入能力判断

[同会话审核与旧服务对照](../tests/firmware/spi_sd_media/sd-write-review-admission-summary.json)
记录 PaperS3 原版能启动、取帧和收键，卡已挂载，写入取证标为 `NOT RUN`。
PaperDIY 的审核计划确认准入，原生探针验证六次 CMD24、拔插和读回。
旧版服务的原版 CardputerDict 仍取得实际写入和 68 字节保留缓存文件。

## 2026-11-18 NC1020 审核保存文件读回

[原版同一 SD 种子的两轮 dry-run](../tests/firmware/spi_sd_media/nc1020-retained-file-review-summary.json)
均观察到 G0 动作后的实际写入，审核停机后核验文件名、大小及哈希。
预期 `/nc1020.state` 时保存文件为 99,384 字节，SD 断言通过。
只改成 `/missing.state` 时报告 `E_SIM_SD_WRITE_PARTIAL`。两轮均释放租约。

## 2026-11-18 Tab5 单 OTA0 身份

[同一原版复验](evidence/2026-11-18-tab5-stock-frame-comparison/ota0-identity-summary.json)
验证 98TAB5 的 OTA0 分区哈希、API 与 ZIP 身份一致，且串口加载偏移为
`0x10000`。98TAB5 软件复位 31 次，仍无完整帧。CarPlay 的 factory
身份和首帧哈希一致，同一原生 DSI 配置取得 14 个有效帧。

## 2026-11-18 Tab5 原版正常启动与无 ELF 取帧

[同一原版 BIN 对照](evidence/2026-11-18-tab5-stock-frame-comparison/README.md)固定
Device Service `c53750bf`，98TAB5 原版 SHA `ea4fb088…` 在 `0.50.0/a4c3468a…`
的 60 秒观察目标内单次启动、没有软件复位，但 29 次帧请求因缺少匹配 ELF 拒绝。
`1.1.0/633a35f9…` 的 DSI + GT911 配置取得连接，29 次帧请求均没有完整帧，
串口记录 32 次启动、31 次软件复位。CarPlay 原版 SHA `4f3bb118…` 在后一配置
取得 14 个有效 720×1280 帧。ZIP、完整 source/runtime/firmware SHA 和实际采样
跨度在摘要中；三个会话及服务均已清理。未连接调试器或发送输入。新旧配置
同时改变运行时与板级/取帧路径，重复复位根因未定；98TAB5 的 OTA 应用身份
解析和正常显示仍开放。

[#227](https://github.com/m5agent/m5stack-esp-emulator/issues/227) 在 Device Service 1.99、
esp-emu 1.1.0 和匹配 GT911 Part 上，用同一 CarPlay 原版在约 1.54 秒取得主页，
两次触摸的报告分别获原版驱动确认，点击打开配对清除确认框。未确认清除。没有旧 BSP
断言或软件复位。界面结果只覆盖该板型和输入，USB/iPhone、独立复位引脚及真机未验证。
[当前原版复验](https://github.com/m5agent/agent-work-logs/blob/8c4997eb70ee10b8af175f631c2d9fa561159fd4/records/esp-emulator/2026-11-17-tab5-st7123-gt911-gestures/followups/2026-11-18-tab5-227-carplay-199/README.md)。

[#226](https://github.com/m5agent/m5stack-esp-emulator/issues/226) 同一原版 Maker Fighter
在 Device Service 1.99 上注册 USB Host 客户端并进入事件等待。只读调试确认 DWC
身份、DMA 启用和根端口供电，端口仍断开。候选能力接口报告 `partial`，未公布端点夹具。
两轮没有完整画面，HID/MSC 枚举和传输未执行。
[原版与能力接口对照](https://github.com/m5agent/agent-work-logs/blob/cb240b4d96bfa470ff7aa19926c8c9f74931a418/records/esp-emulator/2026-11-14-p4-v1-originals/followups/2026-11-18-maker-fighter-dwc-self-check/followups/2026-11-18-maker-fighter-host-setup/followups/2026-11-18-tab5-226-usb-host-capability/README.md)。

2026-11-19，本地工作台和审核后端切换到 Device Service `597e032`。两端回读
Tab5 USB Host `partial`，均未公布端点夹具。OpenAPI 仍为 1.99.0，149 条设备会话
和 129 条 Reviewer 历史及抽查证据保持一致。Reviewer `f0101b6` 就绪，应用文件字节一致。
[常驻切换与两端回读](https://github.com/m5agent/agent-work-logs/blob/e547eefe07c645d55bbe12ecc22d67422499a19b/records/esp-emulator/2026-11-14-p4-v1-originals/followups/2026-11-18-maker-fighter-dwc-self-check/followups/2026-11-18-maker-fighter-host-setup/followups/2026-11-18-tab5-226-usb-host-capability/followups/2026-11-19-tab5-usb-host-resident-readback/README.md)。

## 2026-11-18 经典 Core2 隔离 HTTP

[隔离会话摘要](../tests/network/native_sta_peers/core2-http-linux-summary.json)绑定同一
经典 ESP32 探针与 Linux arm64 QEMU。审核执行计划、准入与回读覆盖显式 HTTP
夹具。只有允许 Host 收到 HTTP 200 和准确正文，拒绝 Host 收到 403。两次 DHCP、
DNS 和二进制 UDP 均通过。缺少命名空间能力在租约分配前拒绝。

## 2026-11-18 Core2 与 Nesso N1 的原生内部 LittleFS

[两种芯片的六个会话](../tests/firmware/littlefs_partition/cross-chip-persistence-summary.json)
各用 ESP-IDF 5.5.4 的来宾实际挂载并写入。停止且保留 Flash 后，重启隔离服务并
导出同一分区，两次导出 ID 相同。新会话读到旧写入，原始种子对照无旧写入。
同会话 ZIP 内分区哈希一致，分区外 Flash 不变，六个租约全部释放。

## 2026-11-18 Dial 原版快转的 GPIO 读回

[两次冷启动](evidence/2026-11-18-dial-fast-rotary/README.md#原版实际读取-gpio-的复验)
验证默认 35 ms 选曲 18/18、显式 5 ms 选曲 15/18。三次漏选均交付完整的 GPIO
相序，按来宾实际读值重算的计数与 UART 选曲一致。5 ms 整圈仍为 PARTIAL，
来宾轮询间隔的成因继续开放。

## 2026-11-18 经典 Core2 受控 STA

[隔离会话摘要](../tests/network/native_sta_peers/core2-linux-summary.json)绑定同一经典 ESP32 探针与 Linux arm64 QEMU。Reviewer 通过原生 `core2-openmac`
执行计划、会话准入与 PCAP 回读；来宾验证 DHCP、DNS A/NXDOMAIN 和二进制 UDP。
错一个回复字节保留连接证据，来宾拒绝载荷；缺少命名空间能力在租约分配前拒绝。
原版云端固件、HTTP、WPA2、物理硬件和浏览器未验证。
## 2026-11-18 PaperS3 原生 GT911 扫描周期

[固件与原版对照](../tests/firmware/paper_runtime/gt911_scan/summary.json)中，ESP-IDF
探针通过 I²C 设为 20 ms。旧版的八次 ACK 后读回间隔为 4.447–6.003 ms，
候选版为 18.757–20.510 ms。两版都读到零点松手和清除后的空闲状态。
原版 Factory V0.5 点按分别切换图标 9/12 和 7/12，仍为 PARTIAL。
候选观测版独立读回两个方向拖动的坐标和松手报告。五个会话已释放。

## 2026-11-18 Cardputer ADV 原版 MP3 播放审核

[同一原版 BIN 与 FAT32 的三轮 dry-run](../tests/uiflow2/api_sweep/cardputer-mp3-review-summary.json)
按下确认键后读到 522.792 Hz 和 522.582 Hz，524 Hz 参考断言通过。改用
880 Hz 参考时，14 个 PCM 窗均未满足断言，审核报告明确标记断言失败。
撤掉音频读取权限时报告取证不足。两个可读轮次的 PCM 块通过各自同会话 ZIP
逐段回验。三轮均释放租约，未提交 Burner。

## 2026-11-18 Cardputer 与 ADV 同会话 WAV 和 PCM API

[两款板原生验证](../tests/uiflow2/api_sweep/cardputer-audio-api-summary.json)在同一来宾中依次
暂存 523 Hz 与零值 WAV。来宾首次录音为 523.217 Hz，替换后录音末段 RMS 为 8。
扬声器 48 kHz 单声道 I2S1 的 DMA 主频为 660.657 Hz。分段 PCM 与同会话 ZIP
逐字节一致，停止后的指标仍可读，全部租约已释放。

## 2026-11-18 Cardputer 与 ADV 隔离 STA

[同会话 Linux 证据](../tests/network/native_sta_peers/linux-session-summary.json)验证两款板的
ESP-IDF 夹具完成 DHCP、DNS A 与 NXDOMAIN、固定 HTTP 正文和二进制 UDP。同一包在仅更换
一个 UDP 回复字节时报告 `udp=0`。缺少命名空间权限的对照在租约分配前拒绝。审核服务
使用实际会话准入和完成后的 PCAP 读回报告传输观测。五个来宾会话均释放租约。

## 2026-11-18 Cardputer ADV ESP32-S3 Flash 转储

[原生会话对照](../tests/firmware/crash_diagnostics/s3-flash-task-summary.json)中，旧版对同一 CRC32
探针仅报告已保存。候选从同一原生 Xtensa 内核上的虚拟 Flash 读取 CRC32 和 SHA-256
转储，各返回五个保存任务。精确匹配 ELF 时，全部任务详情与 Espressif 离线解码一致。
无 ELF 与错配 ELF 均保留 PC/SP。ZIP 与 API 的有界 JSON 一致。默认停止释放 Flash。
显式保留后可读回，只有串口权限时返回 `flash_read_denied`，并保留 panic 符号。

## 2026-11-18 PaperS3 原厂触摸与浏览器 GT911 总线读回

[原版固件与同帧对照](evidence/2026-11-18-papers3-browser-gt911/README.md)在冻结 Chromium QEMU WASM 上运行
PaperS3 Factory V0.5 原 BIN `d6733a0c…`，两轮 15 次触摸中 4 次切换蜂鸣器图标。
成功的 300 ms 和 500 ms 操作均读到正确坐标、按下和松开报告。10 次漏响应
只观察到松手后的清除、空报告读取和再次清除，另 1 次总线证据不足。稳定帧
对照中，共享 RGB565 和 QMP 截屏的图标区域 6/6 逐像素一致。两个会话均
正常关闭，触摸稳定性仍为 PARTIAL。真机未执行。

## 2026-11-18 Cardputer ADV Flash 容量准入

[原版与官方正对照](evidence/2026-11-18-cardputer-adv-flash-capacity/README.md)证明同一 16 MiB
原版先前在实际 8 MiB 来宾的 Flash probe 失败，随后在候选的组合和导入返回 409。
审核保留静态容量原因，无来宾分配。官方 8 MiB 对照正常出帧，所有租约已释放。

Device Service 1.99 与 Reviewer `f0101b6` 再跑同一原版。两个准入接口都返回
`firmware_flash_contract_mismatch`，保存快照复审返回 `E_STATIC` 和两种容量。
官方 8 MiB 对照同轮完成原生出帧、证据 ZIP 校验与停机清理。实机未执行，未提交 Burner。
[当前版本复验](https://github.com/m5agent/agent-work-logs/blob/17f82564772f2f3a7d71ba17a31151931be62656/records/m5stack-esp-emulator/2026-11-17-cardputer-adv-16mb-flash-intake/followups/2026-11-18-cardputer-adv-flash-capacity-current/README.md)。

## 2026-11-18 Nesso N1 ESP32-C6 保存任务栈展开

[CRC32 和 SHA-256 原生会话](../tests/firmware/crash_diagnostics/riscv_c6/session-saved-backtrace-summary.json)
仍使用相同 BIN 和匹配应用 ELF。两次分别展开 main、IDLE 和 esp_timer 的 7、4、5 帧，
逐帧 PC/SP 与 Espressif RV32 GDB 一致。无 ELF 与错配 ELF 保留保存寄存器。
同会话 ZIP、隔离服务重启后读回以及租约释放均已验证。

## 2026-11-18 Nesso N1 ESP32-C6 任务详情

[两份 RV32 原生转储](../tests/firmware/crash_diagnostics/riscv_c6/session-task-metadata-summary.json)
用原有 CRC32 与 SHA-256 探针、同一内核分别跑基线与候选。匹配 ELF 时
三项任务详情逐项与独立离线工具一致。两轮崩溃任务均为 main，优先级
1/1，保存栈已用 288 字节、剩余 3,804 字节。省略和交换 ELF 均保留 PC/SP。
会话 ZIP 与 API 一致，停止和重启服务后仍可读。

## 2026-11-18 Cardputer ADV ESP32-S3 UART 转储

[原生会话对照](../tests/firmware/crash_diagnostics/s3-uart-task-summary.json)用
同一组 8 MiB SDK 5.5.4 探针验证 CRC32 和 SHA-256。早期服务仅记录完整
UART 转储，候选在相同内核上返回五个任务并以匹配 ELF 读取全部任务详情。
两例独立离线结果、同会话 ZIP 和重启后读回一致。留存的 StickS3 原版
watchdog 缺少 UART dump 与匹配 ELF，保留原判定和边界。

## 2026-11-18 Core2 FreeRTOS 任务详情

[同会话 API 与 ZIP](../tests/firmware/crash_diagnostics/session-task-metadata-summary.json)
在 XTENSA `528ab418…` 的两次原生 Core2 会话确认精确匹配 ELF 的任务详情。
abort 与中断 watchdog 分别有 6、5 个完整任务。两次崩溃任务均为
`fixture_fault`，优先级当前值和基础值均为 2。按保存的任务栈指针计算，
已用 1,696 字节、空闲 2,396 字节。两轮全部任务字段与独立离线工具一致。
错误 ELF 与缺少解析依赖时保留原 PC/SP。停止和服务重启后仍可读。

## 2026-11-18 Cardputer GP-SPI 中断分离

[K132 双控制器对照](../tests/firmware/spi_sd_media/cardputer_irq_route/summary.json)
通过真实 GP-SPI FIFO 事务及 Xtensa 待高中断读回。0224 修复了另一控制器清除
原中断源的板级串接错误。三份原厂固件以及原版 NC1020 的外部 SD、ROM/NOR
读回和 G0 均保持通过。无追踪的首次完整 LCD 绘制仍有失败，保留为 PARTIAL。

## 2026-11-18 Cardputer 原生 ST7789 地址方向

[同一 K132 的原生候选](../tests/firmware/cardputer_k132_stock/native-st7789-summary.json)
按 240×320 GRAM、(52,40) 玻璃窗口和固定横屏方向呈现。无追踪运行的原版
NC1020 通过全部 28,800 个自编显示内容像素的三次比对，G0 保存通过，206 ROM bank
和 512 KiB NOR 均逐字节匹配。三份未改动的原厂固件保留各自的画面和输入验收。
首个串口心跳仍可早于来宾完成第一次 LCD 绘制。

## 2026-11-18 PaperS3 浏览器接触时间与 GT911 就绪

[虚拟接触与控制器复测](evidence/2026-11-18-papers3-browser-gt911/README.md#接触时长与-irq-复测)使用同一 Factory V0.5
原 BIN 和冻结 WASM。12 次 300 ms 操作的时长下界均超过 300 ms，按住时均无
GT911 总线访问，松手后才出现清除、空报告和再次清除。四次独立 GPIO48
读回均为按前高、按住时低、松手后首次读回仍低。已确认来宾在接触期间
可见报告就绪。稳定图标与可见全刷两组均有 EPD 扫描，尚未隔离 EPD
负载与 guest 驱动间隙的因果关系。触控稳定性仍为 PARTIAL。

## 2026-11-18 PaperS3 无扫描窗口与浏览器帧轮询对照

[同固件与无扫描控制](evidence/2026-11-18-papers3-browser-gt911/README.md#无扫描窗口与帧轮询对照)复用原版 V0.5 与冻结
WASM。在定向复测的三次无 ET047 锁存行和三次持续扫描接触中，原版均在
松手后才清除 GT911 旧报告。浏览器保持取帧的操作每次发出 9 个请求，
停用组为 0，两组都复现漏响应。持续扫描的三个接触中，来宾同时完成
RTC 日期时间与 BMI270 读取。首次浏览器启动故障单独记录，该次未测试输入。
触控稳定性仍为 PARTIAL。

## 2026-11-18 PaperS3 原生 GT911 驱动读取时序

[原版驱动读取与原生对照](evidence/2026-11-18-papers3-browser-gt911/README.md#原生驱动读取时序)以原 BIN 的 GPIO48 读取位置验证：
一次原生 150 ms 操作中，按下后 7.526 ms 报告就绪，157.832 ms 才首次由
GT911 驱动采样，先清旧报告。160.512 ms 松手，随后仅读到空报告。
另有一次读到按下和松开报告但图标证据未匹配，单独保留。未加观测的
冻结原生版复现成功与漏响应，浏览器和真机边界不变。

## 2026-11-18 PaperDIY 原生 SD 写入时间戳

[同固件、同 FAT32 夹具的虚拟设备复验](../tests/firmware/spi_sd_media/paperdiy-write-stamp-summary.json)
在首次插卡后观察到时间戳递增、6 次 SPI CMD24 和正常卸载。拔卡期间
请求返回 `sd_media_ejected`，重新插卡时介质身份变化，来宾读回并卸载，
时间戳保持不变且没有 CMD24。停机会话保留的 `/PROOF.BIN` 哈希与探针
内容一致。夹具源卡不变，worker 租约清空。

## 2026-11-17 Cardputer SPI 空闲接收

[原生 Cardputer 复验](../tests/firmware/spi_sd_media/idle-rx-dma-summary.json)用同一
ESP-IDF 探针和 FAT32 卡验证 SPI3。基线在 SD 片选为高时漏写接收 DMA，
补齐后按 1、4、16、64 字节均读回 `0xff`。两边都通过片选为低的 FAT
文件读回和片选为高的非 DMA FIFO 接收。原版 NC1020 的首个 ROM bank
仍耗时约 5.9 秒，继续触发任务 watchdog，完整 ROM/NOR 冷导入保持 PARTIAL。

## 2026-11-17 PaperDIY 原生 SD 热插拔

ESP-IDF 驱动在同一 Device Service 会话收到四次 GPIO48 中断。首次
插卡可读写 FAT32，拔卡期间挂载超时，再插入可读回已写入的文件。
旧后端拒绝热插拔，新后端保留开机挂卡路径。
[虚拟设备证据](../tests/firmware/spi_sd_media/paperdiy-hotplug-summary.json)

## 2026-11-17 Tab5 ST7123 关机锁存

原版 Arduventure 1.0.0 长按电源图标后，HP I²C1 上的 PI4IOE2
输出使虚拟 P4 EN 进入低电平。保留最后一帧，来宾串口静默，显式会话
复位后恢复原版帧。短按和图标外长按均保持运行，CarPlay GT911 单指拖动
与确认页回归通过。[运行配置与精确摘要](evidence/2026-11-17-tab5-power-latch/README.md)

同一原版的 [DSI 并发读取复验](evidence/2026-11-17-tab5-power-latch/dsi-receiver-summary.json)
覆盖四个无缓存 HTTP 客户端。按 125 ms 节奏，基线与候选均通过关机图和重启图的哈希校验，
候选该次复验返回 237 张 PNG。25 ms 对照保留了一次重启画面超时和一次原版全流程通过，
原生推送的通用丢包警告仍可复现。

## 2026-11-17

[StickS3 原版首次配网](evidence/2026-11-17-sticks3-portal-page/README.md)使用原版应用 `5c7c0b74…`、合成 Flash `9627c7bc…` 和新原生 QEMU `eca4ab4b…`。同一隔离会话取得真实关联、DORA、ARP 和 HTTP 200 完整首页。保留仅允许夹具 SSID 的同镜像负对照和来宾 HTTP 开启前拒绝连接的观察。

[StickS3 原版同会话配网与 STA](evidence/2026-11-17-sticks3-portal-station/README.md)在原版应用 `5c7c0b74…`、Flash `9627c7bc…`、原生运行时 `e565b98f…` 上完成正常表单、实际关联、第二次 DHCP DORA 和分配地址的 ARP 回应。旧运行时同表单诊断停在扫描阶段，最终运行时上的只读门户仍通过。

2026-11-18 [StickS3 原版两次复位后重连](evidence/2026-11-18-sticks3-station-rejoin/README.md)在相同原版应用和冷 Flash 上采集三次真实启动，分别验证配网 DORA 与复位后的 STA DORA/ARP。事务号跨复位复用时，仍需按捕获分界核对当前交换。

[Cardputer 原生音频](../tests/uiflow2/api_sweep/cardputer-audio-summary.json)在初代与 ADV 的普通 Device Service 会话各验证 440 Hz 麦克风注入和 660 Hz 扬声器输出。两个独立静音输入均读回全零，native I2S1 保留 pilot 后的静音采样。初代默认会话修正后保存生成源与真实 DMA PCM，覆盖注入仅保留 provenance。浏览器和物理声学未执行。

[ESP32-S3 IWDT 时序取证](../tests/firmware/crash_diagnostics/s3-iwdt-timing-summary.json) 用同一 Cardputer 原生 QEMU、同一 ESP-IDF CPU1 watchdog 探针验证开启和默认关闭。两次均出现 guest CPU1 watchdog。开启时只输出一条 TIMERGROUP1 stage-0 摘要，包含 SYSTIMER 两目标、各核确认及 CPU0 喂狗距到期的实测间隔。NC1020 原版未在此候选运行时上验证。

[SkyCompass Satellite 3.6 原版 STA](../tests/network/native_sta_peers/original_skycompass/README.md)从 Cardputer ADV 的原版界面完成扫描和 DHCP，在专用 Unix Ethernet 对端接收 DNS 和固定 SNTP，来宾读回指定 UTC。保留 DHCP/DNS 并扣留 NTP 响应时，原版无成功同步；公开 HTTP 和实体网络未执行。

[设备能力预检](../tests/uiflow2/api_sweep/device-capabilities-summary.json)核对正确 QEMU、缺失二进制、错误机器及不支持型号的独立返回。ADV 预检报告 SPI SD 接入后，同一个隔离服务使用原版 MP3 固件与同一张 FAT32 夹具验证了读卡、帧变化及输出 PCM。能力预检使用当时的模型登记。

[Tab5 原版取帧与单指拖动](evidence/2026-11-17-tab5-st7123-gt911-gestures/README.md)在同一个隔离 worker 按规范化 Flash SHA 选择 ST7123 或 GT911。Arduventure 在实际 GPIO 软件 I²C 板型探测通过后输出含游戏启动画面的 720×1280 原始帧。GT911 探针读到六个有序触点、释放及实际 I²C 确认，CarPlay 空白拖动和弹窗单击分别验证。该轮 ST7123 只做到原版取帧。后续 [ST7123 单触点](evidence/2026-11-17-tab5-st7123-touch/README.md)经设备 I²C/IRQ 探针和原版 Arduventure A/B、四方向验收，同一 worker 复测原版 CarPlay。[ST7123 长按](evidence/2026-11-17-tab5-st7123-hold/README.md)以独立来宾证实单触点持续与释放，原版关机前的界面及实际 PI4IO 脉冲通过。终态断电部分验证。[ST7123 拖动探针](evidence/2026-11-17-tab5-st7123-drag/README.md)通过实际 GPIO23/I²C 读回正反向轨迹和释放，并复验两份原版的既有输入。

[原生崩溃验收](../tests/firmware/crash_diagnostics/summary.json)在 `cbc0ea74…` 的 Core2 来宾分别触发 CPU1 abort 与真实中断 WDT。后者报告双核寄存器 PC。两个会话均输出 UART core dump 标记，匹配 ELF 能解析探针函数，其他 ELF 保持未解码。已验证同会话证据 ZIP 和停止后重启服务读回。

[Core2 会话任务上下文](../tests/firmware/crash_diagnostics/session-task-context-summary.json)用同一 watchdog、abort 固件的两次新原生会话验证。API 和 ZIP 对两份 UART dump 核验 CRC32，分别读出 5、6 个保存上下文。匹配 ELF 将两次故障任务的 PC 分别解析为 `trigger_fault`、`panic_abort`，并经停止与服务重启后读回。

[原生 ESP32-C6 UART 转储](../tests/firmware/crash_diagnostics/riscv_c6/session-core-dump-summary.json)用两份 Nesso N1 探针分别验证 ELF32 CRC32 和 SHA-256。每次读取 3 个任务，GDB 独立读回任务数和崩溃任务 PC/SP。两份 API 与 ZIP 一致，停止并重启服务后仍可读；Core2 两种原有故障回归通过。

[Core2 离线任务解码](../tests/firmware/crash_diagnostics/offline-task-summary.json)复用了上述两份同会话 ZIP、合并 Flash 和应用 ELF。真实中断 WDT 与 abort 的 UART dump 分别通过 CRC32 校验并读出 5、6 个 FreeRTOS 任务，均定位 `fixture_fault`。交换 ELF 后在调用解码器前拒绝。

[Core2 实时 CPU PC](../tests/firmware/crash_diagnostics/live-cpu-pc-summary.json)使用同一份 watchdog 探针，在原生 QEMU `eecf42ad…` 读取两核 PC。运行状态保持，测试夹具暂停后的两次读取一致，恢复后在同会话重现 CPU1 WDT 与 UART dump。停止后拒绝实时读数。

[ESP32-S3 BBPLL 校准完成](../tests/firmware/littlefs_partition/bbpll-6-1-summary.json)：同一 ESP-IDF 6.1.1 Cardputer 镜像在参考运行时停于 `0x6000e040` bit 24 读取。0211 候选完成 LittleFS 读写、重挂载和复位，ESP-IDF 5.5.4 两板及空卷对照通过。

[原生 C6 RISC-V 崩溃符号](../tests/firmware/crash_diagnostics/riscv_c6/summary.json)保留同一 Nesso N1 abort 固件的旧、新 API 对照。精确匹配 ELF 解出 guest MEPC `panic_abort` 与 abort 调用点 `trigger_riscv_abort`，与 Espressif 工具一致；错 ELF、未上传 ELF 均不解码。

[原生 C6 实时 PC](../tests/firmware/crash_diagnostics/riscv_c6/live-cpu-pc-summary.json)在 Nesso N1 通过本地 QMP 核对 ESP32-C6 machine、Espressif CPU 模型和单核 RISC-V32 拓扑。原 MWDT 探针运行和暂停均读到 CPU0，暂停两次读数一致。原 abort 探针在同一会话另取 guest MEPC 与精确 ELF 符号。Meshtastic RFID Demo 原镜像只验证 ROM 启动后的当前 PC；Core2 对照仍返回双核 PC，两个运行时在停止后均拒绝实时读取。

[会话私有文件系统夹具](evidence/2026-11-17-internal-filesystem-fixtures/README.md)：Cardputer/StickS3 的 UIFlow2 LittleFS 与 Cardputer/StickS3/Dial 的 ESP-IDF SPIFFS 都通过真实数据分区夹具路径。保留原 artifact 和以有效 Flash SHA 核对区间外字节的结果。SD 另有停止后清单、哈希导出、重启复用及活动状态拒绝的证据。

[ESP-IDF LittleFS](../tests/firmware/littlefs_partition/summary.json) 在初代 Cardputer、ADV 上用 5.5.4 通过 subtype `0x83` 预置、读取、写入、重新挂载及同会话复位。两份源镜像和可写区间外字节一致，空分区对照未读到预置文件。6.1.1 对照未到应用入口，LittleFS 未执行。

[CardputerDict 0.6.4 原版](evidence/2026-11-17-cardputerdict-stock/README.md)通过正常会话及 saved-snapshot 审核，从自编 FAT32 StarDict 词库查词。缺正文和无卡对照均回退，完整审核仍为 `SIM_PARTIAL`。0.3.0 未执行。

[原生语义输入](evidence/2026-11-17-semantic-native-input/README.md)：ADV 原驱动 56 个物理键与旧 runtime 负对照，K132 Fn、StickS3 A+B/双击/4999 ms 长按和 Core2 两次接触均取得客体证据。Dial 默认对照控制器 9/9、原 RotaryIRQ 3/9，后续 35/50 ms 显式速度原驱动 6/6；StopWatch 原版复审提交关闭并保留应用行为 PARTIAL。

[Dial 普通服务输入](evidence/2026-11-17-semantic-native-input/dial-default-pace-summary.json)使用同一 UIFlow2 镜像和原生运行时对照：旧 5 ms 入口 1/8，35 ms 默认入参后正反转 12/12。ESP-IDF ISR 验证了两种速度的全部相序。省略探针的同步 LCD 重画后，显式 5 ms 也在原 RotaryIRQ 上准确计数 6/6。

[Dial AudioPlayer UART](evidence/2026-11-17-dial-audioplayer/README.md)记录候选原生运行时的两端口官方驱动复验及空介质负控。原版 vinylM5Dial 1.0 在 PORT.B 识别虚拟曲目，按默认旋钮输入切换第 1、4、2 轨。当时原版屏幕为全黑，按键和触摸现象保留为失败对照。

[Dial GC9A01 GPIO 探测](evidence/2026-11-17-dial-gc9a01-gpio-probe/README.md)记录同原版 R1F30 BIN 在 0218 的非黑帧、正反向 35 ms 整圈、触摸及物理按键经 UART 验证。显式 5 ms 整圈保留通过及漏选曲对照，同时保留旧版无 GP-SPI 传输及官方 UIFlow2 非黑帧对照。
[Dial 快速旋转时序](evidence/2026-11-18-dial-fast-rotary/README.md)记录 0220 同 GPIO ISR 夹具的原生边沿时间 A/B、UIFlow2 同步重画控制，以及相关 vinylM5Dial 原版选曲证据。

[Device Service SPI SD 准入](evidence/2026-11-17-spi-sd-admission/README.md)在原生 Xtensa `06db397c…` 上验证初代 Cardputer、Cardputer-ADV 和 PaperS3 的 FAT32 目录、读写和重新挂载。初代 Cardputer另有跨会话读回和无卡负控。PaperDIY 卡检测、浏览器与实体设备仍未验证。 [导出复验](evidence/2026-11-17-spi-sd-admission/export-summary.json)在同一 FAT32 镜像校验目录时间戳修复、运行时拒绝、内容寻址导出和服务重启读回。

[SPI SD 挂载容量复验](../tests/firmware/spi_sd_media/spi-capacity-summary.json)用同一 NC1020 原版和 96 MiB 测试卡定位了重复接入 SDMMC 的启动错误。修正后原版挂载卡并开始 ROM 导入。PaperDIY 新的 96 MiB 读写、重挂载和同会话复位读回通过。

[NC1020 原版 G0 存档](../tests/firmware/spi_sd_media/nc1020-save-summary.json)使用精确原版内嵌 ROM/NOR，在可写 FAT32 上保存了 99,384 字节。停止并导出后，新会话读回存档并继续输出心跳。保存快照复审另用输入后串口事件断言和停止后文件清单确认同一功能，完整审核仍需人工复核。自编 ROM/NOR 冷导入中，64 MiB FAT32 的有界运行到达 128/206；64 MiB FAT16 的 16 KiB 簇减少早期导入耗时，首轮到达 96/206 后出现 CPU1 中断 watchdog 和来宾复位。

[PaperDIY 原生 API 验证](../tests/firmware/spi_sd_media/paperdiy-sd-detect-api-summary.json)使用同一 SDK 固件和 FAT32 镜像，在 `cbc0ea74…` 上确认 G48 有卡低、无卡高及读写重新挂载。旧二进制 `ba82940a…` 仍可无卡运行，有卡请求返回 `409 storage_not_supported` 且无会话分配。

[Cardputer 原生 STA 夹具](../tests/network/native_sta_peers/README.md)在隔离 macOS 测试路径用初代 Cardputer 和 ADV 逐项完成 DHCP、HTTP 正文核对、DNS A/NXDOMAIN、UDP 精确字节校验及同会话 PCAP。错误 UDP 响应仍有双向流量，但来宾业务断言拒绝。Linux namespace 正向执行仍待验收。

Cardputer 与 ADV 在原生 Xtensa `eecf42ad…` 使用同一 SDK 固件 `25eaf534…` 完成 SoftAP 认证与关联。旧版本未向测试站返回认证帧。新运行时复验开放 STA、WPA2 STA、错误口令负控和 PaperDIY 同 FAT32 介质读写。SoftAP DHCP 和门户保持未验收。

[原生开放 SoftAP 夹具](../tests/network/native_open_softap/summary.json)在 Xtensa `201c3611…` 上复用 SDK 夹具 `25eaf534…`。Cardputer 和 ADV 各自通过 Device Service 的私有 UNIX socketpair 获得 DHCP 租约、ARP 回应和固定 HTTP 正文。ADV 同会话复位后再次通过，两个并发租约、正常退出及服务中断的清理均有收据。原版应用门户尚未验证。

[StickS3 按键配网夹具](../tests/network/native_open_softap/sticks3-button-summary.json)在原生 Xtensa `5f8a5f38…` 上运行 SDK 镜像 `85eeb128…`。无输入没有认证、关联、DORA 或 TCP。BtnB 的 GPIO12 低电平被来宾读到，AP 保持未启动；BtnA 的 GPIO11 低电平之后才出现 AP 启动、关联、分配地址和固定 HTTP 正文。复位后必须重新按 A，同一捕获保留两轮 DORA/HTTP，停止后租约归零。

CarPlay 原版 `4f3bb118…` 在可选 Tab5 DSI/GT911 路径使用真实 `POST /input`。空白处单击保持已稳定的原生帧，清除配对按钮单击打开了确认对话框；两次各有 13 个已由来宾读取并应答的控制器报告。已验证的归一化 Flash 可单独准入，其它原版可保留原路径。USB Host 手机握手、其它触摸板修订和拖动仍未验收。

## 2026-11-16

[Cardputer 原生组合验证](evidence/2026-11-16-cardputer-native-integration/README.md)：源码 f2f26604…、原生 Xtensa 06db397c…，独立验证原版 M5Apps 2.7 和 #230 的四个原版执行映像。M5Apps 实际首帧、默认空闲熄屏、A 唤醒、Enter 主菜单均在无跟踪及带跟踪下取证。#230 实际键盘响应与两份 ADV 的 ACK、键盘 FIFO 均通过。EXTMEM 27 项、显示三板各 14 项及 Core2 负控 13 项通过。

[ESP32 引导偏移校验](evidence/2026-11-16-esp32-bootloader-offset/README.md)：原版 `16cd916a…` 在旧服务误判有效，串口重复 19 次 ROM 读头错误并留下 135×240 全黑帧。同一 BIN 在修复候选 `1cb1975b…` 的合并、导入和历史镜像会话入口前被拒绝，静态审核为 `E_STATIC`。官方 UIFlow2 固件 `9b553277…` 的 `0x1000` 引导布局通过并进入 Cloud 画面。原生 Xtensa `5ce7d9f5…` 与 ROM 不变，保留首次观测失败和独立复验。

[Cardputer GPIO 板型探测](evidence/2026-11-16-cardputer-gpio-board-detect/README.md)：四份原版映像在基线 `5ce7d9f5…` 复现 61 秒黑帧和板型 136。定向候选 `1472f4ac…` 四份都显示并响应一次明确按键，两份 ADV 经 GPIO I²C 读到 TCA8418 ACK，并经硬件 I²C 读回 Enter 的按下和松开。两款 Cardputer 和 StickC Plus2 的 GPIO/ST7789 qtest 各 14/14。物理设备、浏览器和其它应用功能为 NOT RUN。

[Tab5 原版启动对照](evidence/2026-11-16-tab5-original-startup/README.md)：CarPlay 4f3bb118… 和 M5TabOS 08aa10d0… 在 esp-emu 0.50.0 分别命中 BSP 板型探测及 USB DWC 自检断言。1.0.0 的两次同 CSR 单步进入异常向量，0.50.0 对照转到 PC+4。各会话使用 C6 伴生实例，原应用分区字节及清场通过。帧接口需要匹配 ELF，未获得 framebuffer。触摸及 USB 主机数据面仍开放。

## 2026-11-14

[Pages 发布与 HTTPS 限定验收](evidence/2026-11-14-pages-local-qualification/README.md)：实际源码 `70ef503f…`、manifest `54fc8d8f…` 的完整串行 72/72、2,993 checks 及全部子进程 exit 0；另有原版 CoreMatrix 1 guest 与 Canvas/COI 18 host controls。75 份子报告闭集分别保留，Chrome `157.0.8103.52` 前后及 393 次 executable SHA 采样一致。发布包 `8c25e92e…`、186,574,444 字节已复算，导出 2,179 文件；42 份既有 runtime 字节未变。Prepared 工作流 `43511659965` 与 deployment `7776988548` 已成功，正式 HTTPS 全部 2,179 文件/304,564,570 字节匹配，0 错误/重试。其后 HTTPS CoreS3 原参考示例 49/49、SDK 候选 34/34，实际触摸、PIR、10 份帧哈希和正常退出通过，20 次外层浏览器采样一致；两个子报告版本缺项仍为 NOT_RECORDED。两例各冷启/重开，共四次生命周期，不扩大用例基数。hosted 全量 NOT RERUN，旧 FAIL/PARTIAL 保留；原生 C6 GPIO 未进入 WASM。

[最终 main 与原生用户路径后验](evidence/2026-11-14-native-identity-delivery/README.md)：源码 `70ef503f…`、C6 `69493c4e…` / Xtensa `5ce7d9f5…`，主分支与同提交 CI 已完成。指定工作台上 Nesso 原执行分区加同一 VFS 探针 `16255a35…` 两轮 32/32、22 次输入与一次重置、APP 字节和 ZIP 8 成员核验及清理通过；原版 CoreS3 `5847a2bc…` 的独立 195 秒 UI/身份 30/30、5,870 次 frame 304、运行错误零。Cloud 仍为 7 次文本心跳、6 次控制 PING/0 PONG、120.047286 秒后 guest-first FIN，持续连接 FAIL。Cloud ZIP 无 Flash 成员，不声称 postrun APP 分区读回；两条执行均非 browser-WASM 或物理硬件。

[同一新 C6 的原版应用复验](evidence/2026-11-14-native-identity-delivery/README.md)：实际执行源码 `0e00cdcb…`，不改写为最终 service HEAD。Mesh A 合同观察 150 秒、8/8 加视觉通过，Bruce 观察 150 秒、6/6 加触摸/复位视觉通过，Honeypot 观察 180 秒、7/7 配置控制台通过但联网范围 PARTIAL；单独 Mesh B 观察 150 秒、5/6，选择观察断言未满足的原始 FAIL 保留。原版选择合同为 A 长/短，不能由不同 B 观察推导按键缺陷。四窗口原应用分区不变、取证后清理，首轮横竖屏观察器基础设施失败保留；不授 RF、Honeypot AP/HTTP、其它 Mesh 路径或 Pages 通过。

[C6 修复后完整原生矩阵](evidence/2026-11-14-c6-gpio-irq/native-matrix/README.md)：执行源码 `0e00cdcb…`、C6 `69493c4e…`、Xtensa `5ce7d9f5…`，70/70、每例一次且零自动重试，全部原应用分区保持一致并清场。与候选 `014841a8…` 的 523 个相关源码文件字节相同，明确不冒充同一提交执行；原 Mesh/Bruce/Honeypot 应用、部署与浏览器独立验收。

[C6 普通 GPIO 中断](evidence/2026-11-14-c6-gpio-irq/README.md)：新 runtime `69493c4e…` 与旧 `80d92a6c…` 在同 BIN、输入和 ROM 上对照。Nano IDF 旧 12/21、新 21/21；Nesso IDF 旧 14/26、新 26/26；原版 Nesso UIFlow `fcbd588f…` 保留执行分区并组合 VFS 探针为 `16255a35…`，可见 Device Service 的两轮/一次复位为旧 20/32、新 32/32，真实回调由零变为每轮六次。ZIP、执行分区 SHA、画面及清场独立核验；初次前置依赖失败保留。新增矩阵 case 16/16 和可移植 IDF runner 21/21 分别通过。不是未改全 BIN、物理中断时序、浏览器 WASM 或部署后验收。

[云端身份能力与回执复验](evidence/2026-11-14-cloud-identity-capability/README.md)：执行源码 `3a4408e4…`、站点 `c9a3b79f…`、同一原版 CoreS3 `5847a2bc…` 与 Xtensa `5ce7d9f5…`。授权身份 195 秒的 UI/身份 36 项通过，5,847 次 304；标准 PONG 仍为零并超时重连，持续连接 FAIL。默认持久 key 的独立 45 秒 27 项通过、1,176 次 304，取码与未绑定状态分开显示。真实旧服务拒绝身份参数发生在 POST 前。前置 COI、阶段划分及随附 Chromium 304 事件差异造成的脚本失败均保留；新观察没有改写旧 FAIL。

[UIFlow2 身份与 WebREPL 心跳分层诊断](evidence/2026-11-14-uiflow-cloud-identity/README.md)：同一 CoreS3 原 BIN `5847a2bc…`、Xtensa `5ce7d9f5…` 的默认会话身份在约 68 秒出现 20 次有效握手、云端身份拒绝及 server-first FIN。授权身份收到真实 `deviceConnected` 和文本心跳，但无 control Pong，约 151 秒后 guest-first FIN，串口明确 PONG 超时；不能称长期连接通过。独立宿主标准协议对照仅作为诊断，未替代虚拟设备验收。旧配对码获取结果不等于账号绑定或 WebREPL 就绪。

[COI 条件取帧修复](evidence/2026-11-14-uiflow-cloud-identity/README.md)：真实 Chrome 13 例对照包含旧 Worker 失败及原地址更新恢复。同一原版 CoreS3 在修正后的候选站点 `a0705b95…` 完成 195 秒观察，5,859 次 304 成功、运行期 API 请求失败/HTTP 错误/页面错误均为零；真实云端 PONG 超时及重连仍 FAIL。证据 ZIP `503c88a7…` 校验和停止清场通过，先前页面误判及 910 次取帧失败保留。主机全量 Python 2,217 项通过、8 项跳过；该主机结果不替代 guest 执行。

[Tab5 稳定后端原版复测](evidence/2026-11-14-tab5-stable-originals/README.md)：固定服务 `a5990e72…`、正式 v1.0.0 `cdfe1e8f…` 下，原 UIFlow2 `94b6b43c…` 的 120.909 秒包含 133 次旧 CSR 指令故障；原 Maker Fighter `d9696236…` 的 60.516 秒包含 79 次同类故障，USB 未到达。两个 guest 均 FAIL，应用区原字节、4 项 ZIP manifest、完整 P4/C6 角色与清理均通过独立审计。后置 GDB 不是 fault-stop，不据零 DSI 推断 PHY 结论；此前失败不覆盖，未替换常驻后端。

## 2026-11-13

原生后续：[SPI SD / RMT / 缓存 / C6 / SDK 竞态对照](evidence/2026-11-13-native-compatibility-followup/README.md)分别绑定原 BIN、运行时和失败控制；最终组合矩阵与常驻交付已由下方独立证据追加，旧失败及原有执行身份保持不变。

[重新构建后的独立复验](evidence/2026-11-13-native-runtime-recovery/README.md)：Xtensa `e529a11c…` 的原 Atom Lite watchdog 阻止交付，其 Matrix/Core2 原路径与五款显示方向结果分别保留；C6 `e4c9bb8d…` 完成七份原版复验，原 Launcher 的错误 mutex 释放链有实际指令追踪。旧运行时及部分原始 ZIP 已丢失；源码重建一致不替代新二进制运行。

| 范围 | 结果与身份 | 证据 |
| --- | --- | --- |
| 经典 ESP32 时钟与 C6 USB 后续 / virtual-device validation | `4a5d28e6…`、Xtensa `5ce7d9f5…`、C6 `80d92a6c…`：原 JIGGLER 两轮有界自适应的主界面后虚拟时间下界均超过 300 秒，默认模式在设置页后继续至少 15.866 虚拟秒。C6 原 Mesh/Bruce/Honeypot 及三页串口切换、Nesso 共享 pad 17/17 通过。联合环境负载回归 69/69、每项单 attempt、零 retry，执行 964.700 秒并清场。main 已快进且两常驻角色健康检查通过，发布后 9/9 配对与编程、两份原版 dry-run 通过，首次 dry-run 脚本依赖失败保留 | [原版、控制器与逐项矩阵](evidence/2026-11-13-native-clock-usb-followup/README.md) |
| main 与常驻发布后验收 / virtual-device validation | 精确源码 `4f09fcba…`、CI `43414271086`、Xtensa `35c35ef2…` / C6 `3679e74e…`：两个常驻角色更新，八条原版云端配对及一条网页本地编程通过；八云端复用第二轮，最终编程来自第四次，前三次脚本 INFRA_FAILED 保留。五份原版方向与 MP3/2048 dry-run 通过；历史/配置/备份核对及最终清场完成，Burner 未提交 | [交付、同会话摘要与边界](evidence/2026-11-13-native-resident-delivery/README.md) |
| Core2 AWS 最终显示控制 / virtual-device validation | 同原 BIN `22ee8c0f…` 在 `35c35ef2…` 观察 90.024 秒，1 boot/0 fatal，三张介绍页的时钟和滚动条继续更新，应用字节不变并取证后清场。首次路径解析 harness 失败与 BMI270 读取错误保留；不授传感器、触摸或云端功能 | [原 BIN、帧与完整串口摘要](evidence/2026-11-13-native-resident-delivery/aws-summary.json) |
| #225 StickC Plus2 GPIO 显示与 BR/EDR 定时器 / virtual-device validation | 148 补丁 fresh Xtensa `0d53fcb1…` 通过 GPIO 与 BR/EDR qtest。原 JIGGLER 在默认 shift 5 经 C 长按到主界面，85 秒无复位；同原 BIN 的 auto 对照在 guest 14.844 秒触发 IDLE0 任务看门狗并复位。Plus2 UIFlow2 按键和 Core2 触摸回归通过。BLE HID 未验 | [运行时、原 BIN、回归与失败控制](../tests/firmware/stickc_plus2_bt_lp_clock/rwbt-sleep-evidence-summary.json) |
| 最终原生高负载矩阵 / virtual-device validation | 执行源码 `890acf8f…`、Xtensa `35c35ef2…`、C6 `3679e74e…`：两轮各 69/69，3×23 scopes，单 attempt、零 retry；1,269 个正式采样全部 ≥10，最低 10.3735。进程/套接字清场且前后 pins 一致；历史失败保留，main/常驻交付另验 | [两轮、六 scope 与逐例 SHA](evidence/2026-11-13-native-final-regression/README.md) |
| 146 补丁 fresh 原版复验 / virtual-device validation | Xtensa `35c35ef2…` 上原 Lite/Matrix/Matrix v1.1 各 130 秒，原 UIFlow1/HamRadio 各 180 秒；应用字节不变，真实输入/帧/网络/SD 子路径通过，Matrix HTTP 404 保留。SD/IMU 两项定向 case 单 attempt 通过；Pillow harness 错误另记 INFRA_FAILED；完整高负载和发布未由此授予 | [精确 SHA、阶段帧和清场](../tests/firmware/classic_factory/final-0194-0198-summary.json) |
| C6 PCR/MWDT 计时对照 / virtual-device validation | 原 `e4c9bb8d…` 六控只过 80 MHz；增量 `d7a6f11d…` 六控通过，原 RFID 5 秒首超时恢复为 5002 guest ticks，但 IDLE 未喂狗导致重启仍 FAIL。全 OFF 阶段 host 边界另发现零时循环，最终修复另验，不授整组发布 | [controller 与原 BIN 两类原因](../tests/firmware/esp32c6_mwdt_clock/README.md) |
| 19 补丁 fresh C6 / virtual-device validation | `3679e74e…` 上六项 PCR 时钟和三项 OFF 阶段控制通过，Nesso 外设/LoRa 单 attempt 通过；原 Mesh/Bruce 各超过 150 秒，按键/触摸/唤醒/请求 reset 后重挂载通过。原 RFID 仍一次非请求重启；五个 Device Service 会话均取证后停止，Flash/租约及进程清场 | [新 SHA、原 BIN 与失败历史](../tests/firmware/esp32c6_mwdt_clock/final-runtime-summary.json) |
| #226 Tab5 原版 USB 自检 / virtual-device validation | 原 `d9696236…` 在 P4 `a4c3468a…` 观察 40.199 秒、20 次 GSNPSID 断言，应用分区不变并取证后清场；同完整串口使用实际 `runtime=qemu` 重分类为模型缺口。最初无 guest 的 HTTP 400 和旧错误参数报告保留；USB 数据面/应用就绪未通过 | [同路径运行、分类重放与边界](../tests/firmware/tab5_usb_model_gap/README.md) |
| IRQ/CPU 变频候选 / virtual-device validation | 0194 记录实际高优先级 IRQ 槽，0197 保持变频 CCOUNT 连续并重排未来 compare；增量 `a2c5e415…` 原 Matrix/Lite 各 130 秒与 UIFlow1 180 秒通过，旧失败和仅恢复 MEMW 门控的失败保留。最终 fresh 组合验收另行追加 | [控制历史与边界](../tests/firmware/classic_factory/irq-clock-recovery-summary.json) |
| Nesso 触摸总线 / virtual-device validation | `e4c9bb8d…` 上原 Launcher 的实际错误任务释放链已定位；完整固定 Launcher、M5GFX 0.2.19 和固定 master 三组源码未修/修复对照通过。修正版各超过 155 秒，完整应用菜单/触摸/返回/设置正常；原发布 BIN 仍 FAIL | [源码、输入、SHA 与复现](../tests/firmware/nesso_touch_bus_shared/README.md) |
| #205 原生帧方向 / virtual-device validation | native `fb90044a…`，原版 Bruce/Launcher/PulseOS/AirMouse/小智分别90/90/270/180/0度，同sample独立Pillow全像素一致、可读帧和取证后停止通过。192项相关host/API checks通过；额外UART探针未同步保留失败，镜像/reset只有host C证据 | [方向、固件身份与边界](evidence/2026-11-13-native-frame-orientation/README.md) |
| #188 Tab5 服务与原版运行时对照 / virtual-device validation | 原版 `94b6b43c…` 应用字节保留；0.51.0 PHY lock=0、rc2 CSR 0x346 illegal instruction 均 FAIL。独立旧参考 `04a809b7…` 首触摸发布修复后实际坐标640,520及帧计数1→2 PASS；完整Flash/cache、会话ELF/eFuse边界已修。最新应用仍 OPEN，全部取证后停止 | [运行身份与边界](evidence/2026-11-13-tab5-service-boundaries/README.md) |
| UIFlow2 配对交付后复验 / virtual-device validation | main `8598b1f6…`、native `dcb5c9f3…`：更新后的 main/review 角色共八次原版配对及一次本地编程通过；旧历史保留、全部取证后停止。完整平台 2098 项（1 skipped）、Node、四 validators 与远端 CI PASS。首轮 observer 路径解析失败保留并独立重跑 | [固定交付记录](https://github.com/m5agent/agent-work-logs/blob/1d3fae72bd990be3ddda105e4185f665916c8e7d/records/esp-emulator/2026-11-13-uiflow-cloud-startup/followups/2026-11-13-published-source-paths/README.md) |
| #211 当前导出浏览器复验 / virtual-device validation (browser WASM) | UI `8598b1f6…`、site `48d868d8…`；固定 LVGL/PIR demo 49 checks，原版 CoreS3 `1324f12d…` 13 checks。真实触摸/像素、PIR、双 SHA、REPL 独立不可用状态、下载、错误 SHA 负控及 CDP Worker 清场通过；本地测试服务器重复响应头失败已修并保留 | [结果、身份及边界](evidence/2026-11-13-browser-skill-acceptance/README.md) |
| UIFlow2 原版云端配对 / virtual-device validation | 最终 native `dcb5c9f3…` 上，CoreS3/StickS3/Core2/AtomS3R/StopWatch/Cardputer ADV 六份固定原版经新 cloud API 完成 DHCP/DNS/SNTP/MQTT，收到实际配对回包并逐帧确认官方六位码；原 boot/main 保留，仅 NVS 与尾部补齐。真实网页两板入口及独立本地编程绘图对照通过，均取证后停止；旧黑帧入口和三次未补齐长度失败保留。常驻部署 NOT RUN，browser-WASM 联网及物理硬件不继承 | [结果、复现与边界](evidence/2026-11-13-uiflow-cloud-startup/README.md) · [白名单摘要](evidence/2026-11-13-uiflow-cloud-startup/summary.json) |
| Core2 eFuse 接线后续 / virtual-device validation | `dcb5c9f3…` + 原 IDF probe `a55d69c9…`，plain/qemu-wifi 两个独立会话的三条 guest 身份 API 均读回与服务 fixture 一致、非零且不同的身份，ROM CRC 和停止后重启历史通过。此前 Core2 未接线结果保留；C6 不继承 | [独立身份读回](../tests/firmware/esp32_efuse_identity/evidence-2026-11-13-core2.json) |
| #218 主动关机 / virtual-device validation | 原版 PaperColor `0f9c9c0f…`、PaperDIY `d7de13e6…` 在干净 0181 runtime `481228b0…` 上均于启动就绪等待期间通过 QMP 识别下电、保存末帧和串口并清场。矩阵为 PARTIAL/guest_poweroff，应用就绪未授予；PaperDIY 首次短观察窗口另保留 | [事件、双 SHA 与证据摘要](evidence/2026-11-13-issue-triage/poweroff-summary.json) |
| #217 / #219 / #220 首轮整合 | 固定 native `d0c0054a…`：原 PaperColor factory 300.74 秒无宿主退出（guest assert/reboot 仍在）；原版两款 AtomS3 120 秒显示，USB MSC EP0 和 cache/atomic PASS。Snake 固定 200ms 输入 FAIL 与 bounded 观察 PASS 分别保留 | [整合摘要](evidence/2026-11-13-issue-triage/integration-summary.json) |
| #216 C6 AES | 固定 C6 `1c5aead3…`，Nesso/NanoC6 同 IDF probe CBC/DMA/IRQ PASS，原 Bruce 越过 AES 等待到 LittleFS 错误页；Launcher/Meshtastic/RFID 整应用仍失败 | [AES 身份与对照](../tests/firmware/esp32c6_aes/evidence-2026-11-13.json) |
| #224 eFuse | Classic 倒序与 ROM CRC 纠正；四板主线集成含真实 guest API、Core2/C6 显式 unprovisioned、证据/停止/服务重启历史保持 | [主线集成](evidence/2026-11-13-issue-triage/efuse-integration.json) |
| #223 I2C buffer lifetime | 原 BIN 仍 FAIL；双核 SDK 探针两次成功返回后被写，诊断 SDK 移动 DONE 通知后 30,000 次 PASS，不作为模拟器修复 | [完整边界](../tests/firmware/s3_i2c_lifetime/evidence-summary.json) |
| #221 / #222 | Classic 时间片实现遗漏与真实 IRQ status 已补；冷启不稳定、Matrix scan、Core2 原 UIFlow/HamRadio 黑屏仍保留，未用原厂 API/UIFlow2 回归代替这些应用 | [逐 issue 记录](evidence/2026-11-13-issue-triage/README.md) |
| 完整原生回归首轮 | `d0c0054a…` + C6 `1c5aead3…` 共 68 项：66 PASS、StackChan/Core2 audio 2 FAIL（固定观察窗口，继续分析）；每例 attempt 1，没有以重试覆盖失败 | [逐项摘要](evidence/2026-11-13-issue-triage/native-matrix-first.json) |

| 最终定向回归 | 最终 native `dcb5c9f3…`：原版 AtomS3两例120秒、PaperColor USB、PM1关机、cache/atomic均PASS；音频真实marker修正后StackChan audio+Core2六例7PASS，保持旧失败与所有原oracle | [最终原版复测](evidence/2026-11-13-issue-triage/final-runtime-summary.json) · [音频对照](evidence/2026-11-13-issue-triage/audio-readiness.json) |


## 2026-11-10

| 范围 | 结果与身份 | 证据 |
| --- | --- | --- |
| 正式 Pages 部署 | 主线 `7edc2d1171634a8975a946625349aa37ce9343a7` 的 prepared 部署 `7680759420` 于 2026-11-10 11:25:02 UTC 成功。发布标签绑定同一源码。 | [部署源码](https://github.com/m5agent/m5stack-esp-emulator/tree/7edc2d1171634a8975a946625349aa37ce9343a7) · [发布包](https://github.com/m5agent/m5stack-esp-emulator/releases/tag/pages-20261110-7edc2d11) · [部署任务](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/42807204507) |
| 正式 HTTPS 静态资产核对 | Manifest `9b9985c36d6511c3018762fcdbdf1b29c368f00896f422528a6237893b0877d0` 及声明的 2,176 个资产共 2,177 份按长度和 SHA-256 匹配。首次 2,175 个资产匹配，余下一份 HTTP 503 在同一 manifest 下复取后匹配。导出有 23 款公开浏览器设备，未打包固件。 | [静态核对与复取证据](https://github.com/m5agent/agent-work-logs/blob/61bc27b30969321afcc11bedd0b1852b0489de94/records/esp-emulator/2026-11-09-pages-23-board-rollout/evidence/pages-7ed-prepared-deployment-https-summary.json) · [对应发布包](https://github.com/m5agent/m5stack-esp-emulator/releases/tag/pages-20261110-7edc2d11) |
| 正式 HTTPS #211 原版 CoreS3 / virtual-device validation | 本地 BIN 入口 16 项通过。源 BIN `1324f12d…` 与补齐后 Flash `ddad233f…` 分别显示并绑定下载记录。实际 320×240 帧 `52966118…` 显示 Develop / Web IDE，同会话串口可读。错误 SHA 拒绝且不继承上一帧和证据。原版固件 REPL 未响应。CDP 目标 6→0。 | [#211](https://github.com/m5agent/m5stack-esp-emulator/issues/211) · [双 SHA、画面及负控](https://github.com/m5agent/agent-work-logs/blob/61bc27b30969321afcc11bedd0b1852b0489de94/records/esp-emulator/2026-11-09-pages-23-board-rollout/evidence/pages-7ed-prepared-deployment-https-summary.json) |
| 正式 HTTPS 四款本地 BIN / virtual-device validation | PaperS3 `9b72f589…` 与 PaperDIY `c89a5d10…` 各 29 项通过，真实 540×960 帧均为 `1c439401…`，分别验证触摸和 A 键按下、松开。CoreMatrix `150ebc83…` 经 C61 WASM 通过 31 项，A 键按下、松开与 16×16 点阵帧 `2362be31…` 可见。初代 Cardputer `2a086148…` 同 BIN 独立复测通过 29 项，观察 F12 按下、松开和 240×135 帧 `045beb71…`。所列四轮均正常 QMP 退出，浏览器关闭前实际 Worker 清零。 | [逐板 Flash、运行时、输入及帧 SHA](https://github.com/m5agent/agent-work-logs/blob/61bc27b30969321afcc11bedd0b1852b0489de94/records/esp-emulator/2026-11-09-pages-23-board-rollout/evidence/pages-7ed-prepared-deployment-https-summary.json) |
| 正式 HTTPS 初代 Cardputer 首次冷启动 / virtual-device validation | 同一 `2a086148…` BIN 的首次冷启动在 ready 前出现 `LoadStorePIFAddrError`，PC `0x4038ba42`，EXCVADDR `0x60023008`。本轮无应用帧和输入，正常 QMP 退出，严格 CDP 目标 6→0。后续同镜像复测通过，冷启动稳定性及 PIF 根因仍开放。 | [首次失败及同 BIN 复测](https://github.com/m5agent/agent-work-logs/blob/61bc27b30969321afcc11bedd0b1852b0489de94/records/esp-emulator/2026-11-09-pages-23-board-rollout/evidence/pages-7ed-prepared-deployment-https-summary.json) |
| 本地主线完整串行门禁 / virtual-device validation | 源码 `7edc2d11`，站点 manifest `9b9985c3…`，Xtensa `96c7f8ba…`，C61 `83ed57e0…`。单 worker `72/72`，含 23 例编辑器、23 例按键、Cardputer ADV 键盘、StackChan 身体触摸及 24 例固定示例。Canvas 正反控五项通过。原版 CoreMatrix UIFlow2 v2.5.4 通过离线点阵、USB REPL 和模型输入。Atom Matrix 硬复位后从新控制台执行实际源码，CDP 目标从 5 清到 0。Cardputer ADV 的 112 次真实输入通过。此前本地 AtomS3 Lite 启动异常保留。 | [完整摘要与逐例报告哈希](https://github.com/m5agent/agent-work-logs/blob/20669a1ab29e1dfb01fef3472ec6dad6cff29179/records/esp-emulator/2026-11-09-pages-23-board-rollout/evidence/local-exact-7ed-full-72-pass-summary.json) · [此前启动失败](https://github.com/m5agent/agent-work-logs/blob/20669a1ab29e1dfb01fef3472ec6dad6cff29179/records/esp-emulator/2026-11-09-pages-23-board-rollout/evidence/local-exact-7ed-atoms3-lite-boot-pif-summary.json) |
| 正式托管 Cardputer ADV / virtual-device validation | 同源码 `7edc2d11` 的正式任务 `42791936544` 在第七例失败。前六例通过，其余 65 例未运行。Cardputer ADV 前 52 次输入通过，第 53 次 `]` 键的两端命令均获确认，原厂回调和按下可见，松开未见。该会话正常退出，实际同层 CDP 目标从 6 清到 0。独立定向追踪在 FIFO 读空与 W1C 之间捕获释放，GPIO11 保持低电平。 | [正式托管失败](https://github.com/m5agent/agent-work-logs/blob/20669a1ab29e1dfb01fef3472ec6dad6cff29179/records/esp-emulator/2026-11-09-pages-23-board-rollout/evidence/formal-cardputer-right-bracket-release-summary.json) · [独立 FIFO 追踪](https://github.com/m5agent/agent-work-logs/blob/20669a1ab29e1dfb01fef3472ec6dad6cff29179/records/esp-emulator/2026-11-09-pages-23-board-rollout/evidence/hosted-cardputer-fifo-release-race-summary.json) |
| 浏览器同层 Worker 定向托管 / virtual-device validation | 任务 `42784540906` 在同一已核验 WASM 上执行候选 `f61c99f7`。Atom Matrix 和 AtomS3 完成实际硬复位及新控制台代码，Cardputer ADV 通过全部 112 次真实输入，原版 CoreMatrix 完成 USB 与点阵交互。四轮实际 CDP 均验证同一顶层页面的引擎与 pthread 目标，正常退出后清零且未用兜底。 | [四个托管定向会话](https://github.com/m5agent/agent-work-logs/blob/20669a1ab29e1dfb01fef3472ec6dad6cff29179/records/esp-emulator/2026-11-09-pages-23-board-rollout/evidence/hosted-sibling-worker-candidate-summary.json) |

## 2026-11-09

| 范围 | 结果与身份 | 证据 |
| --- | --- | --- |
| #204 StickS3 嗅探与有界 TX 捕获 / virtual-device validation | 原版 Evil 的 Probe Sniffing 显示合成 SSID，USB Serial/JTAG 同步报告；独立无输入画面保持空列表，USB 就绪标记未见。源码探针逐字节接收 Action 与 QoS Data，分别捕获 12 帧，晚读保留 5–12，复位清空。受保护帧拒绝 | [精确验证](../tests/firmware/sticks3_wifi_monitor/raw-window-summary.json) |
| #204 StickS3 raw MPDU / virtual-device validation | 独立 Device Service 经 S3 RX DMA/IRQ 交付 42 B 受控 Action frame，guest 回调逐字节一致。MAC TX 路径在 IRQ 前保留完整 47 B DMA 缓冲区。错误 FCS 与无输入负控通过。原版 Evil 混杂模式未测 | [运行身份](../tests/firmware/sticks3_wifi_monitor/raw-summary.json) |
| #204 StickS3 Wi-Fi 夹具 / virtual-device validation | QEMU `ad3b3b7c…` 的独立 Device Service 会话核验无宿主网络后端。ESP-IDF probe 经 S3 RX DMA/IRQ 收到 beacon，radio-off 无回调。无害 Probe Request 通过 TX DMA/IRQ，虚拟 AP 返回 Probe Response。原版 M5Gotchi 扫描为 1/1 和 0/0，四会话取证后停止。Evil、完整 raw TX 和真机未测 | [精确执行身份](../tests/firmware/sticks3_wifi_monitor/evidence-2026-11-09.json) |
| #203 原版 AirMouseS3 原生 VHCI/HID / virtual-device validation | 最终 126 层 QEMU 4/4 完成虚拟加密配对、HID 发现和订阅；BtnA 按下、松开发出两条 4 字节报告，输入前为零。原有 H4 NUS 收到预期 ACK。RF、其他固件与运动输入独立 | [固件、控制器计数、失败对照与清场](../tests/firmware/sticks3_native_hid/evidence-summary.json) |
| #201 StickS3 PM1 完成输出稳定性 / virtual-device validation | 原版升级在固定 USB Serial/JTAG 帧/IN 时钟下 8/8 输出完成标记，坏 CRC 保持 IAP，默认无捕获 PWR ROM/Flash 路径通过。Bit Pirate 两个模式各读回 406 字节。墙钟失败独立保留 | [重复与负控](../tests/firmware/sticks3_pm1/terminal-cdc-evidence-summary.json) |
| #201 StickS3 PM1 IAP 与 ROM 下载 / virtual-device validation | 原版固件实际写入 20,480 字节，内层 CRC 校验通过，原 guest 经 USB Serial/JTAG 输出完成标记。坏 CRC 留在 bootloader。长按进入 ROM，短按后原应用再次启动。保留较早的 TCG 退出与 guest 复位断言 | [三组证据](../tests/firmware/sticks3_pm1/evidence-summary.json) |
| #202 StickS3 USB OTG / virtual-device validation | Bit Pirate 原版经 DWC2 枚举，CDC line coding 双向读写，bulk OUT 触发原 guest 的 406 字节终端输出 | [原固件与端点证据](../tests/firmware/sticks3_usb_otg/evidence-summary.json) |
| #201–#204 StickS3 矩阵判定 / virtual-device validation | 同一 QEMU `6d9af027…` 复跑 PMIC Upgrade、Bit Pirate、AirMouseS3、M5Gotchi 和 Evil-StickS3。五个样本由 UI 基线 PASS 改为结构化 `PARTIAL/runtime_model_gap`。PM1 IAP 请求和 TinyUSB 安装失败仍可观测，PulseOS 对照未命中缺口 | [模型缺口和关闭条件](runtime-model-gap-register.md#runtime-10sticks3-固件审查中的-pm1usbble-hid-与-wi-fi-monitor) |
| #199–#200 StickS3 矩阵采样 / virtual-device validation | M5Launcher 启动帧与 t+10/30 秒主菜单分开。A/B 用真实面板键路径与逐键无输入控制。只响应 B 的 guest 对照、无输入动画负控均符合预期 | [采样与输入判据](user-firmware-simulation-matrix.md) |
| #206 StickS3 Flash 重放 / virtual-device validation | 同一原版 M5Gotchi v0.7 由冷启写 LittleFS，独立会话从完整 8 MiB Flash 读回配置。首个观察窗口未达 marker 的结果保留。超大镜像及错误上传 SHA 拒绝 | [两会话证据](evidence/2026-11-09-issue-fixes/flash-replay-summary.json) |
| CoreMatrix 官方启动 / virtual-device validation | 官方 UIFlow2 v2.5.4 原镜像在独立原生 Device Service 及 C61 浏览器 WASM 上通过离线启动、36 像素点阵、216 字节 USB REPL 与 A/B/C 输入。浏览器另通过三个组合镜像会话。8 MiB Quad PSRAM、Wi-Fi 实际收发和实体硬件仍待验收 | [原生证据](../tests/firmware/corematrix_backend_feasibility/stock-startup-summary.json) · [浏览器证据](../tests/firmware/corematrix_backend_feasibility/browser-qualification-summary.json) |
| 四款主机 / virtual-device validation | 四款 3D 深链与帧写入通过。PaperS3、PaperDIY、初代 Cardputer 的限定固件交互和 CoreMatrix C61 诊断分别绑定各自镜像、内核、输入与输出。正式 QEMU-WASM 和真机未复验 | [工作台与各板证据](evidence/2026-11-09-four-controller-integration/README.md) |
| Core2 显示刷新 / virtual-device validation | 原生 `0167` 使用既有 60 Hz 刷新。相同官方 UIFlow2 v2.5.4 基底及触摸探针在旧 `d150c645…` 和新 `75e61d00…` 上均读到点击和四向滑动的原始与逻辑坐标，FT5x06 I²C 逐点匹配，松手后触点归零。新会话取证后清场，真机与浏览器未测 | [同路径摘要](evidence/2026-11-09-core2-panel-refresh/stock-touch-summary.json) |
| #178 Classic 烧录 / virtual-device validation | Atom Lite 的首次真实 `0107` 保留，低速重试完成逐字节读回和 guest 验证。Core2、StickC 和独立 Atom Lite 服务冷烧录通过；全 Classic 高负载可靠性仍待复验 | [失败与恢复](evidence/2026-11-09-issue-fixes/classic-flash-summary.json) |
| #178 Classic 烧录后续 / virtual-device validation | 11 台原报告设备各三轮。旧路径 23 PASS、10 FAIL。下载 VM 使用指令时钟并在 ROM 启动前等待串口连接后，33/33 完整读回并启动 guest。Atom Lite 独立服务和 canonical 118 单板补验通过 | [下载与复现入口](../tests/uiflow2/README.md) |
| #190–#191 目录资料 | 三款主机规格与 Joystick2 SKU 更正，四项公开 Unit 驱动资料和 ADC v1.1 差异更新。相关生成物和静态检查通过 | [目录来源](evidence/2026-11-09-issue-fixes/README.md) |
| #192 基线帧 / virtual-device validation | 旧版在高负载复现两例黑帧，最终版在负载 6.73–8.68 下首轮通过。超时负控在输入前保留黑帧并失败，全矩阵高负载门禁待验收 | [同路径结果](evidence/2026-11-09-issue-fixes/README.md) |
| #192 自然负载后续 / virtual-device validation | Canonical 118 的 StackChan 与 Core2 AXP192 并发首轮通过原帧、触摸和串口断言。宿主负载保护中止全矩阵，完整两轮仍待验收 | [定向与中止结果](evidence/2026-11-09-issue-fixes/peripheral-natural-load-followup.json) |
| #193 Unit 身份 / virtual-device validation | CoreS3 三 runner 的 19 项运行身份 VERIFIED，错误 SHA 负控 FAIL，独立历史、ZIP 和清场已核对 | [结果与边界](evidence/2026-11-09-issue-fixes/README.md) |
| Cardputer ADV 裸板与 SPI SD / virtual-device validation | 原版 MP3 v1.0.0 在原生 QEMU `d150c645…` 无卡显示提示，有卡列出 `TEST.MP3`。回车后真实 SPI 曲目扇区读取、画面切换及 524 Hz PCM 通过。三款 SPI SD 主机与 Cap 显式挂载回归通过。独立浏览器 WASM `684ee05c…` 同 BIN 无卡出画，Stop 后六个 Worker 均关闭。真机未测 | [同镜像结果](evidence/2026-11-09-cardputer-adv-model-fix/summary.json) |

## 2026-11-06

| 范围 | 结果与身份 | 证据 |
| --- | --- | --- |
| 本地无输入展示 / virtual-device validation | 最终自动版 31 项通过：同会话屏幕与 Relay 变化、自动观察/串口尾跟随、无控件、1920/1440 一屏适配、短黑屏任务 purge 后展示、异常、新活动优先全景、12 总/8 同型号容量、关闭页面不停止与清场；64 逻辑设备的预算切换/进出/位置稳定独立为展示测试。QEMU `6d9af027…00f39d`；精确固件与来源见摘要。此前原生 fetch 绑定、直接源码固件启动超时、旧断言和自动预算切换漂移分别保留；不作硬件或性能结论 | [证据与边界](evidence/2026-11-06-local-observatory/README.md)、[有界摘要](evidence/2026-11-06-local-observatory/summary.json) |

## 2026-11-05

| 范围 | 结果与身份 | 证据 |
| --- | --- | --- |
| 最新固件原生问题战役 | 冻结 fresh112 QEMU `27df1b40…`：首次设备矩阵 17 PASS / Basic 1 FAIL 保留，真实 redraw fence、450 ms 输入后独立 Basic 与新矩阵 18/18 PASS；首次外设矩阵 67 PASS / Core2 Mic 1 FAIL 保留，独立 Mic draw fence 后真实 PCM/serial/green pixel PASS。旧 PMIC/EPD 两例和旧 AtomS3 一例通过。Unit 首次 stock whitelist 六失败保留，修后 301 total = 300 passed + 1 skipped。现有 Buzzer FAIL、Tab5 latest 在独立 0.51 仍等待 DSI PHY lock，Python/UI/touch PARTIAL；最终主机 2020 PASS+1 skip、30 Node PASS；CI/交付见工作记录 | [问题、边界与精确身份](evidence/2026-11-05-latest-firmware-issues/README.md)、[冻结矩阵与后续](evidence/2026-11-05-latest-firmware-issues/root-integration-summary.json) |
| Unit 预览 / 本机无 Token Preview | Host 20 项、原生 CoreS3 + PIR 14 项、打开独立 Unit 目录模型的 browser-WASM CoreS3 编辑器 65 项通过。原生 8 次真实同源 POST 不含 Authorization；原程序、QOM/帧/ZIP/清场保留。配置 Bearer 与跨源/Host/peer/mode-only 负控仍拒绝；首两观察器 FAIL 独立保留 | [范围与有界身份](evidence/2026-11-05-unit-preview-local-control/README.md) |
| 统一工作台 / 原生 CoreS3 + PIR | 新首页 13/13：同 VM 三次代码运行、导入、取消、原驱动 PIR 0→1→0、QOM/串口/红绿 framebuffer 与主机模型、停止前 ZIP/CRC/执行身份、PID/lease/Flash 释放。固件 `0ede4060…c7c78e8`，native QEMU `6d9af027…00f39d`；环境前提与观察器失败保留，不升级为 guest FAIL | [验收与范围](evidence/2026-11-05-unified-web-workbench/README.md) |
| 统一工作台 / browser-WASM CoreS3 | 独立导出完整编辑器 63/63，12 次 raw-paste；固件 `52f38f56…`，WASM `96ea9f91…`，精确 div1/oneInsn/0027 profile。硬复位 epoch0→1，normal QMP0、无 forced/fallback、iframe 前与 context 前实际六个 CDP targets 全消失。其它设备未在本轮重跑 | [验收与范围](evidence/2026-11-05-unified-web-workbench/README.md) |
| 统一工作台 / host 合同 | Chrome 18 项、四宽度、Unit 主机草稿、失效草稿拒绝、快速切板和已有会话竞态；无 guest/WASM。Unit 19 与 service adapter 15 项 Node 控制独立通过，不冒充设备运行 | [设计](plans/2026-11-05-unified-web-workbench.md)、[验收](evidence/2026-11-05-unified-web-workbench/README.md) |

## 2026-11-04

| 工作流 | 结果 | 证据 |
| --- | --- | --- |
| `UI-03` / 用户要求携已知问题部署 | prepared-preview工作流41816252534于10:45:44Z UTC部署success，MAIN23d/treef892、MF685/fa6/96；149451828B归档上传下载SHA相同，正式HTTPS全部2130资产/251196202B length/SHA匹配，向量90eb…；standard hosted与同导出本地完整计划FAIL保留，07/08/09 OPEN，无C修复或生产功能门禁PASS。独立HTTPS首6已SUBSET_PASS/full_scope=false：Matrix/Plus/Core各editor+buttons，222检查/35程序/6默认Run/10输入，normal0/零fallback、32CDP全关；三editor held-iframe已捕获/三buttons未捕获，余34NOT RUN/HOLD，不授全19线上；此前“未部署”保持旧检查点，不改写原JSON | [部署与边界](evidence/2026-11-04-pages-workbench-release/README.md)、[摘要](evidence/2026-11-04-pages-workbench-release/summary.json) |
| `UI-03` / PR165后续发布资格 | regular attempt2完成sourcebuild/export/host控制，但Matrix首case600s未app-ready，4UI检查/零program，1FAIL/59NOT RUN；同版本本机CfT152/M4单case58项含reset/两阶段5CDP通过，不授hosted或19板。新MAIN23d/prod-prefix导出685e…、合法fa6/96执行完整计划，17completed=16PASS+Lite1FAIL、43NOT RUN；Lite48项后硬reset在403864c3/6002306c复现Core1 PIF，尽管实际oneInsn/div1/无icount。Lite normal0/零fallback/六CDP-before-context、held-iframe未捕获；AtomS3R peer63项正常drain/two-stage6CDP。正式9c与本机fa6 producer差异保留；旧R8PASS不覆盖此FAIL。RUNTIME-09 OPEN，无release/deploy/HTTPS，既有公开站点未变 | [分层资格证据](evidence/2026-11-04-pages-rollout-qualification/README.md)、[公开固定摘要](evidence/2026-11-04-pages-rollout-qualification/summary.json) |
| `UI-03` / R8 canonical全19本地验收 | V6/e597…、WASM96ea与各精确Flash的独立完整60例均PASS，共2564检查；19编辑器完成224次raw-paste，逐板ready仅为max2并发功能观察；未改初始样例每板首/再Run均实际Hello且无stderr；19普通按键+Card56+Stack三区共200组subject trials，Fn pointer有键盘伴随。11S3逐收据实际oneInsn/div1/无icount，classic/fixed不继承。全部normal0/零fallback及实际CDP关闭，20个buttons/Card case的held-iframe围栏NOT CAPTURED；V5四宽DOM检查独立。首pretty汇总超64KiB拒绝保留，compact-only编码后63855B严格COMPLETE。07/08/09根因OPEN，逐板性能/长稳/正式HTTPS仍另验 | [全19证据](evidence/2026-11-04-browser-uiflow-all19-acceptance/README.md)、[同轮摘要](evidence/2026-11-04-browser-uiflow-all19-acceptance/summary.json)、[V5 DOM分层摘要](evidence/2026-11-04-browser-uiflow-all19-acceptance/dom-qa-summary.json)、[逐板功能ready观察](evidence/2026-11-04-browser-uiflow-all19-acceptance/readiness-summary.json) |
| `UI-03` / S3 精确工作台执行策略 | R7 AtomS3 Lite首次启动在ready前普通对齐32位读SYSTIMER_INT_CLR触发PIF，4UI检查/零程序，normal0/六CDP清场，held-iframe未捕获；同Flash实际指令和当前映射/read/write已核，事务根因09OPEN。其后同96ea、各精确FW/main、div1/oneInsn/0027的八款独立preview共17用例、656检查、40输入通过，逐17真实argv无icount/override且正常清场。候选publicationfalse；仅已验功能行推广，Node首旧Stack白名单失败及修正后28合同PASS分开保留。V6 canonical导出有独立身份，完整60和线上仍另验，不授C根因关闭、全设备速度或未知固件 | [限定证据](evidence/2026-11-04-s3-workbench-execution-policy/README.md)、[摘要](evidence/2026-11-04-s3-workbench-execution-policy/summary.json) |
| `UI-03` / Paper PM1 配置 API | R6 PaperColor按键准备因缺driver.m5pm1失败，只有1项UI检查、零输入，不能称PWR路由失败。保留StopWatch/StickS3已实测helper路径，PaperColor/PaperMono显式选择公开machine.I2C，真实49 RMW 2a→2d/4a不变，不读取/消费IRQ。两Paper各23/19项、8/6个250ms键鼠试验及原M5.update/BtnPWR事件通过；普通按键normal0/六CDP在context前关闭，held-iframe独立围栏未捕获。Mono最终8f9编辑器63项含默认两Run/半黑白/复位与两阶段清场另验通过。500ms为应用识别窗，未改变输入、默认Flash或C；完整门禁另验 | [限定证据](evidence/2026-11-04-paper-pm1-application/README.md)、[摘要](evidence/2026-11-04-paper-pm1-application/summary.json) |
| `UI-03` / PaperColor 精确调色板观察器 | R5完整门禁24项已执行23PASS，PaperColor41项代码检查后因LCD F800假设超时；实际400×600全240000点B800，正常QMP0/零fallback/6CDP已捕获，held-iframe围栏未捕获。96ea编入Spectra6 index3/ARGB BF0000经PIXMAN565精确得B800。仅该板改为全帧精确色及display/source双新鲜序列，16负控通过；A8控制脚本窄64项含未修改默认源码两次Run、复位恢复与正常两阶段清场通过。后续8f9仅报告快照层修改单列，不追认旧run身份；完整矩阵与线上仍另验 | [限定证据](evidence/2026-11-04-papercolor-frame-oracle/README.md)、[摘要](evidence/2026-11-04-papercolor-frame-oracle/summary.json) |
| `UI-03` / 输入专项与观察器边界 | 保留 StopWatch 原矩形帧判据 FAIL，按真实圆屏/公开亮度修正后完整55项通过；默认PM1 250ms PWR无事件保留，显式应用配置500ms窗口后的250ms输入另验。Cardputer原公开IRQ全56键/112次输入通过，但R3 finally被第二Ctrl-C打断；运行中断改单次且同执行幂等，受控拆包负正对照分层，V4独立516项含deinit通过。Fn pointer含键盘伴随；不授完整editor复位、其它固件或全矩阵 | [分层输入证据](evidence/2026-11-04-browser-input-acceptance/README.md)、[索引摘要](evidence/2026-11-04-browser-input-acceptance/summary.json) |
| `UI-03` / Cardputer 精确工作台复位调查 | V4原多指令策略44项后硬复位第二boot触发WASM OOB；normal QMP未完成、fallback1，六CDP闭合仅授失败清场。独占与ACK并发诊断未复现，保留观察器首FAIL及ACK边界；同b625 Flash/96ea WASM/div1的精确oneInsn+0027/保留0029候选原runner54项与ACK额外12次复位126项分别通过，正常0/两阶段6CDP；仅功能variant推广，不证明原策略内存安全根因修复。RUNTIME-08 OPEN，单次ready不是性能保证，新导出完整矩阵和线上另验 | [调查与限定策略](evidence/2026-11-04-cardputer-workbench-reset/README.md)、[摘要](evidence/2026-11-04-cardputer-workbench-reset/summary.json) |
| `UI-03` / StamPLC 精确工作台复位策略 | 同0b2b Flash/96ea WASM/div1/无icount：原多指令TB在44项已完成检查后硬复位第二boot触发Core1 PIF；实际对齐32位读取已实现的SYSTIMER UNIT1_OP，C根因未定。精确main/0027绑定的oneInsn候选54/54 PASS，原始API/reset后新代码及正常QMP0/两阶段6CDP清理通过；仅功能variant随后应用canonical，V3完整矩阵另验。准备阶段两次无guest目录失败单列；原FAIL保留，RUNTIME-07 OPEN，不转授其它固件或线上 | [限定证据](evidence/2026-11-04-stamplc-workbench-reset/README.md)、[摘要](evidence/2026-11-04-stamplc-workbench-reset/summary.json) |
| `UI-03` / 经典 ESP32 浏览器慢启动复现 | 正式 `3c6b2490…` WASM，原固定 Flash 与原 icount5：Atom Matrix ready 109.458 s、15/15；原 StickC Plus ready 90.687 s、26/26，分别验证真实输入/输出与正常两阶段 CDP 清理。Matrix MT+oneInsn 在 ready 前 cache panic；single/icount+oneInsn ready 126.620 s 未改善，后续观察器心跳假设 FAIL 保留，失败轮正常清场未捕获。另一个独立早启 guest 的 20 秒全 Worker CDP 只授诊断，不是 CPU 利用率或 C 根因。旧 `0bd…` 测量已撤回范围；新默认工作台、全部按键、0030 guest 收益和新部署均 NOT RUN by this record | [身份与范围](evidence/2026-11-04-browser-startup-investigation/README.md)、[摘要](evidence/2026-11-04-browser-startup-investigation/summary.json) |
| `UI-03` / host poll 唤醒两板原 Flash cold | 本地已提交 `e0d0d7dd…` 固定75层 fresh build，WASM `96ea9f91…`；真实SDK v7正向六组PASS，取消未建立/最终版未重测。V1源码冻结，同原Flash `f028cf0b…` / `69567208…`、TCG single/icount5/div1/无oneInsn：Matrix54.775s/15项、Plus39.144s/26项PASS；分别对原正式3c的109.458/90.687s与中间74的113.164/96.755s记录单次cold差值。真实USER或BtnA、RMT或native帧/模型及各自正常5个CDP targets两阶段清理通过。旧候选FAIL保留；本独立cold批次未测warm，后续四组同页对照已另行完成，75两组warm更慢、纯cache收益未建立，不改写本轮cold事实；不授予其余型号、新默认镜像、全按键、重复性能保证或线上/硬件提速 | [来源与范围](evidence/2026-11-04-wasm-wakeable-poll/README.md)、[摘要](evidence/2026-11-04-wasm-wakeable-poll/summary.json)、[后续warm限定摘要](evidence/2026-11-04-wasm-wakeable-poll/warm-summary.json) |
| `UI-03` / 两板原Flash同页stop/start后续四组 | 原固定f028/6956 Flash、同TCG single/icount5/div1/无oneInsn，冻结75V1/原3c源码，各组独占新browser/context/page。cold-prime→warm：75Matrix53.491→76.480s、75Plus39.378→63.627s、3cMatrix109.448→108.710s、3cPlus96.703→111.456s；八轮原15/26检查共164项PASS，五资产download→memory/Module compiled→memory，新session/目标与相同URL/timeOrigin、各normal0/两阶段5CDP全关。75两组暖更慢，主要额外时间在首UART前；全部首组值保留。首3cMatrix cold109.625s/15PASS后因stale模型reference就绪条件在warm Start前FAIL，无第二VM，copied cold timing无效；只改observer的freshshell/当前标题等待和timing清零、18host控制后独立新组通过，原FAIL与两个后处理/控制错误保留。stop后公开重选CoreS3→目标重建模型，保留页面/后台效应未排除，纯cache收益与严格只点重新运行NOT ESTABLISHED；取消未建立、非新默认/全板/线上性能或统计保证，原独立cold记录不改写。初期余3组NOT RUN仅为历史检查点 | [四组与首次FAIL限定摘要](evidence/2026-11-04-wasm-wakeable-poll/warm-summary.json)、[方法与范围](evidence/2026-11-04-wasm-wakeable-poll/README.md#后续同页-stopstart-四组) |
| `UI-03` / CoreS3 UIFlow 网页编程工作台 | 同完整 Flash `52f38f56…`：首次旧3c signed-array UART adapter FAIL保留；unsigned修复后20项smoke PASS；fresh74 WASM `2c72cda0…` div8完整54/54，实际10次raw-paste、UTF-8/长源码、异常恢复、导入、暂停/继续/中断、红帧、硬reset epoch0→1与正常6CDP Worker回收。19组LittleFS包装与四宽度model-only布局分层记录，不授予其余18款新默认guest、全按键、提速或新部署 | [限定验收](evidence/2026-11-04-browser-uiflow-workbench/README.md)、[摘要](evidence/2026-11-04-browser-uiflow-workbench/summary.json) |
| `UI-03` / CoreS3 exact-workbench 正常钟后续 | 同52f Flash、同2c72 WASM、同guest控制脚本：div1+oneInsn+0027精确绑定候选54/54 PASS，正常exit0、零fallback、全部6个实际CDP Worker在context前关闭；单次ready10.971 s，对div8完整轮次27.483 s，约2.51倍观测比值，非重复基准。候选显式preview导出、未发布；双文件功能源码随后按相同SHA应用canonical，五个窄Node合同PASS，新C运行时仍待独立guest复验。其余18板、完整按键与新部署NOT RUN，UI-03仍PARTIAL | [后续证据](evidence/2026-11-04-browser-uiflow-workbench-wallclock/README.md)、[摘要](evidence/2026-11-04-browser-uiflow-workbench-wallclock/summary.json) |

## 2026-11-03

| C/QEMU 性能修复与最终逐板门禁 | 新鲜 72-patch WASM `0bd94787…94ea`，12,759,914 B；最终独立静态导出 19 板 20 固定例全部 PASS，真实输入、帧/纹理、暂停恢复和正常退出/两阶段实际 Worker 关闭。原始 StackChan `c854d3ac…4542` ready `3.559/2.746 s`，20 秒实际位置变化 `165/163`、UART cues `30/30`；独立触摸真实 guest 响应 `96.80 ms`，非一般延迟保证。原始 CoreS3 `78961297…bd3f` 正常时钟 `13.151/11.876 s`，实际双 ROI 计数像素和输入通过；修复 Promise 假阳性与保留帧旋转，原失败保留。独立原生四 VM/46 项 PASS；最终 UI 仅源码同路径证明，不伪称重跑。JIT 四控制均故障、未并入；Factory 浏览器兼容 PARTIAL，物理/hosted CI/部署 NOT RUN；全部 virtual-device | [evidence](evidence/2026-11-03-emulator-performance/README.md) | `2026-11-03` |

| `UNIT-01` / 第十二批 b 7 款 driver-gap I2C Unit 虚拟设备证据 | 独立 Device Service（`127.0.0.1:8805`，独立 state/token，`M5_SERVICE_FLASH_MODE=host-image`；未使用 8799/8801/8802/8803、未碰 8787）；QEMU canonical `75f1d24` native + reconciled **39 层 Unit 链**（`0120`–`0159`），runtime bin `69ebd3cb…`；cores3 参考固件 `uiflow2.bin`。**无官方 Unit 驱动（driver-gap）→ guest raw `machine.I2C` 寄存器探针**；0x41 两款、0x64 四款地址互斥 → 7 个独立可见会话。7/7 PASS：bmm350 0x14 CHIP_ID=0x33 且按 datasheet §9.2.3 丢弃 2 dummy 后 MAG X/Y/Z raw `14144/-7072/3484`、TEMP raw `51453` 与 QOM fixture 反算精确；ina226-10a 0x41 ID `0x5449/0x2260`、config `0x4127`、cal `0x0C80`、shunt/bus/current/power raw `4000/9600/6250/3000`；ina226-1a cal `0x0800`、raw `16000/4000/16000/3200`（注释 0x811 vs 代码 0x0800 按代码路径）；roller485/485-lite（product id 0x01）与 rollercan/can-lite（0x02）FW=3/addr=0x64/状态/编码器/速度/位置/电流/VIN/温度读与 mode=2、target speed 150000、position 9000、save=1 写回读均与 QOM 一致。每例先取 evidence ZIP 再 `purge=0` 并核对 history；session id 仅 sha256；未发现模型 bug（无 0160 补丁）；catalog 保持 partial、7 款 profile 升 implemented+hosts cores3 + virtual_device_evidence（39 层 patch 列表）；磁力/heading/OTP 校准、隔离/精度/保险/热、FOC 电机/编码器物理、RS485/CAN 帧层/电气全部 NOT RUN；全部 virtual-device，不授予硬件 PASS | [evidence](evidence/2026-11-03-unit-batch12b-evidence/README.md) | `2026-11-03` |
| 工作流 | 结果 | 证据 |
| --- | --- | --- |
| `UI-02` / 原生工作台性能与真实动作桥 | 同固件/原生 QEMU 的四次串行前后对照，46/46 scoped checks PASS：StackChan 实际 PNG 更新约 1.25→27.17/s，CoreS3 固定 LVGL 候选约 1.42→8.42/s。自动模式在 browser 同时可用时选择原生服务；同 guest SCS 原始读回、DOM、实际 3D 中间姿态、CoreS3 输入、ZIP-before-stop、保留历史及 PID/浏览器/服务清理通过。native startup、atomic 完整帧、浏览器 CPU 和物理性能不从本结果继承 | [范围与复现](evidence/2026-11-03-emulator-performance/README.md)、[原生摘要](evidence/2026-11-03-emulator-performance/native-summary.json) |
| `UNIT-01` / 第十一批 7 款已有模型 Unit 虚拟设备证据 | 独立 Device Service（`127.0.0.1:8803`，独立 state/token，`M5_SERVICE_FLASH_MODE=host-image`；未使用 8799/8801、未碰 8787）；QEMU canonical 75f1d24 + 35 层链（0120–0154），runtime `9232cb1e…`；cores3 参考固件 `uiflow2.bin`。6 款 PASS：lorawan-as923/eu868（官方 LoRaWANUnit 字节层：CWORKMODE=2 构造、set_work_mode(1)、DTRX；产品 STM32WLE5 vs ASR650x mismatch unresolved）、rf433t（machine.Pin 输出 10101010 → QOM bitstream/edge/bit）、rf433r（Pin 采样 1/0 + QOM samples）、audioplayer（raw UART 9600 TX + fixture RX）、fingerprint2（raw UART 115200 TX + fixture RX）。glass BLOCKED：官方 GlassUnit/M5.addDisplay 返回 Display，但绘制后 QOM commands=0/data-bytes=0，无模型可见 I2C 事务，不伪造 PASS。每例先 ZIP 后 purge=0；PORT.B/C 使用 cores3 PORT.A harness；RF/音频/指纹/光学/硬件语义 NOT RUN；本批无 0155 模型修复 | [evidence](evidence/2026-11-03-unit-batch11/README.md) | `2026-11-03` |
| `UI-01` / `UNIT-01` 视觉主机与 Unit 接入战役阶段汇总（历史时点 #146） | 汇总不新增 PASS：视觉库存 38 主机中 9 个独立 host 完成同 guest 原厂固件路径接入（AtomS3U/Atom VoiceS3R/AtomS3R-CAM/AtomS3R-M12/AtomU/Atom Echo/Basic v2.7/M5Stick/M5StickT2；M5Stick 工厂固件仍 blocked/partial），5 项 boundary-only/composition-only（AtomS3R-Ext、K147、K147-CAM、D062-M12、StickV）。Unit catalog 160 条 = 129 implemented/partial + 31 planned（**历史时点 #146**；最终 **158 implemented + 2 DEFER**、canonical 41 层见本日末行），另 25 款 c 类边界不登记；184 个 unit 产品 184/184 有登记或边界结论。10 个研究批 + 实现/证据 PR #80–#146（最终 #80–#161）；列真实模型 bug（BH1750 掩码、MCP4725 fast-mode、AMeter EEPROM 跨距、写偏移、LCD read、BMI270 状态/温度、UART responder arming、ASR650x RX 路由）与剩余 DEFER/BLOCKED。所有结论为 virtual-device；PORT.B/C 使用 cores3 PORT.A harness；光学/RF/电气/声学/机械 NOT RUN | [战役汇总](evidence/2026-11-03-visual-campaign-summary/README.md) | `2026-11-03` |
| `UNIT-01` / 第六批剩余 6 款 Unit 虚拟设备数据面 | 独立 Device Service（`127.0.0.1:8799`，独立 state/token，用户 `8787` 未触碰）在单一 QEMU 构建（canonical 25 层链至 0144 + `0145` 证据修复）上为 6 款各建一个可见会话，运行参考固件自带的原始冻结 UIFlow2 驱动。thermal2：device detail `0x4064`/`100.1`、alarm 0、median 31.5C、768B（384×u16）温度数组 head `12224/12256/12224/13216` 与 fixture 精确，QOM median/average/differential 精确；qrcode：status=1、len=15、data=`M5STACK-TEST-QR`、trigger mode 0、clear→status 0，QOM 回读一致；uwb：构造完整通过 UART AT 应答器，`tx-hex` 捕获 `AT`/`anchor_tag=0`/`AT+RST`/`interval=5`/`switchdis=1` 字节序列与 frame 计数；dmx：`cdriver.esp_dmx` 可执行，`write_data(1,255)` 后 QOM `tx-hex` 以 `00ff…` 开头观测 DMX start-code/channel 字节；finger：FPC1020A version gate `B1.10.00`、user count/capacity=150、frame 计数。5/5 PASS。unit-id BLOCKED：guest `IDUnit` 扫描到 0x35，但冻结 ATECC 驱动在每条命令前 wake 写 I2C 地址 `0x00`，绑定 0x35 的 Unit 从机无法接收该 wake，revision/serial/random 均失败（CRC mismatch/port error），不伪造任何 revision/serial；真实 ECDSA/AES/Trust&GO、key slot、10Kb EEPROM 与真机全部 `NOT RUN`，树内无真实密钥/证书。`0145` 修复 Thermal2 fixture 槽位、UWB/DMX/Finger UART idle arming、FPC1020A 多帧注入。PORT.C 未准入使用 cores3 PORT.A harness；UWB RF/测距、热成像光学/精度、QR 摄像头/解码、DMX512/RS485 电气、指纹采集/匹配全部 `NOT RUN` | [范围与复现](evidence/2026-11-03-unit-batch6b/README.md)、[机器摘要](evidence/2026-11-03-unit-batch6b/summary.json) |
| `UNIT-01` / 第七批 8 款 Unit 虚拟设备数据面 | 独立 Device Service（`127.0.0.1:8799`，独立 state/token，`M5_SERVICE_FLASH_MODE=host-image`）；QEMU canonical 75f1d24 + 0120–0147 28 层 + 0149 证据修复，运行时 bin `beb95e4c…`；cores3 参考固件 `uiflow2.bin`，8 个可见会话（mini-tof-90/hbridge-v11/cardkb-original/env-ii/hex/catm/catm-gnss/lorawan-cn470）全 PASS；证据 ZIP 先取、`purge=0` 停止；`can` BLOCKED（CAN attachment/帧注入 gap，无 session），mini-bps-v11/mini-pdm DEFER，mini-imu-pro 不在本批；PORT.B/C 用 cores3 PORT.A harness 替换；0149 修复 UART 应答器 idle arming 与 ASR650x RX 注入路由；光学/电机/键程/传感精度/RF/蜂窝/LoRaWAN stack 语义 NOT RUN | [evidence](evidence/2026-11-03-unit-batch7/README.md) | `2026-11-03` |
| `UNIT-01` / 第十批 a 类 6 款 Unit 虚拟设备数据面 | 独立 Device Service（独立 state/token，`M5_SERVICE_FLASH_MODE=host-image`；8799 被其他 agent 服务占用时使用下一空闲隔离端口，不碰 8787）；QEMU canonical 75f1d24 + 0120–0152 33 层 + 0154 证据修复，运行时 bin `7e608233…`；cores3 参考固件 `uiflow2.bin`，6 个可见会话（dcssr/puzzle/dof6/dof9/dof10/asr）全 PASS；证据 ZIP 先取、`purge=0` 停止；puzzle/asr driver-gap 与 dof9/dof10 BMM350/SPA06 BLOCKED 如实记录；puzzle PORT.B/asr PORT.C 用 cores3 PORT.A harness；0154 修复 BMI270 INTERNAL_STATUS 与 TEMP 0x22 小端别名；SSR 电气/LED 光学/IMU 运动/磁力/气压/语音语义 NOT RUN | [evidence](evidence/2026-11-03-unit-batch10/README.md) | `2026-11-03` |
| `UNIT-01` / 第十二批 c 类 4 款 Unit 虚拟设备证据 | 独立 Device Service（`127.0.0.1:8823`，独立 state/token、host-image；未触碰 8787/8799/8801/8802/8803/8831）；QEMU canonical 75f1d24 + 39 层链（0120–0159）+ `0161-unit-batch12c-chain-frames`，runtime `feec1b11…`；cores3 参考固件 `uiflow2.bin`。4/4 PASS：8servos2-chain（raw UART AA55 Chain，modes/angles/ADC/RGB/current，type 0x000C）、chainbus（ChainBus type 0x0006，UID/GPIO/ADC/brightness，I2C forward fail-closed status 0）、cat1-cn（ML307R-DL AT CPIN/CREG/CSQ/CGSN/CGMM 字节层）、mini-imu-pro（BMI270 0x68 accel/gyro/temp + BMP280 0x76 pressure）；0160 修复 length=3 无数据 AA55 帧被清缓冲 bug。每例先 ZIP 后 purge=0；chain/cat1 PORT.C 使用 cores3 PORT.A harness；级联拓扑/舵机 PWM/9-24V/蜂窝 RF/SIM/TLS/BMM150 aux/运动/磁力物理 NOT RUN；mini-bps-v11 无模型未测 | [evidence](evidence/2026-11-03-unit-batch12c-evidence/README.md) | `2026-11-03` |
| `UNIT-01` / Unit Glass BLOCKED 根因修复 | 独立 Device Service（`127.0.0.1:8821`，独立 state/token、host-image；未触碰 8787 和其他 agent 端口）；QEMU canonical 75f1d24 + 36 层链（0120–0156）+ `0157-unit-glass-m5gfx-protocol`，runtime `893a8d21…`；根因：官方 M5GFX M5UnitGLASS 使用自定义 STM32 REG_INDEX 寄存器协议（0x00/0x10/0x90/0xB0/0xC0/0xD0/0xFE），旧模型误实现 SSD1309 0x00/0x40 控制字节，导致所有真实事务被忽略（commands/data=0）；修复后官方 GlassUnit/M5.addDisplay 的 fillScreen/fillRect/print 产生 QOM commands=4366、data-bytes=13144、pages=44、command-hex=10、panel-framebuffer=8458bede、i2c-address=0x3D，PASS；透明 OLED 光学/按键/蜂鸣器语义与 0x3D 冲突仍 NOT RUN | [evidence](evidence/2026-11-03-glass-unblock/README.md) | `2026-11-03` |
| `UNIT-01` / 第八批 12 款 Unit 虚拟设备数据面 | 独立 Device Service（`127.0.0.1:8801`，独立 state/token，用户 `8787` 与占用 8799 的并行服务均未触碰）在单一 QEMU 构建（canonical 32 层链至 0151 + `0152` 证据修复，runtime `bed1fea8…`）上为 12 款各建一个可见会话，运行参考固件自带的原始冻结 UIFlow2 驱动。PASS 10 款：pahub-v21（PAHUBUnit mask 读/选/释放 0/8/40/32 → QOM 0x20、channel-writes≥3、DIP 0x70）、gps-v11/gps-sma（NMEA fixture 解出 2242.10772N/11348.64472E/10:44:23/01-11-22/14 星/52.1m/90.5°/18.52kph；9600 fixture，页面 115200 unresolved）、lcd（0152 修复 READ_ID 写读分离后 init 通过，fillScreen/fillRect 命令/像素 QOM）、oled（SH1107，显式 0x3D）、mini-oled（SSD1315，显式 0x3D）、glass2（SSD1309，默认 0x3C）（三款均经 M5.addDisplay 组合并产生 command/data/pixel/framebuffer QOM）、nbiot-cn（SIM7020C AT/AT+CRESET/AT+CFUN=1/AT+CGSN 字节）、lora-e220-920（0xC0 等长回显 + 432107 发送帧 + config-hex）、mic（machine.ADC 33832@1600mV + comparator 1，read_uv 因 eFuse 校准缺失不可用；无官方 Unit 驱动）。BLOCKED 2 款：mini-can（session 被拒 `QEMU Unit model/state contract is incomplete`，Unit runtime 无 CAN attachment lane，不伪造帧）、lorawan-us915（冻结 ASR650x 驱动/STM32WLE5 产品错配，guest 构造与 get_DevAddr/DevEui/AppEui 完成但无 AT 字节到达 Unit UART，字节层无法断言）。每例先 ZIP 后 purge=0；显示光学/GNSS RF/蜂窝 RF/LoRa RF/Telec/CAN 电气/声学全部 NOT RUN；PORT.B/C 使用 cores3 PORT.A harness | [范围与复现](evidence/2026-11-03-unit-batch8/README.md)、[机器摘要](evidence/2026-11-03-unit-batch8/summary.json) |

| `UNIT-01` / Unit ID ATECC608A 解锁虚拟设备数据面 | 独立 Device Service（`127.0.0.1:8802`，独立 state/token；用户 8787 与占用 8799/8801 的并行服务未触碰）在单一 QEMU 构建（canonical 35 层链至 0154 + `0156` ATECC wake 修复，runtime `aec121a0…`）上建立 1 个可见会话。冻结 `unit/id.py` + `driver/atecc608b_tngtls/atecc.py` 的 wake-to-address-0 路径通过：驱动向 I2C 地址 0x00 写 0x00 wake token 被 broadcast ACK（wake-count=28、idle-count=10、transactions=57），命令帧跨命令/响应之间的 wake token 保留；guest `get_revision_number()`=0x260、`get_serial_number()`=101112131415161718（READ 0x00/0x02/0x03）、SHA-256 digest fixture、`get_generate_key(0)` 公钥 fixture 与 QOM `revision`/`serial-hex` 完全一致，`randint(0,100)` 在 0..100 范围内（精确整数映射未断言）。`0156` 修正冻结驱动精确 `_at_crc` CRC 算法、READ/SHA/NONCE/GEN_KEY 响应模式并暴露 serial/wake/idle/read QOM。全部为固定非敏感测试向量；真实 ECDSA/AES/Trust&GO、key-slot locking、10Kb EEPROM、wake 时序与物理安全 NOT RUN，树内无真实密钥/证书 | [范围与复现](evidence/2026-11-03-unit-id-unblock/README.md)、[机器摘要](evidence/2026-11-03-unit-id-unblock/summary.json) |
| `UNIT-01` / CAN、Mini CAN 与 LoRaWAN-US915 lane 解锁虚拟设备数据面 | 独立 Device Service（`127.0.0.1:8831`，独立 state/token，`M5_SERVICE_FLASH_MODE=host-image`；用户 `8787` 与 8799/8801 并行服务均未触碰）在单一 QEMU 构建（canonical 35 层链至 0154，runtime `cead867a…`；本批无新增 QEMU 补丁）上为 3 款各建一个可见会话。CAN lane：Unit runtime 契约从错误的 `rx-frames/tx-frames/can-state` 对齐到真实 QOM `frames-observed/injected-frames/last-frame-hex/inject-hex` 并把 profile 升 implemented+hosts cores3 后，`can`/`mini-can` 由 guest 经真实 esp32s3 TWAI 控制器发送标准帧 `123#0102030405060708`（QOM frames-observed=1、last-frame-hex 精确），host 经 QOM inject-hex 注入 `456#deadbeef` 后 guest TWAI 收到（injected-frames=1、guest recv 精确、state RUNNING 6）；冻结 release `unit/can.py` wrapper 在本固件不可用（TypeError/ESP_ERR_INVALID_ARG）如实记录，probe 使用其同一官方 `m5can` C 模块取证。LoRaWAN-US915：补上 batch-7 已文档化的 guest-side UART bootstrap（冻结 ASR650x wrapper 先建 UART(1,tx,rx) 无 baud、再 init）后，冻结 `LoRaWANUnit` 的 `AT+CWORKMODE=2`/`AT+CWORKMODE=1`/`AT+DTRX=5,48454C4C46` 字节进入既有 Unit UART lane（tx-hex、frames-sent=3），fixture responder 注入 3 次（frames-injected=3）；仅字节层。边界：CAN 电气/收发器/隔离/终端/位定时/过滤/仲裁 NOT RUN；LoRaWAN 驱动/产品错配（ASR650x vs STM32WLE5/RAK3172）与 US915 OTAA/ABP/Join/duty-cycle/FCC/RF/天线 NOT RUN；PORT.C 使用 cores3 PORT.A harness；全部 virtual-device，不授予硬件 PASS | [范围与复现](evidence/2026-11-03-unit-can-lorawan/README.md)、[机器摘要](evidence/2026-11-03-unit-can-lorawan/summary.json) |

| `UNIT-01` / batch-12a 7 款 driver-gap 虚拟设备数据面 | 独立 Device Service（`127.0.0.1:8804`，独立 state/token，host-image；用户 8787 与占用 8799/8801/8803/8831 的并行服务均未触碰）在单一 QEMU 构建（canonical 39 层链至 0159 + `0160` 证据修复，runtime `bf304e61…`）上为 7 款无官方 Unit 驱动的产品各建一个可见 session，guest 用 **raw machine.I2C 探针**直接读写 Unit 寄存器文件（driver-gap caveat 已写入每条 report/profile）：byteswitch 0x46（bitmap 0xA5/ch0=1/ch7=1/FW=1，写 brightness 0x42/mode 1/RGB 11-22-33/save F0/IRQ F1 后读回，QOM state-bitmap/rgb-hex/save/irq 一致）、bytebutton 0x47（bitmap 0x5A 同套读写）、step16 0x48（position 7，写 direction 0/brightness 42/RGB 0x123456/save 2 后读回）、timerpwr 0x56（buttons 0、电池 LE32 0x172=3700mV、charging 1，写 Grove 输出/背光 0/12:34 定时/cycle 后读回）、mq 0x11（valid 1/ADC8 139/ADC12 2234/NTC 10000Ω/ref 1100mV，写 mode/LED/heat 60 后读回；valid 极性按驱动 get_valid_tags()==1、协议 PDF 0=有效冲突 unresolved）、8servos2-i2c 0x28（rotary=3，读 UID fixture/modes/FW，写 mode 2/servo/PWM/RGB 后读回）、cardkb2 0x5F（legacy raw key 0x71 + 0xF1 FW=1）；`0160` 修复 MQ ADC12 QOM 截断（2233→2234 与 guest 0x08BA 一致）。全部 register/byte 层 PASS；机械/电气/光学/热学/声学、WS2812/舵机/PWM 波形、INA199、9-24V、RTC/电池、MQ-5 气体物理、cardkb2 UART AA03/v2/BLE HID/ESP-NOW 与 PORT.CUSTOM 准入 NOT RUN | [范围与复现](evidence/2026-11-03-unit-batch12a-evidence/README.md)、[机器摘要](evidence/2026-11-03-unit-batch12a-evidence/summary.json) |

| `UNIT-01` / 视觉主机与 Unit 接入战役最终收口（不新增 PASS） | 最终汇总：设备登记 33 台（服务可创建 32）；视觉库存 38 主机中 9 个独立 host 完成同 guest 原厂固件路径接入、5 项 boundary-only/composition-only；Unit catalog 160 条 = **158 implemented/partial + 2 planned DEFER**（`mini-bps-v11` QMP6988 0x56/0x70；`mini-pdm` 无 Unit PDM 驱动）+ 25 c 类边界，184/184 覆盖；canonical QEMU 链 **41 层**（`0120`–`0161`，手工实测 41/41 replay 可复现）。本行只汇总既有证据，不新增 PASS：batch11/12 通过 PR #149–#159 解锁/取证（unit-id #149、batch11 研究/证据 #150/#151、CAN/mini-CAN/lorawan-us915 #152、batch12a 模型 #153、glass #154、batch12b 模型 #155、recon11 #156、batch12a 证据 #157、batch12c 证据 #158、batch12b 证据 #159）；真实模型 bug 修复 `0156`（unit-id ATECC wake/CRC）、`0157`（glass REG_INDEX 协议）、`0160`（MQ ADC12 QOM 截断）、`0161`（AA55 Chain length=3 帧被清缓冲）。所有结论仍为 virtual-device；PORT.B/C 使用 cores3 PORT.A harness；光学/RF/电气/声学/机械/蜂窝语义 NOT RUN | [战役汇总](evidence/2026-11-03-visual-campaign-summary/README.md) | `2026-11-03` |

## 2026-11-02

| 工作流 | 结果 | 证据 |
| --- | --- | --- |
| `UI-01` / M5Stick 主机接入 | 前置修正 `stickc` SKU 为官方 `K016-C`；新增独立 classic ESP32 machine `m5stick`（SH1107 64×128 SPI OLED、GPIO35 自定义按键、MPU9250 0x68、IP5306 0x75、buzzer G26/IR G17/LED G19 仅接线、无 PSRAM）。官方 EasyLoader FactoryTest 安装包 SHA-256 `99c640b0…`，修正提取长度后的规范化 4 MB 镜像 SHA-256 `84228dfb…`（研究计划原 `d960e57e…` 少拷 0x10000 字节会截断 app0）。确定性 icount 下 ROM/bootloader/app 启动并输出原生串口 `mpu9250 addr: FF`；SH1107 收到完整 64×128 初始化命令流与 4,096 字节 GDDRAM 写（1,024 非零）。设备矩阵 `firmware` case PASS（PASS 仅表示进入固件原生 MPU 探测并显式报告未检测到）。工厂固件 legacy IDF I2C FIFO 数据路径未在 classic I2C 模型上完成，MPU 探测/按键/最终 UI blocked；MPU9250/IP5306/GPIO35 模型数据面由 generic classic-ESP32 MicroPython fixture 取证（WHO_AM_I 0x71、QOM accel-x=2.0→guest 8192、QMP key A→GPIO35 0/1、IP5306 0xbe/0xff）。AK8963/DMP、蜂鸣器/IR/LED、Grove Unit 与物理声学/光学/电气 `NOT RUN`；不转授 StickC/Atom 系列 | [范围与复现](evidence/2026-11-02-m5stick-host/README.md)、[机器摘要](evidence/2026-11-02-m5stick-host/summary.json) |
| `UNIT-01` / A 类 5 款 Unit 虚拟设备数据面 | 在独立 Device Service（`127.0.0.1:8799`，独立 state/token，用户 `8787` 未触碰）上为 `ssr`(cores3)/`earth`(atoms3r)/`hall`(sticks3)/`reflective-ir`(stopwatch)/`vibrator`(cores3) 各建一个可见 session，运行参考固件自带的原始冻结 UIFlow2 驱动。`ssr` 的 guest `on/off/set_state` 经黄线 pad 观测 true→false→true→false 且无 I2C 事务；`earth` 注入 `analog-mv` 1000→2500/`digital-level` true→false 后 QOM 精确回读、guest raw `21141→52844`、数字 1→0；`hall` 低有效输入 true→false/1→0 且两个方向 guest IRQ 回调均出现；`reflective-ir` 注入 `analog-mv=2000` + 电平翻转后 QOM 精确、guest raw `26422→42282`、双沿回调出现；`vibrator` 的 `set_freq(4000)/set_duty(50→25)/turn_off` 经真实 LEDC 观测 `≈4000Hz/49.99→24.99→0%`，`once()` 编程到 2000Hz/60% 但 one-shot 完成未清零。每例停止前取得 evidence ZIP 并以 `purge=0` 保留 history。`earth` 的 read_uv/humidity 需 S3 ADC 校准 fixture 未应用、`vibrator` Haptic/SoftTimer one-shot completion 未观测；SSR 电气、Hall 空间逻辑、RIR 光学/阈值、Vibrator 电机与真机全部 `NOT RUN`，不转授未列主机/固件 | [范围与复现](evidence/2026-11-02-unit-batch1/README.md)、[机器摘要](evidence/2026-11-02-unit-batch1/summary.json) |
| `UNIT-01` / B 类 4 款 Unit I2C 虚拟设备数据面 | 在独立 Device Service（`127.0.0.1:8799`，独立 state/token，用户 `8787` 未触碰）上为 `dlight`(atoms3r)/`accel`(sticks3)/`4relay`(cores3)/`weight-i2c`(stopwatch，独立会话避开 0x26 冲突) 各建一个可见 session，运行参考固件自带的原始冻结 UIFlow2 I2C 驱动。`dlight` 注入 `illuminance-lx` 400→1000 后 `get_lux()`=`400.0→999.9999`（1 LSB≈0.42lx）；`accel` 注入 `accel-x/y/z-g`=1.0/-0.5/2.0g 后 `get_accel()`=`9.80665/-4.903325/19.6133 m/s²`；`4relay` 的 0x10 mode 往返、单通道 relay/LED 读回、`set_relay_all(1)` 写 0xff 使四路 relay+LED 全亮、最终 relay2=on，QOM `relay-*/led-*-level` 与 guest 读回一致；`weight-i2c` 注入 `weight-g=12.34`/`adc-raw=1234567` 后 0x00/0x10/0x60(驱动 /100)/0x70/0xFE/0xFF 与校准/滤波写入读回一致。证据首次运行暴露出已合入 0119 的 BH1750 命令掩码 bug（`data&0xe0` 恒零导致测量命令 NACK），`0120-unit-i2c-dlight-command-mask.patch` 修复后 4/4 PASS；每例先 ZIP 后 `purge=0`。4relay 触点/负载/时序/隔离、dlight 光学与 MTreg 上电默认、accel 物理量程/DEVID、weight 校准运算/0x60 版本语义与 HX711 时序、以及真机全部 `NOT RUN`，不转授未列主机/固件 | [范围与复现](evidence/2026-11-02-unit-bclass/README.md)、[机器摘要](evidence/2026-11-02-unit-bclass/summary.json) |
| `UNIT-01` / C 类 3 款 Unit I2C 虚拟设备数据面 | 在独立 Device Service（`127.0.0.1:8799`，独立 state/token，用户 `8787` 未触碰）上为 `ncir2`(atoms3r，独立会话避开 0x5A 与 ncir 冲突)/`extio2`(sticks3)/`hbridge`(cores3) 各建一个可见 session，运行参考固件自带的原始冻结 UIFlow2 I2C 驱动。`ncir2` 注入 `object-c=25.5`/`chip-c=30.25`/`button-pressed=true` 后 guest 输出 `25.5/30.25/1`，`-20.5°C` 可编码，`380°C` fixture 因 signed int16×0.01 编码饱和为 `327.67°C`（显式边界），发射率/阈值/报警 LED/蜂鸣器/RGB/`0xFE`/`0xFF` 写读回一致且 QOM `rgb-led/buzzer-on` 观测；`extio2` 8 通道模式/输出/舵机/RGB 写读回一致，`input-levels`/`adc-mv` fixture 的 8 通道数字输入与 adc8/adc12 量化值精确，`fw-version=7`/地址 0x45；`hbridge` 注入 `adc-mv=1650`/`vin-current-a=1.5` 后 ADC8=128/ADC16=2048/电流=1.5，direction/PWM16/freq 写读回一致，最终 QOM `direction=2/pwm-duty≈50.196%/freq=500Hz`。每例先 ZIP 后 `purge=0`。ncir2 红外光学/报警状态机、extio2 ADC 满量程/舵机单位/RGB 内部字节序/v3 PWM、hbridge 电机电气/死区/0x30 v1.0 语义与真机全部 `NOT RUN`，不转授未列主机/固件 | [范围与复现](evidence/2026-11-02-unit-cclass/README.md)、[机器摘要](evidence/2026-11-02-unit-cclass/summary.json) |
| `UNIT-01` / 第二批前 6 款 Unit 虚拟设备数据面 | 在独立 Device Service（`127.0.0.1:8799`，独立 state/token，用户 `8787` 未触碰）上为 `joystick`(cores3)/`watering`(atoms3r)/`fader`(atoms3r)/`dac`(cores3)/`bps`(sticks3)/`adc-v11`(stopwatch) 各建一个可见 session，运行参考固件自带的原始冻结 UIFlow2 驱动。`joystick` 注入 x/y/button=37/201/1 → guest `37/201/1`；`watering` 注入 analog-mv=1600 → `read_u16()=33832`，`on/off/set_pump` 的 PUMP_EN 跳变被 QOM 计数 5 次且无 I2C 事务；`fader` 注入 analog-mv=2500 → `read_u16()=52844`，`update_color/update_brightness` 的 14 灯 SK6812 帧与 guest buffer 逐项一致（led-frames=7，incomplete=0）；`dac` 的 set_raw(2048)/set_voltage(1.0→819)/save_to_eeprom/再 set_raw(1024) 与 QOM dac-raw/eeprom-value/eeprom-writes 一致；`bps` 注入 25.0°C/101325Pa 与 10.5°C/95000Pa 后 guest 温度/气压/海拔与驱动公式一致；`adc-v11` 注入 1000mV → `get_voltage()=1.0`、raw=2623，配置写入后 QOM config-word=0x95。DAC 证据暴露 0125 的 MCP4725 fast-mode 3 字节写 bug，`0127-unit-dac-fast-mode-write.patch` 修复后 6/6 PASS；每例先 ZIP 后 `purge=0`。joystick 原始按键字节/机械、watering 水泵与土壤物理、fader LED 光学与驱动 SHA、dac EEPROM/物理输出、bps QMP6988/物理气压、adc-v11 ADS1100 分歧与真机全部 `NOT RUN`/unresolved，不转授未列主机/固件 | [范围与复现](evidence/2026-11-02-unit-batch2/README.md)、[机器摘要](evidence/2026-11-02-unit-batch2/summary.json) |
| `UNIT-01` / 第二批后 6 款 Unit 虚拟设备数据面 | 在独立 Device Service（`127.0.0.1:8799`，独立 state/token，用户 `8787` 未触碰）上为 `env`(atoms3r)/`ameter`(sticks3)/`extencoder`(cores3)/`ain4-20ma`(stopwatch)/`acssr`(atoms3r)/`gesture`(sticks3) 各建一个可见 session，运行参考固件自带的原始冻结 UIFlow2 驱动。`env` 双从机 0x5C+0x76 注入 25.5°C/60.5%/100000Pa → guest 25.5/60.5/1000.0；`ameter` 注入 1.0A → guest 0.9376（PGA-256 量化）、raw=-6，EEPROM 校准可读、写入被拒并计数；`extencoder` 注入 counter=1234 → value/increments=1234，perimeter/pulse/zero-mode/zero-pulse=500/20/1/10，reset 清零且 reset-writes=1；`ain4-20ma` 注入 raw=2500/12.5mA → guest 2500/12.5；`acssr` on/off 继电器电平跳变≥2 + RGB=0x112233（**仅 I2C 事务，不是 AC 市电开关模型**）；`gesture` 官方 219 项初始化写 + part-id 0x7620 校验通过，注入 64/256 手势读回一致。证据暴露 0126 的两个 bug：AMeter EEPROM 记录跨距（16 vs 驱动 8）导致 `expect/real=0/0`，由 `0128-unit-ameter-eeprom-layout.patch` 修复；EXTENCODER/ACSSR 写偏移 `write_pos-1` off-by-one，由 `0129-unit-batch2b-write-offset.patch` 修复后 6/6 PASS；每例先 ZIP 后 `purge=0`。acssr 市电安全（24–480V/10A/过零/漏电/隔离/寿命）、env 变体与传感器精度、ameter 出厂校准/真实电流、extencoder 机械/ABZ、ain4-20ma 环路、gesture 光学与真机全部 `NOT RUN`/unresolved，不转授未列主机/固件 | [范围与复现](evidence/2026-11-02-unit-batch2b/README.md)、[机器摘要](evidence/2026-11-02-unit-batch2b/summary.json) |
| `UNIT-01` / 第三批 12 款 Unit 虚拟设备数据面（并行双树） | 独立 Device Service（`127.0.0.1:8799`）上为 A+B 8 款与 C 4 款各建一个可见会话。A+B 8 款跑 0130+0133+0135 树（runtime `f71ae85c…`）：rfid 卡/UID、tube-pressure raw ADC（33832/2114，ADC 校准路径 OSError 95）、laser-rx 0→1、extio 165 读回、dac2 CH0/CH1/BOTH→0xFFFF/10V、scales 123456/543+R​GB/校准 2 次、vmeter 11.78V/raw-3+EEPROM 写拒、adc 8192/3.3V/config 0x99。C 4 款跑 0131+0132 树（runtime `d56e7b47…`）：env-iv 25.5/60.5/1000.0+序列号、co2 1234/60.5（温度 buf[1] 驱动 bug 不判 PASS）、pbhub 6 通道+RGB 0xFF0000、ultrasonic 1000mm echo 5820us+guest timeout。证据发现 4 个真实模型 bug：0132（PbHub RGB 提交晚 1B、Ultrasonic pad observer 内 set_input 触发 QEMU abort、SCD40 序列号少 1 字）、0133（VMeter 默认 gain 与驱动分辨率表不一致）、0135（PCA9554 config 掩码反、Scales RGB 只收首字节）。co2 温度、pbhub IO0/IO1 折叠、dac2 15/16-bit、vmeter 3.93V/LSB 量化、tube ADC 校准与真机全部 `NOT RUN`/unresolved，不转授未列主机/固件 | [范围与复现](evidence/2026-11-02-unit-batch3/README.md)、[机器摘要](evidence/2026-11-02-unit-batch3/summary.json) |
| `UNIT-01` / 第四批 12 款 Unit 虚拟设备数据面 | 独立 Device Service（`127.0.0.1:8799`，独立 state/token，用户 `8787` 未触碰）在单一 QEMU 构建上为 A+B 6 款与 C 6 款各建一个可见会话（runtime `a06eb87c…`，树 = canonical `75f1d24` + 0120…0129 + 0131 + 0134 + 0136 + 0138）。A+B：rs485-iso guest TX `HELLO`→QOM `48454c4c4f`、注入 `MODBUS` 后 guest RX 一致（冻结 RS485Unit 包装器构造不兼容时回退官方 uSerial `_mdbus_uart`）；laser-tx on/off/on/off→output-level 0、transitions≥3（仅 GPIO DIN，光学 NOT RUN）；co2l 1234ppm/60.5%RH（温度 `buf[1]` 驱动 bug 不断言、序列号 blocked）；neco 35 灯 0x112233 RMT 帧；midi `903c64803c00b00000c005`；tof4m model-id(234,204,16)/1000mm/range-status 9。C：weight adc-raw 123456→guest raw 8635520 + conversions；bldc-driver mode/direction/poles/pwm/rpm/pid 读回 + QOM 25Hz/rpm1500；ac-measure ASCII `230.0/1.00/230/230/1.00/0.00` 与 byte `23000/1000/23000/23000/100/0`（AC 100–240V@10A 只是测量输入，绝不是可切换负载）；dds 1000Hz/90°/sine/ctrl 0x80；gps GGA/RMC/VTG 解析；uhf-rfid JRD4035 两帧 inventory EPC（RF/Gen2/真实标签 NOT RUN）。证据发现并修复 0138 两个真实模型 bug：AC Measure 视图未从 fixture 派生且 ASCII 读偏移用 `reg&0x0f`（0x00/0x40 均返回首字符），以及 Weight HX711 pad observer 内 `esp32_gpio_set_input()` 触发 `!g_pad_dispatch_depth` abort（QEMU exit -6）；修复后 12/12 PASS。端口使用 cores3 PORT.A harness（官方 PORT.B/C 在 runtime 未准入）；AC 市电/隔离/计量、UHF RF、激光光学、HX711 电气、电机/传感器物理精度、DDS 组合 burst/读快照、NMEA checksum 与真机全部 `NOT RUN`/unresolved，不转授未列主机/固件 | [范围与复现](evidence/2026-11-02-unit-batch4/README.md)、[机器摘要](evidence/2026-11-02-unit-batch4/summary.json) |
| `UNIT-01` / 第四批 12 款 Unit 虚拟设备数据面 | 独立 Device Service（`127.0.0.1:8799`，独立 state/token，用户 `8787` 未触碰）在单一 QEMU 构建上为 A+B 6 款与 C 6 款各建一个可见会话（runtime `a06eb87c…`，树 = canonical `75f1d24` + 0120…0129 + 0131 + 0134 + 0136 + 0137）。A+B：rs485-iso guest TX `HELLO`→QOM `48454c4c4f`、注入 `MODBUS` 后 guest RX 一致（冻结 RS485Unit 包装器构造不兼容时回退官方 uSerial `_mdbus_uart`）；laser-tx on/off/on/off→output-level 0、transitions≥3（仅 GPIO DIN，光学 NOT RUN）；co2l 1234ppm/60.5%RH（温度 `buf[1]` 驱动 bug 不断言、序列号 blocked）；neco 35 灯 0x112233 RMT 帧；midi `903c64803c00b00000c005`；tof4m model-id(234,204,16)/1000mm/range-status 9。C：weight adc-raw 123456→guest raw 8635520 + conversions；bldc-driver mode/direction/poles/pwm/rpm/pid 读回 + QOM 25Hz/rpm1500；ac-measure ASCII `230.0/1.00/230/230/1.00/0.00` 与 byte `23000/1000/23000/23000/100/0`（AC 100–240V@10A 只是测量输入，绝不是可切换负载）；dds 1000Hz/90°/sine/ctrl 0x80；gps GGA/RMC/VTG 解析；uhf-rfid JRD4035 两帧 inventory EPC（RF/Gen2/真实标签 NOT RUN）。证据发现并修复 0137 两个真实模型 bug：AC Measure 视图未从 fixture 派生且 ASCII 读偏移用 `reg&0x0f`（0x00/0x40 均返回首字符），以及 Weight HX711 pad observer 内 `esp32_gpio_set_input()` 触发 `!g_pad_dispatch_depth` abort（QEMU exit -6）；修复后 12/12 PASS。端口使用 cores3 PORT.A harness（官方 PORT.B/C 在 runtime 未准入）；AC 市电/隔离/计量、UHF RF、激光光学、HX711 电气、电机/传感器物理精度、DDS 组合 burst/读快照、NMEA checksum 与真机全部 `NOT RUN`/unresolved，不转授未列主机/固件 | [范围与复现](evidence/2026-11-02-unit-batch4/README.md)、[机器摘要](evidence/2026-11-02-unit-batch4/summary.json) |
| `UNIT-01` / 第五批 12 款 Unit 虚拟设备数据面 | 独立 Device Service（`127.0.0.1:8799`，独立 state/token，用户 `8787` 未触碰）在单一 QEMU 构建上为 A 5 款与 B 7 款各建一个可见会话（runtime `0962a76a…`，树 = canonical + 0120-0139 + 0141）。A：pbhub-v11 v2 fw/6 通道 digital/PWM/RGB（digital 读 1/1/512，IO0/IO1 折叠）；op90 注入 digital-level 1→0→1 被 guest Pin 读回；rgb-led-10cm fill 0x112233 → QOM 15 灯；8angle ADC12/ADC8/switch 100/800、10/80、1 + 9 灯 RGB；kmeter-iso-v11 123.45/26.5°C + ready/fw。B：pahub-v20 select/release mask 1→9→41→33→0、channel-writes≥5（下游 NOT modeled）；rtc 基准 2026-01-01 + 虚拟时钟推进，running=false 后 guest set_date_time(2026-03-02 12:00) 写回 QOM；tmos-pir presence/motion/shock=1/1/0 + raw 3150/2225 + 1.575°C；neohex generic WS2812 37 灯 0x445566（public 源无 unit 驱动 gap）；lora setup/read + tx frame、zigbee 0xED P2P + fixture RX、nbiot2 AT/AT+CFUN=1 + fixture RX 均字节层通过。证据发现并修复 0141 四个真实模型 bug（op90 digital-level 缺失、RTC 停止时钟被虚拟时钟覆盖、TMOS fixture/状态位/页读取、KMeter fixture 同步），修复后 12/12 PASS。PORT.B/C 未准入，使用 cores3 PORT.A harness；IR/光学/LED 功率/RTC 晶振电池/热学/433MHz RF/Zigbee Mesh/NB-IoT 网络与真机全部 `NOT RUN`/unresolved，不转授未列主机/固件 | [范围与复现](evidence/2026-11-02-unit-batch5/README.md)、[机器摘要](evidence/2026-11-02-unit-batch5/summary.json) |
| `UNIT-01` / 第六批首批 6 款 Unit 虚拟设备数据面 | 独立 Device Service（`127.0.0.1:8799`，独立 state/token，用户 `8787` 未触碰）在单一 QEMU 构建（runtime `0bf77bf1…`，树 = canonical + 0120-0141 + 0144）上为 6 款各建一个可见会话。mini-scales：guest ADC=123456/weight=123.5/button pressed、tare→0.0、calibration gap=10.0、reset/LPF/avg/EMA 读写回，0144 修复 0140 的 write_pos 指针相位（原先 readfrom_mem 被 NACK）与 button-pressed alias；rgb-led-strip-50cm：30 灯 fill/index 帧 QOM 一致、led-frames≥2；op180：digital-level 1/0/1 与 QOM blocked/input-events 一致；synth：TX-only MIDI 字节流精确等于 903c64803c00b00000c028f07f7f0401007ff7，written-bytes=19，无 RX 注入；mini-imu：whoami=0x19、accel=(1.5,-0.5,1.0) g、gyro=(12.5,-25,50) deg/s、temp=31.25°C，2g/250→8g/1000 量程切换后 QOM 同步（0144）；env-pro：chip-id=0x61/variant=1/status=0x80 与 synthetic raw field 8001188940000478747a/QOM fixture 一致，guest 解码 T/RH/P 因 BME68x 补偿逆运算未建模而 NOT ASSERTED。6/6 PASS；PORT.B/C 未准入使用 cores3 PORT.A harness；称重/光学/音频/热学/气体物理全部 NOT RUN | [范围与复现](evidence/2026-11-02-unit-batch6/README.md)、[机器摘要](evidence/2026-11-02-unit-batch6/summary.json) |
| `UI-01` / Basic v2.7 主机接入 | 新增独立 classic ESP32 machine `m5basic`（ESP32-D0WDQ6-V3、ILI9342C 320×240、A/B/C GPIO39/38/37、IP5306 0x75、I2S0 DAC 扬声器、无 PSRAM）。官方 UIFlow2 `v2.5.4-4MB`（`1897200000000000786`，SHA-256 `613a802d…`）在同一 guest 内输出 `BASIC27_BOARD 1`、`BASIC27_DISPLAY 320 240`、`BASIC27_BUTTONS 0 0 0`，QMP 注入 A/B/C 后回读 `BASIC27_BUTTON_STATE 1 0 0 / 0 1 0 / 0 0 1`；IP5306 寄存器 `SYS 0xb9`、充电电压请求 `0x02→0x09`、`READ0 0x08`、`READ4 0xff`（无电芯，不伪造电量）；I2S0 DAC 捕获 250,368 bytes 非静音 PCM；`battery-mv=3900` QOM fixture 得到 `READ4 0x80`/`getBatteryLevel()=75`，boost 清零记录 `power-off-requests=1`。设备矩阵 case 三次独立运行 `3/3 PASS`（另含 QOM fixture 补充复跑）。IP5306 电气/电芯、microSD、电源键、背光 PWM、Grove Unit、模拟 DAC/声学与真机 `NOT RUN`；不转授 Core2/Atom 系列 | [范围与复现](evidence/2026-11-02-basic-v27-host/README.md)、[机器摘要](evidence/2026-11-02-basic-v27-host/summary.json) |
| `UI-01` / AtomS3R-CAM 相机数据面 | 根因：UIFlow2 BOARD_ID 144 的 esp32-camera 用软件 bit-bang SCCB（GPIO12/9），而 `m5stopwatch_soft_i2c_set_hardware_active_on_bus()` 把共享 bus 上所有软 I2C 桥随硬件 I2C 事务永久关闭，相机桥波形被解码后丢弃；另缺 N8R8 8 MiB PSRAM 模型。修复：dedicated-pin SCCB 桥变体 + m5atoms3rcam PSRAM 建模 + QVGA DVP 几何（0115）。官方固件同 guest `CAM_INIT_RESULT True`、`CAM_CAPTURE_BYTES 153600`、`CAM_FRAME_DIGEST fnv1a 42521dc5`、`CAM_STATUS ok`，宿主机重建帧 sha256 与 guest 一致；matrix PASS 4 次，stopwatch/cores3 与 cores3-camera 回归 PASS。非 QVGA framesize、多帧流、IR/Grove/USB 与物理光学/电气 `NOT RUN`；不转授 AtomS3R/其它 S3 | [范围与根因](evidence/2026-11-02-atoms3r-cam-sccb/README.md)、[机器摘要](evidence/2026-11-02-atoms3r-cam-sccb/summary.json) |
| `UI-01` / AtomS3R-CAM 相机几何与多帧流 | 关闭上一条 SCCB 条目遗留的 non-QVGA / 多帧流边界：esp32-camera 在 `CONFIG_GC_SENSOR_SUBSAMPLE_MODE` 下把输出尺寸编码在 GC0308 page 0 window（0x09/0x0a 高+8、0x0b/0x0c 宽+8）与 page 1 subsample（0x54/0x56–0x59）寄存器；模型按 8 组 subsample 配置精确整数反解并发布给 LCD_CAM，在 `CAM_START` 锁存几何（0118）。官方 UIFlow2 v2.5.4 同 guest 请求 QQVGA 160×120 / 240×240 / QVGA 320×240 / CIF 400×296 / VGA 640×480，分别得到 38,400 / 115,200 / 153,600 / 236,800 / 614,400 字节 RGB565 整帧，逐帧 SHA-256 与宿主重建的确定性 DVP 波形一致；QOM `auto-increment` 下连续 5 帧 digest 互异且各自等于重建的 scene seed 0–4 帧（无撕裂/半帧）。设备矩阵 PASS 2/2，宿主 `frame_oracle.py` 两次均 `FRAME_ORACLE_OK geometry=5 stream=5`；cores3-camera / stackchan-camera 外设用例与 cores3 / stopwatch 设备矩阵回归 PASS。运行中动态改 framesize、超过 VGA 的尺寸、IR/Grove/USB 与物理光学/电气 `NOT RUN`；不转授其它 S3 主机 | [范围与复现](evidence/2026-11-02-atoms3r-cam-geometry/README.md)、[机器摘要](evidence/2026-11-02-atoms3r-cam-geometry/summary.json) |
| `UI-01` / AtomS3R-M12 OV3660 主机接入 | 新 machine `m5atoms3rm12`（复用 AtomS3R-CAM 的 控制器/GC9107/N8R8 PSRAM/LCD_CAM/专用 SCCB 桥，仅挂 BMM150 0x10、BMI270 0x68、OV3660 0x3c）；新增 OV3660 16-bit SCCB 从设备模型（PID 0x300A/0x300B=0x3660、0x3008 bit7 软复位、0x3808-0x380b 输出几何发布给 LCD_CAM 并在 CAM_START 锁存，0122）。固件为 M5Burner 官方 `UIFlow2.0 AtomS3R-CAM` v2.5.4（`1897200000000003117`，SHA-256 `1b29cc3d…`），其条目标述明确覆盖 AtomS3R-CAM 与 AtomS3R-M12，无 M12 专属条目。同一 guest 内 guest PID `3660`、`camera.init()` True，QQVGA 160×120 / QVGA 320×240 / VGA 640×480 / HD 1280×720 帧 SHA-256 与宿主重建 DVP 波形一致，QOM auto-increment 下 5 帧 digest 互异且各自匹配重建 scene seed 0–4 帧；设备矩阵 2/2 PASS，宿主 `frame_oracle.py` 两次均 `M12_FRAME_ORACLE_OK geometry=4 stream=5`。另一条黑盒路径 `AtomS3R-CAM M12 User Demo`（`1897200000000000208` v0.1，SHA-256 `96b9acc6…`，usb_webcam/IDF v5.1.4）启动后其自带 esp32-camera 在 0x3c 识别并初始化 OV3660（I2C 扫描 0x10/0x3c/0x68），但其 MJPEG/UVC 数据面未建模（NO-SOI）且应用周期性软复位。物理光学/镜头/曝光、DVP/SCCB 电气时序、IR/Grove/USB、社区 demo 完整应用与第三方固件 `NOT RUN`；不转授 AtomS3R-CAM/AtomS3R | [范围与复现](evidence/2026-11-02-atoms3r-m12-host/README.md)、[机器摘要](evidence/2026-11-02-atoms3r-m12-host/summary.json) |
| `UI-01` / M5StickT2 FLIR Lepton 热成像主机接入 | 新 machine `m5stickt2`（classic ESP32-PICO-D4、ST7789 135×240、AXP192 0x34/PCF8563 0x51/MPU6886 0x68、Lepton CCI 0x2A、编码器 0x30）与 `m5.lepton` 传输驱动 VoSPI 模型（164 字节包、4 段×60 包/160×120 帧、确定性 fixture seed、VSYNC 脉冲/复位）、16-bit CCI 从设备、classic SPI slave 挂载、classic UART TX_DONE 锁存修复，0124。自建 bare-metal 探针（源码 `tests/uiflow2/stickt2_probe`，ELF SHA-256 `8eed52a9…`，xtensa-esp-elf 14.2.0）经真实 UART/HSPI/GPIO-I2C/VSPI 控制器运行：CCI PING/序列号/FPA 30000/AUX 29950/OEM SET 全部完成，3 帧 VoSPI 160×120 的 guest FNV-1a（`0xeef6b214`/`0x07861e5a`/`0xcdea9a2b`）与宿主 fixture oracle seed 0/1/2 一致、0 包错误，ST7789 面板截图 135×240/32,400 非黑像素/89 色，QOM 注入 encoder increment=5 被 guest 读回；探针 runner 2/2 PASS，设备矩阵新增 `kernel` lane PASS。官方 M5Burner `StickT2 User Demo` v1.0（`1897200000000001879`，SHA-256 `bb33ffd4…`）在确定性 icount 下经 UART 修复后启动到 `M5StickC initializing...OK`，但其热成像/UI 路径未到达且不可注入探针。物理 LWIR 光学/热测量、PDM 麦克风、Grove、编码器实际接线（文档 PA2/PA3/PA4 vs 官方示例 I2C 0x30，按示例建模）、完整工厂 UI `NOT RUN`；不转授 M5Stick/StickC 系列 | [范围与复现](evidence/2026-11-02-stickt2-host/README.md)、[机器摘要](evidence/2026-11-02-stickt2-host/summary.json)、[探针证据](../tests/uiflow2/stickt2_probe/evidence-2026-11-02.json) |
| `UI-01` / AtomU 主机接入 | 新增独立 classic ESP32 machine `m5atomu`（ESP32-PICO-D4、4 MB Flash、无 PSRAM/无屏、SK6812 G27、USER G39、Grove G26/G32）。固件来源为新增的固定 SHA 官方 GitHub release 策略：`m5stack/uiflow-micropython` `2.5.4` 的 AtomU 精确板镜像（SHA-256 `affa252d…`），`fetch_firmware.py` 直接下载并按 SHA fail-closed 校验。同一 guest 内输出 `ATOMU_BOARD 130`、`ATOMU_RGB 1 204060`；QOM `/machine/onboard_io` 解码 `led-rgb=0x204060`、`led-frames=5`；QMP `key:a` 经板级 input handler 驱动 GPIO39，guest 回读按下/释放并重绘；Grove G26/G32 I2C 扫描到 `['0x48']`（QEMU 机器自带 tmp105，非板载器件）。设备矩阵 case 三次独立运行 `3/3 PASS`。SPM1423 PDM 麦克风、IR G12、Grove Unit 协议与真机 `NOT RUN`；不转授 Atom Lite/Atom Echo | [范围与复现](evidence/2026-11-02-atomu-host/README.md)、[机器摘要](evidence/2026-11-02-atomu-host/summary.json) |
| `UI-01` / Atom Echo 主机接入 | 新增独立 classic ESP32 machine `m5atomecho`（ESP32-PICO-D4、4 MB Flash、无 PSRAM/无屏、SK6812 G27、USER G39、Grove G26/G32）。官方 C008-C 是 **NS4168 无寄存器 I2S 功放 + SPM1423 PDM 麦克风**：实测扬声器走 I2S1（补充 trace 8,070 次寄存器写、`1,366,016` bytes PCM）、麦克风走 I2S0 PDM（131 次寄存器写）；板载没有 ES8311/I2C codec，probe 如实输出 `ATOMECHO_ES8311 absent`，未伪造 codec 模型。官方 UIFlow2 `v2.5.4` 精确板镜像（SHA-256 `8bae8739…`，GitHub release 固定 SHA 源）在同一 guest 内输出 `ATOMECHO_BOARD 142`、`ATOMECHO_SPEAKER_RUNNING 1`、`ATOMECHO_MIC_STATUS ok`，宿主在 I2S1 DMA 边界捕获非静音 PCM（47,920 非零采样、peak-to-peak 34,567），宿主注入 PCM fixture 经 I2S0 PDM RX 到达 guest（`MIC_PCM 6325 255`）；QMP `key:a` 驱动 GPIO39 按下/释放回读，QOM RGB `0x204060`/5 帧，Grove G26/G32 扫描 `['0x48']`（QEMU tmp105，非板载器件，0x18 不存在）。设备矩阵 case 三次独立运行 `3/3 PASS`。模拟功放/声学、IR G12、Grove Unit、共用 G33 pad 同时录放与真机 `NOT RUN`；不转授 AtomU/Atom Lite/EchoS3R | [范围与复现](evidence/2026-11-02-atom-echo-host/README.md)、[机器摘要](evidence/2026-11-02-atom-echo-host/summary.json) |
| `UI-01` / AtomS3R-CAM 主机接入 | 新增独立 machine `m5atoms3rcam`（AtomS3R 控制器 + GC0308/LCD_CAM）。官方 UIFlow2 `v2.5.4`（`1897200000000003117`，SHA-256 `1b29cc3d…`）在同一 guest 内输出 `CAM_BOARD 144`、I2C 扫描 `0x21`、`CAM_PID 9b00`；原厂 `camera.init()`/`capture()` 仍为 `ESP_ERR_NOT_SUPPORTED`，`CAM_STATUS blocked`，没有相机帧数据面。设备矩阵 case `PASS` 仅表示探针执行到 blocked 状态。IR、Grove、USB CDC 与物理光学/电气 `NOT RUN`；不转授 AtomS3R | [范围与复现](evidence/2026-11-02-atoms3r-cam-host/README.md)、[机器摘要](evidence/2026-11-02-atoms3r-cam-host/summary.json) |
| `UI-01` / Atom VoiceS3R 主机接入 | 新增独立 machine `m5atomvoices3r`（AtomS3R 控制器 + Atomic Voice Base）。官方 UIFlow2 `v2.5.4`（`1897200000000000775`，SHA-256 `9348083a…`）在同一 guest 内输出 `VOICES3R_BOOT_FLAG`/`MAIN_START`/`M5_BEGIN_OK`/`BOARD 145`/`SPEAKER_RUNNING 1`/`STATUS ok`/`AUDIO_WINDOW_DONE`；原厂 `Speaker.begin()`/`tone(440,900)` 经 I2S1 TX DMA 捕获 53,248 bytes PCM（52,293 非零，SHA-256 `7dccc526…`）。NS4150B 功放 GPIO18、Voice Base IR GPIO47、麦克风、Grove Unit、USB CDC 与物理声学/光学/电气 `NOT RUN`；不转授 AtomS3R | [范围与复现](evidence/2026-11-02-atom-echos3r-host/README.md)、[机器摘要](evidence/2026-11-02-atom-echos3r-host/summary.json) |
| `UI-01` / AtomS3U 主机接入 | 新增独立 machine `m5atoms3u`（ESP32-S3FN8、8 MiB Flash、无 PSRAM/无屏）。官方 UIFlow2 `v2.5.4`（`2099000000000000005`，SHA-256 `7b874293…`）在同一 guest 内输出 `ATOMS3U_BOOT_FLAG`/`ATOMS3U_MAIN_START`/`ATOMS3U_M5_BEGIN_OK`/`ATOMS3U_BOARD 138`/`ATOMS3U_RGB 0x204060`；QOM 同步观测 `led-frames=4`、`rmt0.tx-completions=4`/`tx-symbols=96`/`tx-errors=0`，GPIO41 按键经 QMP 输入到达 guest 模型。设备矩阵 case `PASS`。IR GPIO12、SPM1423 PDM 麦克风、Grove Unit 数据面、USB CDC 与物理光学/声学/电气 `NOT RUN`；不转授 AtomS3/AtomS3 Lite | [范围与复现](evidence/2026-11-02-atoms3u-host/README.md)、[机器摘要](evidence/2026-11-02-atoms3u-host/summary.json) |
| `DOCS` / virtual-device-first validation policy | 删除 Tab5 deferred backlog 的 real-hardware production-ready 前置条件，并移除项目级 `HW-01` P0、workstream、依赖和 Task 索引。保留 `virtual-device validation`/`hardware validation` 事实分层：只有结论明确声称 RF、功耗、声学、光学、机械或电气属性时，才要求对应 physical evidence。文档契约 `50/50`、project snapshot write/check 和 diff check PASS；本轮不运行 QEMU、物理设备或固件矩阵，不改变 Tab5 外设 `partial` 状态 | [`tab5 backlog`](tab5-deferred-backlog.md)、[`project backlog`](project-backlog.md)、[`project status`](project-status.md)、[`workstreams`](workstreams.md)、[`engineering handoff`](engineering-handoff.md)、[`docs contract`](../platform/tests/test_docs_current_state_contract.py) |

## 2026-10-30

| 工作流 | 结果 | 证据 |
| --- | --- | --- |
| `DOCS` / 首页与维护指引 | 默认中文首页精简并新增英文入口；更新真实浏览器主图及明确无固件运行的模型画廊，修正浏览器/原生/视觉范围、历史 startup 与旧运行时包的当前描述。根与六个责任域 AGENTS 分层，生成快照补浏览器配置登记。中英桌面/窄屏渲染、语言切换及无 `.work/` 源码目录启动检查有独立结果；本轮不增加硬件、触摸/PIR 或完整设备 PASS，最终离线检查及哈希见摘要 | [范围与验证](evidence/2026-10-30-docs-homepage-refresh/README.md)、[结构化摘要](evidence/2026-10-30-docs-homepage-refresh/summary.json)、[图片来源](images/README.md) |
| `UI-02` / StackChan 跳舞与 Cardputer-ADV 全键 | StackChan 完整 Flash `c854d3ac…` 绑定 `stackchan-wasm-dance-div6`：源码 `7ee22ca5…`、WASM `5d6c36bd…`、manifest `c27de9d6…`，同 guest 产生 30 个 SCS 包且零拒绝，左右 present/goal `307..613`、抬头 `677..850`，23 个状态样本、1056 帧、3D/DOM 同步和正常 Stop 清理通过。1:1 时钟下 M5GFX 首帧约 2.2 秒，超过 400 ms cue 间隔；真实 div6 探针约 300 ms，证明是运行时调度而非固件锁角。Cardputer-ADV 重建 8 MiB 镜像 `4faaccde…` 经原 TCA8418 reader 通过 56 物理键、55 直接 PC code、修饰键别名、Esc/Delete 与四方向 Fn 和弦、四旋转和正常 Stop。全部为 virtual-device；div6 不授予实时性能，物理舵机/键盘、机械和电气 `NOT RUN` | [范围、根因和复现](evidence/2026-10-30-stackchan-dance-and-cardputer-all-keys/README.md)、[机器摘要](evidence/2026-10-30-stackchan-dance-and-cardputer-all-keys/summary.json) |
| `UI-02` / Cardputer-ADV 与 StackChan 输入 | 基线 main `e3f149c1`；67-patch 全新 WASM `a7fe7180…`。ADV 原 IRQ reader 的 56 物理键、PC 双 Shift/grave/Fn-Up、四旋转/四角/局部绘图及纹理读回通过。StackChan 原默认同步工作饥饿有计时负控，真实 UART 后台线程版 V4 默认镜像 `407f6260…` 的实际 105/302/803ms 点按与 Touch 坐标、同时实际位移、帧及正常 Stop 六 Worker 清场通过；187ms 最大观察轮询间隔不授任意短按保证。Arduino 对照独立记录；原用户镜像、硬件和本轮完整 native 矩阵未运行 | [范围、失败、复现](evidence/2026-10-30-cardputer-stackchan-input/README.md) |
| `CORE2-02` current tool-hash rebind | SVC-03 的三个无语义边界移动将 `device_service.py` 工具哈希从 `5b4ed0f5…` 更新为 `a96b1506…`；在 `origin/main` `3fc436e4…` 上重跑两批独立零错峰 `2x60s`，均 `2/2 PASS`，合计 `4/4`。四个 lease 均完成三次 1 MiB PSRAM sweep、两次 controlled HTTP/公网 recheck、WiFi/DHCP、外部 NUS GATT、非空 frame、32 节点 QOM、pcap、evidence 和 cleanup；每 lease HLI `45/45`、36 events/9 ACLs，errors/prealloc/panic/GATT timeout/dropped 为 0。输入在首 lease 前冻结且运行期无漂移。该结果只关闭当前工具哈希的双实例回归，不覆盖八实例 cold-start、九实例容量、吞吐或物理边界 | [重绑证据](evidence/2026-10-30-core2-toolhash-rebind/README.md)、[机器摘要](evidence/2026-10-30-core2-toolhash-rebind/summary.json)、[runner](../tests/uiflow2/core2_native_hci/run_service_5x.py) |
| `SVC-03` QEMU WiFi security/env boundary | `parse_qemu_wifi_security` 与 `apply_qemu_wifi_environment` 移入 `device_service_qemu_wifi.py`，`device_service.py` 以 same-object 方式 re-export。open/WPA2-PSK validation、password normalization、SSID bounds、S3-only trace gate 和 runtime env key/value 保持不变。专向 `4/4`、Device Service `126/126`、platform `1,678` 项为 `1,677 PASS + 1 skip`，生成器、compileall、scoped Ruff 和 diff check PASS。该结果仅为 platform-contract 边界重构，不改变 HTTP、network 配置、QEMU、session、evidence 或硬件语义 | [边界证据](evidence/2026-10-30-svc03-qemu-wifi/README.md)、[机器摘要](evidence/2026-10-30-svc03-qemu-wifi/summary.json)、[boundary tests](../platform/tests/test_device_service_qemu_wifi.py) |
| `SVC-03` esp-emu network execution parsing boundary | `parse_network_execution` 移入 `device_service_network_execution.py`，只依赖 `ServiceError`、共享 SHA256/capture parser、`DeviceSpec` 和 network-lane normalizer；`device_service.py` 以 same-object 方式 re-export。profile 默认值、WiFi/BLE/TCP booleans、hostfwd/I2C normalization、ELF requirement、PSRAM 与 expected-marker bounds、network pcap rejection 和返回结构不变。专向 `4/4`、Device Service `126/126`、platform `1,674` 项为 `1,673 PASS + 1 skip`，生成器、compileall、scoped Ruff 和 diff check PASS。该结果仅为 platform-contract 边界重构，不改变 HTTP、network runtime、session、evidence、QEMU 或硬件语义 | [边界证据](evidence/2026-10-30-svc03-network-execution/README.md)、[机器摘要](evidence/2026-10-30-svc03-network-execution/summary.json)、[parser tests](../platform/tests/test_device_service_network_execution.py) |
| `SVC-03` storage/NVS execution parsing boundary | storage/NVS 执行请求解析移入 `device_service_execution_parsing.py`，只依赖 `ServiceError`、共享 SHA256 validator 和 `DeviceSpec`；`device_service.py` 以 same-object 方式 re-export。SD capability、unknown-field fail closed、NVS partition label bounds、错误码与返回结构均不变。专向 `5/5`、Device Service `126/126`、platform `1,670` 项为 `1,669 PASS + 1 skip`，四个生成器检查和 scoped Ruff/compileall/diff check PASS。该结果是 platform-contract 边界重构，不改变 HTTP、session、runtime、evidence、QEMU 或硬件语义 | [边界证据](evidence/2026-10-30-svc03-execution-parsing/README.md)、[机器摘要](evidence/2026-10-30-svc03-execution-parsing/summary.json)、[parser tests](../platform/tests/test_device_service_execution_parsing.py) |
| `CORE2-02` 九实例容量边界与网络重检恢复 | 三次独立零错峰 `9x120s` 中，两次 `9/9 PASS`，第三次 `8/9`；失败 attempt 8 在已有真实并发 9 时触发 `ble_hs_hci_process_ack` `LoadProhibited`（`0x402630cc`），随后 `0x40092e43` 为复位次生 panic。九实例因此不进入默认容量，Device Service/runner 保持 `max-per-device=8`，并新增 concurrency 9 fail-closed 契约。当前固件/ELF/QEMU/工具 hash 下，两批独立零错峰 `2x60s` 均 `2/2 PASS`，合计 `4/4`；每 lease 完成三次 1 MiB PSRAM 连续读回、两次 controlled HTTP 和公网 recheck、WiFi/DHCP、NUS GATT、frame/32 节点 QOM、pcap、evidence 和 cleanup，HLI `45/45`，errors/prealloc/panic/GATT timeout 为 0。guest 网络 recheck 现最多三次、间隔 1 秒；PSRAM error 与可恢复 network error 分字段记录。当前 120 秒持续压力 floor 经最新 runtime 校准为 `hold/40` 且最低三次 sweep。当前高负载宿主下的八实例 cold-start tool-hash 重绑仍未 PASS，不能用旧 A/B 或宿主 BLE 初始化超时替代。全部为 virtual-device validation | [容量边界](evidence/2026-10-30-core2-concurrent-capacity-boundary/README.md)、[机器摘要](evidence/2026-10-30-core2-concurrent-capacity-boundary/summary.json)、[runner](../tests/uiflow2/core2_native_hci/run_service_5x.py)、[guest probe](../tests/uiflow2/unified_core2/main.py)、[容量契约](../platform/tests/test_core2_concurrent_capacity_boundary.py) |

## 2026-10-29

| 工作流 | 结果 | 证据 |
| --- | --- | --- |
| `UI-02` / Cardputer-ADV 用户固件 | `Piano Tiles ADV 2.0` 完整 Flash `470aabe2…872f0a` 在最终 49-patch browser QEMU 中通过：ADC calibration 错误 `0`，240×135 原生帧全部有内容，135×240 竖屏自动旋转且无裁切，5.0126 秒墙钟对应 5.0119 秒虚拟时间。该固件发布于 M5GFX `5f8a783f` 修复前，确实上报 board 14；仅在 guest 实际执行旧矩阵扫描时启用兼容输入，Enter 保持 500ms 后画面切换、帧序号差 23。未把兼容路径称为 ADV 原生旧键盘接线或物理硬件 PASS | [范围、根因与复现](evidence/2026-10-29-cardputer-adv-user-firmware/README.md)、[机器摘要](evidence/2026-10-29-cardputer-adv-user-firmware/summary.json) |

## 2026-10-28

| 工作流 | 结果 | 证据 |
| --- | --- | --- |
| `UI-02` / CoreS3 C/QEMU浏览器guest | 同步main；typed SHA callback与Asyncify Fiber/SjLj主CPU jump栈恢复修正，独立C/libffi负控复现下降、正控64KiB/2MiB零漂移；真实CoreS3每场64组Flash-MMU入口SP平稳。默认wallclock r11因LVGL queue full为PARTIAL，两个single/icount对照失败。r15/r16重开QMP失败已保留，40秒负控证明socket/guest/主循环仍活且专用context不再poll fd0。0012仅浏览器stdio改用既有main-loop context（无OOB）；最终显式vm-div8保留双CPU/原WDT，两场58检查的完整RGB/负触摸/两次计数/PIR QOM→GPIO→guest→帧、两ZIP/历史/leaseFlash释放/exit0与各5Worker自然退出通过，另三次冷启smoke通过；虚拟时间和WDT墙钟到期一起慢放，非物理时序。逐轮源码、运行指纹、活跃RSS与计时口径见证据；未发布/未转授其它板型或硬件 | [证据及边界](evidence/2026-10-28-qemu-wasm-cores3/README.md)、[指纹](evidence/2026-10-28-qemu-wasm-cores3/summary.json) |
| `UI-02` / C/QEMU 静态公众入口 | 固定 C/QEMU 源码/依赖与实际 64KiB 链接审计；本地无隔离头项目子路径两场 LCD/DOM触摸/PIR/QMP暂停恢复/分享重开/21检查 PASS，10 Workers 清理；Linux固定源码重建及导出站21检查通过，13 Workers关闭；测试fork Pages部署成功，公开HTTPS同测试器另跑21检查、10 Workers关闭；首场完整LCD/输入，第二场分享启动/退出，原仓库部署仍由管理员执行 | [本轮证据](evidence/2026-10-28-qemu-wasm-pages/README.md)、[部署说明](pages-deployment.md) |
| `UI-02` / 现有C/QEMU到WASM | 固定QEMU9.2.2和完整30层板级/Unit补丁，真实依赖、编译/链接及Chromium版本/板型枚举通过；同对象256MiB初始配置CLI退出码0。无固件QMP capabilities/query-status/quit已验；初版退出未回调保留，经显式process-exit修正后三case均exit0、四Worker在强制清理前自然关闭。未跑guest/LVGL/触摸/Unit/性能；未发布 | [研究与复现](qemu-wasm-port-research.md)、[分层摘要](evidence/2026-10-28-qemu-wasm-build/summary.json)、[WASM补丁与当前选集](../patches/qemu-wasm-probe/README.md) |
| `UI-02` / 公众工作台与独立browser backend | 固定源码双archive/target重建相同WASM，PaperS3/StopWatch官方演示在Chromium真实Worker启动/帧/输入/暂停/停止通过，无仿真API；最终首页17组含实际PaperS3 URL直开、四档布局与DOM触摸，默认16契约通过；模型独立完整第三轮17主机/184附着/201预览/423PNG通过。合并origin/main@0d4f53a3后平台1363项、6可选依赖skip及四生成器通过，1902导出资源大小/SHA核验。独立CoreS3 plain源示例触摸计数0→1；最终merged真实创建首响应丢失后同key/body恢复单guest、ZIP-before-stop、明确leasefalse/历史/PID清理通过；有界停止及未知租约另有故障契约。stock输入、unified READY、完整原生矩阵、硬件和部署不继承 | [本轮范围与复现](evidence/2026-10-28-public-simulator/README.md)、[哈希与逐层状态](evidence/2026-10-28-public-simulator/summary.json)、[架构调研](browser-runtime-feasibility.md) |

## 2026-10-27

| 工作流 | 结果 | 证据 |
| --- | --- | --- |
| Core2 UIFlow2 issues #2/#3 / LVGL | 固定 stock `V2.5.3` executable 的普通会话复现 `WLAN.active(True)` 卡在缺失 MAC/MMIO；0049 补离线控制器、服务统一 Core2 时钟。截图另定位 SPI DMA OUT_LINK/USR 双消费，0050 修复后同源码标题由全宽横条变为正常字形。最终 `712851db…` 的 display/Widgets/LVGL/offline-network 四个可见 session 通过，显式 WiFi 两个连续 session 的 scan/association/DHCP/受控 HTTP/pcap 通过；先 ZIP 后停止、历史帧/串口、Flash 释放及 PID 退出均核验。Core2 设备组 6/6、24 checks 与平台1261项（1skip）通过；完整矩阵66PASS/1Cardputer-ADV IMU FAIL、274checks、无重试，未修改主线同固件也复现该FAIL；各运行时哈希及独立对照分别记录。原始私有完整 app、旧 UIFlow1 LVGL7 `RUNTIME-03` 和物理硬件不继承通过 | [根因与范围](evidence/2026-10-27-core2-startup/README.md)、[摘要与哈希](evidence/2026-10-27-core2-startup/summary.json) |
| `UNIT-01` / GitHub issues #2–#10 | 在主线 `8a0d99a0` 上以 14-patch/109-source 重冷构建 `9aca9a8d…`，经可见 `/api/v1` session 顺序复测；平台1241项PASS/1skip，四生成器、Unit定向、四个Node契约、bootstrap receipt及0048 reverse-check通过。Issue #2/#3 仍复现 Core2 WDT/reset 与 302-byte 纯黑帧，保持 open；#4 ENV III 与 #5–#8 Servo8 HAT、8Servos、Joystick2、NFC 均通过原 UIFlow2 驱动/扫描/寄存器读取；#9 Cardputer-ADV app-bound synthetic ADC calibration 消除了 calibration fatal，并达到 nonblack/running；#10 同一 Canvas/键盘/GPIO0/Speaker/IMU setup 路径显示 `ALL SETUP OK`。九份 evidence 均 ZIP-before-stop、`purge=0`；完整矩阵、物理硬件、舵机/RF/电气精度和 Tetris 逐帧逻辑 `NOT RUN`。issue #4–#10 可在公开记录固定后关闭 | [本轮 summary](evidence/2026-10-27-issues-2-10/README.md)、[machine-readable hashes](evidence/2026-10-27-issues-2-10/summary.json) |
| `UNIT-01` / 冷pad与当前bug收尾 | 0047实际GPIO/AW/RTC来源事件与连续低C实现、旧实际源码负控通过；首候选825fd6共享回归2FAIL/1PASS原样保留。CoreS3官方2.2k上拉及M5GFX探测定位后，为soft-I2C注册独立弱bias，修订13patch/109source重放和冷构建faee96通过；修复后受影响组22/22（92checks）、平台1226、四validator和旧Web两契约通过；新完整矩阵NOT RUN。旧Unit/Web冻结契约保持，不为旧runtime读取新QOM字段。用户要求bug修完即收尾，新Unit四host API/Web、新完整矩阵和硬件NOT RUN，37/36不关闭，未push | [本轮记录](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-flashlight-cold-pad/README.md) |
| `UNIT-01` / 路由历史块提交与主线同步 | 6ca4c158提交后fetch/merge origin/main@f2061759，已同步且无代码变化；未push。初始11436份归档指纹全部保持，独立完整副本以系统Python在/tmp通过根与四child门禁；owner隐私完整scope零命中。gen48当前83source/3f1617与全部历史包/源码记录不变，active/lease0，未新guest/再重载；原字节空白保留，整体Unit/AIFlow继续 | [同步与收尾](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-flashlight-route-history/integration/index.json) |
| `UNIT-01` / FlashLight OUT_SEL历史与矩阵命令 | 0046真实MMIO route生命周期撤旧资格/三timer/旧low；独立C旧26case/357checks/152失败、新0，12patch/106source冷QEMU build为3f161756…，复用43依赖缓存/3下载不含QEMU objects。gen47四host Torch/Flash八lane共168次同VM执行及CoreS3 Web14执行/13状态阶段通过；7个optional200空frame体PARTIAL。13会话原cleanup12PASS/1UNCONFIRMED，后者独立finalization证已释放不回写原失败；均ZIP-before-stop、保留精确历史末帧。最终gen47的83source/runtime一致、旧322包文件/408source record原字节保留、active/lease0。平台1220+窄24PASS；独立完整矩阵66PASS/1Core2IMU黑marker FAIL、274checks、无重试/拼补；Xtensa62与旧C6五例来源分开。UNIT-HOST-22 old/new负控及实际PaperColor命令修复通过；38仅限定route历史关闭，37/36/OEN/IOMUX/S1/PWM/硬件/AIFlow/SSE继续。后续仅元数据三路径更新、旧guest/program记录逐字节保留，窄17/文档48/五validator PASS；idle gen48同runtime重载及API/83source读回、active/lease0，无新guest | [分层证据与原始指纹](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-flashlight-route-history/README.md) |
| `UNIT-01` / main.mpy块提交与主线同步 | 5be2687a提交后fetch/merge origin/main@f2061759，已同步且无代码变化；未push。最终83份产品SHA与gen46启动receipt一致，active/lease均0，沿用已验runtime无需重载或重复guest；原字节CRLF与归档器失败保留，整体Unit/AIFlow继续 | [同步与收尾](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-public-main-mpy/integration/index.json) |
| `UNIT-01` / 公共main.mpy与动态能力 | API1.46受控bootstrap真实bytecode canary、session/固件/runtime/PID/worker绑定、显式base Preview、早拒绝/锁内复验与RESTORE_ERROR撤权；gen45/7c898 CoreS3 stock与兼容固件普通会话+真实Web共14执行（8MPY），同bytes重跑/仅dep变化、if-main/三模块身份、异常/格式拒绝、PIR真实UART/QOM/PNG、取消回同nonce/owner源码通过。最终三个ZIP86成员与精确历史帧/Flash/PID/lease清理通过；Web六阶段mandatoryPASS，8个optional HTTP200空PNG体PARTIAL，不作纹理传输证明。gen46在最终恢复门禁上另验2会话9执行（5MPY）及58ZIP成员/清理，最终平台1218PASS；异常污染guest测试被安全审查拦截，仅宿主负控，不授guest PASS。OpenAPI3.1 null/公开worker投影按766原JSON与48类型控制修正；原fixture/code-map/Preview/快照失败保留，更多主机/固件与AIFlow/SSE继续 | [分层证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-public-main-mpy/README.md) |
| `UNIT-01` / FlashLight块提交与主线同步 | 50d990ba提交后fetch/merge origin/main@f2061759，Already up to date；4897份原块文件SHA复核，原serial CRLF/空白不归一化。owned idle重载gen43，保留源码/包字节，30 Unit、FlashLight partial/creation-only、API1.45、公共MPY false和包容量1024读回一致；active/lease均0。未新跑guest，route历史缺口UNIT-HOST-38及整体Unit/AIFlow继续 | [同步与重载收据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-flashlight-and-uiflow-base/integration/index.json) |
| `UNIT-01` / FlashLight、显式base与loader诊断 | API1.45严格manifest base、normalized pin与CAS冲突保护；仅非语义顶层created_at允许变化，安全/PSRAM/能力仍完整重验，包容量默认256/显式1–4096且保留历史。gen40候选CoreS3同VM loader诊断11源码阶段/171HTTP/44ZIP成员通过，公共main.mpy仍关。gen42/7c898八个最终Flash/Torch会话60Run、360ZIP成员与精确历史帧/Flash/PID/lease清理通过；15个脉冲程序qualified、17个保持unknown，不是全16码或硬件PASS。CoreS3实际mounted五阶段另通过；optional browser4个空200体单列PARTIAL。新完整矩阵独立67/67、无重试；旧Core2 IMU偶发未自动关闭。平台1162PASS；cold-route、配额、observer304/DOM失败原文保留 | [分层证据与原始指纹](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-flashlight-and-uiflow-base/README.md) |
| `UNIT-01` / checkpoint块提交与主线同步 | 9a107c69提交后fetch/merge origin/main@f2061759，Already up to date；8份r2执行源码SHA不变、gen38 active/lease均0，无需重载或重复guest。兼容候选仍未准入，下一块另做真实loader探针，整体Unit/AIFlow继续 | [同步收据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-binary-checkpoint-admission/integration.json) |
| `UNIT-01` / 二进制checkpoint与兼容构建 | API1.44分开main.mpy不可变存储与执行；gen38/850426下四host统一r2双lane：16源码Run、12拒绝、36fresh PIR/UART/QOM/PNG、8ZIP152成员与精确历史帧/Flash/PID/lease清理通过，MPY始终未执行。r1三PASS/superseded与StopWatch圆屏角落oracle FAIL保留。官方固定CoreS3两宏候选pack_all及image/partition检查通过，但未guest准入、stock/能力声明不变；4Relay/FlashLight协议冲突已反馈，研究不授予功能准入 | [分层证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-binary-checkpoint-admission/README.md) |
| `UNIT-01` / 控制组提交与主线同步 | 9e2dc55b实现及55050f86原始日志提交后fetch/merge origin/main@f2061759，Already up to date；20份本块产品/runner SHA不变。owned idle重载为gen37，29 Unit及五类profile元数据与文件一致，runtime仍850426，active/lease均0；未重跑guest，不授予新执行结论，整体Unit/AIFlow继续 | [同步收据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-preview-controls-and-2relay/integration.json) |
| `UNIT-01` / 托管控制组、U131与相机 | gen36/850426四主机各4Run HUB控制组与7Run 2Relay限定闭环通过；后者精确1512B官方源、GPIO/逐通道计数/两蓝灯、主机输入、取消再跑和精确历史帧SHA。相机四断点与长dt负控/修复、宿主负控通过；取证器RGB565 oracle、无界browser observer、IPC EOF与短按漏采的原失败/不完整轮保留，optional browser bodies缺失单列，不冒充mandatory缺证。新定向7PASS、原完整66/67，Core2单例PASS不拼全通过；硬件/AIFlow调用侧/main.mpy/SSE仍NOT RUN或开放 | [分层证据与原始SHA](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-preview-controls-and-2relay/README.md) |
| `UNIT-01` / Web块提交与主线同步 | f058d8d2提交后重新fetch并merge origin/main@f2061759，Already up to date；最终r4的12份产品/runner源码SHA不变，gen34 active/lease均0。整体Unit/AIFlow仍继续，窄屏构图/main.mpy/其它Unit组合等按Backlog推进 | [同步收据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-preview-web-consumer/integration.json) |
| `UNIT-01` / Preview Web消费者 | API1.43完整包只读读取与共享PreviewClient接通Live sessions；gen34/b8de下最终r4两CoreS3 PIR/Relay各5/6实际execution，同PID/固件/VM nonce，外部完整包/真实MPY→Web保留依赖编辑、可信PIR输入/QOM1→0、Relay输出true、Run蓝绿PNG与Web选定像素、取消恢复/续租/关闭通过。537直接HTTP/1317browser、2ZIP含manifest共129成员hash、历史/末帧/Flash/PID/lease0经独审；r1目录401、r2raw-paste oracle误拒与r3旧按钮文字保留。平台1110、client22、program27、Unit23、frame22、create9及旧回归通过；窄屏3D裁切UNIT-HOST-35、SSE/AIFlow/GC/main.mpy仍OPEN，完整矩阵/硬件NOT RUN | [原始证据与精确边界](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-preview-web-consumer/README.md) |
| `UNIT-01` / Preview块提交与主线同步 | f510a908提交后重新fetch/merge origin/main@f2061759，Already up to date；clean worktree、17份实际运行源码SHA保持，gen33 active/lease均0。下一块优先UNIT-HOST-34托管Web消费者；整体Unit/AIFlow仍继续 | [同步与清理收据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-preview-run-control/integration.json) |
| `UNIT-01` / 同VM Preview/Run | API1.42增加稳定Preview、持久化幂等/预分配身份/latest-wins、独立raw prompt取消、输入drain/帧fence、managed session与保留保护。gen33/b8de CoreS3 PIR/Relay各6Run意图/4execution、同PID/固件/VM nonce、公共完整包/真实MPY依赖、typed UART/rawQOM/PNG、epoch/gen/key拒绝、运行中取消后再跑及ZIP-before-close/自动ZIP/历史/Flash/PID清理通过；B/C均pending superseded；另1234HTTP的PIR样本在真实包writing确认pad131072B后取消、独立53B新prompt、未publish/START，同VM C/MPY/PIR恢复及31成员ZIP/清理通过；不声称单chunk中断。冻结平台1107、runner44、五validators及独立契约/并发/retention审查通过；8边界旧失败、两个momentary旧算法负控和语义损坏漏根复现保留。SSE/GC/main.mpy/AIFlow及Web新消费者仍OPEN，完整矩阵/硬件NOT RUN | [原始证据与范围](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-27-preview-run-control/README.md)、[API](device-service-api.md#stable-preview-and-asynchronous-runs) |
| `UNIT-01` / checkpoint块提交与主线同步 | 实现提交19f2bdeb后重新fetch/merge origin/main@f2061759，Already up to date；clean worktree、8份验证源码SHA保持。跨日索引日期不一致的原文档失败保留，修正后独立48项文档检查通过。整体Unit/AIFlow工作继续，不将本块或视觉新增数量当全部协议完成 | [同步收据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-visual-refresh-and-checkpoints/integration.json)、[本块范围](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-visual-refresh-and-checkpoints/README.md) |

## 2026-10-26

| 工作流 | 结果 | 证据 |
| --- | --- | --- |
| `UNIT-01` / 3681外壳、公共checkpoint与同VM复测 | 固定3681a648外壳14主机/113视觉Unit/287PNG；独立完整r2核278层五类printed-artwork、196LED/44joint、59context全关闭与零资源/回声错误，83配置NOT RUN、Fader slider bridge不支持，28内部协议准入不变。旧基线和AudioPlayer固定色fixture失败均保留精确源码。gen32/b8de下两CoreS3同色灯8execution/14灯56阶段材质与独立raw QOM PASS，Scroll另1execution的API/串口/PNG/材质PASS，但独审因无逐leaf raw QOM保留PARTIAL；HUB遮挡/Encoder光学未验收。公共完整checkpoint保存/查询和同步revision引用新增15宿主HTTP测试；PIR/Relay新实际session各12execution含预期失败，合法4次只引用revision、每例8引用拒绝后B持续，983HTTP完整状态/headers/body核SHA、两ZIP共168成员。先ZIP再purge0，历史/末帧保留、PIDgone与Flash释放。串口seek有界窗口原失败/新通过；平台972、runner19与7前端fixture通过，OpenAPI240refs/59schema通过，独审所报500/503文档遗漏已修。未改QEMU/C，完整矩阵NOT RUN；Preview/Run/latest-wins/独立取消/SSE/AIFlow/GC/main.mpy及UNIT-HOST-29/33/21保持OPEN；仅虚拟设备 | [本块原始证据、失败与范围](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-visual-refresh-and-checkpoints/README.md)、[API](device-service-api.md)、[Agent指南](unit-agent-api.md) |
| `UNIT-01` / 默认同色灯与程序能力 | gen31/b8de下最终r3两CoreS3可见session，HUB+Encoder/8Encoder原I2C与直连RGB原RMT各同VM连续4程序，共8 execution/14灯/56阶段材质检查；uniform A/C、非对称B unknown撤色、全灭D、26次browser-only503负控与同程序恢复，原电气数组/独立raw QOM/fresh UART/真实帧分别绑定。两次main.mpy入口409未增execution，零Unit输入回声。2ZIP共46成员/12新鲜串口窗逐字节/SHA核验，先ZIP再stop/purge0；两owned PID退出、Flash释放/末帧历史保留。r3全canvas/直接renderer与RGB可见三灯已看图；HUB投影遮挡与Encoder两灯closeup可读性仍未验收，不称14灯同屏可辨。通用QOM截断不当raw证据；r1帧接口错误/r2截图裁切及独审均保留。平台952项、g版7个Node回归程序与5个生成检查通过；早期snapshot/导航失败保留。API1.40发布program_features；另固定UIFlow/MicroPython源码与gen30 CoreS3三次同VM实验确认普通.py/.mpy导入不运行if-main，独立main.mpy为UNIT-HOST-33 OPEN。不关闭UNIT-HOST-29、Preview/SSE/AIFlow/清场/硬件，完整矩阵本轮NOT RUN | [最终/早期批次、源码与边界](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-uniform-led-and-program-capabilities/README.md)、[main.mpy来源](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-uniform-led-and-program-capabilities/main-mpy/README.md)、[Agent API](unit-agent-api.md) |
| `UNIT-01` / Scroll限定控制器 | 固定内部FW ae60717a、原UIFlow ScrollUnit，独立CONTROL_SCROLL经真实主机I2C；gen28新b8de冷构建，四主机各22次有限程序/共88次，同PID/固件/VM、count低16/API偏移、TX跨程序续读/增量选择即清零、按键/RGB/改址、越界/overflow/混合请求拒绝及末帧/ZIP/history/Flash释放核验。CoreS3真实Web另验可信canvas按放、计数表单→guest、唯一RGB灯material/glow及实际PNG采样像素到mounted Display、零回声。旧Encoder/8Encoder/Joystick四主机回归通过；新完整矩阵66/67、270/274，Core2 IMU串口正确但marker黑，保留UNIT-HOST-21 OPEN，不用单例拼接。RGB只证quiescent/latest-value，队列/回绕/轴角/bootloader/持久化/地址0未完成；早期LittleFS ABI失败、source256配额429和旧探针均保留。源码容量新增显式1..4096配置，默认256；原记录逐一保留，不关闭自动回收/Preview/SSE/AIFlow或真机 | [范围、原始报告、ZIP与构建收据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-scroll-controller/README.md)、[Agent使用与边界](unit-agent-api.md#scroll-的限定运行时) |
| `UNIT-01` / 同guest文件包与detent | gen24冻结源码下四主机×PIR/Relay八个8787可见session，各12次execution共96预期结果，含故意SyntaxError及4种包失败；另8个stale409不产生execution。相同main.py配A/B/C不同官方编译helper.mpy、普通/namespace模块、JSON/PNG；同PID/固件/VM、原驱动fresh UART/独立QOM/应用图像、复用完整目录/文件重验、异常恢复及8ZIP原始bytes均核验。八owned PID退出、purge0历史/末帧保留、Flash释放/active0；实际QEMU d1ba，未改controller。早期路径API及StopWatch裁切失败保留，最终独立8例不拼接；PNG bytes同guest成功，路径兼容UNIT-HOST-30 OPEN。detent position丢失已修，7项可信vendor fixture/全模型与Panel通过，但synthetic极性无guest电气binding，UNIT-HOST-29仍OPEN。native清场/二进制入口/开机保存/Preview/SSE/AIFlow/SLA/硬件不继承 | [批次、负控、固定源码与检查](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-live-package-and-detent/README.md)、[Agent接口](unit-agent-api.md) |
| `UNIT-01` / CoreS3 多 Unit 真实网页边界 | 两组HUB装配另以实际DOM字段输入、REST提交程序验证，共10次预期程序结果、24个逐leaf向量、92次实际POST、168次GET及58份DOM/model快照；原驱动、guest串口、QOM与DOM读回通过。Encoder两灯与8Encoder九灯的QOM/DOM颜色正确，但mounted 3D灯仍默认熄灭、旋转为零，因此功能PASS、整体动画PARTIAL，UNIT-HOST-29保持OPEN。官方链图/内部固件/模型目标未闭合电气链索引到物理光孔映射，30pulses与示例58计数也不足以确定角度；不猜绑定、不把counter写/reset解释为轴运动。两自有会话取ZIP后停止并释放Flash；只覆盖本拓扑，不授予其它主机Web、AIFlow或硬件结论 | [边界负控](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-live-unit-preview/unit-web/web-boundary-audit.json)、[固定来源审计](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-live-unit-preview/encoder-binding-research/README.md) |
| `UNIT-01` / 四主机同 guest HUB 传感器与控制 | 最终服务PID45439下CoreS3/AtomS3R/StickS3/StopWatch各HUB+ENV III/NCIR/TVOC及HUB+Encoder/8Encoder/Joystick v1.1，共8个可见session、40次程序提交的预期结果、96次逐leaf fixture全部通过；包含故意SyntaxError与恢复，不称40个程序均正常完成。每例同PID/固件/VM nonce、原驱动、精确I2C scan、fresh串口与独立QOM、A/B应用帧；Encoder灯与8Encoder九灯由guest写入，第九灯明确走原register helper。实际QEMU d1ba0063…；runner、加载服务源码收据前后相同，八ZIP成员索引/大小/SHA核验，全部导出JSON无内部mono。八自有guest PID均退出，stopped历史/最后帧保留、Flash释放；并行非本批session不算清理失败，也不冒称全服务idle。原r1保留，最新final独立成批。限这六leaf和拓扑的API/guest/controller路径，不授予六leaf真实Web、其它组合、原IR/Buzzer、物理精度或硬件结论 | [最终批次与来源](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-live-unit-preview/README.md)、[Agent API](unit-agent-api.md) |
| `UNIT-01` / QEMU按需共享预览 | 显式 `max_age_ms=1..1000`共享同generation的按需帧样本，ETag/304与采集时程序身份冻结；默认GET即使带条件头仍fresh，evidence/wait/stop保留直采。最终真实CoreS3通过八观察者共享样本、同像素新execution的304与新context、不同应用像素、program/reset失效和停止历史；wait及ZIP不导出内部mono。前端每visual独立有界请求、owner/慢body/decode/销毁隔离等13组browser fixture通过，资源version更新后重跑通过且当前源码SHA一致；该fixture不执行guest。独立真实Web的CoreS3 PIR/Relay两例通过125ms显式共享请求、实际B execution/采集时间、PNG→模型屏幕像素、双向Unit、DOM错误/串口与SyntaxError恢复；本轮观察200=32、304=90，非吞吐或SLA。预览序号仅计cache发布，不代表guest重绘、原子Unit快照、固定FPS或SLA；无后台producer，Tab5/network显式共享请求拒绝，旧fresh路径保留。Preview/Run资源、SSE、AIFlow接入、多文件/保存、其它leaf真实Web和硬件均继续开放 | [实际条件请求、Web与fixture范围](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-live-unit-preview/README.md)、[API评估计划](plans/2026-10-26-aiflow-live-preview-api.md) |
| `UNIT-01` / Web 实时程序与四主机 | `program_mode=uiflow-live` 的 CoreS3/AtomS3R/StickS3/StopWatch × PIR/Relay 八个实际可见会话、40次程序提交的预期结果全部通过；每例同 PID/固件、VM nonce、单次bootstrap、原驱动/QOM、不同应用帧、无限循环替换、故意SyntaxError与恢复及ZIP内revision/source均核验。实际QEMU为d1ba0063…，四主机各自固件SHA在原报告，不能混成同一镜像。独立真实CoreS3 Web两例通过创建/编辑/替换、PIR网页输入到guest、Relay guest输出到网页、实际frame→模型display白/绿角像素、错误可见与恢复、先ZIP后stop和保留历史；page/resource errors均空。`browser-r2` 初始picker跨主机竞态曾错选custom、返回409，修复后完整13项browser fixture与最终实际浏览器两例通过，记UNIT-HOST-27 FIXED。40次中包含预期语法失败，不称40个程序均正常完成；其它Unit、多文件/.mpy/Run Always、AIFlow/Preview/SSE、native/IRQ/thread完整清理、SLA与硬件均不继承 | [实际Web、四主机、负控与fixture](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-live-program-web-and-hosts/README.md)、[Agent API](unit-agent-api.md) |
| `UNIT-01` / 公开外壳更新48667b7 | 固定公开Git对象`48667b728736fbfd4365a06575473ce538d3c972`，14主机/29视觉Unit；65许可PNG精确路径/来源SHA256/notice hash、210 JS及资源闭包，Three同锁包SHA512认证的DecalGeometry全部核验。Chrome156.0.8078.48下65图image.decode、51层主机实际raster材质ready、14主机frame/input和29Unit挂载/反馈无回声/释放通过，无页面错误或404。Scroll/Roller485仅视觉，内部协议库仍27种；固定快照check与9项导入故障控制通过。本块没有QEMU/固件/硬件执行，不升级原功能证据或逐设备机械保真 | [导入清单与浏览器证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-visual-refresh-48667b7/README.md) |
| `UNIT-01` / UIFlow 同 guest 实时运行 | AtomS3R 同一初始化固件 `f9880647…`、实际 QEMU `d1ba0063…`、同 PID/VM 连续五次 `/program`，原生 UART FIFO/raw-paste。有限程序、PIR 原驱动 motion 1/0/1 新鲜串口、无限循环替换、不同应用帧、故意 SyntaxError 与恢复均通过；VM 内存nonce、单ROM/bootstrap保持，独立 execution/revision/source 及停止前ZIP的25成员大小/SHA均核验，停止后历史保留/Flash释放。单机暖VM提交确认0.190–0.328秒（5样本，非首帧/P95/SLA）；其它主机、Run Always/多文件/.mpy/AIFlow集成与硬件不继承 | [同 guest 证据与重放](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-uiflow-live-program/README.md)、[Agent API](unit-agent-api.md) |
| `UNIT-01` / AIFlow预览细则与客户端响应隔离 | session/input epoch、旧输入队列及跨session装配所有权已修复；同一新测试对旧产品稳定复现GET晚到覆盖POST，新产品完整browser34 checks、annotation17、audio113 assertions/15 checks、bridge31 POST/12 trusted events通过。均为离线/browser fixture，无新guest或硬件执行；本地epoch不建立server快照全序。独立复核AIFlow947d及脏树十文件稳定SHA：新增data snapshot/SSE不等于代码checkpoint；runner结束后file_ready及当前workspace下载仍需新契约。Preview/Revision/Run、输入admission/幂等/重启/GC/帧身份已细化为方案，未实现 | [客户端证据与只读收据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-preview-client-fencing/README.md)、[预览首版方案](plans/2026-10-26-aiflow-live-preview-api.md) |
| `UNIT-01` / 启动取消与预览基础 | 宿主生命周期事务/单调取消/pending自动收尾、停止意图版本、Network子进程原子收据与可取消等待、重附着identity保留、Tab5 reset失败清理、lease失败重试及draining/janitor所有权已实现。真实8787/gen13下十九文件AtomS3R+PIR冷准备先ZIP再一次stop，约1.007秒pending确认且容量/lease仍占用，准备退出自动terminal、零booting/running/Flash；同镜像新guest再验证PIR true/false新鲜UART+QOM、原生帧、停止前ZIP与历史/Flash/PID/idle。固件240d70e6…、source2786bbcc…、实际QEMU d1ba。宿主回归与其它后端现场执行分列，不关闭Preview/Revision/Run/同guest重部署、首帧SLA或硬件 | [取消修复与实际会话](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-session-cancellation-f309/README.md)、[契约](device-service-api.md) |
| `UNIT-01` / AIFlow实时预览架构评估 | emulator0a6a与AIFlow最终b499源码只读核对；24原ZIP timeline创建→READY14.428–21.341秒、中位16.984秒，创建→booting为12.073–18.821秒；非首帧/AIFlow全链路/SLA。实际DeviceSession方法+Event屏障确认stop返回后provision仍mock launch、running和重建Flash，零API/QEMU/guest。AIFlow已有SSE但file_ready在任务结束发，缺不可变checkpoint/virtual目标；拟定Preview/Revision/Run、fence与缓存分发，未实现/部署 | [只读审查与时序](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-aiflow-preview-api-audit/README.md)、[实施门禁](plans/2026-10-26-aiflow-live-preview-api.md) |
| `UNIT-01` 三主机八种 Unit 源码控制 | AtomS3R/StickS3/StopWatch各PIR、DualButton、LIMIT、Key、RGB、Fan、RS485、HUB（ENV/NCIR/TVOC）共24可见源码session全PASS，均原驱动；Fan3为cba上下文，其余21在PWM块提交0a6a并fetch/merge origin/main@f206175（Already up to date）后fresh准备，481依赖字节完全相同，实际d1ba/gen12。每例19caller保留、完整原host/IO oracle、BMI内部总线、字体/canvas、真实DOM/HTTP与controller数据面、新鲜串口上下界/source-pin/PID/ZIP-before-stop/history/Flash/idle核对。RGB短帧及RS485超FIFO负控保留，Fan/RGB零正向input POST。两间接依赖源码仅精确SHA/Git blob omission，原实测数据不清洗；可读性仅捕获帧，三主机HUB数字token连续性PARTIAL。其它组合、ADC/Thermal、IR/Buzzer、hotplug/硬件不转授 | [24组合证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-source-host-io-d1ba/README.md)、[60份场景请求](unit-agent-api.md#三主机新增八种-unit) |
| `UNIT-01` PWM 初始化路由与共享回归 | `0038` 独立冷构建d1ba，八patch正反重放、18组实际C片段通过。同固件81187ab0…/caller CAS9466b760…/相同请求，无后续setter；gen11旧29d8八窗0Hz/0%为FAIL_REPRODUCED，gen12新d1ba八窗2000Hz/0%为PASS，guest getter均2000/0；实际HTTP/DOM/source-pin/PID/worker/ZIP-before-stop/history/Flash/idle有独审。每批约4秒guest窗口，不是60秒soak或首瞬间连续。新完整原矩阵单次67/67、274/274首次通过，summary SHA0d518bee…，Core2实际marker绿；388输入、204最终Python源码和134 PNG/PPM核验通过。完整ROM/C6仅mid/end、PaperColor RGB launch为静态重构、六IR例mutable Flash hash变化均保留；旧66/67不改写，完整PWM周期/原Buzzer/偶发根因/硬件仍OPEN。平台652/652、零skip及四generated checks PASS | [A/B与冷构建/完整矩阵](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-pwm-route-d1ba/README.md)、[问题范围](unit-integration-host-issues.md) |
| `UNIT-01` 同步主线后三主机源码 API | 当前工作块提交 `0fe6a013b7ca040583339ef7827d4daf8e3810dc` 后重新fetch并merge `origin/main@f2061759897955e6017d4aa2a41bd5ba962c35b6`，结果Already up to date、工作树干净；以该同步后HEAD全新准备九组合。AtomS3R/StickS3/StopWatch各Button/Relay/ENV III的九个独立gen11/29d8源码API session全部PASS，批次终态2026-10-26T04:53:58.569276Z，最终离线check通过。原host_probe四文件逐字保留、只生成主机配置，原BMI前后/loop、ENV精确scan与两fresh向量、Button四边沿、Relay双输出及原ZIP断言完整；三实际base、caller source pin、真实Web共30 POST、直接PID、停止前ZIP、purge0历史/最后帧、Flash释放和owned PID退出/active0均绑定。原生帧尺寸与非空核对；不扩大到各主机其它24种Unit、所有UI状态可读性、原子快照、完整矩阵或硬件 | [九组合与精确来源](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-source-hosts-29d8/README.md)、[源码请求与接线](unit-agent-api.md#三主机buttonrelayenv-iii)、[同步收据](https://github.com/m5agent/m5stack-esp-emulator/tree/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-source-hosts-29d8/sync) |
| `UNIT-01` 外部 Agent 源码 API 扩展 | gen11/29d8 CoreS3 二十五个独立 source HTTP→compose→source-pin session：七传感器、九 IO、四控制与两种显式 custom 共22功能PASS，Thermal missing-fixture另1负控PASS；原IR为REVIEW_REQUIRED/protocol PASS、独审OBSERVED_PROTOCOL_PASS_RISK_OPEN，历史GC风险OPEN；原Buzzer自然timer-zero FAIL，旧harness误要求输入POST的browser_error单列，手动OFF不补PASS。结合首轮选定27种源码场景为25原驱动+IR/Buzzer两custom，非单次原版27全绿。四控制只做可逆display-only调整；Fan动画限100% duty观测段，Heart只证raw IR/red/FIFO，Thermal功能使用显式raw fixture。实际同source/guest/controller/Web、直接PID、停止前ZIP与清理均绑定；其余三主机仅离线compose，完整矩阵仍66/67、270/274，hardware NOT RUN | [扩展范围与冻结输入](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-source-api-expanded-29d8/README.md)、[27种源码请求](unit-agent-api.md#已验证的-27-种源码场景)、[原驱动风险批](https://github.com/m5agent/m5stack-esp-emulator/tree/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-source-api-expanded-29d8/batches/original-risk2-r1)、[Thermal负控](https://github.com/m5agent/m5stack-esp-emulator/tree/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-source-api-expanded-29d8/batches/thermal-negative-r1) |
| `UNIT-01` 原驱动上游源码查证 | 2026-10-26首末远端查询均固定m5stack/uiflow-micropython master@3a86d8f611b3639cca755a933e01a5a829771ef1；五个固定commit源码HTTP200。Buzzer/IR wrapper与vendored逐字相同，Haptic/SoftTimer/IR native与补丁依据同字节；callback参数与IR保活模式仍在，两custom patch零fuzz dry-run通过。此为只读源码调查，不推断所有port或最新发行固件失败，不替代运行验证 | [固定源码报告与hash](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-source-api-expanded-29d8/research/upstream/report.json) |
| `UNIT-01` 外部 Agent 源码 API 首批 | 合入主线 `f206175`（21提交、merge `c53950a`）后，gen11/29d8 的 CoreS3 Button/Relay/ENV III/RGB/Encoder 五例源码 HTTP→固件→sourcepin session→guest/QOM/Web→ZIP/清理全部 PASS；RGB 完整/短帧/完整原负控保留。指南逐字 Button 与 HUB+ENV III+NCIR 两个独立 session 也 PASS，自动 boot 与两个 leaf 的 fresh 串口/独立 I2C 计数/互不改输入核对；加独立 Button 预检共八会话、七种 Unit。PID 退出、Flash false、历史与 ZIP 来源绑定；限 CoreS3，本批非硬件/全矩阵门禁 | [调用指南](unit-agent-api.md)、[原始来源与范围](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-source-api-29d8/README.md) |
| `UNIT-01` S3 getter 与浏览器试听 | 七层源码冷构建 `29d8f6ec…`、106源及完整正反重放通过。相同 `3ce76c80…` guest 在 gen9/a8fe 与 gen10/29d8 各60 sample/480raw；修复后六档 getter/MMIO一致，严格QOM窗口76/75分别核对。独立显式zero setter+20s准备窗固件 `43e0be7b…` 的实际Chrome六档试听、默认静音/用户启用/停止context关闭通过；无额外产品POST。旧四次接入/时序失败均保留；原Buzzer.once与初始化QOM仍OPEN。新完整矩阵66/67、270/274，Core2 IMU单例复测PASS，不拼成全量通过；hardware NOT RUN | [本轮范围与清单](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-ledc-audio-29d8/README.md)、[完整回归与复测](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-ledc-audio-29d8/regression/aggregate.json)、[主机问题](unit-integration-host-issues.md) |
| `UNIT-01` 三主机传感器收敛检查 | 18 条精确 host_validation 合入后，平台 558 项与 Unit 离线 172 项通过；Node 读数语义/读数桥/恢复 17+39+23 项及 Web 输入桥契约通过，coverage/catalog/profile/snapshot 四检查通过。三主机实时 inventory 已读回这 18 条 SENSOR 结果，整体仍 implemented；主目录 main 干净。QEMU 未修改，本批完整矩阵 NOT RUN。外部 agent-work-logs 按用户明确指示跳过，不作为文档交付阻塞 | 本地检查 `.work/unit-host-sensors-final-checks-20261026-r1/`；[仓内证据与清单](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-host-sensors-gen9-a8fe/README.md)；完整 UNIT-01 仍进行中 |
| `UNIT-01` 三主机六传感器实际执行 | AtomS3R/StickS3/StopWatch × Color/ToF/NCIR/Heart/TVOC/Ultrasonic-I2C 的完整 18 组合通过 gen9/a8fe 可见会话，无重试。独审核对 36 个 fresh 串口向量、84 次真实产品 POST、93 条 READY 前负控、294 项原 controller 断言及 18 个直接 PID；源/工具链/VFS/adapter、内部 BMI、ZIP 与实际停止历史绑定。18 张历史原生帧及两张不同的 Heart controller 帧逐张看图，可读性只覆盖这 20 图；Heart 零值暂态仍 OPEN，三路帧分别取证，不称原子一致。18 owned PID 已退出、active0、Flash 默认释放；hardware NOT RUN，原准备记录和初版错误帧等式的独审 FAIL 均保留 | [范围、清单与实际归档](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-host-sensors-gen9-a8fe/README.md)、[精确主机元数据](../platform/units/runtime-profiles.json)、[主机问题](unit-integration-host-issues.md) |
| `UNIT-01` 本轮收敛验证 | 平台544项、Unit离线161项、文档契约39项和Node读数/桥/恢复17+39+23项通过；coverage/catalog/profile/snapshot四检查及diff检查通过。两次导航/源码快照格式失败保留，修复后全平台重跑通过。本轮6个owned runtime已退出、活动会话0；QEMU未改，完整矩阵本轮NOT RUN。整体目标仍进行中 | 本地收敛记录 `.work/unit-expanded-final-checks-20261026-r1/convergence.json`；两份新证据归档在仓内，预期外部工作日志仓库不存在，未声称外部归档 |
| `UNIT-01` 扩展同 guest 读数 | 显式跨批选择9款原批成功记录和Light/Thermal新双例批次，共11款通过；225外层检查、27新鲜phase GET/body、25串口offset及11ZIP核验。Light真实5POST且首前GET证明False；Thermal双rawfixture经guest768像素/9样本计算，rail仍仅控制字/ready。原Light失败保留；111PNG完整解码，20张额外大fullPage图不套用原Checker的用途上限，也不称构图验收 | [白名单归档与独审边界](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-readout-expanded-a8fe/README.md) |
| `UNIT-01` Buzzer once | natural与独立trace诊断分别绑定固件SHA；trace直接捕获frozen scheduler调用Haptic的参数TypeError及线程退出。原版d06e243c…在收紧的自然零窗口下FAIL；显式custom wrapper 1be66530…六阶段PASS，默认原镜像字节不变，原vendor/frozen/QEMU不改。PWM getter恒0与QOM非零的差异仍OPEN，SDK dirty来源未完整绑定 | [原版负控、custom与诊断分层](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-buzzer-once-a8fe/README.md)、[显式补丁](../patches/uiflow2-unit-buzzer/README.md) |
| `UNIT-01` 可复用传感器入口 | 三主机×六传感器18份正式准备镜像与离线候选逐字节相同，原9驱动与初始化/负控/采样链保留。完整VFS、源/工具链与配置恢复前后显式绑定；默认预检/未准入execute观测0 API。18组合仍BLOCKED，guest/Web/BMI/字宽/可读性均NOT RUN；新增测试造成旧源清单漂移时按预期拒绝，重新准备后独审通过 | [入口与限制](../tests/units/README.md)、[离线故障控制](../tests/units/test_host_sensor_preparation.py)；本地receipt `.work/unit-host-sensors-independent-review-20261026/receipt-r2.json` |
| `UNIT-01` 可复用控制类入口 | prepare `c19cf0c9…` / runner `53db1e39…`：三主机五款共 15 个离线镜像与已验证版本逐字节一致，默认预检观测到零 HTTP/socket/子进程；平台 544 项与 Unit 工具 84 项通过。StopWatch/8Encoder 代表例经新入口通过，保留原始停止历史和 health body；原始会话包仅本地保留，本项不授予新增可外发运行结论或主机准入 | [准备/执行说明](../tests/units/README.md)、[漂移与文件反例](../tests/units/test_host_control_preparation.py)；本地记录 `.work/unit-host-control-entry-validation-20261026-r1/`，外部工作日志未归档 |
| `UNIT-01` 固定视觉源 | 公开 commit `48ab992f5ff63c1a91296051e1afcb5959877903` 的 14 主机/27 Unit 接入，浏览器像素、输入意图、装配、异步竞争与释放检查通过；只证明浏览器集成 | [浏览器报告](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-visual-model-integration/README.md) |
| `UNIT-01` 首批 guest | CoreS3 Button、Relay、ENV III 通过同 guest 的输入 GPIO、输出电平和官方传感器补偿路径，非空画面、停止前 ZIP、冻结 Unit contract 和 `purge=0` 历史均保留；完整矩阵、其他主机和硬件 `NOT RUN` | [首批证据](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-runtime/README.md)、[hash 汇总](../tests/units/evidence-2026-10-26-service-first3.json) |
| `UNIT-01` 构建基础 | 固定公开 QEMU commit `40edccac415693c5130f91c01d84176ae6008566`，5 层补丁的正反向应用与 106 源文件比对通过；独立冷构建成功。冷构建不替代固件功能验证，执行 hash 与构建目录分别记录 | [bootstrap 与边界](../patches/qemu-unit-runtime/README.md) |
| `UNIT-01` 冻结运行时复跑 | Xtensa SHA `1880891da692de06612aa0a10b2026c0209875f4641e837df29dc818bb3ac81d` 上首批 `3/3`、控制类 `5/5`、传感器 `7/7` / `114` 断言、I/O `11/12` 正向通过；IR 保持分层 PARTIAL。每例保留串口、帧、停止前 ZIP 与历史；直接 PID 采样与固定 worker generation 的间接运行时关联分别声明，不虚构逐 PID 证明 | [first3](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-first3-final/summary.json)、[controls](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-controls-final/summary.json)、[sensors](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-sensors-final/aggregate.json)、[I/O 与保留尝试](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-io-final/README.md)、[exact source replay](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/unit-runtime-source-replay-20261026.json) |
| `UNIT-01` 服务冻结元数据 | 修复 `flashing` 或尚无运行快照即终止时 `/units` 缺少 session 冻结定义与 hash；回归覆盖三种状态，运行读数继续 unavailable。只在确认无活动会话后重启同 binary，generation 6 与新源码 hash 独立记录 | `platform/tests/test_unit_service_state.py`、[generation 6 receipt](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/unit-service-generation6-20261026.json) |
| `UNIT-01` 共享控制器完整回归 | 初轮 `53 PASS / 14 FAIL` 保留；13 项由刷新 reference 的 LittleFS VFS 偏移变化引起，改为解析实际分区表后定向 `13/13 PASS`。另一项 Core2 SoftI2C handoff 回归由独立 `0036` 单行修复；六层 patch 的 fresh replay、106 源文件和正反向检查通过。新冻结 Xtensa `a8fe15db…` / RISC-V `ff6c2ef7…` 的独立全量单次执行 `67/67 cases`、`274/274 checks PASS`，全部首次通过、binary start/end 一致；不是前两轮拼接，不关闭 Core2 legacy WDT 或真机验证 | [三轮 aggregate](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-shared-regression/aggregate.json)、[全量 run](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-shared-regression/full-core2-compat/run-summary.json)、[源码重放](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/unit-runtime-source-replay-core2-compat-20261026.json)、[Core2 A/B](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-core2-soft-i2c-handoff/README.md) |
| `UNIT-01` CoreS3 严格显式选择 | 冻结 Xtensa `a8fe15db…` 上，gen7 固定 16 个成功记录与 gen8 固定 11 个补测记录组成明确的 27 项选择；strict-direct CLI exit 0，guest/controller、live-browser、bridge 三层各 27 PASS。核对 266 条 guest 断言、189 条 Web 断言、617 个浏览器快照与全部 ZIP/hash/PNG；原轮非一次全绿运行。IR 仅选择明确 custom callback-root guest，不升级原发布驱动结论 | [selection/summary 与边界](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-final-selection-a8fe/README.md)、[原轮](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-web-cohort-a8fe/README.md)、[gen8 补证](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-web-supplement-gen8-a8fe/README.md) |
| `UNIT-01` 启动与浏览器同步修复 | 确定性 A/B 复现启动线程与早期 frame/units 请求争抢 QMP 连接；同锁复用和失败 socket 关闭后 5/5 回归通过（ResourceWarning 作 error）。真实 11 项补测全过，另用仅增加未导入元数据模块的新 Button 固件执行自然冷写入；同会话初始 flashing 截图、自然 running、4 次真实手势/POST、GPIO/ZIP/历史全部通过，无刷新。初始 disabled 来自截图目视，未伪造数字 DOM receipt | [QMP A/B](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-qmp-startup-connection/README.md)、[readiness/Linux 进程证明](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-web-readiness-regression/README.md)、[独立冷写入](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-web-flashing-gen8-a8fe/README.md)、[gen8 receipt](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/unit-service-generation8-20261026.json) |
| `UNIT-01` 跨主机九组合 | AtomS3R、StickS3、StopWatch 各自的 Button/Relay/ENV III 在 gen9 的九个独立可见 session 中严格功能 `9/9 PASS`，无失败或重试；每例同 session/firmware/direct PID、guest 控制器、真实 Web、ZIP 和历史绑定。九张 native frame 完整；三张 ENV 浏览器截图的卡片标题上缘被 sticky header 遮挡，framing 单列 `PARTIAL`，不升级成完整视觉验收。仅这九组合通过，其余每 host 的 24 Unit 未运行 | [归档与范围](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-host-web-gen9-a8fe/README.md)、[视觉边界](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-host-web-gen9-a8fe/visual-review.json) |
| `UNIT-01` 前端故障恢复 | 异步 shell 以独立 mount 隔离 DOM，晚到拒绝与已提交图像异常清理；本客户端 momentary 松开意图在失败后以一次有界补偿恢复。23/23 确定性故障回归通过；单个 gen9/a8fe CoreS3 Button 实际 session 验证晚到模型后保留同 SHA 的 2D 帧、恢复挂载、丢失一次 release 后 controller 仍按住、一次补偿使 guest GPIO 释放，普通手势仍两 POST、无轮询 echo。23项命名源执行前后相同，PID/firmware/worker、全部ZIP成员/CRC/hash绑定；停止前取证、purge0保留历史并释放Flash，active0。物理硬件NOT RUN，同键多客户端仲裁仍开放 | [离线回归及源码阶段](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-frontend-recovery-regression/README.md)、[真实故障专项](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-web-recovery-a8fe/README.md) |
| `UNIT-01` 静态读数语义与浏览器 | 12款标量展示改为画布外rail，严格校验冻结定义、running/live/guest-QOM/available与范围；模拟输入、固件输出、Thermal模型/寄存器状态分别标注。17项语义、23项P2恢复、5种源码负控通过；四个当前源browser suite通过，46 PNG完整解码。只证明离线/fixture与placement，nested原housing互叠仍OPEN | [语义审核](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-readout-semantic-review/README.md)、[浏览器回归](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-readout-browser-regression/README.md) |
| `UNIT-01` 同guest实时读数 | gen9/a8fe CoreS3两个实际session：ENV III六次产品POST、两fresh向量，Relay零输入POST、guest输出false/true。实际HTTP/QOM/Panel/readout对齐，文字命中不增mutation，停止后实时字段清空；ENV16/Relay17外层检查及各6项controller检查全过。独立330项审查验证26冻结源、28工件、20 ZIP成员与16磁盘PNG；两session stopped/Flash释放/active0。整页framing PARTIAL，各通道异步抓取不证明原子LCD/DOM一致性；不升级其他10款或其他主机 | [实际读数归档](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-readout-live-a8fe/README.md)、[独立审查](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-readout-live-a8fe/independent-review.json) |
| `UNIT-01` 读数收敛检查 | 读数推广阶段的完整平台544项、文档契约39项、读数17项与前端恢复23项通过；runtime/peripheral/profile/snapshot四项检查及diff检查通过。此记录早于后续HUB布局和证据契约改动，未改冻结QEMU；本批不重复共享控制器67项矩阵，也不授予新设备/固件或硬件结论 | [检查命令、原始日志来源与结果](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-readout-live-a8fe/verification/summary.json) |
| `UNIT-01` HUB限定布局与长卡片取图 | CoreS3单层直连HUB、ENV/ToF/Color四档展开，原生Button手势/focus、可选布局异常隔离和嵌套生命周期13组PASS；6144条实际线缆表面采样段0壳体命中，错误走线负控58命中后恢复0。两源精确promote后model/panel/bridge/mount/实际产品HUB五项PASS，36命名源与202 vendor资产无漂移；新增运行依赖纳入后续freeze，原归档不改。长卡片标题真实命中、完整1483px PNG/400px viewport与旧bridge隔离负控通过。仅浏览器/fixture；其他排列/主机、手机触控舒适度与物理等价未关闭 | [候选历史、合入回归与范围](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-hub-layout/README.md) |
| `UNIT-01` AtomS3R 控制类原批 | gen9/a8fe 五个独立可见session功能5/5 PASS；CardKB 413次真实POST、四键表/修饰锁，RFID2多UID/认证/读写/错误路径通过。380项执行源、直接PID/worker、Web/ZIP/帧与实际停止历史绑定，Flash默认释放。20张磁盘PNG与五ZIP完成复核；原生多行文本覆盖，可读性PARTIAL。原始准备字段不回填，由显式功能证据契约和五份normalization receipt区分；新显示固件与其余主机未继承 | [原批与范围](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-atom-controls-r1-a8fe/README.md)、[严格选择](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-atom-controls-r1-a8fe/selection.json) |
| `UNIT-01` 控制类显示修正三主机 | AtomS3R/StickS3/StopWatch × Joystick/Encoder/8Encoder/CardKB/RFID2 三个独立gen9批次、十五个可见session功能15/15 PASS，无重试；三批421-entry源图及原文件SHA相同，字体实际高10/15/30与布局标记逐例核对。原CONTROL、真实产品输入、直接PID/a8fe、ZIP/帧和实际stopped/Flash false历史绑定；60张运行PNG解码、15张实际最终原生帧与before-evidence卡片图逐张复审，原生可读性只覆盖这些最终帧。严格控制类证据契约12项在实际加入15条host_validation后通过；完整平台544项与runtime/peripheral/profile/snapshot四项检查通过。旧双观察者和旧Atom r1可读性PARTIAL记录不改，QEMU未变，本批未重复67项共享矩阵。1692项公共清单重算、75PNG/15ZIP150成员受控格式核验及私有完整pipeline/故障留存复审通过；工具不授任意恶意输入安全结论，外部work-log仍NOT ARCHIVED | [三批范围与来源](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-control-display-gen9-a8fe/README.md)、[清单](https://github.com/m5agent/m5stack-esp-emulator/blob/a37342f61c05964c060719a6e35c2d568c828e84/docs/evidence/2026-10-26-unit-control-display-gen9-a8fe/SHA256SUMS)、[精确主机元数据](../platform/units/runtime-profiles.json) |
| Core2 LVGL double-buffer flush wait and SPI transaction-done diagnostic | BIN-bound analysis of `UIFlow_Core2 v1.15.4` identified `0x40100010` as LVGL `lv_refr_vdb_flush`. At the WDT-off late state, `A2` is `lv_disp_buf_t` with both buffers valid and `flushing=1`; `A10` is the display driver with `wait_cb=0`, `flush_cb=0x40174758`. A 50-second PC trace observed `flush_cb` once at `44.198632 s`, but the completion callback `0x40174884` and `lv_disp_flush_ready` did not run; the frame stayed the same 302-byte black PNG. `0042` now models `SPI_SLAVE.TRANS_DONE/TRANS_INTEN` and drives the SPI IRQ as their logical AND, while adding bounded object-word dumps. The IRQ trace reached `trans_done=1/trans_inten=1/level=1`, but the completion callback remained unobserved in the 50-second WDT-off window. A 60-second normal-WDT run still grouped under `BOOTLOADER_TG0_STAGE1_RESET_WITH_TG1_LIVE`: stage-0 timeout `5.914197 s`, stage-1 timeout `15.915653 s`, first reset `15.915713 s`, TG1 `7,248` feeds with zero timeout, 302-byte black frame. This converts the former unknown object into a precise LVGL/SPI completion-chain blocker, but does not close `RUNTIME-03`. Only virtual-device and static BIN-bound evidence; matching ELF/MAP and physical hardware remain `NOT RUN` | [`LVGL/SPI wait evidence`](../tests/firmware/core2_handoff_trace/evidence-2026-10-26-core2-lvgl-spi-wait.json)、[`0042 patch`](../patches/qemu-m5stack-peripherals/0042-esp32-spi-trans-done-irq-diagnostic.patch)、[`PC trace runner`](../tests/firmware/core2_handoff_trace/run_pc_trace.py)、[`pause runner`](../tests/firmware/core2_handoff_trace/run_pause_sweep.py)、[`WDT liveness runner`](../tests/firmware/core2_handoff_trace/run_wdt_liveness.py)、[`contract`](../platform/tests/test_core2_wdt_off_late_state.py)、[`runtime gap`](runtime-model-gap-register.md) |
| WebBurner 导入选择与 ZIP 路径策略 | 新审计确认导入器会在以下场景静默接受歧义或平台相关输入：同包多份 WebBurner manifest、多个 `sdkconfig`/`sdkconfig.defaults`/eFuse/flasher 候选、多 build 未绑定目标 SoC、ZIP casefold/NFC 冲突或 symlink、布尔 offset 被当作整数。现在 ZIP path 先做 NFC/POSIX 归一，并拒绝绝对路径、反斜杠、控制字符、空/`.`/`..` 段、Windows 保留名/非便携名称、文件或目录 casefold 冲突、父子路径冲突和 symlink；WebBurner manifest、flasher、eFuse、ELF/MAP/SBOM 同角色资源必须唯一；实际 `sdkconfig` 明确优先于唯一的 `sdkconfig.defaults`；multi-build 包必须指定目标设备并唯一匹配一个 SoC build。验证：`test_firmware_manifest.py` `36/36`，新 static evidence `16/16` checks，manifest-policy 在最新工具哈希下 `14/14`，Secure Boot v2 重绑 `26/26`；平台 `543/543`，coverage/catalog/profile/snapshot、compileall 和 diff check PASS。该结果是导入/静态选择策略，不证明任何镜像可烧录、可启动或可运行，也不证明真机 | [`WebBurner import evidence`](../tests/firmware/evidence-2026-10-26-webburner-import-policy.json)、[`runner`](../tests/firmware/webburner_import_policy/run_test.py)、[`contract`](../platform/tests/test_webburner_import_policy_evidence.py)、[`manifest tests`](../platform/tests/test_firmware_manifest.py)、[`manifest-policy rebind`](../tests/firmware/evidence-2026-10-26-manifest-policy-fail-closed.json)、[`Secure Boot rebind`](../tests/firmware/evidence-2026-10-26-secure-boot-image-manifest-policy-v2.json)、[`FirmwareManifest`](firmware-manifest.md) |
| FirmwareManifest capability-policy and security-evidence consistency | 新审计确认三类手写/篡改 manifest 绕过：删除根 `capabilities` 后旧结构校验无错误且兼容性为 `PASS`；保留 signed image blocks 但把 `secure_boot_image.status` 改为 `not-found` 后旧 preflight 为 `PASS`；把 `efuse_summary.secure_boot/flash_encryption` 改成任意启用字符串后 schema/结构校验和 preflight 均放行。现在 root `capabilities` 及 `required`/`optional` 数组为必填，每数组最多 64 项、每项 1–64 字符；`validate_capabilities()` 独立检查缺失/畸形声明。Secure Boot image status 与 signed blocks/trust-root evidence 必须一致，eFuse summary 使用严格枚举，key digest mismatch 和 image secure-version below eFuse 直接拒绝。验证：`test_firmware_manifest.py` `32/32`、新 `manifest_policy/run_test.py` 全部 checks PASS、平台全套 `537/537`，schema JSON、runtime coverage、peripheral catalog、QEMU profiles、project snapshot、compileall 和 diff check PASS。该结果是 static manifest policy，不证明包内 eFuse 来源、live eFuse、bootloader trust-chain/anti-rollback 执行、Flash Encryption runtime、生产 key 或真机 | [`manifest policy evidence`](../tests/firmware/evidence-2026-10-26-manifest-policy-fail-closed.json)、[`runner`](../tests/firmware/manifest_policy/run_test.py)、[`contract`](../platform/tests/test_manifest_policy_evidence.py)、[`FirmwareManifest tests`](../platform/tests/test_firmware_manifest.py)、[`schema`](../platform/tools/firmware_manifest.schema.json)、[`FirmwareManifest`](firmware-manifest.md) |
| HTTP Host / exact DNS hardening and Core2 tool-hash rebind | HTTP Host authority 现在只接受单一 Host header、可选数字端口和 origin-form target，拒绝 userinfo、逗号/多重冒号、非法或越界端口、重复 Host 和 absolute-form。Controlled DNS 的 exact A/AAAA 与 CNAME terminal 都必须落在 allowed endpoint 内，IPv4-mapped IPv6 record fail closed；strict Host normalization 与 policy parser 同步收紧。Linux arm64 Docker namespace 中同一 StickS3 guest 完成 controlled DNS allow/NXDOMAIN、TLS 200/403、DHCP、pcap、namespace cleanup 和 QEMU reap，并生成 `evidence-2026-10-26-host-authority-exact-dns-namespace-pass.json`。代码变化更新 `device_service.py` 和 `network_policy.py` tool hash 后，用同一 `c3eaa35b…` firmware/`5bec056b…` ELF 独立重跑两批零错峰 `8×120s`；两批均 `8/8 PASS`，合计 `16/16`，每 lease 完成 frame/31 节点 QOM、WiFi DHCP/HTTP、公网 DNS/HTTP、NUS GATT、pcap、11–12 次 1 MiB PSRAM 全缓冲读回、bounded TCG、evidence 和 cleanup，HLI errors/reset/panic/dropped 为 0。A/B evidence SHA-256 分别为 `a4da8bc0…` 与 `6442574c…`。该结果只关闭当前虚拟网络边界和 tool-hash 容量门禁，不证明物理跨主机、任意 NAT、外部 side effect、物理 PSRAM/cache、bit-exact controller/RF 或真机 | [`Host/DNS namespace pass`](../tests/network/tls_allowlist/evidence-2026-10-26-host-authority-exact-dns-namespace-pass.json)、[`sandbox tests`](../platform/tests/test_network_sandbox.py)、[`policy tests`](../platform/tests/test_network_policy.py)、[`Core2 A`](../tests/uiflow2/core2_native_hci/evidence-2026-10-26-core2-concurrent-8x120-network-hardening-pass-a.json)、[`Core2 B`](../tests/uiflow2/core2_native_hci/evidence-2026-10-26-core2-concurrent-8x120-network-hardening-pass-b.json)、[`Core2 contract`](../platform/tests/test_docs_core2_runtime_contract.py) |
| Project code/document organization and metadata drift gate | 将当前入口收敛为“五分钟阅读顺序”，明确当前事实、待办、生成快照、契约和专题/历史证据的分层；工程交接与当前状态新增网络、Core2、FirmwareManifest 三组 P0 的已完成/缺口对照，Backlog 单列已完成里程碑并声明局部完成不扩大结论。机器可读源同步到当前证据：Core2 验证日期更新到 `2026-10-26`，AtomS3R/CoreS3/StickS3 吸收后续 WPA2-PSK 正误密码路径，生成设备目录和项目快照已重建。代码侧在 `qemu_profiles.py --check` 增加 catalog/profile 生成日期及验证日期/状态一致性门禁，并新增反例：手工制造 `generated_at` 和 Core2 日期漂移时，检查必须返回 structured errors。验证：平台 `531/531`、QEMU profile `20/20`、runtime coverage、peripheral catalog、QEMU profiles、project snapshot、`compileall` 和 `git diff --check` PASS；Ruff `E9/F` 因当前 Python 环境未安装 `ruff` 为 `NOT RUN`。本次不重跑固件或 QEMU lease，不改变 Core2、网络、固件安全或其他 runtime 结论，也不构成 hardware validation | [`docs index`](README.md)、[`engineering handoff`](engineering-handoff.md)、[`current status`](project-status.md)、[`backlog`](project-backlog.md)、[`QEMU matrix`](qemu-device-adaptation-matrix.md)、[`profile drift check`](../platform/tools/qemu_profiles.py)、[`negative test`](../platform/tests/test_qemu_profiles.py)、[`generated snapshot`](project-snapshot.md) |
| Firmware security evidence understatement fail-closed | Device Service 现在从 aggregate、sdkconfig、Secure Boot v2 image status 和包内 eFuse summary 四层联合判断。手写 manifest 把 `security.secure_boot` / `security.flash_encryption` 改成 `unknown`，但 config 声称 v2/enabled、签名镜像存在、签名证据 invalid 或 eFuse summary 声称 enabled 时，均返回结构化错误，不创建 firmware/session。结构校验要求三个核心 security 字段存在且为合法枚举，schema 增加显式 `disabled` config 值。静态 fixture `11/11` checks PASS；当前 `firmware_manifest.py` 哈希下 Secure Boot v2 原 fixture 也重跑 `26/26` PASS，signature authenticity/trust root/anti-rollback 仍固定 `not-verified`。验证：平台 `530/530`、定向 security/docs/service `28/28`、Node SHA/upload `2/2`、两类 evidence 均可重复生成且 byte-identical，coverage/catalog/profile/snapshot、compileall、Ruff `E9/F` 和 `git diff --check` PASS。该结果防止 manifest 聚合字段 understatement 绕过 preflight，不证明包内 eFuse 来源、live eFuse、ROM/bootloader 执行、Flash Encryption runtime、生产 key 或真机 | [`security preflight evidence`](../tests/firmware/evidence-2026-10-26-firmware-security-preflight-fail-closed.json)、[`runner`](../tests/firmware/security_preflight/run_test.py)、[`contract`](../platform/tests/test_security_preflight_evidence.py)、[`Secure Boot rerun`](../tests/firmware/evidence-2026-10-26-secure-boot-image-security-preflight.json)、[`FirmwareManifest`](firmware-manifest.md) |
| Core2 eight-instance evidence rebind | manifest identity 与 unknown-required capability 语义更新使 `device_service.py` tool hash 变化；按证据规则用当前代码重建同 SHA `c3eaa35b…` Core2 unified 固件，并重跑两批独立零错峰 `8×120s`。两批均 `8/8 PASS`，合计 `16/16`，`maximum_concurrent_sessions=8`；每 lease 完成 frame/31 节点 QOM、WiFi DHCP/HTTP、公网 DNS/HTTP、外部 NUS GATT、pcap、11–12 次 1 MiB PSRAM 全缓冲读回、`tcg,thread=single,tb-size=128`、`shift=5`、evidence 和 cleanup，HLI `45/45`、36 events/9 ACLs，errors/reset/panic/dropped 为 0。首次服务未设置 `M5_CORE2_RADIO_QEMU` 的 503 被视为 infrastructure control，未计入有效批次。该结果重绑当前服务容量门禁，不证明大于八实例、持续吞吐、物理 PSRAM/cache、bit-exact controller/RF 或真机 | [`rebind A`](../tests/uiflow2/core2_native_hci/evidence-2026-10-26-core2-concurrent-8x120-fixed-icount-pass-a.json)、[`rebind B`](../tests/uiflow2/core2_native_hci/evidence-2026-10-26-core2-concurrent-8x120-fixed-icount-pass-b.json)、[`runner`](../tests/uiflow2/core2_native_hci/run_service_5x.py)、[`Core2 contract`](../platform/tests/test_docs_core2_runtime_contract.py) |
| Secure Boot v2 evidence rebind after manifest identity change | `firmware_manifest.py` 的 manifest identity/capability 语义更新后，用当前工具哈希重跑 Secure Boot v2 静态 fixture。RSA-PSS、ECDSA P-192/P-256/P-384、签名数学、image digest、包内 eFuse public-key digest match/mismatch/unavailable 及 secure-version below/satisfied/unavailable 共 `26/26` checks PASS；`input_assets_unchanged=true`，authenticity/trust-root/anti-rollback 仍固定 `not-verified`。该结果只重绑静态镜像分析，不证明 boot ROM、live eFuse、生产 key、Flash Encryption 或真机执行 | [`secure-boot-image-2026-10-26.json`](../tests/firmware/evidence-2026-10-26-secure-boot-image.json)、[`runner`](../tests/firmware/secure_boot_image/run_test.py)、[`security contract`](../platform/tests/test_docs_firmware_security_contract.py) |
| Unknown required capability fail-closed / manifest identity stability | 同一 public StickS3 Weather SHA `8b7b47c8…` 分别作为 merged image 和 WebBurner 三段包导入，并绑定相同规范化 Flash SHA `d291e77f…`、8 MiB 大小和 `esp32s3`。known `wifi` required baseline 为 `PASS`；unknown `vendor-private-sensor` required 在 merged/WebBurner 两条路径均返回 `REJECTED`、CLI exit `1` 和唯一 error `unknown_required_capability`；同值作为 optional 时保持 `PASS` 并产生 `unknown_optional_capability` warning。两个内容相同但目录名不同的 WebBurner 包还验证 `manifest_id` 稳定：输出 artifact 文件名不同，但 content SHA 和 `manifest_id` 一致。Device Service manifest contract 同样拒绝对应未知 required 能力，不创建 firmware/session。验证：平台 `525/525`、定向 capability/docs/security/service `21/21`、Node SHA/upload `2/2`、两次 capability evidence 与两次 Secure Boot evidence 均 byte-identical，coverage/catalog/profile/snapshot、compileall、Ruff `E9/F` 和 `git diff --check` PASS。该结果只证明静态 capability 兼容性和 manifest identity，不证明任何 known capability 的 runtime 调用、boot、网络、安全启动或真机外设 | [`fail-closed evidence`](../tests/firmware/evidence-2026-10-26-unknown-required-capability-fail-closed.json)、[`runner`](../tests/firmware/unknown_required_capability/run_test.py)、[`contract`](../platform/tests/test_unknown_required_capability_evidence.py)、[`FirmwareManifest`](firmware-manifest.md) |
| Code/document consolidation after Core2 WDT-off late state | 将 `0041` 与 WDT-off 45/120 秒结论统一到 README、当前状态、Backlog、运行时缺口、工程交接、工作流、QEMU/固件矩阵、代码地图、平台/测试说明和历史调查。Backlog 重新收敛为“一句已满足基线 + 当前阻断 + 五步下一门禁”，不再复制 `0035-0040` 的诊断流水；工程交接删除重复的逐次时间线。新增 stale-claim 门禁，禁止“应用初始化未在 TG0 deadline 完成”“Flash 累计吞吐是当前瓶颈”等旧结论回流，并把固件测试说明、Core2 探针说明、QEMU profile 和 peripheral patch 专题纳入扫描。验证：平台 `522/522`、文档/Core2 定向 `36/36`、Node UI smoke `1/1`、Node SHA/upload `2/2`、runtime coverage/peripheral catalog/QEMU profile/project snapshot、`compileall`、Ruff `E9/F`、`git diff --check` 与 `0041` retained-tree reverse apply check PASS。该整理不重跑固件，不改变 legacy 失败状态；`RUNTIME-03` 仍 `OPEN`，仍无 normal-WDT 非空应用帧或 hardware validation | [`project-status.md`](project-status.md)、[`project-backlog.md`](project-backlog.md)、[`runtime-model-gap-register.md`](runtime-model-gap-register.md)、[`engineering-handoff.md`](engineering-handoff.md)、[`project-snapshot.md`](project-snapshot.md)、[`stale claims`](../platform/tests/fixtures/stale_doc_claims.json)、[`Core2 contract`](../platform/tests/test_docs_core2_runtime_contract.py)、[`late-state evidence`](../tests/firmware/core2_handoff_trace/evidence-2026-10-26-core2-wdt-off-late-state.json) |
| Core2 WDT-off late-boot state | `0041-esp32-handoff-register-stack-dump.patch` 给 exact-time dump 增加 A0-A15、PS、对象前向指针和最多 64-word stack window；WDT-off 只作为诊断 control。两个独立 lease 在 `45.0000355 s` 和 `120.00037 s` 均停在 CPU0 `0x4026306e` halted `waiti`、CPU1 `0x40100049` running spin。Flash handoff 均为 `49,848` cache-sync / `45,847` changed pages / `49,265` state updates，SSI 均为 `22,554` transactions / `671,936` RX bytes，最后活动约 `43.91-44.00 s`；cross-core writes 从 `123,476` 增至 `139,094`。CPU1 `A2+24=1`、`*(A3)=A10`、`A10+28=0`，Serial 均为 507-byte banner-only SHA。结论从“Flash 扫描可能无限慢”修正为“Flash phase 有终点，随后稳定 late-boot wait”；late object 无 matching ELF symbol，`RUNTIME-03` 仍 `OPEN`。该控制不是产品修复，仍需 normal-WDT 非空应用帧 | [`late-state evidence`](../tests/firmware/core2_handoff_trace/evidence-2026-10-26-core2-wdt-off-late-state.json)、[`0041 patch`](../patches/qemu-m5stack-peripherals/0041-esp32-handoff-register-stack-dump.patch)、[`pause runner`](../tests/firmware/core2_handoff_trace/run_pause_sweep.py)、[`contract`](../platform/tests/test_core2_wdt_off_late_state.py)、[`runtime gap`](runtime-model-gap-register.md) |
| Core2 WDT stage and feed-liveness reconciliation | 新增 `run_wdt_liveness.py`，在三个独立 Device Service lease 中关闭 PC trace、启用 TIMG verbose trace。三次都观察到 TG0 stage-0 在 `5.910698-5.922631 s` timeout 且中断被 mask，随后 TG0 stage-1 在 `15.911945-15.926599 s` 触发首次 system reset。TG1 分别完成 `6,807 / 6,618 / 6,681` 次 feed，最大相邻间隔 `8.478 / 10.410 / 8.505 ms`，最后 feed 距 reset `1.779 / 4.271 / 1.797 ms`，三次均 `0` TG1 timeout；stage-0 后也没有 TG0 feed/reconfigure/protect 写入。当前首 reset 分类为 `BOOTLOADER_TG0_STAGE1_RESET_WITH_TG1_LIVE`，早期 `800 ms` TG1 gap 在当前配置下为 `NOT_REPRODUCED`。Serial 均只有 MicroPython banner、无 REPL，frame 均为 302-byte black PNG。该检查点当时排除了当前配置下的 TG1 feed 停止，但仍未解释 reset 前的启动进度；只完成 virtual-device validation，不关闭 `RUNTIME-03`。验证：平台 `520/520`、Core2/文档/profile 定向 `59/59`、Node SHA/upload `2/2`、coverage/catalog/profile/snapshot、compileall、Ruff `E9/F` 和 `git diff --check` PASS | [`WDT liveness evidence`](../tests/firmware/core2_handoff_trace/evidence-2026-10-26-core2-wdt-liveness-3x.json)、[`runner`](../tests/firmware/core2_handoff_trace/run_wdt_liveness.py)、[`contract`](../platform/tests/test_core2_wdt_liveness.py)、[`runtime gap`](runtime-model-gap-register.md) |
| Code/document consolidation after completed handoff trace | 将 `0039/0040` 的结论同步到当前状态、Backlog、运行时缺口、工程交接、工作流、QEMU 矩阵、代码地图、README、平台/测试说明和历史调查；统一口径为“CPU1 持续执行、首次 reset 前约 4,376 次 handoff 已完整往返、永久 deadlock/UART 解释撤回”，并把下一门禁收敛到首个 stage-0 timeout 后的 WDT feed/service liveness 与启动 workload 累计 virtual time。文档新鲜度与自动快照重新生成；新增 state sweep/PC trace patch、runner、evidence 和契约测试。验证：平台 `515/515`、Core2 定向 `35/35`、Node SHA/upload `2/2`、runtime coverage/peripheral catalog/QEMU profile/project snapshot、`compileall`、Ruff `E9/F`、`git diff --check` 及 `0039/0040` retained-tree reverse apply check 全部 PASS。该整理不改变 legacy firmware 结果，`RUNTIME-03` 仍为 `OPEN`，仍无同 SHA 非空应用帧或 hardware validation | [`project-status.md`](project-status.md)、[`project-backlog.md`](project-backlog.md)、[`runtime-model-gap-register.md`](runtime-model-gap-register.md)、[`engineering-handoff.md`](engineering-handoff.md)、[`workstreams.md`](workstreams.md)、[`project-snapshot.md`](project-snapshot.md)、[`state sweep evidence`](../tests/firmware/core2_handoff_trace/evidence-2026-10-26-core2-handoff-state-sweep.json)、[`setter trace evidence`](../tests/firmware/core2_handoff_trace/evidence-2026-10-26-core2-handoff-pc-trace.json) |
| Core2 exact-time state sweep | `0039-esp32-handoff-state-dump.patch` 在 pause 前输出两核 PC/IRQ 状态、handoff flags、DPORT cache state、cache-sync/SSI/cross-core counters；`run_pause_sweep.py` 通过独立 Device Service leases 在 14.8、15.3、15.9 s 各采一点。CPU0 在前两点均为 `0x40087980`，CPU1 在 15.9 s 已进入不同路径；cache-sync calls `16144→16180→17444`，changed-page 累计停在 `6679`，SSI transactions `6984→6998→7506`、cross-core writes `40274→40566→43584` 继续增长。证明两核整体未永久停止，但未解释启动 liveness 或应用 PASS | [`state sweep evidence`](../tests/firmware/core2_handoff_trace/evidence-2026-10-26-core2-handoff-state-sweep.json)、[`0039 patch`](../patches/qemu-m5stack-peripherals/0039-esp32-handoff-state-dump.patch)、[`runner`](../tests/firmware/core2_handoff_trace/run_pause_sweep.py)、[`contract`](../platform/tests/test_core2_handoff_state_sweep.py)、[`runtime gap`](runtime-model-gap-register.md) |
| Core2 completed handoff setter trace | `0040-xtensa-handoff-pc-trace.patch` 新增默认关闭的 `M5SW_XTENSA_PC_TRACE` BIN-bound PC 列表。首轮 18 秒 normal-WDT run 在 `5.913935 s` 出现 stage-0 timeout，`15.914787 s` 首次 reset；reset 前 complete/can-start set/clear 四个 setter 各命中约 `4,377` 次。Serial 仍只到 MicroPython banner，无 REPL，frame SHA 仍为 `57580743…` 302-byte black frame。该结果否定了“单次 handoff 永久不返回”，但确认启动 workload/liveness 仍失败；零 changed-page flush 跳过 control 也仍进入同一 reset 和黑帧，因此被拒绝且未保留 | [`setter trace evidence`](../tests/firmware/core2_handoff_trace/evidence-2026-10-26-core2-handoff-pc-trace.json)、[`0040 patch`](../patches/qemu-m5stack-peripherals/0040-xtensa-handoff-pc-trace.patch)、[`runner`](../tests/firmware/core2_handoff_trace/run_pc_trace.py)、[`contract`](../platform/tests/test_core2_handoff_pc_trace.py)、[`runtime gap`](runtime-model-gap-register.md) |
| Core2 exact-time handoff freeze | `0038-esp32-handoff-pause.patch` 新增默认关闭的 `M5SW_ESP32_HANDOFF_PAUSE_NS`；在指定 QEMU virtual time 输出 pause marker 后向自身发送 `SIGSTOP`，不启用高频 PC sampling。两次 independent freeze：`14.800033 s` 早窗口没有固定 PC；`15.301447 s` 晚窗口 CPU0 `0x40087980`、CPU1 `0x40084484`。晚窗口 CPU1 `INTSET=0x40`、`interrupt_request=CPU_INTERRUPT_HARD`；两轮 serial 均保持同一 507-byte banner-only SHA。public BIN 自身在 CPU0 地址附近清零 `0x3ffc7ec8`、置位 `0x3ffc7ec9` 后等待，源码形态匹配旧 IDF `spi_flash_op_block_func` complete/can-start 握手；CPU1 旁路清零 `0x3ffc7750/54`，但 exact function 仍未 symbol-bound。默认 trace-off 下 Core2 UIFlow2 定向回归为 `6/6 cases`、`24/24 checks`、零 retry；平台 `508/508`。该结果证明 UART 高频 PC 簇是 sampling-dependent，并把调查收敛到 Flash/cache handoff；仍不证明具体未返回操作或应用 PASS | [`pause evidence`](../tests/firmware/core2_handoff_trace/evidence-2026-10-26-core2-handoff-pause.json)、[`0038 patch`](../patches/qemu-m5stack-peripherals/0038-esp32-handoff-pause.patch)、[`contract test`](../platform/tests/test_core2_handoff_pause.py)、[`runtime gap`](runtime-model-gap-register.md)、[`historical investigation`](core2-cache-panic-investigation.md) |
| Core2 public BIN / local ELF address audit | 新增 `audit_elf_bin_mapping.py`，从 normalized 16 MiB flash 的 app image 按 segment/VMA 提取字节，并与 local ELF 的同地址 section 字节比较。public `UIFlow_Core2 v1.15.4` BIN `152127c8…` 与 local `UIFlow2 v2.5.3` Core2 ELF `5bec056b…` 在 CPU0 样本地址 `0x400843ac/af/b1` 三处均 mismatch；因此此前 `uart_rx_intr_handler_default`、`mp_execute_bytecode` 符号映射被拒绝，UART storm 解释撤回。BIN 自身在这三个地址所在控制流中读取 CPU ID、`0x3ffc7750/48/60/58` 状态并访问 DPORT `0x3ff000e8/e4`，与 cross-core Flash/cache-disable handoff 路径一致，但因没有 matching ELF/MAP，精确函数名和等待对象仍未绑定。新增 extractor 单测与 audit evidence；只完成 static artifact mapping，不改变 legacy reset/black-frame 状态 | [`pc mapping audit`](../tests/firmware/core2_handoff_trace/evidence-2026-10-26-core2-pc-mapping-audit.json)、[`audit tool`](../tests/firmware/core2_handoff_trace/audit_elf_bin_mapping.py)、[`contract test`](../platform/tests/test_core2_pc_mapping_audit.py)、[`runtime gap`](runtime-model-gap-register.md) |
| Core2 unified flash/cache handoff timeline | `0037` 增加默认关闭的 `M5SW_ESP32_HANDOFF_TRACE`，统一记录 virtual time、CPU、guest PC，以及 cross-core、DPORT cache、SSI transaction、UART IRQ 和 TIMG WDT 事件。两次 normal-WDT 运行均在最后 TG1 feed 后恰好 `800,000,000 ns` 进入 stage-0 timeout，约 `1.6 s` 后 reset；timeout PC 在两次运行中不同。WDT-disabled `sample=1024` 与 trace-off 均为 507-byte banner-only Serial，SHA 相同，说明该采样级别没有改变序列输出。可选 1 ms PC 采样对照仍保持 800 ms gap，但 reset 提前；最终窗口 800 个样本只出现 CPU0 `uart_rx_intr_handler_default` 与 CPU1 `mp_execute_bytecode`，同一窗口没有 UART register event，因此 UART storm 只是候选而非根因。默认 trace-off 回归为 Core2 设备组 `6/6`、`24/24` checks 和完整 UIFlow2 矩阵 `67/67`、`274/274` checks，零 retry。trace 的 267/287 条采样事件覆盖到约 `14.19 s` 虚拟时间；该结果把“缺少统一时间轴”转为“CPU0 最后 800 ms 中断/服务饥饿待定位”，不关闭 `RUNTIME-03`。`0037` 以 `0036` 后的 retained target tree 为前序状态完成 forward/reverse check，不是裸上游单补丁；仅 virtual-device validation | [`handoff timeline evidence`](../tests/firmware/core2_handoff_trace/evidence-2026-10-26-core2-handoff-timeline.json)、[`summarizer`](../tests/firmware/core2_handoff_trace/summarize.py)、[`0037 patch`](../patches/qemu-m5stack-peripherals/0037-esp32-handoff-trace.patch)、[`runtime gap`](runtime-model-gap-register.md)、[`historical investigation`](core2-cache-panic-investigation.md) |
| Core2 stateful SSI batch and throughput correction | `0036` adds an optional byte-buffer SSI transfer callback with the original per-byte fallback, an m25p80 `STATE_READ` fast path, and ESP32 SPI receive-only batching. The first 512 sampled 64-byte batches matched the original per-byte implementation. After rebuilding `qemu-system-xtensa` from the exact patch set, the Core2 device group passed `6/6` cases and `24/24` checks, and the shared-controller regression passed the full `67/67` cases and `274/274` checks with no retries. The same legacy firmware still reset under the normal watchdog; with watchdog reset disabled, 180 seconds were insufficient to reach setup text or REPL. The earlier direct-read REPL observation did not reproduce in the current rebuild. A direct memory-state trace observed flash-operation can-start/complete and cross-core reason flags repeatedly transitioning, so the permanent cross-core deadlock hypothesis is retired and the next boundary is aggregate synchronous Flash/cache-handoff throughput. Patch clean-base forward/reverse check, platform `501/501`, docs `41/41`, QEMU profiles `19/19`, Node SHA/upload, worker credential migration, compileall, scoped Ruff `E9/F`, runtime coverage, peripheral catalog, project snapshot and `git diff --check` all PASS. Only virtual-device validation | [`stateful SSI evidence`](../tests/firmware/evidence-2026-10-26-core2-ssi-transfer-buf.json)、[`0036 patch`](../patches/qemu-m5stack-peripherals/0036-ssi-transfer-buf.patch)、[`QIO/cross-core diagnostic`](../tests/firmware/evidence-2026-10-26-core2-qio-crosscore-diagnostic.json)、[`Core2 group summary`](../tests/uiflow2/run_peripheral_matrix.py)、[`runtime gap`](runtime-model-gap-register.md) |
| Core2 QIO/TIMG/cross-core diagnostic reconciliation | TIMG trace proved that the old model raised the WDT level IRQ while `INT_ENA=0x00000000`, `INT_RAW=0x00000004` and masked status were `0`; `0035` now gates the level on `INT_RAW & INT_ENA` while preserving raw status and stage-timer behavior. Two Device Service controls still reached `TG0WDT_SYS_RESET`/reset PC `0` after the mask fix, so `RUNTIME-03` remains open. Legacy QIO scanning showed per-byte SSI forwarding as a major host cost. A temporary direct `blk_pread` diagnostic matched the subsequent SSI byte stream on sampled cache lines and one run reported the MicroPython banner and `>>>`; that progress did not reproduce in later rebuilds, and the path bypasses the SSI/m25p80 command/dummy/data machine. The later stateful-SSI row supersedes the REPL and permanent-deadlock interpretations. The QEMU dirty worktree and ad hoc logs are retained locally, but this evidence remains diagnostic and not artifact-bound to a product runtime. Only virtual-device validation | [`QIO/cross-core evidence`](../tests/firmware/evidence-2026-10-26-core2-qio-crosscore-diagnostic.json)、[`0035 WDT mask patch`](../patches/qemu-m5stack-peripherals/0035-esp32-timg-wdt-int-ena.patch)、[`runtime gap`](runtime-model-gap-register.md)、[`historical investigation`](core2-cache-panic-investigation.md)、[`Core2 docs contract`](../platform/tests/test_docs_core2_runtime_contract.py) |
| Code/document authority sync after equal-deadline timer work | 将 latest Core2 事实同步到顶层 README、项目状态、Backlog、工程交接、工作流、QEMU 矩阵、代码地图、公开固件矩阵、测试 README、历史调查、验证台账和运行时缺口登记；文档口径统一为“shared I2C 与 minimal-probe timer `FIXED`，legacy `TG0/TG1WDT_SYS_RESET`/reset PC `0`/black frame `OPEN`”。同时把 flash-IPC runner 的默认观察窗口修正为 `15 s`，将已进入 `READ_START` 但未完成的运行标为 `INCOMPLETE`，并把已知 image/ELF SHA 设为默认 fail-closed 门禁，阻止旧 `.work/core2-flash-ipc-16m.bin` 被上传。验证：平台 `500/500`、runtime coverage、peripheral catalog、QEMU profiles、project snapshot、compileall、Ruff `E9/F`、`git diff --check` 和 patch clean-base forward/reverse check PASS；真实 Device Service 新版 runner `3/3 PASS`，错误镜像在 SHA 门禁处 exit `2` 且未上传。仅 virtual-device validation | [`project-status.md`](project-status.md)、[`project-backlog.md`](project-backlog.md)、[`engineering-handoff.md`](engineering-handoff.md)、[`runtime-model-gap-register.md`](runtime-model-gap-register.md)、[`probe README`](../tests/firmware/core2_flash_ipc/README.md)、[`probe runner`](../tests/firmware/core2_flash_ipc/run_test.py)、[`equal-deadline evidence`](../tests/firmware/core2_flash_ipc/evidence-2026-10-26-core2-ccompare-equal-deadline.json)、[`0034 patch`](../patches/qemu-m5stack-peripherals/0034-xtensa-ccompare-equal-deadline.patch) |
| Core2 Xtensa equal-deadline timer root cause and fix | IRQ ring 在最小 `core2_flash_ipc` probe 中捕获到 timer ISR 写入 `CCOMPARE == CCOUNT` 后，旧 QEMU 算出 `dcc=0x100000000`；Core2 下一次 timer 中断因此被推迟约 `26.8 s`，随后 interrupt-WDT。业务补丁 `0034` 只把相等期限安排到下一 cycle，其他 delta 仍保留原 32 位回绕语义；补丁从 clean base forward/reverse apply check 均为 PASS，且不包含 ring/trace。冻结 image `c2762e5f…`、ELF `7636c3e5…` 后，修复版四批合计 `40/40` 首启动完成全部 1000 次 CPU1 `esp_partition_read()`，`0` interrupt-WDT、`0` spinlock assertion、`0` reboot；其中三批固定 `icount shift=5`，一批 `shift=auto`，并包含 trace-disabled control。更新 runner 后再次经真实 Device Service 运行 `3/3 PASS`，旧错误镜像在 SHA 门禁处退出且未上传。相同 public `UIFlow_Core2 v1.15.4` SHA `18d77e28…` 仍在修复版上出现 `TG1WDT_SYS_RESET`/`TG0WDT_SYS_RESET`、reset CPU PC `0` 和同一 black-frame SHA，因此只关闭 minimal-probe timer 子问题，`RUNTIME-03` 保持 OPEN；仅 virtual-device validation | [`equal-deadline evidence`](../tests/firmware/core2_flash_ipc/evidence-2026-10-26-core2-ccompare-equal-deadline.json)、[`pre-fix evidence`](../tests/firmware/core2_flash_ipc/evidence-2026-10-26-core2-flash-ipc-wdt.json)、[`probe README`](../tests/firmware/core2_flash_ipc/README.md)、[`probe runner`](../tests/firmware/core2_flash_ipc/run_test.py)、[`0034 patch`](../patches/qemu-m5stack-peripherals/0034-xtensa-ccompare-equal-deadline.patch)、[`runtime gap`](runtime-model-gap-register.md)、[`historical investigation`](core2-cache-panic-investigation.md) |
| Current work/docs consolidation after Core2 probe correction | 将最新工作回写到当前状态、Backlog、交接、工作流、QEMU 矩阵和代码地图，并把易漂移的单次运行数字从上层入口移回本台账与 evidence：`RUNTIME-03` 上层只描述“partition read 可执行，但 flash 活动后仍可复现 interrupt-WDT”，不再复制探针通过率；`CORE2-02` 的 `profiles.json` blocker 改成长稳/容量边界，不再嵌入整串并发批次。压缩 `platform/README` 的 Core2 历史流水，明确 `code-map` 验证表是指向 evidence 的入口索引而不是当前快照，并要求 PASS 比例、轮次、资源值、哈希和逐项检查数只在日期化证据维护。扩展文档契约，禁止探针比例回流到 README、状态、Backlog、交接、工作流、QEMU 矩阵和代码地图，同时验证 Core2 profile blocker 不再携带并发数。验证：平台 `500/500`、文档契约 `40/40`、QEMU profile contract `19/19`、compileall、Ruff `E9/F`、runtime coverage、peripheral catalog、QEMU profiles、project snapshot 和 `git diff --check` PASS。该结果只整理代码入口与文档口径，不改变 QEMU/固件行为，也不新增 legacy UIFlow、buffer controller、物理 PSRAM/cache、RF 或 hardware validation 结论 | [`project-status.md`](project-status.md)、[`project-backlog.md`](project-backlog.md)、[`engineering-handoff.md`](engineering-handoff.md)、[`workstreams.md`](workstreams.md)、[`code-map.md`](code-map.md)、[`platform README`](../platform/README.md)、[`QEMU profiles`](../platform/qemu/profiles.json)、[`Core2 docs contract`](../platform/tests/test_docs_core2_runtime_contract.py)、[`QEMU profile test`](../platform/tests/test_qemu_profiles.py) |
| Code/document work-state consolidation | 将总览、状态、Backlog、工作流和 QEMU 适配矩阵收敛为“当前能力 / 调查假设 / 待办依赖 / 日期化证据”四层；README、handoff、QEMU/network 专题不再复制易漂移的 PASS 比例、轮次和资源数字，具体结果统一留在本台账与 evidence。Backlog 新增立即可做、多机环境、真机/授权、后端阻塞四类依赖；`RUNTIME-03` 明确当前仅验证 flash-cache disable、跨核 IPC 与 DPORT high-interrupt 交接假设，S32C1I 锁空闲只否定首要锁泄漏假设，不写成根因。Core2 GDB/VHCI lane 统一标为 historical/diagnostic，避免 `current 1/2` 等旧措辞回流。`SVC-03` 记录“先锁 API/evidence 契约、一次只移一个边界、代码变动必须配套重跑 tool-hash-bound evidence”的拆分门禁。验证：平台 `499/499`、文档契约 `39/39`、Node SHA256/upload/UI smoke、runtime coverage、peripheral catalog、QEMU profiles、project snapshot、compileall、selected Ruff `E9/F` 和 `git diff --check` PASS；未改 `device_service.py` 或 QEMU/固件行为，未新增 hardware validation | [`project-status.md`](project-status.md)、[`project-backlog.md`](project-backlog.md)、[`workstreams.md`](workstreams.md)、[`engineering-handoff.md`](engineering-handoff.md)、[`code-map.md`](code-map.md)、[`runtime-model-gap-register.md`](runtime-model-gap-register.md)、[`project-snapshot.md`](project-snapshot.md)、[`current-state contract`](../platform/tests/test_docs_current_state_contract.py)、[`Core2 contract`](../platform/tests/test_docs_core2_runtime_contract.py) |
| Core2 flash/IPC and interrupt-WDT diagnostic | 先纠正探针自身错误：早期镜像把 4096-byte 局部 buffer 放在 4096-byte CPU1 task stack，栈溢出覆盖了同一区域的 FreeRTOS queue lock，因此旧的 `spinlock_release()` owner mismatch 被撤销。修正版改用静态 internal-RAM buffer、每 50 次读取让出 CPU；current QEMU `7226de8c…` 5 次首启动为 `1 PASS / 4 interrupt-WDT`，portable QEMU `4095fb11…` 15 次为 `13 PASS / 2 interrupt-WDT`。合并 `14 PASS / 6 WDT / 0 spinlock assert`，20/20 均出现 `READ_START`，PASS 轮完成 1000 次 4 KiB CPU1 partition read；WDT 轮已至少完成 250 次读取，CPU0/CPU1 backtrace 均为 `esp_cpu_wait_for_intr -> esp_vApplicationIdleHook -> prvIdleTask`。该结果把剩余最小复现收敛到 flash workload 开始后的虚拟 timer/interrupt 交付，不证明 legacy UIFlow 同因，也未覆盖物理时序。artifact：image `c2762e5f…`、ELF `7636c3e5…`，仅 virtual-device validation | [`probe README`](../tests/firmware/core2_flash_ipc/README.md)、[`probe runner`](../tests/firmware/core2_flash_ipc/run_test.py)、[`evidence`](../tests/firmware/core2_flash_ipc/evidence-2026-10-26-core2-flash-ipc-wdt.json)、[`runtime gap`](runtime-model-gap-register.md)、[`historical investigation`](core2-cache-panic-investigation.md) |

## 2026-10-25

| 工作流 | 结果 | 证据 |
| --- | --- | --- |
| Core2 legacy shared board I2C | 重新从公开 CDN 下载 `UIFlow_Core2 v1.15.4`，source SHA 仍为 `18d77e28…`。修复前 controller trace 的 123 个事务全部位于 `/machine/soc/i2c0`，`0x34` write/read ACK 正常，`0x51` 在 `i2c0/i2c` 上 `start_rc=1`，随后串口返回 `OSError: I2C bus error (19)`；板模型当时把 RTC 只挂在 controller 1。`0031` 将两个 controller register block 路由到唯一物理 GPIO21/22 board bus并仅挂一份器件，修复后 trace 的 480 个事务仍位于 controller 0，`0x34` write/read、`0x51` write/read 和 INA3221 `0x40` 均 ACK，原 I2C error 消失；AXP192 变体同样越过该错误。现有 UIFlow2 Core2 外设组 `6/6`、`24/24` checks PASS，无 retry。下一阻断变成独立 interrupt-WDT reset/panic，frame 仍为 black，因此不关闭 `RUNTIME-03` 或 legacy firmware PASS | [`shared-board evidence`](../tests/firmware/evidence-2026-10-25-core2-shared-board-i2c.json)、[`0031 patch`](../patches/qemu-m5stack-peripherals/0031-core2-shared-board-i2c.patch)、[`before trace`](../tests/firmware/evidence-2026-10-24-core2-axp-i2c-trace.json)、[`Core2 device group`](../tests/uiflow2/run_peripheral_matrix.py) |
| Core2 legacy WDT timing diagnosis | 同一 `UIFlow_Core2 v1.15.4` BIN/ELF-less image 在默认单会话运行 `285` 秒，TG0/TG1 持续 config/feed/arm，无 interrupt-WDT 或 TG reset。两批独立四实例默认运行各观察 `84` 秒，interrupt-WDT 分别为 `3/4` 和 `2/4`，合计 `5/8` 失败、`3/8` 未出现 WDT；失败 CPU/PC 不固定。显式 `tcg,thread=single,tb-size=128`、`tcg,thread=multi,tb-size=128`、`icount shift=5` 和 `icount shift=0` 均未修复；thread/single 与两种 icount 对照为 `4/4` TG hardware reset，multi 为 `2/4` interrupt-WDT。`icount shift=0` 单会话 trace 显示 TG1 最后一次 feed 在虚时 `13.782s`，`0.8s` 后进入 interrupt stage，再 `1.6s` 后 reset。该结果把问题从固定 I2C/PMIC 外设或单一 firmware PC 收敛为启动期长同步路径与虚拟时间/宿主调度的交互；仍未定位具体 guest 代码点，frame 仍为 black，physical hardware `NOT RUN` | [`WDT timing evidence`](../tests/firmware/evidence-2026-10-25-core2-wdt-timing.json)、[`0032 TIMG trace`](../patches/qemu-m5stack-peripherals/0032-esp32-timg-wdt-trace.patch)、[`shared-bus evidence`](../tests/firmware/evidence-2026-10-25-core2-shared-board-i2c.json)、[`QEMU TIMG model`](../patches/qemu-m5stack-peripherals/README.md) |
| Code/document current-state reconciliation | 将 shared-bus 修复回写到状态、Backlog、工作流、交接、代码地图、QEMU 矩阵、公开固件矩阵和测试 README；旧 2026-10-24 无 ACK/board-routing 结果保留为历史，当前口径统一为 I2C ACK 已修复、后续 interrupt WDT/black frame 仍开放，`Core2FactoryTest` 修复后重跑明确为 `NOT RUN`。新增 3 条退役说法，fixture 总计 `144` 条。验证：文档契约 `38/38`、平台 `498/498`、Node UI smoke、runtime coverage、peripheral catalog、QEMU profiles、project snapshot、compileall、selected Ruff `E9/F`、patch reverse-check 和 `git diff --check` PASS；当前 QEMU binary SHA-256 为 `a8070d23…`。该结果只整理代码/文档事实，不改变 WDT、黑帧、物理硬件或其他固件 SHA 的验证边界 | [`project-status.md`](project-status.md)、[`project-backlog.md`](project-backlog.md)、[`workstreams.md`](workstreams.md)、[`engineering-handoff.md`](engineering-handoff.md)、[`code-map.md`](code-map.md)、[`user-firmware-simulation-matrix.md`](user-firmware-simulation-matrix.md)、[`stale_doc_claims.json`](../platform/tests/fixtures/stale_doc_claims.json)、[`core2 contract`](../platform/tests/test_docs_core2_runtime_contract.py)、[`Node UI test`](../platform/tests/test_ui.mjs) |
| Code/document authority consolidation | 将原 6436 行 `test_docs_consistency.py` 拆为导航、当前状态、Core2、固件安全、网络/worker 五个领域契约，旧路径保留 6 行兼容入口；把 141 条退役说法迁入结构化 claim/authority JSON。`project-status.md` 从 803 行收敛到 131 行，只保留当前能力、边界和下一门禁；`project-backlog.md` 从 412 行收敛到 301 行，任务板不再复制 PASS 轮次；`workstreams.md` 从 164 行收敛到 85 行，只做工作流路由。同步修正跨容器 worker README 的过期“下一项”状态，并让 Node sessions 页测试等待 `API online` 而不是提前读取 Loading 文案。验证：平台 `497/497`、文档契约 `37/37`、Node 页面 smoke PASS；runtime coverage、peripheral catalog、QEMU profiles、project snapshot、compileall、selected Ruff `E9/F` 和 `git diff --check` 均 PASS。该结果只覆盖代码/文档组织，不重新定义固件功能；真实矩阵、Core2 legacy I2C、跨主机 worker 与 hardware validation 边界保持不变 | [`project-status.md`](project-status.md)、[`project-backlog.md`](project-backlog.md)、[`stale_doc_claims.json`](../platform/tests/fixtures/stale_doc_claims.json)、[`docs contract support`](../platform/tests/_docs_contract_support.py)、[`index contract`](../platform/tests/test_docs_index_contract.py)、[`current-state contract`](../platform/tests/test_docs_current_state_contract.py)、[`core2 contract`](../platform/tests/test_docs_core2_runtime_contract.py)、[`firmware contract`](../platform/tests/test_docs_firmware_security_contract.py)、[`network-worker contract`](../platform/tests/test_docs_network_worker_contract.py)、[`Node UI test`](../platform/tests/test_ui.mjs) |
| Core2 fixed-icount five-instance concurrency | 默认 `icount shift=5,align=off,sleep=off` 下，两批独立零错峰 `qemu-unified/profile=core2-native-hci` `5×120s` 均为 `5/5 PASS`，合计 `10/10`，最大并发 5。每个 lease 均绑定同一 firmware/ELF/QEMU/tool hashes，完成 WiFi DHCP/HTTP、公网 DNS/HTTP、外部 NUS GATT、PNG frame、31 节点 QOM、pcap、evidence 和 14–15 次 1 MiB PSRAM 全缓冲读回；HLI `45/45`、36 events/9 ACLs，errors/reset/panic/dropped/queue depth 为 0。证据原始 SHA-256 分别为 `87dd7166…` 与 `8f9a913a…`。该结果关闭五实例 120 秒 simultaneous cold-start 门禁，不证明大于五实例、持续吞吐、物理 PSRAM/cache、bit-exact controller/RF 或真机 | [`fixed icount pass A`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-5x120-fixed-icount-blefirst-pass-a.json)、[`fixed icount pass B`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-5x120-fixed-icount-blefirst-pass-b.json)、[`qemu_accel.py`](../platform/tools/qemu_accel.py)、[`run_service_5x.py`](../tests/uiflow2/core2_native_hci/run_service_5x.py) |
| Core2 fixed-icount six-instance concurrency | 同一默认 `icount shift=5,align=off,sleep=off` 与冻结输入下，两批独立零错峰 `qemu-unified/profile=core2-native-hci` `6×120s` 均为 `6/6 PASS`，合计 `12/12`，最大真实并发 6。每个 lease 完成 WiFi DHCP/HTTP、公网 DNS/HTTP、外部 NUS GATT、PNG frame、31 节点 QOM、pcap、evidence 和 12–13 次 1 MiB PSRAM 全缓冲读回；HLI `45/45`、36 events/9 ACLs，reset/panic/dropped/queue depth 为 0。batch B 的一个 lease 记录一次可恢复 `hli-prealloc-failures=1`，最终仍全部走 36/9 fast path 并完成 45/45 HLI 投递，该瞬态保留为诊断。证据原始 SHA-256 为 `ae49660b…` 与 `6131b3c6…`。该结果关闭六实例 120 秒 simultaneous cold-start 门禁，不证明大于六实例、持续吞吐、物理 PSRAM/cache、bit-exact controller/RF 或真机 | [`six-instance pass A`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-6x120-fixed-icount-pass-a.json)、[`six-instance pass B`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-6x120-fixed-icount-pass-b.json)、[`focused test`](../platform/tests/test_core2_six_instance_concurrency.py) |
| Core2 fixed-icount eight-instance concurrency | 最高服务并发 8 的首个 `8×120s` control 在旧 `hold/10` floor 下为 `4/8`，但所有 8 个 guest 的 WiFi/公网、NUS GATT、frame、31 节点 QOM、pcap/evidence、HLI health 均通过，零 reset/panic/dropped；4 个失败 lease 均完成 11 次连续 sweep，仅低于旧 12 次下限。失败 evidence 保留。将固定时钟 highest-concurrency floor 校准为 `hold/12` 后，两批独立零错峰 `8×120s` 均 `8/8 PASS`，合计 `16/16`；每 lease 完成 11–12 次 1 MiB PSRAM 全缓冲读回，两批各保留一次可恢复 prealloc transient。原始 SHA-256 为 fail `a1241057…`、pass `36d52c32…`/`96d12ff4…`。达到当前服务单设备容量上限，不证明大于八实例、持续吞吐、物理 PSRAM/cache、bit-exact controller/RF 或真机 | [`threshold fail`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-8x120-threshold-fail.json)、[`eight pass A`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-8x120-fixed-icount-pass-a.json)、[`eight pass B`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-8x120-fixed-icount-pass-b.json)、[`focused test`](../platform/tests/test_core2_eight_instance_calibration.py) |
| Core2 five-instance concurrency | 两批独立的 `qemu-unified/profile=core2-native-hci` `5×120s` 使用 30 秒错峰，均 `5/5 PASS`，合计 `10/10`，最大并发 session 数为 5。每个 lease 完成 WiFi/公网、NUS GATT、持续 PSRAM stress、frame/31-node QOM、pcap、evidence 和 cleanup；HLI `45/45`、36 events/9 ACLs、errors/reset/panic 为 0，bounded TCG 与输入哈希绑定成立。另保留相同实现的零错峰对照：一批 `5/5 PASS`，独立确认批 `3/5 FAIL`；失败包含 HLI queue 残留、`ble_hs_hci_process_ack` `LoadProhibited @ 0x402630cc` 和 external GATT exchange failure，因此五实例错峰稳态 PASS 不外推到同时冷启动，更多实例仍 `NOT RUN` | [`stagger pass A`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-5x120-stagger30-pass-a.json)、[`stagger confirm B`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-5x120-stagger30-confirm-pass-b.json)、[`no-stagger pass`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-5x120-no-stagger-pass-1.json)、[`no-stagger fail`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-5x120-no-stagger-fail-1.json)、[`runner`](../tests/uiflow2/core2_native_hci/run_service_5x.py) |
| Core2 zero-stagger ACK observability | `0010` opt-in trace 在旧 `shift=auto` 五实例零错峰 `5×20s` 诊断批中保留 `3 PASS / 2 FAIL`。失败 attempt 的首条 Reset Complete 已由 Bumble 返回，但 response→HLI 时间戳差为 `4.506306s`（host trace time，不是 guest 虚拟时钟）；期间 guest 连续发出三次 Reset，恢复后旧 Reset Complete 与新 `0x1001` response 交错，`ble_hs_hci_process_ack` 以 error `12` 调度 reset，后续 `0x402630cc` `LoadProhibited` 属于次生故障。首条 event 进入 semaphore check 时 `ack=null`、count `0`，排除初始 stale ACK pointer/semaphore state。后续 trace 将该窗口归因到 PSRAM 初始化关中断与 host-contention-scaled `shift=auto`；固定 `shift=5`/BLE-first 的替换门禁已 `10/10 PASS`，本行仅保留历史失败与 `0010` 默认关闭观测 | [`aggregate`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-5x20-ack-observability.json)、[`default PASS`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-ack-observability-default-1x.json)、[`summary`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-ack-observability-summary.json)、[`qemu trace summary`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-ack-observability-trace-summary.log)、[`serial summary`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-ack-observability-serial-summary.log)、[`0010 patch`](../patches/qemu-core2-native-hci/0010-esp32-native-hci-ack-observability.patch) |
| Core2 `0008` full peripheral matrix | `0008` guest HLI event/ACL 预分配版本在 `f2bc2b4d…` QEMU 上重跑完整 UIFlow2 外设矩阵：`67/67` case、`274/274` check PASS，全部 `attempts=1`、`retry_used=false`。Core2 六个 case 共 `24/24` check PASS，覆盖显示/触摸、RTC、电源键、NS4168/I2S DMA、SPM1423/I2S RX、INA3221、MPU6886 和 AXP192；runner 固定为 `770db317…`，原始 summary SHA-256 为 `f5029d96…`。该结果是 regression virtual-device validation，不新增物理 controller、PSRAM/cache、RF 或真机结论 | [`core2-hli-preallocation-full-matrix.json`](../tests/uiflow2/evidence-2026-10-25-core2-hli-preallocation-full-matrix.json)、[`run_peripheral_matrix.py`](../tests/uiflow2/run_peripheral_matrix.py)、[`0008 patch`](../patches/qemu-core2-native-hci/0008-esp32-native-hci-preallocate-hli-objects.patch) |
| Core2 current-binary QOM boot timing | 重建 QEMU `b5b2d878…` 后首次 Core2 六例设备组为 `5 PASS / 1 FAIL`：`core2-power-monitor` 进程正常退出但未出现 INA3221 成功 marker，画面仍显示 `bus=625 shunt=12`。同一参数无重试复跑仍 FAIL；将固定通道值从默认 post-boot `qom-set` 改为 `qom-set-boot` 后 PASS，原 post-boot 方式延长到 20 秒的对照也 PASS，因此归类为 `runtime_fixture_timing`，不是 firmware、INA3221 模型或电气结论。修正后 Core2 六例定向门禁 `6/6`、`24/24` checks，全部单次不重试；失败、扩展等待对照和通过轨迹均保留 | [`postboot-injection-fail.json`](../tests/uiflow2/evidence-2026-10-25-core2-power-monitor-postboot-injection-fail.json)、[`qom-boot-device-group.json`](../tests/uiflow2/evidence-2026-10-25-core2-qom-boot-device-group.json)、[`run_peripheral_matrix.py`](../tests/uiflow2/run_peripheral_matrix.py) |
| Secure Boot v2 image signature-sector evidence | 静态 fixture 在 bootloader 和 app partition 的 4 KiB 对齐位置构造 RSA-PSS、ECDSA P-192/P-256/SHA-256 与 ECDSA P-384/SHA-384 signature sector，验证 magic/version、block CRC32、SHA-256/SHA-384 image digest、embedded public-key digest 和最多三个 block 的解析；RSA-PSS 使用 block 内 modulus/exponent 完成 PSS/MGF1/salt 数学验签，ECDSA P-192/P-256/P-384 使用 block 内 public point/r/s 完成曲线与 recover-r 校验，坏 RSA/ECDSA 签名即使摘要和 CRC 正确也会返回 `invalid`；篡改镜像摘要或无 signature sector 分别得到 `invalid`/`not-found`。FirmwareManifest 把 signature block 的公钥 SHA-256 与包内 `espefuse` summary 的 `SECURE_BOOT_DIGEST` 做 match/mismatch/unavailable 对照并记录 `matching_pairs`；mismatch 另产生 `secure_boot_v2_image_public_key_digest_mismatch`。应用 `secure_version` 还会与 eFuse `SECURE_VERSION` 做 below/satisfied/unavailable 对照；低于最低版本产生 `secure_boot_image_secure_version_below_efuse`。`signature_authenticity`、顶层 `security.trust_root.status` 和 `security.anti_rollback.status` 都固定为 `not-verified`，因为包内 summary 是自报数据，不是 live eFuse read，bootloader 也未执行。当前 Secure Boot fixture `26/26` checks。该结果证明 RSA-PSS 与 ECDSA P-192/P-256/P-384 数学签名、镜像摘要、包内公钥摘要和 secure-version 对照自洽，但不证明 summary 来源、公钥/设备 trust root、ROM/bootloader 安全启动或 anti-rollback 执行、Flash Encryption、生产 key、真机或 RF | [`secure-boot-image.json`](../tests/firmware/evidence-2026-10-25-secure-boot-image.json)、[`run_test.py`](../tests/firmware/secure_boot_image/run_test.py)、[`firmware_analysis.py`](../platform/tools/firmware_analysis.py)、[`firmware_manifest.py`](../platform/tools/firmware_manifest.py) |
| Worker-local unified companion partition fence | 三个独立 privileged Linux Docker 运行均在 worker namespace 内启动 central Device Service、worker-local `qemu-unified` Device Service 和 8 MiB StickS3 unified firmware。partition 前要求同一 session 出现 HTTP fixture request、BLE `BLE_BUMBLE_PASS` 和非空 pcap；断网后 attempt 1 被 lease fence，QEMU PID/HTTP fixture/BLE peer 全部停用，BLE PID 消失，首轮 pcap summary `PASS`；attempt 2 启动新 unified session，再次完成 HTTP/BLE/pcap 与 terminal `PASS`。三轮均 `30/30` checks，source revision/worktree、runner/QEMU/firmware/tool hashes 一致，namespace/service/runtime cleanup 完成；平台测试 `447/447`、文档契约 `33/33`、Node `2/2`，CI `40163651476` 的 `platform-contracts` 与 `network-namespace-policy` 均 PASS。该证据关闭 worker-owned QEMU process 和 `qemu-unified` companions/pcap 的 partition fencing；QEMU 内 guest/controller 内部状态、worker 未拥有的外部 side effect、物理跨主机和真机仍 `NOT RUN` | [`partition-fencing-unified-3x.json`](../tests/network/worker_partition_fencing/evidence-2026-10-25-partition-fencing-unified-3x.json)、[`run_test.py`](../tests/network/worker_partition_fencing/run_test.py)、[`summarize_runs.py`](../tests/network/worker_partition_fencing/summarize_runs.py)、[`CI 40163651476`](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/40163651476) |
| Code/document freshness reconciliation | 顶层 README 压缩为当前能力摘要；`project-status` 增加当前工作/下一门禁/不可继承边界；Backlog 删除已完成流水并保留开放项；网络与 worker 专题统一区分 worker-owned QEMU process、QEMU guest/controller、`qemu-unified` companion 和外部 side effect。自动快照新增文档职责分布及落后于事实日期的非历史页候选；文档契约新增索引重复链接、权威页重复长行和审计结构检查；清理 `qemu_profiles.py` 无占位符 f-string 与 `sd_image.py` 未使用变量。平台测试 `447/447`、文档契约 `33/33`、Node `2/2`，coverage/catalog/profile/snapshot、Ruff `E9/F`、compileall 和 `git diff --check` PASS；CI `40162500104` 的 `platform-contracts` 与 `network-namespace-policy` 均 PASS。该结果只校准代码入口、契约和文档事实，完整功能矩阵、QEMU guest 内部 side-effect fence、物理跨主机与真机仍 `NOT RUN` | [`project-status.md`](project-status.md)、[`project-backlog.md`](project-backlog.md)、[`project-snapshot.md`](project-snapshot.md)、[`test_docs_consistency.py`](../platform/tests/test_docs_consistency.py)、[`CI 40162500104`](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/40162500104) |
| Worker lease ownership fencing | Queue 在 lease 过期、worker stale/stop 或 generation 变化后重新入队；下一次 claim 生成不同 `lease_id`。旧 lease 的 heartbeat/result 被 `409 job_lease_mismatch` 拒绝，不能覆盖新 claim。真实 `DeviceService` HTTP 契约验证旧 result `409`、新 result `completed`；`WorkerAgent` 单测在 job heartbeat 409 后打断 evidence wait、DELETE worker-local runtime session、写本地 `lease_fenced=true` FAIL，并完全不调用中央 result API。该证据关闭 queue result 与 worker 可达本地 runtime 的 fencing；断网远端进程、外部网络 side effect、物理跨主机和真机仍 `NOT RUN` | [`test_worker_queue.py`](../platform/tests/test_worker_queue.py)、[`test_worker_agent.py`](../platform/tests/test_worker_agent.py)、[`test_device_service.py`](../platform/tests/test_device_service.py)、[`worker_queue.py`](../platform/tools/worker_queue.py)、[`worker_agent.py`](../platform/tools/worker_agent.py) |
| Worker network-partition side-effect fencing | 两个独立 Linux namespace 运行真实 central Device Service、`WorkerAgent` 和 worker-local runtime。廉价 lane 先用 600 秒 child process；nftables 只 drop worker→control TCP，本地 runtime 仍可达。heartbeat socket timeout 现在受剩余 control recovery budget 限制；约 2 秒内 heartbeat 失败、`lease_fenced=true`、runtime DELETE、process reap、worker 不提交 stale result。中央 5 秒 lease 到期重排，网络恢复后第二个 worker 以 attempt 2 完成 PASS。真实 QEMU lane 在 worker namespace 运行 Device Service、上传完整 StickS3 image、启动真实 `qemu-system-xtensa`；同样断网后首轮 QEMU PID 被 reap，attempt 2 启动新 QEMU 并完成 PASS。两个 lane 各 `3/3 PASS`、`18/18` checks，QEMU/firmware/tool hashes 无漂移，namespace/process 清理。该证据关闭 worker-owned OS process 与 worker-local QEMU process side effect；QEMU 内 guest/device side effect、未被 worker 拥有的外部网络 side effect、物理跨主机和真机仍 `NOT RUN` | [`partition-fencing-3x.json`](../tests/network/worker_partition_fencing/evidence-2026-10-25-partition-fencing-3x.json)、[`partition-fencing-qemu-3x.json`](../tests/network/worker_partition_fencing/evidence-2026-10-25-partition-fencing-qemu-3x.json)、[`runtime_fixture.py`](../tests/network/worker_partition_fencing/runtime_fixture.py)、[`run_test.py`](../tests/network/worker_partition_fencing/run_test.py)、[`test_worker_agent.py`](../platform/tests/test_worker_agent.py) |
| Core2 8 MiB PSRAM and upper-bank MMU | `m5core2` machine 的 default/QOM 从 4 MiB 提升为 8 MiB，并模型化 PSRAM MMU 的 128 个 32 KiB DRAM1 页；普通 ESP32 heap 仍是 4 MiB 直接映射窗口。独立 ESP-IDF `esp_himem` probe 通过真实 `/api/v1` 运行 3 个 lease：每轮把两个不同 upper physical blocks 依次映射到同一个虚拟 32 KiB 窗口并反向读回，`physical_himem_bytes=4,456,448`、reserve `262,144 B`、QOM `8,388,608 B`，无 mismatch/failure marker。若 MMU 被忽略，后写块会覆盖前块并使反向校验失败。该结果是 virtual-device validation，不证明物理 PSRAM/cache timing 或真机 | [`core2-himem-bank-switch-3x.json`](../tests/firmware/core2_psram_himem/evidence-2026-10-25-core2-himem-bank-switch-3x.json)、[`app_main.c`](../tests/firmware/core2_psram_himem/main/app_main.c)、[`run_test.py`](../tests/firmware/core2_psram_himem/run_test.py)、[`0030 patch`](../patches/qemu-m5stack-peripherals/0030-core2-eight-mib-psram.patch) |
| Core2 8 MiB QOM unified sustained stress | 同一 `core2-native-hci` soak 镜像运行 3 个独立 artifact-bound lease，每轮 120 秒。QOM PSRAM device 为 `8,388,608 B`；普通 4 MiB DRAM1 heap 上分配 `1 MiB` bytearray，各完成 35/35/35 次全缓冲校验（累计 `105 MiB`）、30 次受控 HTTP、10 次公网 recheck。每轮 active BLE、HLI `45/45`、frame、QOM、pcap、evidence、bounded TCG 和 cleanup 全 PASS，firmware/ELF/QEMU/tool hashes 无漂移。物理 PSRAM/cache timing、RF 和真机仍 `NOT RUN` | [`core2-psram-sustained-8m-3x120.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-psram-sustained-8m-3x120.json)、[`run_service_5x.py`](../tests/uiflow2/core2_native_hci/run_service_5x.py)、[`device_service.py`](../platform/tools/device_service.py) |
| Core2 2×120s staggered concurrent leases | 同一 `core2-native-hci` 固件/ELF/QEMU 同时运行两个 artifact-bound lease，启动错峰 `30s`，最大并发 session 数为 `2`。前两个对照先分别暴露共享宿主 HTTP 端口冲突和无错峰冷启动第二个 guest 在 `ble_hs_hci_process_ack` 的 LoadProhibited；随后 Device Service 为 Core2 native-HCI 使用 per-session QEMU `guestfwd` HTTP，runner 增加 `--concurrency/--stagger-seconds` 和真实 session-interval overlap 证据。最终 `2/2 PASS`：两轮均各自完成 WiFi、公网 DNS/HTTP、active BLE GATT、30+ 次 `1 MiB` PSRAM sweep、frame/QOM、pcap、bounded TCG、evidence 和 cleanup，HLI `45/45`，无 panic；frame/QOM 一致。该历史记录只覆盖 30 秒错峰后的稳态并发；同时冷启动的后续结论见同日 `guest-object preallocation` 行 | [`core2-concurrent-2x120-stagger30.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-2x120-stagger30.json)、[`shared-port failure`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrency-http-port-collision-fail.json)、[`simultaneous-start failure`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrency-simultaneous-start-fail.json)、[`unified_http_guestfwd.py`](../platform/tools/unified_http_guestfwd.py)、[`run_service_5x.py`](../tests/uiflow2/core2_native_hci/run_service_5x.py) |
| Core2 no-stagger extended GATT timeout | extended BLE exchange 把 Bumble GATT request 和 notification timeout 从 `10/15s` 提升到 `30s`；第一对同时冷启动 lease 达到 `2/2 PASS`，每轮仍有 WiFi、公网、NUS GATT、PSRAM、frame/QOM、pcap、bounded TCG 和 evidence。扩展为四个 lease 后结果为 `3 PASS / 1 FAIL`：失败轮仍完成 `45/45` HLI posts/consumed，WiFi/公网、PSRAM、frame/QOM、pcap 和 evidence 也通过，但 `hli-errors=3` 使 aggregate FAIL。该历史结果证明 timeout 只能改善等待预算；后续 `0007` 和 `0008` 分别处理 valid queue 与投递延迟 | [`core2-concurrent-2x120-simultaneous-timeout30-pass.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-2x120-simultaneous-timeout30-pass.json)、[`core2-concurrent-4x120-hli-errors-fail.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-4x120-hli-errors-fail.json)、[`ble_probe.py`](../platform/tools/ble_probe.py)、[`device_service.py`](../platform/tools/device_service.py) |
| Core2 no-stagger HLI valid-queue gate | `0007` 在 `esp32_native_hci_schedule_hli()` 中要求最近一次 `observe_hli()` 已观察到有效 guest scheduler/meta queue；未 ready 时保持 packet pending，而不是安排一次会递增 `hli-errors` 的投递。同一固件、ELF、QEMU 和工具哈希下，首批四个无错峰 lease 为 `4/4 PASS`，每次 `45/45` HLI、`hli-errors=0`、队列清空。独立四 lease 复核没有复现 HLI counter 错误，但首个并发批仍有一个 guest 在 `ble_hs_hci_process_ack` LoadProhibited；该历史失败随后由 `0008` object preallocation 修复 | [`core2-concurrent-4x120-simultaneous-pass.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-4x120-simultaneous-pass.json)、[`core2-concurrent-4x120-simultaneous-confirm-fail.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-4x120-simultaneous-confirm-fail.json)、[`0007 patch`](../patches/qemu-core2-native-hci/0007-esp32-native-hci-require-valid-guest-queue.patch)、[`run_service_5x.py`](../tests/uiflow2/core2_native_hci/run_service_5x.py) |
| Core2 no-stagger guest-object preallocation | Packet trace 证明旧路径中 Bumble 在约 `4.6ms` 内返回 Command Status，但 ACL FIFO head 阻塞 HLI 约 `3.660s`，超过 NimBLE `2s` command-ack budget。`0008` 在 CPU0 idle 时用真实 guest allocator 保留 2 个 event buffer 和 2 个 ACL mbuf；繁忙时直接填 `os_mbuf`/event 并投递真实 HLI callback，不使用 fake ACK。两批独立 `4×120s` 无错峰门禁各 `4/4 PASS`，合计 `8/8`；每 lease 36 events/9 ACLs 全部 fast path、2+2 spare objects、HLI `45/45`、errors/reset/panic 为 0。trace Command Status 接收→HLI 降至约 `0.328s`。只证明当前双实例虚拟 workload，不是物理 controller/RF | [`prealloc pass A`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-4x120-prealloc-pass-a.json)、[`prealloc confirm B`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-4x120-prealloc-confirm-pass-b.json)、[`latency comparison`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-hli-preallocation-latency.json)、[`0008 patch`](../patches/qemu-core2-native-hci/0008-esp32-native-hci-preallocate-hli-objects.patch) |
| Core2 three-instance no-stagger concurrency | 三实例同时冷启动首先以 `0/3 FAIL` 暴露 Device Service 固定 `40s` BLE peer scan 窗口早于约 `55s` 的 guest BLE 初始化退出；peer 关闭 socket 后才出现 HCI reset/timeout，不是 guest panic。peer scan 现按 session readiness 计算 `min(120s, max(40s, ready_timeout-10s))`，与 `30s` GATT operation timeout 分离。下一轮 `1 PASS / 2 FAIL` 已完成全部 HCI/GATT/网络数据面，但两个 lease 只完成 29 次 sweep，旧 `hold/4=30` 阈值过紧；sweep 下限改为保守 `hold/5=24`，仍要求连续 sweep、heartbeat、HTTP 和公网 recheck。最终两批独立三实例 `3×120s` 各 `3/3 PASS`，合计 `6/6`；每个 PASS lease 完成 29–30 次 `1 MiB` PSRAM 全缓冲校验、HLI `45/45`、36 events/9 ACLs、WiFi/公网/GATT/frame/QOM/pcap/evidence，errors/reset/panic 为 0。pass A 的 attempt 1 记录一次启动期 prealloc allocation failure，但随后恢复 2/2 spare depth，36/9 packets 全 fast path 且 45/45 投递成功；该计数作为启动诊断保留，不代表最终对象缺失。该结果关闭当前三实例 virtual-device workload，不外推到更多实例、物理 controller/PSRAM/cache 或真机 | [`peer scan failure`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-3x120-peer-timeout-fail.json)、[`sweep calibration failure`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-3x120-scan120-threshold-fail.json)、[`pass A`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-3x120-pass-a.json)、[`confirm B`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-3x120-confirm-pass-b.json)、[`ble_runtime_limits.py`](../platform/tools/ble_runtime_limits.py) |
| Core2 four-instance no-stagger concurrency | 四个 `qemu-unified/core2-native-hci` lease 在零错峰下同时冷启动 120 秒，最大并发 session 数为 `4`，结果为 `1 PASS / 3 FAIL`。attempt 2 的 WiFi/公网/GATT/PSRAM/frame/QOM/pcap 均完成，但 QOM 记录 `hli-errors=1`、`hli-prealloc-failures=2`，因此 aggregate health 正确为 FAIL。attempt 3/4 在 `UNIFIED_CORE2_READY` 前先出现 NimBLE HCI ACK timeout/process error，反复 `LoadProhibited @ 0x402630cc`；地址符号化为 `ble_hs_hci_process_ack()` 的 `l_ble_hs_hci_ack->opcode` 读取（`ble_hs_hci.c:495`），reboot 后再出现 `PC=0` 是次生故障。四个 attempt 均保留完整 evidence ZIP/tool hashes；该结果把“大于三实例”从 `NOT RUN` 改为已执行开放项，不覆盖物理 controller/PSRAM/cache 或真机 | [`4-way failure`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-4x120-prealloc-4way-fail.json)、[`run_service_5x.py`](../tests/uiflow2/core2_native_hci/run_service_5x.py)、[`0008 patch`](../patches/qemu-core2-native-hci/0008-esp32-native-hci-preallocate-hli-objects.patch) |
| Core2 four-instance expanded HLI reserve | 四实例首批失败后，Bumble peer H4 日志证明 Reset/Read Local Version 等命令的 Command Complete 已正常从 controller 返回，差异发生在 QEMU HLI 注入侧。`0008` 的 2 event buffer 会被四条并发 guest 启动命令 burst 耗尽，而 CPU0 在等待 ACK 时没有新的 idle safe point；`0009` 将真实 guest preallocation reserve 扩为 8 event/4 ACL。两批独立四实例 `4×120s` 均 `4/4 PASS`，合计 `8/8`，firmware/ELF/QEMU/tool hashes 绑定，且 `input_assets_unchanged_during_run=true`。每 lease 完成 WiFi、公网、NUS GATT、32 次 `1 MiB` PSRAM 全缓冲校验、frame/31-node QOM/pcap/evidence，QOM 结束 depth `8/4`、HLI `45/45`、36 events/9 ACLs、errors/reset/panic 为 0。首批 attempt 2 保留 2 次 transient refill failure，最终补满且无 HCI error；确认批为 0。`0009` 源码构建的 QEMU `0e1165fb…` 同时通过 Core2 六例外设组 `6/6`、`24/24` checks，全部单次无 retry。该结果关闭当前 `4×120s` 四实例 virtual-device 边界，不覆盖五实例、bit-exact controller、物理 PSRAM/cache 或真机 | [`pass A`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-4x120-prealloc8x4-pass-a.json)、[`confirm B`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-concurrent-4x120-prealloc8x4-confirm-pass-b.json)、[`0009 group`](../tests/uiflow2/evidence-2026-10-25-core2-0009-device-group.json)、[`0009 patch`](../patches/qemu-core2-native-hci/0009-esp32-native-hci-expand-hli-preallocation.patch) |
| Core2 8 MiB device-group compatibility | 同一 `m5core2` QEMU device group 在 CLI `-m 0` / QOM 8 MiB 配置下以无 retry 的 6 个 case、24 个检查全部 PASS：显示/触摸/RTC/电源键、NS4168/I2S DMA、SPM1423/I2S RX、INA3221、MPU6886 和 AXP192。该回归用于确认 memory/MMU 模型改动没有破坏既有板级路径；物理 PSRAM/cache timing 与真机仍 `NOT RUN` | [`core2-psram-device-group.json`](../tests/uiflow2/evidence-2026-10-25-core2-psram-device-group.json)、[`run_peripheral_matrix.py`](../tests/uiflow2/run_peripheral_matrix.py) |
| Worker QEMU across Docker containers | 三个独立运行均在 user-defined Docker bridge 上启动 central 与 worker 两个容器。central 容器保存 durable queue/directory；worker 容器启动独立 runtime Device Service 并创建真实 StickS3 QEMU session。每轮均完成注册、submit/claim、双 heartbeat、terminal `completed/PASS`、`execution_plane=worker-local`、source/normalized firmware/QEMU 三哈希、manifest/serial/QOM evidence、QEMU reap、token 不落日志以及 container/bridge cleanup。两次早期失败分别保留为容器网络未通与宿主绝对 QEMU 路径泄漏；修复后三个当前实现哈希一致的运行全部 PASS。该结果是两个独立容器共享 one Docker daemon 的 virtual-device validation，不是物理跨主机、进程迁移、NAT discovery 或 RF/真机 | [`cross-container-qemu-3x.json`](../tests/network/worker_cross_container/evidence-2026-10-25-cross-container-qemu-3x.json)、[`run_test.py`](../tests/network/worker_cross_container/run_test.py)、[`summarize_runs.py`](../tests/network/worker_cross_container/summarize_runs.py)、[`Dockerfile`](../tests/network/worker_cross_container/Dockerfile) |
| Firmware guest CNAME lifecycle | 三个独立 Device Service lease 均使用同一 stock StickS3 UIFlow2 probe、`qemu-wifi/uiflow2-sticks3-wifi`、Linux private namespace 和 controlled DNS。每轮 guest 查询 `alias.cname.test`，resolver 返回 CNAME→`origin.cname.test`→`10.0.2.2`；guest 完成 18080 HTTP/1.0 200，未允许名称得到 NXDOMAIN，未允许 18081 端口被阻止。resolver/HTTP fixture/pcap/isolation 文件位于同一 evidence ZIP，session stop 后 QEMU reap、DNS/HTTP close 和 namespace cleanup 全 PASS；三次 probe/QEMU/service/sandbox hash 一致。两次 pre-guest 启动失败分别定位为 DNS record 二次规范化与 QEMU ROM 目录缺失，均保留为服务启动诊断而非固件 FAIL。该结果是 virtual-device validation，不证明 public DNS/DNSSEC、RF 或真机 | [`cname-guest-lifecycle-3x.json`](../tests/network/cname_guest_lifecycle/evidence-2026-10-25-cname-guest-lifecycle-3x.json)、[`run_test.py`](../tests/network/cname_guest_lifecycle/run_test.py)、[`summarize_runs.py`](../tests/network/cname_guest_lifecycle/summarize_runs.py)、[`test_device_service.py`](../platform/tests/test_device_service.py) |
| Controlled DNS CNAME chain | 本地 controlled resolver 对两跳 exact-terminal alias 返回 A response `2 CNAME + 1 A`，对 CNAME query 返回两条 CNAME，并对 domain-suffix terminal 返回 `1 CNAME + 1 A`；未知名称保持 NXDOMAIN。结构化 log 记录 chain、terminal 和最终 exact/suffix rule；cycle、uncontrolled terminal、越权 alias、exact/domain owner 冲突均被拒绝。单元测试另锁定最多 8 跳包含边界与 9 跳拒绝。该结果是 resolver-data-plane validation；同 guest 固件跟随 CNAME 后完成 TCP/HTTP、namespace isolation、public DNS/DNSSEC、RF 和真机均未由本证据覆盖 | [`evidence-2026-10-25-controlled-cname-chain.json`](../tests/network/dns_cname_chain/evidence-2026-10-25-controlled-cname-chain.json)、[`run_test.py`](../tests/network/dns_cname_chain/run_test.py)、[`test_network_sandbox.py`](../platform/tests/test_network_sandbox.py)、[`test_device_service.py`](../platform/tests/test_device_service.py) |
| Public macOS runtime bundle | 复现 issue #1 的两个核心事实：`da100c90` 对公网 GitHub API 返回 422；公开 tag + zqqf16 v0.1.0 五补丁 + stopwatch patch 后，multiboard 与 peripherals 均因共享文件前像不同而失败。C6 `febae182...` 本身可公开访问，issue 中对此的笼统否定未复现。发布 `runtime-macos-arm64-2026.10.25`（71 MiB、SHA256 `735464…`）；在全新 public clone 中解压后，`sticks3` 与 `nesso-n1` 均 `backend_ready/creatable=true`，公开 StickS3 与 Nesso 固件分别取得 135×240 frame 并接受 key/touch。该 release 解决可执行运行时缺失，不是 clean-room 源码重建；一次 StickS3 QMP 启动超时保留为 residual service flake | [`evidence-2026-10-25-public-runtime-bundle.json`](../tests/firmware/evidence-2026-10-25-public-runtime-bundle.json)、[`runtime release`](https://github.com/m5agent/m5stack-esp-emulator/releases/tag/runtime-macos-arm64-2026.10.25)、[`issue #1`](https://github.com/m5agent/m5stack-esp-emulator/issues/1) |
| WebBurner part integrity | 合成的 3-segment WebBurner 包声明 size、SHA-256、SHA-1 和 MD5；importer 流式复算后 3/3 segment 记录 `status=verified`、算法集合 `[size,sha256,sha1,md5]` 与 `weak_digest=true`。负向用例覆盖 SHA-256 mismatch、size mismatch、非法 SHA-256、顶层/`integrity` 冲突声明和未知 integrity 字段，均在规范化前结构化拒绝。该结果是 static-manifest validation，不证明发布者签名、来源真实性、boot、网络、secure boot/Flash Encryption 或真机 | [`webburner-part-integrity.json`](../tests/firmware/evidence-2026-10-25-webburner-part-integrity.json)、[`run_test.py`](../tests/firmware/webburner_part_integrity/run_test.py)、[`test_firmware_manifest.py`](../platform/tests/test_firmware_manifest.py) |
| Core2 guest PSRAM sustained stress（历史基线） | `core2-native-hci` 通过真实 `/api/v1` 创建 3 个独立 artifact-bound lease，每个 120 秒。每轮 QOM 生效外部堆总量为 `4,194,304 B`，guest 分配 `1,048,576 B` bytearray，分别完成 35、35、36 次全缓冲校验，累计 `106 MiB`；每轮同时执行 10 次受控 HTTP、3–4 次公网 DNS/HTTP recheck，并保持 active BLE、34 节点 QOM、PNG frame、pcap、evidence 和 cleanup PASS。pcap 分别含 222、205、211 个包、53/46/48 flows 和 DHCP DORA；HLI `45/45`、errors/queue/panic 为 0。每轮 4 个资源采样的 RSS delta 为 `+656/+48/+112 KiB`；host-memory 结论只覆盖该 120 秒 workload。该历史基线后来由同日 8 MiB QOM/MMU 行取代；两者都不证明物理板载 PSRAM、cache timing、RF 或真机 | [`core2-psram-sustained-3x120.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-psram-sustained-3x120.json)、[`pcap summary`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-psram-sustained-3x120-pcap-summary.json)、[`main.py`](../tests/uiflow2/unified_core2/main.py) |
| Core2 guest PSRAM 600-second stress | 单 lease 600 秒完成 179 次 `1 MiB` 全缓冲校验（约 `179 MiB`）、51 次受控 HTTP 和 18 次公网 DNS/HTTP recheck。active BLE、HLI `45/45`、bounded TCG、34 节点 QOM、PNG frame、evidence 和 cleanup 全 PASS；pcap 为 `97,951 B`、912 packets、208 flows，含 DHCP DORA 与 `example.com` DNS。20 个 host RSS 采样 `327472→327824 KiB`（`+352 KiB`），phys footprint `246784→187392 KiB`；该 host-memory 结论只覆盖本 workload。仍是 `virtual-device validation`，不证明物理板载 `8 MiB`、cache/PSRAM 时序、RF 或真机 | [`core2-psram-sustained-1x600.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-psram-sustained-1x600.json)、[`pcap summary`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-psram-sustained-1x600-pcap-summary.json)、[`main.py`](../tests/uiflow2/unified_core2/main.py) |
| Core2 PSRAM threshold calibration failure | 首次 `3×120s` 运行中，第一个 lease 已 PASS 全部 guest 行为：35 次 PSRAM 全缓冲校验、10 次受控 HTTP、3 次公网 recheck、active BLE 和 bounded TCG 均正常，无 panic；但 runner 的 sweep 阈值乐观设为 `hold/3=40`，因此聚合结果 FAIL。该失败仅关闭测试阈值缺陷；阈值改为保守 `hold/4=30`，并增加 heartbeat 与最终计数器一致性检查后重跑 | [`core2-psram-sustained-threshold-fail-1x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-psram-sustained-threshold-fail-1x.json)、[`run_service_5x.py`](../tests/uiflow2/core2_native_hci/run_service_5x.py) |
| Core2 guest PSRAM initial path | 初始 `3×20s` 门禁每轮完成 6 次 `1 MiB` 校验（其中前 3 次用于初始 PASS），并保持 WiFi/公网/NUS GATT/frame/QOM/pcap/cleanup 同实例 PASS。该门禁证明 guest PSRAM 分配和读写路径；后续 `3×120s` sustained 证据取代其稳定性结论，原 evidence 保留为历史检查点 | [`core2-psram-guest-stress-3x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-psram-guest-stress-3x.json)、[`run_service_5x.py`](../tests/uiflow2/core2_native_hci/run_service_5x.py)、[`main.py`](../tests/uiflow2/unified_core2/main.py) |
| Bounded CIDR and controlled domain-set policy | Linux privileged Docker fixture 中，隔离 namespace 允许 `10.203.0.4/30` 内的 TCP 目标和精确 IPv6 目标，拒绝同一地址的未允许端口及 `/30` 外地址；IPv4/IPv6 均经 worker veth/NAT 重写，namespace 和 NAT table 清理完成，`22/22` checks PASS。单元契约另行验证 IPv4 `/16+`、IPv6 `/48+`、broad/special/mapped/SLiRP CIDR 拒绝、domain label boundary、exact/longest suffix 优先级，以及每个 domain answer 必须被 allowed endpoint 覆盖。该结果是 `linux-virtual-network-policy`，不是 guest 固件、任意公网域名解析、RF 或真机验证 | [`evidence-2026-10-25-cidr-dual-stack-docker-pass.json`](../tests/network/egress_allowlist/evidence-2026-10-25-cidr-dual-stack-docker-pass.json)、[`test_network_egress.py`](../platform/tests/test_network_egress.py)、[`test_network_policy.py`](../platform/tests/test_network_policy.py)、[`test_network_sandbox.py`](../platform/tests/test_network_sandbox.py) |
| Code/document reconciliation and CI | CIDR/domain policy 与代码地图、当前状态、Backlog 边界、OpenAPI `1.29.0`、网络方案和新鲜度断言对齐后，平台套件 `411/411 PASS`，文档契约 `22/22`，Node `2/2`，OpenAPI YAML、compileall、runtime coverage、peripheral catalog、QEMU profiles、project snapshot、selected Ruff 和 `git diff --check` 均通过。GitHub Actions run `40145733947` 在 `8c125fb` 上同时通过 `platform-contracts` 与本提交源码的 Linux `network-namespace-policy` job | [`project-status.md`](project-status.md)、[`code-map.md`](code-map.md)、[`validation-ledger.md`](validation-ledger.md)、[`CI 40145733947`](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/40145733947) |
| Core2 active-stop/recovery | `run_service_teardown.py` 通过真实 `/api/v1` 连续创建 3 个 `core2-native-hci` session；每个 session 在 BLE peer 仍处于 120 秒 linger 窗口、HTTP companion 仍运行时 DELETE。停止耗时 `0.359/0.222/0.154s`，三次均为 `stopped`/无错误、HTTP/BLE companion `terminated`、BLE/QEMU PID 回收、worker active lease 为 0；随后新 session 继续通过 frame/QOM、WiFi DHCP/HTTP、公网 DNS/HTTP、外部 NUS GATT、pcap 与 evidence。firmware/ELF/QEMU/runner/service/accelerator/limits 哈希在首 lease 前冻结且运行期无漂移。GitHub Actions run `40146597625` 在 `3621301` 上通过两个 job。该结果关闭 active-stop cleanup，不覆盖长时吞吐、其他停止时序、bit-exact controller 或物理 cache/PSRAM | [`core2-active-stop-recovery-3x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-core2-active-stop-recovery-3x.json)、[`run_service_teardown.py`](../tests/uiflow2/core2_native_hci/run_service_teardown.py)、[`CI 40146597625`](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/40146597625) |
| Image capability observation and mismatch | 公开 StickS3 Weather 镜像没有 sdkconfig；规范化完整 Flash 的前 `8 MiB` 全部扫描，观察到 low-confidence `wifi` (`esp_wifi_init`) 和 `display` (`lcd_panel_`, `m5gfx`)。required wifi + optional display 为 PASS；required camera 在 StickS3 上仍返回结构化 `unsupported_capability`，artifact hash 与正常导入一致。observed entry 固定 `source=image-signature`/`confidence=low`；required 未观察、observed 未声明和 observed 设备不支持均为 review warning，不能降级或替代 required hard mismatch。GitHub Actions run `40147212974` 在 `9ad3771` 上通过两个 job。该结果是 static-manifest validation，不证明运行态调用、boot、网络、安全执行或真机 | [`image-capability-observation.json`](../tests/firmware/evidence-2026-10-25-image-capability-observation.json)、[`run_test.py`](../tests/firmware/image_capability_observation/run_test.py)、[`CI 40147212974`](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/40147212974) |
| WebBurner capability review display | 真实 WebBurner 页面加载同一公开 StickS3 Weather Manifest；界面分别显示 `SDKConfig capabilities: none`、`Image observations: wifi (low: esp_wifi_init), display (low: lcd_panel_|m5gfx)`、`Image scan: SCANNED · 8.00 MiB / 8.00 MiB · complete`、`PASS` 和 5 条 `[warning:<code>]`。Node 契约验证纯渲染模块的 detected/observed/scan、issues 和 warning notice；未创建 Device Service session，未执行 QEMU/boot/网络，也不证明镜像运行时调用能力。GitHub Actions run `40147624694` 在 `e759777` 上通过两个 job | [`webburner-capability-display.json`](../tests/firmware/evidence-2026-10-25-webburner-capability-display.json)、[`webburner-capability-observation.jpg`](images/webburner-capability-observation.jpg)、[`firmware-report.js`](../platform/web/firmware-report.js)、[`CI 40147624694`](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/40147624694) |
| Core2 bounded TCG memory and evidence binding | macOS `vmmap` 把旧两小时 soak 的 host RSS 增长归因到未限容 TCG translation buffer，而不是 guest PSRAM。全部 Core2 路径改用 `tcg,thread=single,tb-size=128`；同固件 120 秒 active-BLE WiFi/公网/GATT/frame/pcap/HLI 复测 PASS，RSS `323600→323584 KiB`、phys footprint `214016→196608 KiB`。runner 把 accelerator 的 `bounded_tcg_cache` 设为必需检查，并在首 lease 前绑定 firmware/ELF/QEMU 与 runner/service/accelerator/BLE-limit 工具哈希 | [`hci4-tb128-hold120-1x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-tb128-hold120-1x.json)、[`qemu_accel.py`](../platform/tools/qemu_accel.py)、[`run_service_5x.py`](../tests/uiflow2/core2_native_hci/run_service_5x.py) |
| Core2 final bounded 7200-second hold | 1/1 artifact-bound lease PASS：launch firmware `4e1012…`、ELF、QEMU、runner、Device Service、accelerator 和 BLE limits 哈希无漂移；`bounded_tcg_cache`、frame/QOM `34`、WiFi/public DNS/HTTP、active NUS GATT、pcap `71967 B`、HLI `45/45`、active peer、evidence ZIP 和 cleanup 全部 PASS。240 个资源采样中 RSS `323536→252992 KiB`、phys footprint `250880→188416 KiB`；无 panic、dropped、queue、HLI error 或 peer close | [`hci4-active-ble-hold7200-tb128-artifact-bound-1x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-hci4-active-ble-hold7200-tb128-artifact-bound-1x.json) |
| Core2 121-cycle readiness budget failure | 首次 `121` 轮运行完成 `29` 个 scan/connect/NUS GATT/disconnect cycle 并开始第 `30` 轮，应用 READY、WiFi、公网和 frame 均通过，guest 无 panic，peer 无 GATT timeout；固定的 `180s` readiness 预算仍终止了 session。runner 与 Device Service 现共享 workload-aware 预算 `min(7200, 60 + cycles × (6 + delay))s`，`121` 轮/`2s` 延迟为 `1028s`。该失败只关闭等待预算缺陷，不关闭 121 轮功能门禁 | [`hci4-reconnect121-readiness-timeout-1x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-hci4-reconnect121-readiness-timeout-1x.json)、[`ble_runtime_limits.py`](../platform/tools/ble_runtime_limits.py)、[`test_ble_runtime_limits.py`](../platform/tests/test_ble_runtime_limits.py) |
| Core2 121-cycle accelerator sampling failure | 修复 readiness 后的 `121/121` 功能运行通过 WiFi/公网、NUS GATT、frame/QOM、pcap、evidence 和 HLI `3405/3405`，但 reconnect-only 路径没有进入 hold loop，QEMU accelerator 从未采样，形成 `bounded_tcg_cache` 假失败。runner 改为在 session 首次 running 时直接读取 live QEMU 命令；该失败仅关闭 harness 缺陷 | [`hci4-reconnect121-accelerator-sampling-fail-1x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-hci4-reconnect121-accelerator-sampling-fail-1x.json)、[`run_service_5x.py`](../tests/uiflow2/core2_native_hci/run_service_5x.py) |
| Core2 single-lease 121-cycle reconnect | 第一份 `1/1` artifact-bound lease PASS：requested `180s`、effective `1028s`；`tcg,thread=single,tb-size=128`、WiFi DHCP/HTTP、公网 DNS/HTTP、外部 NUS GATT、3710-byte frame、34 节点 QOM、pcap、evidence 和 cleanup 全部 PASS。HLI `3405/3405`、events 2316、ACLs 1089；errors、HLI/meta/TX queue、dropped、last-error、peer-close 和 panic 均为 0。该单份证据由下一行的三 lease 聚合扩展，不单独代表复现门禁 | [`hci4-reconnect121-1x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-hci4-reconnect121-1x.json) |
| Core2 three-lease 121-cycle reconnect | 三个独立 artifact-bound lease 均完成 `121/121`；firmware、ELF、QEMU 和 runner/service/accelerator/BLE-limit 工具哈希跨运行一致，drift 为空。每 lease frame/QOM、WiFi/公网、NUS GATT、pcap、evidence、cleanup、bounded TCG 与 HLI health 全 PASS；HLI `3405/3405`、events 2316、ACLs 1089，errors、queue、dropped、peer-close 和 panic 均为 0 | [`hci4-reconnect121-3x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-hci4-reconnect121-3x.json) |
| Public firmware artifact refresh invariant | 发现同一 public firmware ID/version ID 背后的 CDN BIN 可以变化，旧缓存不能代表当前制品。`user_firmware_matrix.py` 现在首次运行和 `--resume` 都重新解析公开版本并强制下载；结果键为 `device:firmware:sha256`，字节变化不会复用旧完成结果。单测同时覆盖首次选择与 resume rebind。后续 functional row 对同一批刷新字节执行了 Device Service | [`user_firmware_matrix.py`](../platform/tools/user_firmware_matrix.py)、[`test_user_firmware_matrix.py`](../platform/tests/test_user_firmware_matrix.py)、[`user-firmware-simulation-matrix.md`](user-firmware-simulation-matrix.md) |
| Refreshed public artifacts static snapshot | 当前 CDN 的 4 个刷新样本已绑定实际 SHA256、字节数、芯片、Flash、bootloader、分区、app descriptor 和 partition count；四个静态结构分析均 PASS。该记录保留当时 `STATIC_PASS / FUNCTIONAL_NOT_RUN` 检查点，没有继承旧的 21 样本功能结论 | [`refreshed-public-artifacts-static.json`](../tests/firmware/evidence-2026-10-25-refreshed-public-artifacts-static.json)、[`user-firmware-simulation-matrix.md`](user-firmware-simulation-matrix.md) |
| Refreshed public artifacts full manifest | 四个刷新 BIN 均通过 FirmwareManifest validation，并绑定 source SHA、normalized artifact SHA、manifest ID、review finding 数、URL/credential/encoded blob 摘要和文件系统状态。四项 static review 均为 `REVIEW_REQUIRED`；两个 sparse 样本的归一化全 Flash SHA 与下载源 SHA 不同。该 Manifest 检查点本身不声明功能结果 | [`refreshed-public-artifacts-manifest.json`](../tests/firmware/evidence-2026-10-25-refreshed-public-artifacts-manifest.json)、[`firmware-manifest.md`](firmware-manifest.md) |
| Refreshed public artifacts functional execution | 同一四个公开 BIN 经 Device Service 执行并绑定实际 source/normalized SHA、session、frame、input 和 serial digest：`2 PASS / 2 PARTIAL / 0 FAIL`。XiaoZhi 显示 128×128 配网 UI；EDC Book 显示 480×800 启动/续读页；OpenAI Voice Assistant 因 NVS user data 缺失返回 `app_main()` 并保持黑屏；CrossPoint 因通用 session 未挂载 initialized SD fixture，重复 SDMMC OCR `0x107` 后显示 SD card error，归类 `runtime_fixture_gap` 而非 firmware FAIL。Matrix PASS 仍只覆盖 frame/input/runtime 层 | [`evidence.json`](../tests/firmware/evidence-2026-10-25-refreshed-four-functional/evidence.json)、[`user_firmware_matrix.py`](../platform/tools/user_firmware_matrix.py)、[`test_user_firmware_matrix.py`](../platform/tests/test_user_firmware_matrix.py) |
| Refreshed public artifacts with SD MBR fixture | 同一四个公开 BIN 加上内容寻址的 64 MiB FAT32+MBR SD fixture 后为 `3 PASS / 1 PARTIAL / 0 FAIL`。Device Service 把 fixture 复制到 session、重新校验 SHA 并以 writable `if=sd` 挂载；Matrix result key 包含 fixture SHA。CrossPoint 从无卡错误页进入 recent-books 主菜单并响应输入；XiaoZhi、EDC Book 保持 PASS；OpenAI Voice Assistant 仍因 NVS user data 缺失黑屏 | [`evidence.json`](../tests/firmware/evidence-2026-10-25-refreshed-four-functional-sd-mbr/evidence.json)、[`sd_image.py`](../platform/tools/sd_image.py)、[`device_service.py`](../platform/tools/device_service.py) |
| OpenAI first-boot NVS precondition | 公开 OpenAI AtomS3R BIN 的 24 KiB NVS 分区为全 `FF`，应用只读 `config/wifi_ssid`、`config/wifi_password`、`config/openaikey`。session-isolated NVS overlay 与 ESP-IDF generator 逐字节一致。Open fixture、正确 WPA2-PSK fixture 都在同一 BIN SHA 下取得 association、DHCP、`api.openai.com` DNS 与 TCP/443；WPA2 路径同时完成 M1-M4 和成对密钥 CCMP RX。错误密码 control 在 M2 MIC 被拒绝、reason 15 deauth、retry 且无 DHCP/HTTP。22/22 investigation checks PASS；真实 key/Realtime/audio、WPA3、group multicast、物理 RF 和硬件仍 `NOT RUN` | [`openai-nvs-precondition.json`](../tests/firmware/evidence-2026-10-25-openai-nvs-precondition.json)、[`run_test.py`](../tests/firmware/openai_nvs_precondition/run_test.py)、[`nvs_image.py`](../platform/tools/nvs_image.py)、[`device_service.py`](../platform/tools/device_service.py) |
| SHA-bound network-first review expectation | 通用 matrix v1 expectation 以 `device_id + firmware_id + sha256` 绑定审查意图，支持 UI、headless-serial 和 network-first；expectation digest、NVS/SD fixture SHA 进入结果键，明文 WiFi 密码被拒绝。公开 OpenAI BIN 使用 synthetic Open NVS 在 `runtime=qemu-wifi/profile=generic-observe` 完成 `wifi:connected`、DHCP、`api.openai.com` DNS、TCP/443 和 37-packet pcap；无需 UI frame 即按显式 marker/network 证据得到 PASS，session 以 `purge=0` 停止。voice、真实 key、Realtime/WebRTC、物理 WPA2/RF 和硬件仍 `NOT RUN` | [`network-first-review-expectation.json`](../tests/firmware/evidence-2026-10-25-network-first-review-expectation.json)、[`user_firmware_expectations.schema.json`](../platform/tools/user_firmware_expectations.schema.json)、[`user_firmware_matrix.py`](../platform/tools/user_firmware_matrix.py)、[`test_user_firmware_matrix.py`](../platform/tests/test_user_firmware_matrix.py) |
| S3 WPA2-PSK QEMU data plane | `runtime=qemu-wifi/profile=generic-observe` 在 ESP32-S3 上支持 Open/WPA2-PSK。Session-derived locally-administered MAC 同时写入 eFuse fixture 和 QEMU NIC；beacon/probe/assoc 广告 RSN，M1-M4 验证正确/错误密码，S3 radio RX 验证 CCMP 并提供 closed firmware 的 hardware-decrypted 布局。DHCP reply 以 pairwise-key 802.11 unicast 交付，guest 继续完成 DHCP、DNS 和 TCP/443。同一 patch 还通过 AtomS3R、StickS3、CoreS3 的 15/15 定向外设矩阵。`RUNTIME-05` 的 accepted virtual-device scope 已关闭；WPA3、group-key multicast、RF/PHY 和真机不在结论内 | [`openai-nvs-precondition.json`](../tests/firmware/evidence-2026-10-25-openai-nvs-precondition.json)、[`s3-wpa2-regression.json`](../tests/uiflow2/evidence-2026-10-25-s3-wpa2-regression.json)、[`0029-esp32s3-wpa2-psk-data-plane.patch`](../patches/qemu-m5stack-peripherals/0029-esp32s3-wpa2-psk-data-plane.patch)、[`test_device_service.py`](../platform/tests/test_device_service.py) |
| S3 WPA2 milestone regression | WPA2 patch 的 forward/reverse apply check 均 PASS；AtomS3R、StickS3、CoreS3 定向外设矩阵 `15/15 PASS`、无 retry。完整平台套件 `377/377 PASS`，文档契约 `20/20`，Node `2/2`；runtime coverage、peripheral catalog、QEMU profiles、project snapshot、selected Ruff 和 `git diff --check` 均 PASS。该结果只覆盖 virtual-device validation | [`s3-wpa2-regression.json`](../tests/uiflow2/evidence-2026-10-25-s3-wpa2-regression.json)、[`0029-esp32s3-wpa2-psk-data-plane.patch`](../patches/qemu-m5stack-peripherals/0029-esp32s3-wpa2-psk-data-plane.patch)、[`test_docs_consistency.py`](../platform/tests/test_docs_consistency.py) |
| Public firmware resume live refresh | 使用真实公开 metadata 与已存在 plan 执行 `--resume --plan-only`，四个样本全部重新下载、静态分析并重写 `refreshed_at`；SHA 与上一轮一致，未创建 Device Service session 或 QEMU。该结果验证 resume 数据面，不是固件功能结果 | [`public-resume-refresh-live.json`](../tests/firmware/evidence-2026-10-25-public-resume-refresh-live.json)、[`user_firmware_matrix.py`](../platform/tools/user_firmware_matrix.py)、[`user-firmware-simulation-matrix.md`](user-firmware-simulation-matrix.md) |
| IPv6 namespace cleanup evidence | runner 不再硬编码 `cleanup_completed`，改为读取 sandbox 实际 evidence，并联合校验 QEMU reap、DNS close 和 HTTP close；契约测试 PASS。该清理契约随后由下一行同一 guest 生命周期证据使用并关闭 | [`network_sandbox.py`](../platform/tools/network_sandbox.py)、[`ipv6_end_to_end/run_test.py`](../tests/network/ipv6_end_to_end/run_test.py)、[`test_network_sandbox.py`](../platform/tests/test_network_sandbox.py) |
| Guest IPv6 controlled AAAA + HTTP + denied-port | Linux arm64 private namespace 中，同一 UIFlow2 StickS3 test-build guest 通过 controlled resolver 取得 AAAA `FEC0::2`，完成 `/ipv6` HTTP 200，向 `fec0::2:18096` 的连接被 nftables 阻断；pcap 同时包含 allowed `18095` TCP 和 denied `18096` TCP，namespace/NAT、DNS/HTTP fixture 和 QEMU process 均清理完成。原厂 UIFlow2 仍未默认启用 IPv6 link-local | [`evidence-2026-10-25-ipv6-namespace-aaaa-http-pass.json`](../tests/network/ipv6_end_to_end/evidence-2026-10-25-ipv6-namespace-aaaa-http-pass.json)、[`uiflow2-sticks3-ipv6-test-build.patch`](../tests/network/ipv6_end_to_end/uiflow2-sticks3-ipv6-test-build.patch) |
| Worker control/runtime plane split | `WorkerAgent` 新增独立 `runtime_api` 与 `--runtime-service-url`：claim、worker/job heartbeat 和 terminal result 留在中央控制面，session create/wait/evidence/stop 全部发往执行面。单测验证控制 API 不收到任何 session 请求；真实 Linux namespace 的 no-QEMU control-plane 兼容路径在拆分后再次 `13/13 PASS`，token 未进入 server/worker 日志。该里程碑尚未启动 QEMU，执行面门禁由下一行取代 | [`worker_agent.py`](../platform/tools/worker_agent.py)、[`test_worker_agent.py`](../platform/tests/test_worker_agent.py)、[`control-runtime split smoke`](../tests/network/worker_cross_netns/evidence-2026-10-25-control-runtime-split-smoke.json) |
| Worker-local QEMU across network namespaces | central Device Service 和 worker-local runtime Device Service 分处两个 veth 连接的 Linux network namespace。worker 执行面上传并规范化 StickS3 镜像、启动真实 Linux arm64 QEMU、等待 running，再由 central service claim/heartbeat/result；source firmware、normalized artifact 和 QEMU SHA256 均绑定，manifest/serial/frame/QOM evidence 存在，token 不落日志，QEMU 与两个 namespace 均回收。18/18 checks PASS。QEMU 回收检查只认 `argv[0]` 的 `qemu-system-*`，修复了命令行参数含同名文字造成的假失败。该结果是一台主机上的两个 namespace，不声明物理跨主机 executor、自动发现、companion/evidence continuity 或生产多机调度 | [`worker-local-qemu-cross-netns-pass.json`](../tests/network/worker_cross_netns/evidence-2026-10-25-worker-local-qemu-cross-netns-pass.json)、[`run_test.py`](../tests/network/worker_cross_netns/run_test.py)、[`test_worker_cross_netns_paths.py`](../platform/tests/test_worker_cross_netns_paths.py) |
| Worker endpoint advertisement | `worker_agent.py --advertise-endpoint` 把无凭据 HTTP(S) 执行端点写入中央 worker directory；Linux veth fixture 从真实 `/api/v1/workers` 回读到该端点，连同认证、claim、heartbeat、result、cleanup 和 token redaction 共 `14/14 PASS`。这只证明静态注册，不证明自动发现或连接可达性 | [`endpoint-advertisement-smoke.json`](../tests/network/worker_cross_netns/evidence-2026-10-25-endpoint-advertisement-smoke.json)、[`worker_agent.py`](../platform/tools/worker_agent.py)、[`test_worker_agent.py`](../platform/tests/test_worker_agent.py) |
| Authenticated worker discovery | 真实 Device Service 广播 active-token HMAC 签名的 IPv4 multicast beacon；真实 `WorkerAgent --discover-control` 在无硬编码 URL 时发现 control plane、注册、heartbeat、停止并保留 worker history。错误 token 和 SIGHUP rotation 前旧 token 均无法发现/注册，rotation 后新 token 自动发现成功；token 不进入 beacon、service 或 worker 日志。未创建 Device Service session 或 QEMU。范围仅同一 multicast domain，NAT/跨子网和跨主机 executor 仍 `NOT RUN` | [`discovery-rotation-pass.json`](../tests/network/worker_discovery/evidence-2026-10-25-discovery-rotation-pass.json)、[`worker_discovery.py`](../platform/tools/worker_discovery.py)、[`test_worker_discovery.py`](../platform/tests/test_worker_discovery.py)、[`run_test.py`](../tests/network/worker_discovery/run_test.py) |
| Cross-subnet/NAT unicast discovery seed | privileged Linux fixture 建立 `10.213.2.0/24` worker 与 `10.213.1.0/24` control 两个独立 subnet，中间 router 开启 IPv4 forwarding 并 masquerade 到 control side。control-plane multicast announcer 存在但 beacon 不跨 router；worker 改用 reachable unicast seed，获取并验证同一 active-token HMAC beacon 后注册、heartbeat、停止。错误 token、rotation 前旧 token 均被拒绝；rotation 后新 token 通过 same seed 注册。control-side seed access log 只观察到 router `10.213.1.1`，证明 NAT 路径；token 不进入 beacon/log，runner/service/discovery 工具哈希无漂移，namespace、nftables 和进程全清理。三个独立运行 `3/3 PASS`、`23/23` checks。该证据是 virtual control-plane validation，不覆盖物理跨主机、无 reachable seed 的任意 NAT traversal、QEMU placement 或真机 | [`seed-nat-3x.json`](../tests/network/worker_discovery_seed/evidence-2026-10-25-seed-nat-3x.json)、[`worker_discovery_seed.py`](../platform/tools/worker_discovery_seed.py)、[`worker_discovery.py`](../platform/tools/worker_discovery.py)、[`run_test.py`](../tests/network/worker_discovery_seed/run_test.py) |
| Worker central-control-plane restart continuity | 两个真实 Device Service 分别作为 central control plane 和 worker-local runtime；worker claim job 后 central 停止并复用同一 state dir 重启，实测 downtime `2.2s`。第一次运行暴露 `runtime=qemu` 非网络 session 的 `nic` 未初始化并终止 QEMU；修复后 Worker 对 transient network failure 有界 retry，幂等重注册相同 instance/generation，原 `lease_id` heartbeat/result 收敛为 terminal `completed/PASS`；evidence ZIP 保留，runtime QEMU session 停止且进程回收。queue result 现保存 originating lease ID。该结果不覆盖 runtime service restart、跨主机进程迁移、companion 或真机 | [`initial-runtime-qemu-failure.json`](../tests/network/worker_control_restart/evidence-2026-10-25-initial-runtime-qemu-failure.json)、[`central-restart-pass.json`](../tests/network/worker_control_restart/evidence-2026-10-25-central-restart-pass.json)、[`worker_agent.py`](../platform/tools/worker_agent.py)、[`worker_queue.py`](../platform/tools/worker_queue.py)、[`run_test.py`](../tests/network/worker_control_restart/run_test.py) |
| Worker runtime-service restart continuity | Worker claim job 并启动真实 StickS3 QEMU 后，仅对 worker-local runtime Device Service 发 SIGKILL；QEMU 存活。`2.2s` 后同 port/state 新服务启动，按 PID start-time、QMP ownership 和 running 状态重新接管同一 session/PID。Worker 对已知 session 的 status/evidence/stop 做有界 transient retry；原 job/lease 最终 `completed/PASS`，evidence ZIP 含 manifest/serial，runtime session stopped、PID released、QEMU reaped。Session create 的独立 idempotency 证据见下一行；跨主机迁移和 companion/BLE 仍 `NOT RUN` | [`runtime-restart-pass.json`](../tests/network/worker_runtime_restart/evidence-2026-10-25-runtime-restart-pass.json)、[`worker_agent.py`](../platform/tools/worker_agent.py)、[`device_service.py`](../platform/tools/device_service.py)、[`run_test.py`](../tests/network/worker_runtime_restart/run_test.py) |
| Worker unified companion continuity | Trusted-host `uiflow2-sticks3-unified` session 在 BLE 初次 PASS、HTTP generation 1 已持久化后仅 SIGKILL runtime Device Service。新服务保持同一 QEMU PID，并通过 PID/start-time/command-SHA256 校验 adopt 原 BLE peer；HTTP fixture 在 profile port 重建为 generation 2。触发后，同一 peer 完成 GATT cycle 2，guest 发起第二次 `/unified` 请求并输出 `UNIFIED_STICKS3_HTTP_RECHECK_PASS`。Worker 通过有界 `evidence_delay_seconds` 等待最终状态后再取 evidence；原 job/lease `completed/PASS`，ZIP 含两代 HTTP、BLE continuity、serial、network/pcap，QEMU 和 companion 均清理，26/26 checks PASS。仅同一主机 virtual-device；namespace/Tab5/cross-host companion 与真机仍 `NOT RUN` | [`runtime-companion-continuity-pass.json`](../tests/network/worker_runtime_restart/evidence-2026-10-25-runtime-companion-continuity-pass.json)、[`README.md`](../tests/network/worker_runtime_restart/README.md)、[`ble_probe.py`](../platform/tools/ble_probe.py)、[`worker_agent.py`](../platform/tools/worker_agent.py)、[`device_service.py`](../platform/tools/device_service.py) |
| Session-create idempotency | 两个并发 `POST /sessions` 使用同一 caller key 和 canonical request，只创建一个 session/QEMU lease，两个响应返回同一 session ID；异请求复用 key 返回 `409 session_idempotency_conflict`。`session-idempotency.json` 只保存 key/request SHA 和 session ID，mode `0600`；service restart 后相同请求仍返回原 session。跨主机、跨 API token/tenant 的 idempotency 存储仍 `NOT RUN` | [`session-create-idempotency-pass.json`](../tests/network/session_idempotency/evidence-2026-10-25-session-create-idempotency-pass.json)、[`device_service.py`](../platform/tools/device_service.py)、[`worker_agent.py`](../platform/tools/worker_agent.py)、[`run_test.py`](../tests/network/session_idempotency/run_test.py) |
| Capability declaration consistency（历史检查点） | required/optional capability 归一化后若重叠，importer 与 manifest structure validation 均拒绝；未知 optional 产生 `unknown_optional_capability`，目标 profile 缺少 optional 能力产生 `unsupported_optional_capability` warning，不改变候选状态。required mismatch 仍返回结构化错误；`camera` on StickS3 的 required/optional 对照已保留。该检查点当时把 unknown required 作为 warning；其 fail-closed 语义已由 `2026-10-26` 顶部行取代，原始 evidence 不改写 | [`capability-consistency.json`](../tests/firmware/evidence-2026-10-25-capability-required-optional-consistency.json)、[`firmware_manifest.py`](../platform/tools/firmware_manifest.py)、[`test_firmware_manifest.py`](../platform/tests/test_firmware_manifest.py) |
| Capability declaration consistency | required/optional capability 归一化后若重叠，importer 与 manifest structure validation 均拒绝；未知 optional 产生 `unknown_optional_capability`，目标 profile 缺少 optional 能力产生 `unsupported_optional_capability` warning，不改变候选状态。required mismatch 仍返回结构化错误；`camera` on StickS3 的 required/optional 对照已保留 | [`capability-consistency.json`](../tests/firmware/evidence-2026-10-25-capability-required-optional-consistency.json)、[`firmware_manifest.py`](../platform/tools/firmware_manifest.py)、[`test_firmware_manifest.py`](../platform/tests/test_firmware_manifest.py) |
| Security evidence consistency | sdkconfig 与自报 eFuse summary 的 secure boot / Flash Encryption 状态现在做双向冲突检查：config on/eFuse off、config off/eFuse on、v1/v2 模式不一致，以及缺失 secure-boot/XTS key-purpose 都产生结构化 warning。eFuse 仍标记 `unverified`，不升级为真机安全 PASS | [`security-evidence-conflicts.json`](../tests/firmware/evidence-2026-10-25-security-evidence-conflicts.json)、[`firmware_manifest.py`](../platform/tools/firmware_manifest.py)、[`firmware-manifest.md`](firmware-manifest.md) |
| Radio capability detection | sdkconfig 现在把 Classic Bluetooth 与 IEEE 802.15.4/Zigbee 分别记录为 `classic-bluetooth` 和 `ieee802154`，不再把 Zigbee 构建开关当未知字符串或把 classic-only 直接等同于 BLE 数据面。目标 profile 缺失时仅产生 detected warning；这不证明 BLE/Zigbee code path 或 commissioning | [`radio-capability-detection.json`](../tests/firmware/evidence-2026-10-25-radio-capability-detection.json)、[`test_firmware_manifest.py`](../platform/tests/test_firmware_manifest.py)、[`firmware-manifest.md`](firmware-manifest.md) |
| Regression baseline | resume/SHA rebind 与 control/runtime plane split 后完整平台套件为 `351/351 PASS`；Node SHA256/upload client 测试 `2/2 PASS`；runtime coverage、peripheral catalog、QEMU profiles 和自动快照校验全部通过；Python fatal Ruff 与 touched-code `F401/F841` 检查也通过。结果只说明检查项通过，不是真机测量 | [`test_docs_consistency.py`](../platform/tests/test_docs_consistency.py)、[`project_snapshot.py`](../platform/tools/project_snapshot.py) |
| Repository reconciliation baseline | Core2 三 lease 121 轮、guest IPv6 namespace、refreshed firmware 和 session-isolated SD fixture 证据登记后，平台套件 `363/363 PASS`，文档契约 `19/19`，Node `2/2`；runtime coverage、peripheral catalog、QEMU profiles、project snapshot 和 compileall 均通过。GitHub Actions run `40127676353` 在 `437d417` 上成功，`network-namespace-policy` 与 `platform-contracts` 两个 job 均 PASS | [`project-status.md`](project-status.md)、[`test_docs_consistency.py`](../platform/tests/test_docs_consistency.py)、[`CI 40127676353`](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/40127676353) |
| Worker-local execution reconciliation baseline | 将 worker-local QEMU PASS 写回当前状态、Backlog、workstreams、API、code map、网络方案、服务架构和 service README 后，平台套件 `368/368 PASS`，文档契约 `19/19`，Node `2/2`；runtime coverage、peripheral catalog、QEMU profiles、project snapshot、compileall、`E9/F` Ruff 与 `git diff --check` 均通过。GitHub Actions run `40129610677` 在 `461d489` 上成功，`network-namespace-policy` 与 `platform-contracts` 两个 job 均 PASS；前一 run 的无-QEMU result-shape 差异由本次提交修复。文档测试同时锁定“一台主机的两个 namespace 已 PASS”和“物理跨主机 executor/reattach、自动发现、companion continuity 仍 NOT RUN” | [`project-status.md`](project-status.md)、[`validation-ledger.md`](validation-ledger.md)、[`project-snapshot.md`](project-snapshot.md)、[`test_docs_consistency.py`](../platform/tests/test_docs_consistency.py)、[`CI 40129610677`](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/40129610677) |
| NVS and QEMU WiFi model reconciliation baseline（历史） | 历史检查点：NVS partition fixture、任意 S3 `qemu-wifi/generic-observe`、OpenAI NVS 对照和当时仍开放的非空密码 gap 登记后，平台套件 `376/376 PASS`，OpenAI probe `13/13`。该行保留当时 `RUNTIME-05 OPEN` 的事实，当前状态已由上方正常/错误 WPA2 三组 Device Service 证据和 15/15 S3 regression 取代；不能把该历史 PASS 当作非空密码已通过 | [`openai-nvs-precondition.json`](../tests/firmware/evidence-2026-10-25-openai-nvs-precondition.json)、[`runtime-model-gap-register.md`](runtime-model-gap-register.md)、[`project-backlog.md`](project-backlog.md) |

## 2026-10-24

| 工作流 | 结果 | 证据 |
| --- | --- | --- |
| 代码与文档基线 | 动态测试/矩阵计数集中到 `project-status.md`；README、文档导航和工作流台账改为链接；设备 catalog 与 QEMU profile 增加日期/状态交叉校验，并修正 AtomS3R、PaperMono 旧元数据；该检查点为平台套件 `297/297 PASS`，后续当前总数仍只由 `project-status.md` 维护 | [`test_qemu_profiles.py`](../platform/tests/test_qemu_profiles.py)、[`test_docs_consistency.py`](../platform/tests/test_docs_consistency.py) |
| 文档结构与自动快照 | 新增 `project-snapshot.py`，从设备 catalog、QEMU profile、peripheral status、公开固件 evidence、runtime gap 和 Backlog Task 板生成项目快照；README、工作流、统一运行时契约、网络方案和适配矩阵移除重复动态事实，早期 bring-up 批次标为历史；修正 `FW-03` 的 6 台/18 样本旧计数为 7 台/21 样本。完整平台套件 `324/324 PASS`，`runtime_coverage`、`peripheral_catalog`、`qemu_profiles` 和 `project_snapshot --check` 均 PASS | [`project_snapshot.py`](../platform/tools/project_snapshot.py)、[`project-snapshot.md`](project-snapshot.md)、[`test_docs_consistency.py`](../platform/tests/test_docs_consistency.py) |
| 文件系统权限策略 | LittleFS/SPIFFS 每个文件记录 `permission_policy` 并明确 `unix_mode=not-recorded`；FAT 文件和目录记录原生 read-only/hidden/system/archive 属性；构造 read-only FAT 文件只标记属性存在，不升级成 POSIX ACL 或运行态不可变。Manifest schema 暴露 permission model/summary，运行态权限强制仍为 `NOT RUN` | [`filesystem-permission-policy.json`](../tests/firmware/evidence-2026-10-24-filesystem-permission-policy.json)、[`firmware_filesystems.py`](../platform/tools/firmware_filesystems.py)、[`test_firmware_analysis.py`](../platform/tests/test_firmware_analysis.py) |
| 包内源码许可扫描 | 对 `.c/.cc/.cpp/.h/.hh/.hpp/.py/.js/.mjs/.ts/.tsx` 执行有界 SPDX header 扫描，限制为 2048 文件、64 MiB 总计、单文件 2 MiB 和 64 KiB header；记录文件 SHA256、脱敏路径和声明，并纳入 `license_policy.source_code_declarations`。合成源码包含 MIT/Apache-2.0 与敏感路径脱敏，无 allowlist 时保持 `REVIEW_REQUIRED`；生成代码、包外 vendor 和法律结论未声明 | [`source-license-scan.json`](../tests/firmware/evidence-2026-10-24-source-license-scan.json)、[`firmware_manifest.py`](../platform/tools/firmware_manifest.py)、[`test_firmware_manifest.py`](../platform/tests/test_firmware_manifest.py) |
| Core2 legacy I2C 路由 trace | 同一 `UIFlow_Core2` public firmware 在 `m5core2` 上成功完成 AXP address `0x34` probe，并读出 chip id `0x4a`；随后 `disable_timer_interrupt()` 的下一事务发往 address `0x51`、`start_rc=1`（无 ACK），并在产生新的 address-`0x34` PMIC transaction 前返回 `I2C bus error (19)`。冻结 BM8563 qstr、RTC 地址和调用栈指向 legacy controller 到板级 I2C bus 的 routing/handoff 缺口；没有关闭 runtime gap | [`core2-axp-i2c-trace.json`](../tests/firmware/evidence-2026-10-24-core2-axp-i2c-trace.json)、[`core2-public-firmware-model-gaps.json`](../tests/firmware/evidence-2026-10-24-core2-public-firmware-model-gaps.json) |
| 网络隔离 | private net/mount namespace、fail-closed、controlled DNS、TLS/Host allowlist、200/403 与 pcap 联合 PASS | [`controlled-dns-pass.json`](../tests/network/tls_allowlist/evidence-2026-10-24-controlled-dns-pass.json) |
| Controlled DNS A/AAAA | 同一 allowlisted 名称的 UDP A、AAAA 查询分别返回类型和 payload 正确的记录；unknown name 返回 NXDOMAIN；A/AAAA decision log 与 invalid/unspecified/multicast/oversized record 拒绝契约 PASS。该行是 resolver 数据面基线；同 guest controlled AAAA 随后由 Linux namespace guest PASS 关闭 | [`controlled-dns-aaaa.json`](../tests/network/tls_allowlist/evidence-2026-10-24-controlled-dns-aaaa.json)、[`test_network_sandbox.py`](../platform/tests/test_network_sandbox.py) |
| Same-guest IPv6 TCP/HTTP with a test build | 专用 UIFlow2 StickS3 测试构建在 `IP_EVENT_STA_GOT_IP` 后创建 IPv6 link-local；同一 guest 通过 `AF_INET6` 向 `fec0::2:18095` 完成 HTTP/1.0 200，fixture 收到 `/ipv6`，pcap 记录同一条 site-local IPv6 TCP 双向流。evidence 绑定 base/probe/QEMU、test-build app/ELF 和 patch SHA256；该 direct 结果之后由 Linux namespace controlled AAAA/denied-port/cleanup PASS 扩展 | [`evidence-2026-10-24-guest-ipv6-direct-test-build-pass.json`](../tests/network/ipv6_end_to_end/evidence-2026-10-24-guest-ipv6-direct-test-build-pass.json)、[`uiflow2-sticks3-ipv6-test-build.patch`](../tests/network/ipv6_end_to_end/uiflow2-sticks3-ipv6-test-build.patch) |
| Exact IPv4/IPv6 egress | 独立 privileged Linux container 连续 `2/2 PASS`：worker namespace 经 IPv4/IPv6 default route 和 inner veth 到 upstream；允许地址/端口 200，两个拒绝端口和两个拒绝地址均超时；upstream 源地址证明 IPv4/IPv6 masquerade；nftables 默认 drop、IPv6 neighbor control、inner NAT/namespace 与 worker/upstream namespace 清理全部通过。同一 source commit 的 GitHub Actions `network-namespace-policy` job 再次 PASS，平台契约 job `336/336 PASS`。不是固件、公网或 IPv6 DNS 结论 | [`dual-stack-docker-pass.json`](../tests/network/egress_allowlist/evidence-2026-10-24-dual-stack-docker-pass.json)、[`dual-stack-github-actions-pass.json`](../tests/network/egress_allowlist/evidence-2026-10-24-dual-stack-github-actions-pass.json) |
| 错误密码 P0 | ESP32-S3 ESP-IDF guest 使用错误凭据后发生 6 次 auth/reject；无 DHCP、无 HTTP 进度；固件输出 `HTTP_TPUT_RESULT: FAILED (no IP in 20s)`，SoftAP 记录 wrong-password warning；`7/7` 负向检查同次 PASS | [`wrong-password-pass.json`](../tests/network/wrong_password/evidence-2026-10-24-wrong-password-pass.json) |
| DNS/UDP 数据面 | ESP32-S3 guest 完成 DHCP 和 DNS 解析，host peer 收到固定 UDP 载荷，guest 收到带前缀的同载荷回包；5/5 检查 PASS | [`dns-udp-pass.json`](../tests/network/idf_dns_udp/evidence-2026-10-24-dns-udp-pass.json) |
| FirmwareManifest 公共样本 | 公开 StickS3 Weather `2108939572843147265` 的 merged 与 WebBurner 三 segment 输入均规范化到同一 `8 MiB` artifact SHA256；camera-on-StickS3 返回结构化 `unsupported_capability`；Manifest 19 项、定向 service/security 6 项 PASS | [`public-manifest-web-conformance.json`](../tests/firmware/evidence-2026-10-24-public-manifest-web-conformance.json) |
| IP/端口 egress | nftables 默认 drop；允许/拒绝端口、允许/拒绝 IP、`1.1.1.1:80` veth/NAT、namespace/NAT 清理 PASS；TLS guest 在同一策略下 PASS | [`ip-port-pass.json`](../tests/network/egress_allowlist/evidence-2026-10-24-ip-port-pass.json) |
| Linux CI | Ubuntu runner 执行当时的 `236` 项平台测试和 fail-closed namespace/egress fixture；允许端点、拒绝目标、veth/NAT 与清理 PASS。该数字是历史证据，当前套件规模见项目当前状态 | [`github-actions-pass.json`](../tests/network/egress_allowlist/evidence-2026-10-24-github-actions-pass.json) |
| AP/radio loss | StickS3 guest 先 DHCP/HTTP；QOM `radio-enabled=false` 后扫描为 0，恢复后扫描为 1，同一 guest 再 DHCP 并完成 `/after` HTTP；pcap 含两组 DORA | [`radio-loss-pass.json`](../tests/network/reconnect_probe/evidence-2026-10-24-radio-loss-pass.json) |
| AP/radio loss 自动化回归 | 同一 `qemu-wifi` session 中 radio QOM `false→true`，扫描 `1→0→1`，两次 DHCP、前后 HTTP 200；pcap 含 2 组 DORA/OFFER/REQUEST/ACK 和两条受控 HTTP 流；16/16 checks PASS | [`radio-loss-recovery-pass.json`](../tests/network/reconnect_probe/evidence-2026-10-24-radio-loss-recovery-pass.json) |
| DHCP renewal | ESP-IDF guest 调用 `netifapi_dhcp_renew()`；pcap 出现初次 DORA 后的 `REQUEST/ACK`，地址保持并通过 HTTP | [`renewal-pass.json`](../tests/network/idf_dhcp_renewal/evidence-2026-10-24-renewal-pass.json) |
| 双设备 lab fabric | private namespace 内两台 StickS3 完成 DHCP；A→B TCP `19123` 请求/响应成功，两侧 pcap 均有双向 payload hash；宿主、公网、metadata、默认路由不可达，namespace 已清理 | [`two-guest-pass.json`](../tests/network/lab_fabric/evidence-2026-10-24-two-guest-pass.json) |
| 本地 worker lifecycle | 真实 StickS3 `qemu-wifi` lease：heartbeat、active lease、drain、活动会话保留、resume；强杀服务进程组后 generation 递增，旧 lease 标为 abandoned，会话恢复为 interrupted failed | [`worker-lifecycle-pass.json`](../tests/network/worker_lifecycle/evidence-2026-10-24-pass.json) |
| 远程 worker 注册目录 | 持久 identity/generation、stale 判定、live-instance 冲突、heartbeat/drain/stop、capability/结果上限、原子 `0600` 状态文件；HTTP 契约与 Bearer token 路径 PASS。该结果只证明目录 API，不证明 worker supervisor、调度或活动 QEMU 接管 | [`test_worker_directory.py`](../platform/tests/test_worker_directory.py)、[`test_device_service.py`](../platform/tests/test_device_service.py) |
| 远程 durable job queue | 幂等 submit/replay、capability matching、FIFO claim、identity-bound lease heartbeat、expiry retry、terminal result/cancel、worker stale/stop/generation 回收、持久重启恢复和 HTTP `/api/v1/jobs` 契约 PASS | [`queue-pass.json`](../tests/network/worker_queue/evidence-2026-10-24-queue-pass.json)、[`test_worker_queue.py`](../platform/tests/test_worker_queue.py)、[`test_device_service.py`](../platform/tests/test_device_service.py) |
| HTTP-only worker executor | 独立进程持久 generation、注册 worker、claim job、worker/job heartbeat、创建真实 StickS3 QEMU session、等待 running、下载 evidence ZIP/SHA256、`purge=0` 停止并提交 completed/PASS；live `1/1` PASS | [`executor-pass.json`](../tests/network/worker_executor/evidence-2026-10-24-executor-pass.json)、[`test_worker_agent.py`](../platform/tests/test_worker_agent.py) |
| Worker HMAC authentication | worker ID/instance/generation 派生 key；claim/heartbeat/result 需要 timestamp、nonce、body signature；unsigned claim `401`、body identity mismatch 与 replay 拒绝；启用 token 的真实 StickS3 job 仍 completed/PASS，live `1/1` PASS | [`executor-auth-pass.json`](../tests/network/worker_executor/evidence-2026-10-24-executor-auth-pass.json)、[`test_worker_auth.py`](../platform/tests/test_worker_auth.py) |
| Worker HTTPS/mTLS | 真实 Device Service 进程使用临时测试 PKI 启动 mTLS；TLS 1.3 协商、服务端证书校验、无可信客户端证书拒绝、有证书通过；Bearer + worker HMAC 保持，unsigned claim `401`，worker agent 注册/heartbeat/claim/stop over mTLS 退出 0；明文 HTTP 回退失败 | [`worker_tls/evidence-2026-10-24-tls-mtls-pass.json`](../tests/network/worker_tls/evidence-2026-10-24-tls-mtls-pass.json)、[`test_transport_security.py`](../platform/tests/test_transport_security.py) |
| Worker real QEMU job over mTLS | 在 mTLS 服务上上传并 compose 完整 StickS3 flash；签名 worker 领取 durable job，启动真实 QEMU session，下载 evidence ZIP，回查 SHA256 后提交 terminal `completed/PASS`，attempts=1，agent exit 0。该 job 不声明 unified board/network/UI PASS | [`worker_tls/evidence-2026-10-24-tls-mtls-qemu-job-pass.json`](../tests/network/worker_tls/evidence-2026-10-24-tls-mtls-qemu-job-pass.json) |
| Worker unified StickS3 job over mTLS | 通过 mTLS 上传并 compose unified StickS3 flash，签名 worker 在真实 `qemu-unified/profile=uiflow2-sticks3-unified` session 中完成 board/WiFi/BLE markers、network evidence、pcap、PNG frame、evidence SHA256 和 terminal `completed/PASS`，attempts=1 | [`worker_tls/evidence-2026-10-24-tls-mtls-unified-job-pass.json`](../tests/network/worker_tls/evidence-2026-10-24-tls-mtls-unified-job-pass.json) |
| Worker TLS/token rotation | 服务端和 worker 分别监听 A/B 临时 PKI 与 token 文件；原子替换后发送 `SIGHUP`。旧客户端 CA 身份和旧 master token 返回 `401`，新身份通过；worker 记录 `worker credentials reloaded`，再完成真实 QEMU job 的 `completed/PASS`、attempts=1 和 evidence SHA256 回查。只覆盖同主机 loopback 与新连接/后续请求，不声明零中断 draining | [`worker_tls/evidence-2026-10-24-security-rotation-job-pass.json`](../tests/network/worker_tls/evidence-2026-10-24-security-rotation-job-pass.json)、[`run_rotation_test.py`](../tests/network/worker_tls/run_rotation_test.py) |
| Worker rotation activity drain | 在 `SIGHUP` 前保留一个旧 token 的未完成 artifact 上传；服务先输出 drain marker，请求完成并返回 `201` 后才 reload。随后旧 CA/token 拒绝、新凭据完成真实 QEMU job；另有 gate 单元测试覆盖 active request 等待和 timeout 时保留旧配置。只覆盖同主机 loopback，不声明旧/新客户端重叠迁移 | [`worker_tls/evidence-2026-10-24-security-rotation-drain-job-pass.json`](../tests/network/worker_tls/evidence-2026-10-24-security-rotation-drain-job-pass.json)、[`test_transport_security.py`](../platform/tests/test_transport_security.py) |
| Worker credential bounded overlap | A/B previous token 与 client CA 同时启用时，旧客户端和新客户端、旧 token 和新 token 在第一阶段均可认证；worker 切到新身份后删除 previous 文件并再次 `SIGHUP`，旧 CA/token 最终拒绝，新凭据完成真实 QEMU job。客户端迁移为手工 staged，不声明自动化 fleet migration | [`worker_tls/evidence-2026-10-24-security-rotation-overlap-job-pass.json`](../tests/network/worker_tls/evidence-2026-10-24-security-rotation-overlap-job-pass.json)、[`test_worker_auth.py`](../platform/tests/test_worker_auth.py) |
| Worker generation-pointer fleet migration | Device Service 与两个独立 worker 实跑 A→A+B server-trust→B：先确认两 worker 均加载 A+B trust bridge，服务端进入 A/B overlap；原子替换单个 generation pointer 后，两 worker 在下一请求自动加载一致的 token/CA/client key 集合并写 secret-free receipt；两 worker 以 B 身份 heartbeat，移除 previous 后旧 TLS/token 拒绝。未逐个发送 worker `SIGHUP`；仍是同主机 loopback，不覆盖自动主机发现或跨主机迁移 | [`fleet-credential-migration-pass.json`](../tests/network/worker_tls/evidence-2026-10-24-fleet-credential-migration-pass.json)、[`run_fleet_migration_test.py`](../tests/network/worker_tls/run_fleet_migration_test.py)、[`test_worker_agent.py`](../platform/tests/test_worker_agent.py) |
| 本地 QEMU restart re-attach | 单元/契约覆盖 PID start-time、session QMP ownership、`query-status=running`、缺失 identity 与 stale start-time 拒绝；真实服务 SIGKILL 仅杀服务、保留 QEMU，同状态目录重启后接管同一 PID、generation 2 lease，停止时清理 QEMU，live `1/1` PASS | [`reattach-pass.json`](../tests/network/worker_reattach/evidence-2026-10-24-reattach-pass.json)、[`test_device_service.py`](../platform/tests/test_device_service.py) |
| Cross-namespace worker control plane | 真实 Device Service 与 `WorkerAgent` 分处两个 veth 连接的 network namespace；Bearer+worker HMAC 注册、capability job submit/claim、worker/job heartbeat、terminal completed、worker stop、token 不落日志和 namespace 清理均 PASS。fixture 明确 `qemu_started=false`、`device_session_created=false`；跨主机 QEMU executor/reattach 与 companion continuity 仍 `NOT RUN` | [`cross-namespace-pass.json`](../tests/network/worker_cross_netns/evidence-2026-10-24-cross-namespace-pass.json)、[`run_test.py`](../tests/network/worker_cross_netns/run_test.py) |
| 共享 WiFi + 全矩阵 | patch `0028` 后 S3/C6/Core2 `67/67` case、`274/274` check，全部 `attempts=1`、`retry_used=false`；Cardputer-ADV 键盘 settle 已加固 | [`dual-guest-fabric-matrix.json`](../tests/uiflow2/evidence-2026-10-24-dual-guest-fabric-matrix.json) |
| 共享 QEMU | ESP32-S3 AES/GDMA 外部内存读取修复；当轮全矩阵 `67/67`、`274/274`，全部首轮无重试 | [`gdma-external-memory-matrix.json`](../tests/uiflow2/evidence-2026-10-24-gdma-external-memory-matrix.json) |
| 固件文件系统 | LittleFS 与只读 FAT12/16/32 文件清单、SHA256、LFN、敏感路径脱敏与 SPDX 提取 | [`fat-inventory.json`](../tests/firmware/evidence-2026-10-24-fat-inventory.json) |
| SPIFFS 文件清单 | 8 个声明配置的自包含多索引样本 PASS；LUT 与 page header 不一致、随机损坏输入均 `INVALID`；ESP-IDF `spiffsgen.py` canonical 镜像和 60000-byte 多索引文件 PASS | [`spiffs-inventory.json`](../tests/firmware/evidence-2026-10-24-spiffs-inventory.json) |
| 固件上传 | 可恢复 chunk artifact upload 的连续 offset、per-chunk/final SHA256、失败回滚、原子 metadata、abort 和 staging GC | [`streaming-artifact-upload.json`](../tests/firmware/evidence-2026-10-24-streaming-artifact-upload.json) |
| WebBurner | 浏览器流式 SHA256、4 MiB 多 chunk、进度/重试/取消、刷新恢复和 package → FirmwareManifest import；9.44 MiB 三 chunk 探针 PASS | [`webburner-ui.json`](../tests/firmware/evidence-2026-10-24-webburner-ui.json) |
| 固件安全配置 | 解析脱敏 `espefuse summary --format json`，区分镜像、sdkconfig、分区 flag 与 eFuse 证据；安全启动/Flash Encryption preflight 按预期拒绝 | [`efuse-security.json`](../tests/firmware/evidence-2026-10-24-efuse-security.json) |
| WebBurner capability 声明 | Browser client 发送 required/optional arrays；API 规范化 `screen→display`、去重并限制 64×64；非法声明返回 `400 invalid_capability_requirements`；StickS3 上声明 `camera` 返回 `409 unsupported_firmware_capability` 和结构化 issue，而 `wifi/display` manifest PASS。该证据只覆盖 manifest/API/browser 契约，不证明声明与代码路径完全一致或真机能力 | [`webburner-capability-declarations.json`](../tests/firmware/evidence-2026-10-24-webburner-capability-declarations.json)、[`test_firmware_manifest.py`](../platform/tests/test_firmware_manifest.py)、[`test_device_service.py`](../platform/tests/test_device_service.py) |
| sdkconfig capability 观察 | 带 `CONFIG_ESP_WIFI_ENABLED=y`、`CONFIG_BT_ENABLED=y`、`CONFIG_SPIRAM=y` 的测试包在 manifest 中生成 `capabilities.detected`；Cardputer-ADV profile 缺失 PSRAM 时产生 `detected_capability_unavailable` warning，但 manifest 保持 PASS 且不把 detected 自动提升为 required。该结果只说明构建开关与 profile 不一致，不证明代码实际调用或运行态能力 | [`sdkconfig-capability-detection.json`](../tests/firmware/evidence-2026-10-24-sdkconfig-capability-detection.json)、[`test_firmware_manifest.py`](../platform/tests/test_firmware_manifest.py) |
| 固件许可策略 | provenance、文件系统 SPDX、SBOM 声明汇总；allowlist PASS、denylist REJECTED、无 allowlist/无声明/unknown 保持 REVIEW_REQUIRED；策略不是完整源码扫描或法律意见 | [`license-policy.json`](../tests/firmware/evidence-2026-10-24-license-policy.json) |
| 跨厂商公开固件 runtime matrix | 6 台 S3/C6 设备、18 个 MOST_DOWNLOADED 非基线公开样本（8 官方、10 社区）；全部静态分析有效并经 Device Service 执行。10 个渲染非空首帧、保持运行且输入可观测为 PASS；8 个 PARTIAL，其中 Zigbee 未建模 radio 和 C6 软件复位 chip-id 错误标记为 2 个 `runtime_model_gap`。不是全设备族覆盖或硬件结论 | [`cross-vendor-runtime-model-gaps.json`](../tests/firmware/evidence-2026-10-24-cross-vendor-runtime-model-gaps.json)、[`test_user_firmware_matrix.py`](../platform/tests/test_user_firmware_matrix.py) |
| C6 Zigbee `thread-sim` 可行性 | 源码构建 ESP-IDF HA switch/light 在 `esp-emu 0.50.0 --thread-sim` 下产生 21 个 switch→light 和 17 个 light→switch 802.15.4 帧；协调器组网和 light steering 均启动，但 `Joined network` 与 On/Off 命令未出现，结构化返回 `PARTIAL/runtime_model_gap` | [`c6-zigbee-thread-sim-feasibility.json`](../tests/firmware/evidence-2026-10-24-c6-zigbee-thread-sim-feasibility.json)、[`run_feasibility.py`](../tests/firmware/c6_zigbee_thread_sim/run_feasibility.py) |
| Core2 热门公开固件扩展（2026-10-24 快照） | 3 个 MOST_DOWNLOADED 官方 Core2 固件以 90 秒窗口经 Device Service 执行，全部 `PARTIAL/runtime_model_gap`、0 黑帧。`UIFlow_Core2`/`Core2FactoryTest` 在 AXP 发现后暴露当时的 I2C 板级交接缺口，默认 AXP2101 与 AXP192 override 均复现；`Core2_For_AWS` 当时为 ATECC608 未建模。matrix HTTP wait 超时误杀已修复，失败快照保留。该行是历史快照；`UIFlow_Core2` 已由 `Core2 legacy shared board I2C` 行复核并越过原 I2C 错误，`Core2FactoryTest` 的修复后重跑仍为 `NOT RUN`，ATECC608 初始化/identity 后续由 `0085` 关闭 | [`core2-public-firmware-model-gaps.json`](../tests/firmware/evidence-2026-10-24-core2-public-firmware-model-gaps.json)、[`shared-board follow-up`](../tests/firmware/evidence-2026-10-25-core2-shared-board-i2c.json)、[`ATECC608 follow-up`](evidence/2026-10-29-core2-atecc608/README.md)、[`test_user_firmware_matrix.py`](../platform/tests/test_user_firmware_matrix.py) |
| C6 软件复位 Flash/PMP 修复 | 16 MiB Flash 的 4-byte 读模式保留；legacy `0x02/0x20` 固定按 3-byte 地址解析，显式 4-byte opcode 不变；C6 reset 清空 PMP/mseccfg/TLB。同一 Meshtastic SHA 经 Device Service 重跑不再出现 `Invalid chip id`，offset 0 bootloader 头保持 chip id 13，`runtime_model_gaps=[]`；Nesso 官方外设组 `5/5`、NanoC6 板级探针 PASS。样本仍有独立 Instruction access fault，完整功能 `PARTIAL`，物理硬件 `NOT RUN` | [`c6-soft-reset-flash-addressing.json`](../tests/firmware/evidence-2026-10-24-c6-soft-reset-flash-addressing.json)、[`0006-espressif-riscv-reset-pmp.patch`](../patches/qemu-esp32c6-uiflow2-adapters/0006-espressif-riscv-reset-pmp.patch) |
| Core2 稳定性 | 确定性 TCG/icount 下独立启动 `10/10` 首轮 PASS；同 guest board+WiFi+公网+native-VHCI BLE `3/3` | [`native-vhci-pinned.json`](../tests/uiflow2/unified_core2/evidence-2026-10-24-native-vhci-pinned.json) |
| Core2 Device Service | `qemu-unified/profile=core2-native-vhci` 单 lease 返回 frame、QOM、pcap、bridge 和 peer evidence | [`native-vhci-service.json`](../tests/uiflow2/unified_core2/evidence-2026-10-23-native-vhci-service.json) |
| Core2 repeated lease | 同一 GDB 诊断桥 repeated lease 仅 `1/2`，证明该路径不能作为稳定后端 | [`native-vhci-service-stability.json`](../tests/uiflow2/unified_core2/evidence-2026-10-24-native-vhci-service-stability.json) |
| Core2 native-HCI `HCI-1` | QEMU H4 chardev framing、32 packet bounded queue、overflow、peer、clean shutdown 和 QOM counters PASS | [`transport-pass.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-transport-pass.json) |
| Core2 native-HCI `HCI-2` | 不启动 GDB，从真实 VHCI shared memory 捕获 stock HCI Reset `01030c00`；完整命令序列等待 C2H | [`guest-h2c.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-guest-h2c.json) |
| Core2 native-HCI `HCI-3a` | 诊断性单包 C2H：callback status 0，Reset Complete 后 guest 发出下一条 H2C，targeted `5/5`。后续审计不支持把它扩展成产品后端 | [`c2h-delivery.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-c2h-delivery.json) |
| Core2 native-HCI internal-controller relay | 历史变体：Bumble peer 已发现/连接并完成首个 ATT request/response；第二个 ATT request 后 guest `ack returned 12` 并 Reset。该路径不是最终 API-boundary/HLI 方案 | [`hci3b-diagnostic.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci3b-diagnostic.json) |
| Core2 native-HCI API boundary | GDB return 语义审计确认 pre-entry API hook 不旋转 Xtensa window；实验性 QEMU API hook 完成广播、连接、NUS discovery 和订阅，但 final write/notify transaction 仍超时，实验未保留 | [`hci3b-api-boundary-audit.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci3b-api-boundary-audit.json) |
| Core2 native-HCI MTU negative case | 历史 `2/2` 使用 21-byte probe，形成 24-byte ATT PDU，超过 guest 默认 MTU 23；协议栈 trace 显示 `chan-found=9`、`mtu-reject=1`、`rxfn=8`，在 ATT dispatch 前拒绝，后续已用 17-byte PDU 闭环 | [`notification-fail.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci3b-hli-api-notification-fail.json)、[`oversize-att-mtu.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-oversize-att-mtu.json) |
| Core2 native-HCI `HCI-3b` full GATT | 同固件/ELF/QEMU build 使用 15-byte probe / 17-byte ATT PDU，HLI/API-boundary H2C 完成 discovery、subscription、write、Python handler、notify 和 Bumble ACK，连续 `5/5`；旧失败由 24-byte ATT PDU 超过默认 MTU 23 解释 | [`hli-api-gatt-5x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hli-api-gatt-5x.json) |
| Core2 native-HCI `HCI-4` | 规范 profile `core2-native-hci` 通过五个独立 `/api/v1` lease/QEMU 进程；每轮 frame、27 节点 QOM、WiFi DHCP/HTTP、公网 DNS/HTTP、外部 NUS GATT、pcap 和 evidence ZIP 均 PASS，`gdb_bridge=false` | [`hci4-service-5x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-service-5x.json) |
| Core2 extended-run regression（历史失败） | `HCI-4 5/5` 后，带 hold 的独立运行在 READY/联网/BLE 连接后出现 panic。另一轮在 attempt 4 出现 `PC=0`；单轮失败首轮为 `IllegalInstruction` at `0x40266960` (`semphr_give_wrapper`)，随后 `InstrFetchProhibited` reboot loop。runner 已保留 partial evidence 并输出 aggregate FAIL；由下一行 halt-gated 修复证据取代 | [`extended-run-fail.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-extended-run-fail.json) |
| Core2 extended-run halt-gated fix | `0005` 恢复 caller-saved Xtensa sregs，并把 HLI guest allocator/callback 注入限制在 halted/idle vCPU。中间 sregs-only build `4/5`；halt gate 后两批独立 `5×10s` hold 合计 `10/10`。每轮 frame、QOM、WiFi/公网、NUS GATT、pcap 和 evidence PASS，`hli-posts=hli-consumed=47`、events=38、ACLs=9、`hli-errors=0`、HLI/meta queue 深度为 0 | [`hci4-halted-gate-5x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-halted-gate-5x.json) |
| Core2 60-second hold | 3 个独立 QEMU lease 在 WiFi/公网/GATT/pcap/evidence 后保持 60 秒；全部 `3/3` PASS。设备在 BLE peer 正常关闭后继续 running；每轮 48 posts/48 consumed、39 events、9 ACLs、`hli-errors=0`，仅允许与 `peer-closed=1` 同时出现的 write-error 尾态 | [`hci4-hold60-3x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-hold60-3x.json) |
| Core2 120-second hold | 2 个独立 stock Core2 lease 在 frame、34 节点 QOM、WiFi、公网 DNS/HTTP、NUS GATT、pcap、evidence 后各保持 120 秒；全部 `2/2` PASS。每轮 48 posts/48 consumed、39 events、9 ACLs、`hli-errors=0`、HLI/meta queue 为空；GATT peer 关闭后 `tx-queue-depth=32` 与 `last-error=2` 作为显式尾态分类 | [`hci4-hold120-2x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-hold120-2x.json) |
| Core2 active-BLE 120-second hold | `ble_linger_seconds=180` 让 GATT peer 贯穿整个 hold；2 个独立 lease `2/2` PASS，frame/QOM、WiFi、公网、GATT、pcap 和 evidence 全通过。每轮 47/47 HLI posts/consumed、38 events、9 ACLs、`hli-errors=0`、HLI/meta queue 和 TX queue 为空，`peer-closed=0`、`last-error=0` | [`hci4-active-ble-hold120-2x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-active-ble-hold120-2x.json) |
| Core2 active-BLE 600-second hold | `ble_linger_seconds=660` 让 GATT peer 贯穿 600 秒 hold；2 个独立 lease `2/2` PASS，frame/QOM、WiFi、公网、GATT、pcap 和 evidence 全通过。每轮 45/45 HLI posts/consumed、36 events、9 ACLs、`hli-errors=0`、HLI/meta/TX queue 为空，`peer-closed=0`、`last-error=0` | [`hci4-active-ble-hold600-2x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-active-ble-hold600-2x.json) |
| Core2 active-BLE 7200-second diagnostic hold | 1 个 active-BLE `7200s` hold 完成：session 全程 running，WiFi、公网 DNS/HTTP、外部 NUS GATT、frame、pcap 和 evidence 均通过；结束 HLI `45/45`、events 36、ACLs 9，errors/queue/dropped/peer-close 为 0。运行期间 QEMU 路径被临时 AXP trace build 替换，旧 runner 只在结束时计算 QEMU 哈希，因此结果为 `DIAGNOSTIC_PASS`，不关闭 artifact-bound 两小时门禁。runner 随后加入首 lease 前输入哈希冻结、运行期间资产漂移拒绝和 host RSS 采样 | [`hci4-active-ble-hold7200-diagnostic.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-active-ble-hold7200-diagnostic.json) |
| Core2 artifact-bound 7200-second functional hold | 1 个 active-BLE `7200s` lease 在首 lease 前绑定 firmware/ELF/QEMU，结束时 `input_assets_unchanged_during_run=true`、`input_asset_drift={}`；frame/QOM、WiFi、公网 DNS/HTTP、外部 NUS GATT、pcap、evidence 和清理 PASS。HLI `45/45`、events 36、ACLs 9，errors/HLI/meta/TX queue、dropped、peer-close 和 panic 均为 0。QEMU host RSS 从 `744160 KiB` 增至 `1202176 KiB`，增长 `458016 KiB`；功能门禁 PASS，RSS 趋势 `REVIEW`，不声明内存有界 | [`hci4-active-ble-hold7200-artifact-bound-1x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-active-ble-hold7200-artifact-bound-1x.json) |
| Core2 bounded TCG memory | 未限制的 QEMU 默认可预留最多 `1 GiB` TCG translation buffer；旧 soak 的 RSS 增长主要落在 macOS `VM_ALLOCATE`。统一 accelerator 改为 `tcg,thread=single,tb-size=128` 后，同固件 120 秒 WiFi/公网/GATT/frame/pcap/HLI 全部 PASS；RSS `323600→323584 KiB`、phys footprint `214016→196608 KiB`，HLI `45/45`。后续 artifact-bound 两小时复测也 PASS，240 个资源采样为 RSS `323536→252992 KiB`、phys footprint `250880→188416 KiB` | [`hci4-tb128-hold120-1x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-tb128-hold120-1x.json)、[`hci4-active-ble-hold7200-tb128-artifact-bound-1x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-25-hci4-active-ble-hold7200-tb128-artifact-bound-1x.json)、[`qemu_accel.py`](../platform/tools/qemu_accel.py) |
| Core2 native-HCI resolved PSRAM | 同一运行中，CLI 为 `-m 0`，但 QOM snapshot 显示 `memory.size=4194304`、`has_psram=true` 和 `/machine/soc/dport/psram[0]`。因此 runtime evidence 区分 CLI request `0 MiB` 与 QOM-effective `4 MiB`；firmware manifest 的 runtime PSRAM preflight 也按 4 MiB 检查。物理 8 MiB PSRAM/cache timing 仍 `NOT RUN` | [`core2-native-hci-resolved-psram.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-core2-native-hci-resolved-psram.json) |
| Core2 same-guest reconnect boundary（历史失败） | `network.ble_reconnect_cycles=2` 时第一轮 scan/connect/NUS/write/notify/disconnect 成功，第二轮 advertisement 超时。重广告路径出现连续 `NimBLE: HCI process ack returned 12` 和 HCI reset；真正的 no-readvertise 对照无 reset。后续定位为 Bumble 对 `HCI_Host_Number_of_Completed_Packets (0x0c35)` 返回非法 Command Status，由下一命令消费成 stale ACK | [`reconnect2-fail.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-reconnect2-fail.json) |
| Core2 same-guest reconnect fix | 修正 Bumble compatibility 层，使 `0x0c35` 不再产生任何 HCI response。stock Core2 固件在 3 个独立 `/api/v1` lease 中均完成两轮 scan/connect/NUS GATT/disconnect；每轮 frame/QOM、WiFi、公网、pcap、evidence 与 HLI health PASS，第二轮有 guest RX 和 notification；`trace-hs-sched-reset=0`、`trace-gap-adv-start=2`、HLI 73/73 清空 | [`hci4-reconnect2-3x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-reconnect2-3x.json) |
| Core2 five-cycle same-guest reconnect | 同一固件/QEMU build 在 3 个独立 lease 中各自完成 5 轮 scan/connect/NUS GATT/disconnect。每轮 frame/QOM、WiFi、公网、pcap、evidence 和 HLI health PASS；HLI `157/157`、events 112、ACLs 45，HLI errors 和队列深度为 0，connection/L2CAP/GATT 池回到 `3/9/3` 空闲基线，`trace-hs-sched-reset=0`、`trace-gap-adv-start=5` | [`hci4-reconnect5-3x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-reconnect5-3x.json) |
| Core2 ten-cycle reconnect service timeout（历史失败） | 首次 `ble_reconnect_cycles=10` 运行完成 5 轮并开始第 6 轮，guest 无 panic；Device Service 的 `_wait_hci_probe_result()` 将 ready timeout 硬截断为 30 秒，误判 peer 未完成并终止 QEMU。该证据由下一行修复版本取代 | [`hci4-reconnect10-timeout-fail.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-reconnect10-timeout-fail.json) |
| Core2 ten-cycle same-guest reconnect | 等待改为使用 session ready timeout 后，同一固件/QEMU build 在 3 个独立 lease 中各自完成 10 轮 scan/connect/NUS GATT/disconnect。每轮 peer/guest 均有 PASS/RX/notification marker；HLI `297/297`、events 207、ACLs 90，HLI errors 和队列深度为 0，connection/L2CAP/GATT 池回到 `3/9/3`，`trace-hs-sched-reset=0`、`trace-gap-adv-start=10`，native-HCI health 超 30 秒回归测试 PASS | [`hci4-reconnect10-3x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-reconnect10-3x.json) |
| Core2 twenty-cycle same-guest reconnect | Device Service、Bumble peer 和 service runner 的 reconnect API 上限统一扩到 `30`。同一 ELF/QEMU SHA 下，3 个独立 lease 各自完成 20 轮 scan/connect/NUS GATT/disconnect；每轮 peer/guest 均有 PASS/RX/notification，HLI `577/577`、events 397、ACLs 180，HLI errors、队列深度和 panic 均为 0，connection/L2CAP/GATT 池回到 `3/9/3`，`trace-hs-sched-reset=0`、`trace-gap-adv-start=20` | [`hci4-reconnect20-3x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-reconnect20-3x.json) |
| Core2 thirty-cycle same-guest reconnect | 同一 ELF/QEMU SHA 与 unified 镜像下，3 个独立 lease 各自完成 30 轮 scan/connect/NUS GATT/disconnect，全部 `3/3 PASS`；每 lease HLI `857/857`、events `587`、ACLs `270`，HLI errors、HLI/meta/TX queue 和 panic 均为 0，connection/L2CAP/GATT 池回到 `3/9/3`，三次 frame SHA256 一致；`gdb_bridge=false`，仅 virtual-device validation | [`hci4-reconnect30-3x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-reconnect30-3x.json) |
| Core2 sixty-cycle same-guest reconnect | 同一 ELF/QEMU SHA 与 unified 镜像下，3 个独立 lease 各自完成 60 轮 scan/connect/NUS GATT/disconnect，全部 `3/3 PASS`；每 lease HLI `1697/1697`、events `1157`、ACLs `540`，HLI errors、HLI/meta/TX queue 和 panic 均为 0，connection/L2CAP/GATT 池回到 `3/9/3`，三次 frame SHA256 一致；`gdb_bridge=false`，仅 virtual-device validation | [`hci4-reconnect60-3x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-reconnect60-3x.json) |
| Core2 120-cycle same-guest reconnect | 同一 ELF/QEMU SHA 与 unified 镜像下，3 个独立 lease 各自完成 120 轮 scan/connect/NUS GATT/disconnect，全部 `3/3 PASS`；每 lease HLI `3377/3377`、events `2297`、ACLs `1080`，HLI errors、HLI/meta/TX queue、dropped 和 panic 均为 0，connection/L2CAP/GATT 池回到 `3/9/3`，三次 frame SHA256 一致；`gdb_bridge=false`，仅 virtual-device validation | [`hci4-reconnect120-3x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci4-reconnect120-3x.json) |
| Core2 WiFi deterministic repeat | runner 之前文档声称使用 `tcg,thread=single` + `icount`，但代码漏传，导致 idle `WAITI` Cache error。修正后 WiFi-only scan/association/DHCP/HTTP 独立运行 `5/5` PASS | [`deterministic-5x.json`](../tests/network/core2_openmac_wifi/evidence-2026-10-24-deterministic-5x.json) |
| Core2 HLI queue | 实验写入 firmware `g_rw_schd_queue`/meta queue 并置 `INTSET[29]`；guest ISR/controller task 消费 event-13 marker，QOM 无错误、队列清空。该结果只证明交付 seam，不是 HCI/GATT PASS，实验未保留 | [`hci3b-hli-queue-diagnostic.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci3b-hli-queue-diagnostic.json) |
| Core2 HLI event | 保留的 QEMU patch 通过 guest `ble_transport_alloc_evt(0)` 分配真实 Reset Complete，经 event 13 和 `ble_transport_to_hs_evt_impl` 交付；`01030c00` 后 guest 发出 `01011000`，连续 `5/5`，HLI/meta queue 清空且无 malformed/dropped packet | [`hli-event-5x.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hli-event-5x.json) |
| Core2 callback 路线审计 | safe-point callback 仍崩溃；nested `r_eif_send → vhci_send` 触发 cache-disabled 异常。两个实验均回退，patch reverse-check PASS | [`safe-point-audit.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci3b-safe-point-audit.json)、[`controller-entry-audit.json`](../tests/uiflow2/core2_native_hci/evidence-2026-10-24-hci3b-controller-entry-audit.json) |

## 2026-10-23

| 工作流 | 结果 | 证据 |
| --- | --- | --- |
| 单机网络隔离 | StickS3 QEMU guest 在 Linux private network namespace 内运行，外部路由缺失时按预期阻断 | [`linux.json`](../tests/network/linux_isolation/evidence-2026-10-23-linux.json) |
| TLS blocker | 当轮 TLS 阻塞点定位到 ESP32-S3 AES/GDMA 外部内存读取，作为后续 patch `0027` 的负向证据保留 | [`blocked.json`](../tests/network/tls_allowlist/evidence-2026-10-23-blocked.json) |
| TLS/Host allowlist | 测试 CA、允许 Host 200、拒绝 Host 403、请求决策和 pcap PASS | [`pass.json`](../tests/network/tls_allowlist/evidence-2026-10-23-pass.json) |
| 零重试矩阵 | 无自动重试的外设矩阵基线 | [`zero-retry-matrix.json`](../tests/uiflow2/evidence-2026-10-23-zero-retry-matrix.json) |
| 固件静态审查 | 公开固件 round-trip、URL/凭据脱敏、高熵块指纹和 SBOM | [`static-review.json`](../tests/firmware/evidence-2026-10-23-static-review.json) |

## 阅读规则

1. 先读 [项目当前状态](project-status.md)，确认该结论是否仍是当前能力。
2. 再读本页确认证据日期和当时边界。
3. 最后打开 evidence JSON，核对固件 SHA、runtime/profile、设备、检查项和
   `PASS`/`PARTIAL`/`FAIL` 字段。
4. 新证据按日期和主题追加，不改写旧失败；若结论被推翻，在当前状态页更新，
   在历史页说明取代关系。

## 2026-10-28：UIFlow2 双主机接口审计与修复

最终运行时 `cc21773f0ad91fa589447d3badb1eb681b74170cd8b749153f37ad23cebc70c2`，
28补丁/112文件exact-upstream正向/反向/往返回放通过；完整外设矩阵
68/68 PASS、自动重试0。Core2 IMU改用真实绘制完成marker后本轮通过，
保留前轮67/68失败收据。摄像头raw/重初始化/JPEG/BMP、Cardputer Canvas
以及两板SD/FAT、Mic PCM/WAV均有最终runtime可见session数据面收据。
SDK0001–0020独立候选与stock/matching结果分lane；0017 observer修正版
三lane对照27/27证据检查，0018 allocator含28 C cases/version与30 native契约。
逐项接口分母、失败/阻塞、固件/runtime/serial/frame/ZIP哈希及复现入口见
[本轮证据](evidence/2026-10-27-uiflow2-api-sweep/README.md)。原私有应用、旧
UIFlow1 LVGL7、未选外设和物理硬件不继承通过；API-01继续保留剩余项。

## 2026-10-28：StopWatch / StickS3 / Core2 UIFlow2 三设备复测

三台当前 M5Burner UIFlow2 v2.5.3 镜像经独立可见 Device Service 和 28 补丁
QEMU runtime 执行；全部为 virtual-device validation，physical hardware 为
`NOT RUN`。system runtime 每台 `50 PASS + 1 STATE_PASS`；sockets `23/23`、
MQTT `42/42`、network `14/14`、EasySocket `57 PASS + 1 N/A`、EzData
`17/17`。HTTP stock 三台均为 `15 PASS / 1 FAIL`，候选 form/UTF-8 三台
`2/2`；Modbus stock `42 PASS / 8 ERROR`，候选源码三台 `50/50`。

确认并固定为候选补丁的 shared defects：BLE 32-bit UUID 的
`struct.unpack("<d")`、Modbus TCP→RTU 的非法默认构造、Modbus async
`Loop.sock_recv`，以及 M5UI Canvas/Image/Spinbox Python 绑定问题。
StopWatch/Core2 的同 VM stock→candidate 对照、ESP-NOW 控制面和 WAV/mic
基线见[三设备证据](evidence/2026-10-28-multi-board-uiflow2-revalidation/README.md)。
Core2 按键在该轮只保留形状检查，最终 A/B/C/PWR 结论由后续
[Core2 触控/电源键证据](evidence/2026-10-28-core2-touch-buttons/README.md)
取代。

## 2026-10-28：QRCode.setText 与 TLS epoch 三设备候选固件

StopWatch、StickS3、Core2 分别使用匹配 cached build 增量重链接
`0014-widgets-qrcode-text` 和 `0010-mbedtls-epoch`，只替换 application
partition；所有 receipt 均确认 application 外字节不变、原始源码和 cached
library 不变。QR stock/preimage 三台均解码旧文本 `ORACLE_MISMATCH`，候选
三台均 `FRAME_PASS` 解码新文本。TLS preimage 三台均为
`2 ERROR + 3 STATE_PASS`，错误为 owned 2020–2035 证书被判过期；候选三台均
`5/5 PASS`，每台完成两次 TLSv1.2 双向认证 HTTP GET，服务端验证精确客户端
证书。StickS3 TLS 使用含 native UART REPL 的 `unified` build，并新增显式
native bootstrap，避免对 UART0 重复 `os.dupterm`。全部为 virtual-device
validation；incremental relink、公网 PKI、证书持久化和真机为 `NOT RUN`。
哈希、peer、证书和边界见
[候选固件证据](evidence/2026-10-28-qrcode-tls-candidate-firmware/README.md)。

## 2026-10-28：Display.drawPixel framebuffer transaction

此前 StopWatch `drawPixel` 失败被归因于 CO5300 单像素/偶数窗口限制；本轮
framebuffer path 对照退役该判断。StopWatch 使用 `Panel_AMOLED_Framebuffer`，
其 auto-display 只在 `endWrite()` 时提交 dirty range，而 Python
`gfx_drawPixel()` 原先直接调用 `drawPixel()`，没有打开事务。`0024` 增加嵌套
安全的 `startWrite()/endWrite()`。同一 StopWatch preimage 中，显式事务红/绿
像素出现而 standalone 青/白像素缺失；候选即使把显式事务放在 standalone
调用之前，仍保留四个目标像素并保持奇偶相邻背景。StopWatch、StickS3、Core2
三台候选均 `FRAME_PASS`。所有候选只改变 application partition；真机与长期
framebuffer DMA soak 为 `NOT RUN`。见
[drawPixel 证据](evidence/2026-10-28-stopwatch-drawpixel-transaction/README.md)。

## 2026-10-28：StopWatch / StickS3 / Core2 音频数据面

三台当前 v2.5.3 镜像在独立可见 Device Service 中完成 Mic 与 Speaker
数据面验证。同一 440 Hz、16 kHz、mono s16le、32,000-byte 输入夹具下，
三台 `Mic.record` 均产生非静音 PCM 且录音状态从 1 返回 0；
`Mic.recordWavFile` 均生成合法 32,044-byte mono s16 16 kHz WAV。最终
`03d74d53…` runtime 上，抗裁剪自相关 oracle 测得 StopWatch 440.088 Hz、
StickS3 440.088 Hz、Core2 443.792 Hz（0.86% 误差，门限 5%）。

Speaker raw/WAV/file 路径按板级原生输出格式解码：StopWatch 44.1 kHz
stereo、StickS3 22.05 kHz stereo、Core2 48 kHz mono。修复前
StopWatch/StickS3 的 `playWavFile` 在完整一秒 WAV 上阻塞，而 1/2/4 个
512-byte 分块可完成；trace 显示固件已排队到 chunk 15，但 QEMU 在
`TX_START + 2s` 或 128 个描述符后停止 DMA completion。`0062` 将持续
DMA completion 与 PCM evidence capture 窗口分开。新 runtime
`feb143e4c4f8140a8946356db39968a606861fb4b40b86f7bb50ea85603f5da2`
下，三台 raw/WAV 以及 StopWatch/StickS3 的完整 `playWavFile` 与
`playWav → playWavFile` 均到达 guest done marker，独立频谱主频为
659–662 Hz。最终六个 Mic/Speaker 会话并发复测也全部通过。全部为
virtual-device validation；物理声学、声压和真机为
`NOT RUN`。见[三设备音频证据](evidence/2026-10-28-three-board-audio/README.md)。

最终
`03d74d53ff8187c4f0a3b22d34c4e898bdd93b61cfc98432dbbeecd1beb12419`
runtime 重绑三台 Mic、WAV/file 与 raw 路径。三台 Mic 和 Speaker 六会话
首次使用固定 60 秒 guest READY 预算时 StopWatch Mic 在 QEMU 启动前超时；
runner 增加显式 `--ready-timeout` 后，以 180 秒预算重新并发六个会话，
Mic/Speaker `6/6` 一次完成，三台 raw 另行并发全部通过。第一次 Core2
并发 WAV 被旧矩形 DFT 误报为 395 Hz；同一 32,000-byte 裁剪 PCM 的自相关
主频为 443.828 Hz，单会话重复为 443.758 Hz。测试 oracle 已改为有界归一化
自相关和抛物线插值，并增加裁剪波形回归，避免把相位相关的泄漏峰当固件音频
故障。

## 2026-10-28：Core2 UIFlow2 A/B/C/PWR 回调

最终 runtime
`03d74d53ff8187c4f0a3b22d34c4e898bdd93b61cfc98432dbbeecd1beb12419`
在四个独立可见 session 中分别注入 `key:a/b/c/p`。A/B/C 经 FT5x06
触控条得到 `(53,260)`、`(160,260)`、`(266,260)`；PWR 经 AXP2101
`IRQ_STATUS1(0x49)`。四例 `WAS_HOLD` 回调均收到 `[2]`，remove 后没有
新事件，pressed/holding/released 状态及 cleanup 均通过。首版 `0063`
在 `touch_buttons` 分支无条件提前 `break`，同时吞掉 `key:p`；现只让
A/B/C 走触控条，P 继续到电源键事件路径。该结果是 virtual-device
validation，物理触控压力和 PMIC 电气为 `NOT RUN`，见
[Core2 触控/电源键证据](evidence/2026-10-28-core2-touch-buttons/README.md)。

## 2026-10-28：Core2 pending SPI IRQ remap

Core2 ESP-IDF 5.5.4 probe 以 `spi_master` queue 一个 16-byte SPI3
transaction，并要求 guest `post_cb` 和
`spi_device_get_trans_result()` 都完成。pre-fix QEMU
`03ae86b5…` 观察到 `QUEUE_OK` 后 callback timeout；trace 显示 guest
先将 source 31 映射到 CPU interrupt 5，清回 unconnected 6，抬高
`SPI_SLAVE.TRANS_DONE && TRANS_INTEN`，最后才写回 map 5。旧
interrupt-matrix 只在输入 level 变化时转发，没有在 mapping 写入时重算
pending level，因此 guest ISR 永不运行。

`0064-esp32-intmatrix-pending-irq-remap.patch` 保存 69 个输入 level，
在输入或 mapping 变化时按 CPU external interrupt 汇总所有映射 source，
并把 SPI IRQ 改为 `TRANS_DONE && TRANS_INTEN`。同一 firmware
`1f4d1b40…` / ELF `00d946fe…` 在 fixed QEMU `22bf9dba…` 上
`3/3 PASS`，每轮各一次 callback 和 queued result；平台合同直接编译
patch 的真实 C 函数并覆盖 pending remap 与同 output 多 source OR。同一
fixed runtime 的 Core2 UIFlow2 设备组 `6/6 PASS`（touch/RTC/PWR、音频、
Mic、INA3221、MPU6886 和 AXP192），均 attempt 1、无 retry。

该结果关闭通用 SPI/INTMATRIX completion 子缺口，但不关闭
`RUNTIME-03`。最新 legacy `UIFlow_Core2 v1.15.4` 的 60 秒 PC trace
没有命中 display flush/callback 地址，并在约 `15.53 s` 发生 reset；
仍无非空应用帧或 REPL。见
[`evidence`](../tests/firmware/core2_spi_irq_remap/evidence-2026-10-28-core2-spi-irq-remap.json)、
[`pre-fix control`](../tests/firmware/core2_spi_irq_remap/evidence-2026-10-28-core2-spi-irq-remap-control.json)、
[`probe`](../tests/firmware/core2_spi_irq_remap/README.md)、
[`本块说明`](evidence/2026-10-28-core2-intmatrix-pending-irq/README.md)。

## 2026-10-28：Core2 high-priority IRQ、classic RMT 与三设备最终回归

最终 QEMU
`2026673273b5bced2c2696ac4850a48f5ea47d8e9c80d6ceb2cf15f68c36d29f`
加入 `0065-xtensa-high-priority-irq-cooperative-yield.patch` 和
`0066-esp32-classic-rmt-legacy.patch`。`0065` 记录 level-4/5 handler，
只在 `memw` 发布 DPORT start 后和 sender `retw` end 路径协作让出，不改
guest 指令、virtual time 或 IRQ level；同一 legacy public firmware 的五轮
首启动均在 `5.000000002-5.000000031 s` 结束，`5/5 PASS`，旧固定 CPU0/CPU1
双等待不再复现。

`0066` 替换此前未实现的 classic ESP32 RMT region，模型 8 channel、寄存器、
2 KiB RMTMEM、`conf0.mem_size`、memory TX、threshold、`TX_END`、INTMATRIX
source 47 和有界 capture。修复前 `mem_size=0` 导致
`RMT translator buffer create fail` / Neopixel `OSError`；修复后 debug trace
捕获四次 channel 7 TX、每次 49 symbols，同一 legacy Serial 到达
`BOARD NAME`/`APIKEY`。该模型不证明 GPIO waveform、光学或电气时序。

模型修复没有关闭 `RUNTIME-03`。final runtime 的 normal-WDT control 在
`7.249439902 s` 进入 TG0 stage-0 timeout、`17.249439902 s` 进入 stage-1、
`17.249530334 s` 首次重启，串口报告 `TG0WDT_SYS_RESET` 和两核 `PC=0x0`。
WDT-off 68 秒 exact-time 控制到达 `APIKEY`，但 320x240 帧仍为 302-byte、
`0` 个非黑像素，SHA256
`57580743a08a3f4ebdf57240cbcc997002ef63b7234531f946127f1495973f43`；
display completion、setup/REPL 与非空应用帧继续 `OPEN`。

同一 final runtime 并发回归 StopWatch、StickS3、Core2 当前 UIFlow2 v2.5.3：
system runtime 每台 `50 PASS + 1 STATE_PASS`、零 ERROR/FAIL；BLE UUID 与
Modbus RTU shared candidates 每台 `7/7`；设备组 StopWatch `6/6`、
StickS3 `5/5`、Core2 `6/6`，17 个 group case 全部 attempt 1 且无 retry。
全部仅 virtual-device validation，物理硬件/RF/声学/光学/电气为 `NOT RUN`。
见[本轮证据](evidence/2026-10-28-cooperative-highint-rmt/README.md)和
[机器摘要](evidence/2026-10-28-cooperative-highint-rmt/summary.json)。

## 2026-10-28：ESP-NOW controlled loopback 与三设备接口最终重绑

新增
`0067-esp32-espnow-controlled-peer-loopback.patch`，SHA256
`d269334ac039e78a75cc3054c4f6e853865cb16f7489a242c40ddf095a57163b`。
补丁默认关闭，只在 `M5SW_ESPNOW_LOOPBACK=1` 时把 guest 经正常 TX DMA
写出的 802.11 management action frame 交换 peer/source 后从正常 RX DMA
送回；broadcast 使用固定 locally-administered fixture peer
`02:00:00:00:00:42`。最终 QEMU SHA256 为
`c3c3140322513de6f3ef724513e2f1272764e6af8a8fdd7c7bfd4448dc17f534`。

三台 StopWatch/StickS3/Core2 上，原厂 `m5espnow` 的
`send_data`、`broadcast_data`、`recv_data`、`set_irq_callback` 均 PASS，
结果为 `12 PASS + 5 STATE_PASS + 1 CONFIGURED_UNVERIFIED`；native
`espnow.ESPNow`、`ESPNowBase`、`m5espnow.M5ESPNow` 的
`send`/`recvinto`/`irq` 均 PASS，每台
`21 PASS + 21 STATE_PASS + 3 CONFIGURED_UNVERIFIED`。该结果证明同 guest
controller TX/RX DMA 和 IRQ，不证明外部 peer、PMK 加密 payload、跨设备
fabric、loss/retry、RF 或 timing；保留为 `RUNTIME-06 PARTIAL`。

同一 final runtime 重新绑定三设备 system runtime
`50 PASS + 1 STATE_PASS`、shared corrections `7/7`，以及 17 个设备组
case（StopWatch `6/6`、StickS3 `5/5`、Core2 `6/6`），全部 attempt 1、
无 retry。Sockets `23/23`、MQTT `42/42`、network `14/14`、EzData
`17/17`、requests2 candidate `2/2`、Modbus async candidate `50/50` 均在三台
PASS。audio wrapper 的 `play_tone(sync=True)` 旧 probe 在返回瞬间读取状态，
最小复现显示状态在约 1.5–2 秒后正常从 `RUNNING` 进入 `FINISHED`；probe
已改为 3 秒有界等待，StopWatch/StickS3 `audio-player 15/15`、
`audio-recorder 12/12`，Core2 `audio` 模块为 `NOT_EXPORTED`。

TLS candidate firmware 在同一 runtime 上三台各 `5/5`；StopWatch/Core2
使用 `dupterm`，StickS3 unified native-REPL image 使用 `native` bootstrap。
stock 边界仍保留：HTTP `15 PASS / 1 FAIL`、Modbus `42 PASS / 8 ERROR`、
TLS `2 ERROR + 3 STATE_PASS`。全部为 virtual-device validation；
物理硬件、RF、声学、光学和电气为 `NOT RUN`。见
[最终接口复测](evidence/2026-10-28-espnow-and-three-board-interface-retest/README.md)、
[机器摘要](evidence/2026-10-28-espnow-and-three-board-interface-retest/summary.json)、
[`0067`](../patches/qemu-m5stack-peripherals/0067-esp32-espnow-controlled-peer-loopback.patch)和
[`contract`](../platform/tests/test_esp32_espnow_loopback_patch.py)。

## 2026-10-28：Core2 legacy VFS 与 WiFi fixture 校正

复核发现旧 legacy WDT-off/黑帧诊断同时混入了两个测试 fixture 问题：通用
LittleFS 镜像被 guest 拒绝后 `/flash` 被重新格式化；直接 QEMU 控制又未传
`-nic user,model=misc.esp32_wifi,id=wifi0`，因此没有实例化 legacy 启动路径
访问的 WiFi 设备。前者使注入的 `/flash/boot.py` 从未执行，后者可能让 guest
在 `0x60033d24` 的 `WIFI_DMA_OUT_STATUS` APB alias 上等待无设备状态。

使用 UIFlow checkout 自带 LittleFS2 packer 重建 `0x6de000` VFS，再经
`/api/v1` 的 `runtime=qemu-wifi`、`profile=core2-openmac` 执行
120 秒精确时点检查后，Serial 首次出现 `CORE2_LEGACY_VFS_BOOT`，证明注入的
VFS 被识别并执行；Serial 为 575 bytes、SHA256
`f837bbcc8402c299cce8abc1ce0820c3f20b801f4e3b4e3ceceeb6823f7c08b7`。
此时 CPU0 `0x40249c5d`、CPU1 `0x400e1ffd`，旧 `0x40100049` LVGL 等待未复现；
但 setup/main marker 和非空帧仍未出现，320x240 帧为 302-byte 纯黑，normal
WDT 仍出现 `TG0/TG1WDT_SYS_RESET`。因此 `RUNTIME-03` 保持 `OPEN`，此前的
无 NIC 黑帧不能单独作为 legacy 应用到显示路径的证据。见
[夹具校正证据](evidence/2026-10-28-core2-legacy-vfs-wifi-fixture/README.md)、
[机器摘要](evidence/2026-10-28-core2-legacy-vfs-wifi-fixture/summary.json)和
[VFS probe](../tests/firmware/core2_legacy_vfs_probe/README.md)。

## 2026-10-28：Core2 legacy HSPI/VSPI panel routing

公开 UIFlow `v1.15.4` 的 `display.TFT` 路径选择 classic ESP32 HSPI/SPI2，
而 `m5core2` 板级模型此前只把 ILI9342 panel sink 接到 VSPI/SPI3。正确
LittleFS2 VFS + `runtime=qemu-wifi` 的负控中，legacy LCD DMA 在非面板
控制器记录 `412` 次 `addr=104` 写，面板控制器 `0` 次，最终帧 `0` 非黑像素。

`0068-core2-dual-spi-panel-routing.patch` 将同一个面板对象同时接到 SPI2 和
SPI3，均使用 DC GPIO15。同一 Device Service `/api/v1` WiFi-backed 会话执行
原厂 `boot.py` 的 SD 初始化后调用 legacy `m5stack`/`lcd` 绘制，Serial 为
`652` bytes、SHA256 `8c0dc777…`，120 秒帧为 `320x240`、`1422` nonblack
pixels / `2` colors，SHA256 `55249d07…`。这关闭面板控制器路由子问题；
原厂 startup UI 仍没有完成帧，normal-WDT 仍 TG0 reset，因此 `RUNTIME-03`
保持 `OPEN`。见
[dual-SPI 证据](evidence/2026-10-28-core2-dual-spi-panel-routing/README.md)、
[机器摘要](evidence/2026-10-28-core2-dual-spi-panel-routing/summary.json)、
[`0068`](../patches/qemu-m5stack-peripherals/0068-core2-dual-spi-panel-routing.patch)
和 [`contract`](../platform/tests/test_core2_dual_spi_panel_patch.py)。

## 2026-10-28：三设备 UIFlow2 并发复测与 runner 竞态修复

StopWatch、StickS3、Core2 官方 UIFlow2 `v2.5.3` 在同一最新 QEMU
`6ff2aca0…` 上以三设备并发、设备内串行复测。三台 system runtime 均为
`50 PASS + 1 STATE_PASS`，shared corrections 均 `7/7`；sockets `23/23`、
MQTT `42/42`、network `14/14`、EzData `17/17`。StopWatch/StickS3 audio
player `15/15`、recorder `12/12`，Core2 `audio` 模块 `NOT_EXPORTED`。

并发暴露了两个测试基础设施问题并已修复：多个 `qemu-wifi` 会话竞争固定
HTTP fixture 端口；串口 READY 可能早于 session 发布 `running`，使首个
marker action 得到 `409`。新增 `network.http_fixture=false`，并让
`run_hardware_guest` 在 marker action 前等待 `running`，Core2 bounded
drive 的等待上限由 10 秒放宽到 30 秒。修复后 StickS3 sockets/network 两
会话并发仍 `23/23`、`14/14`；BtnA/WAS_HOLD attach/input/remove PASS。

Core2 `core2-peripherals`、`core2-imu`、`core2-axp192` 顺序复测均为
PASS，frame 分别 `6612`、`3766`、`3917` nonblack pixels，peripherals
成功标记为绿色。此前并发批处理中的黑帧/缺 marker 保留为失败 control，
不作为 UIFlow2 API 回归。

Stock 边界继续复现：HTTP `requests2.urlencode` 失败；Modbus TCP 八个
async 方法缺少 `Loop.sock_recv`；StopWatch/Core2 M5UI 的 triangle、
image scale 和 integer spinbox step 失败；StopWatch standalone
`Display.drawPixel` 依赖既有 `0024` 候选修复。Device Service API sweep
`81` operations、`95` cases、`13` positive + `70` boundary PASS；
platform `1364` 项 `OK`、`1` skip。全部为 virtual-device validation，
物理硬件、RF、声学、光学和电气为 `NOT RUN`。见
[并发与竞态证据](evidence/2026-10-28-concurrent-fixture-and-ready-state/README.md)
和[机器摘要](evidence/2026-10-28-concurrent-fixture-and-ready-state/summary.json)。

## 2026-10-28：ESP32 TIMG WDTFEED 写保护语义

ESP-IDF v4.4.8 的 `wdt_hal_feed()` 直接调用 `mwdt_ll_feed()`，不会先解锁
`WDTPROTECT`。旧 QEMU 把 `A_TIMG_WDTFEED` 整体放在保护条件内，导致已锁定
watchdog 丢弃合法 feed。`0069` 只把 feed 路径移出保护条件，配置寄存器继续
要求 `TIMG_WDT_WKEY_VALUE`；C 合同和 patch reverse-check 通过。

同一 public legacy Core2 镜像 `4d2d648b…` 在 `runtime=qemu-wifi`、TCG
`shift=5`、TIMG trace 开启的 60 秒窗口仍显示：TG0 stage-0 timeout
`7.252822559 s`（masked），stage-1 timeout `17.252822560 s`，首个 reset
`17.252907520 s`；TG1 在 reset 前完成 `14,993` feeds、最大间隔
`5.181212 ms`。Serial 只有 MicroPython banner、无 REPL，frame 仅
`49` nonblack pixels，因此 `0069` 是模型语义修复，不是 `RUNTIME-03`
startup UI/应用帧的关闭证据。QEMU SHA256
`78555183…`；全部为 virtual-device validation，物理硬件和 watchdog 电气
行为 `NOT RUN`。见[证据](evidence/2026-10-28-core2-timg-wdt-feed/README.md)
和[机器摘要](evidence/2026-10-28-core2-timg-wdt-feed/summary.json)。

## 2026-10-28：最新 runtime 三设备 UIFlow2 接口复测

在包含 `0069` 的 QEMU
`78555183d53318fc25bc8413300e928d35bbbc1305f9d9648e97a73d34ce63b1`
上，StopWatch、StickS3、Core2 的设备间并发复测结果为：system runtime
各 `50 PASS + 1 STATE_PASS`；shared corrections 各 `7/7`；设备组分别为
`6/6`、`5/5`、`6/6`，17 个 case 首轮通过且无 retry。三台
socket `23/23`、EasySocket `57 + 1 N/A`、MQTT `42/42`、
network `14/14`、EzData `17/17`；StopWatch/StickS3 audio player
`15/15`、recorder `12/12`；三台 ESP-NOW 与 native ESP-NOW loopback
通过。Device Service API `81` operations、`95` cases 全部 PASS。

冻结 stock 固件仍分别复现 `requests2.urlencode`、Modbus async
`Loop.sock_recv` 和 mbedTLS epoch 缺陷；同一 runtime 上 hash-pinned
requests/Modbus 候选分别 `2/2`、`50/50`，TLS candidate 三台各 `5/5`。
所有可见 session 均保存 evidence 并 `purge=0` 停止。`RUNTIME-03` legacy
startup、外部/加密 ESP-NOW、显式 HCI BLE、未准入 RTU/PPP、完整 M5UI
矩阵和全部物理硬件仍为未关闭项。全部为 virtual-device validation；
物理硬件、RF、声学、光学和电气为 `NOT RUN`。见
[证据](evidence/2026-10-28-three-board-uiflow2-latest-runtime/README.md)
和[机器摘要](evidence/2026-10-28-three-board-uiflow2-latest-runtime/summary.json)。

## 2026-10-29 舵机与电源预览

固定源 `35ce38c8`、WASM `3880086c…` 与 StackChan 默认固件 `25d0ae3d…`：同 manifest 浏览器窄烟测 9/9，通过真实 present-position → 模型、同实例 reset、新 ready、6 秒 PWR 自然 exit0 与全部 Worker 清理。独立默认显示/触摸用例也通过。Fork Pages [任务 40862804528](https://github.com/yuyun2000/m5stack-esp-emulator/actions/runs/40862804528)成功，公网 manifest `5c0b933d…` 精确核验；原生 Arduino 八阶段与逐板控制器证据及明确缺口见[本轮摘要](evidence/2026-10-29-motion-power-preview/README.md)。未运行本轮完整 69-case 回归，不作为全设备新版通过。

## 2026-10-29：Core2 legacy UART 与虚拟时钟对齐

新增 `0070-esp32-uart-tx-virtual-clock.patch`，在默认关闭的
`M5SW_UART_TRACE` 输出中加入 virtual time，并让
`run_pause_sweep.py` 将逐字节输出重组为带起止时间的串口行。QEMU
`f0eb5f6c…` 上 WDT-off 80 秒诊断中，MicroPython banner 于 `2.7724 s`
完成，BOARD NAME/APIKEY 于 `54.995/55.002 s`，用户 boot.py start/done
于 `77.109/77.615 s`；80 秒状态点两核分别位于 `0x4008798e/0x40095b31`，
SSI 已执行 `104,061` transactions，cross-core writes `432,918`。

同固件 normal WDT 仍在 `17.2529 s` 触发 TG0 stage-1 reset，早于 BOARD
NAME；显式 `shift=2` 在更长墙钟窗口中仍于 `15.5609 s` reset，serial
仍未到 BOARD NAME，TG1 `0` timeout。这说明 lowering accelerator does not
change the watchdog gate and cannot be used as a product fix. `RUNTIME-03`
保持 `OPEN`；下一项是找出造成 pre-boot work budget 膨胀的 guest/controller
模型缺陷或取得 matching legacy source。全部为 virtual-device validation，
物理硬件和电气行为为 `NOT RUN`。见
[证据](evidence/2026-10-29-core2-legacy-uart-clock/README.md) 和
[机器摘要](evidence/2026-10-29-core2-legacy-uart-clock/summary.json)。

## 2026-10-29：Cardputer-ADV 当前参考固件 BMI270 闭环

官方 UIFlow2 `v2.5.3` Cardputer-ADV 参考固件在 QEMU
`f0eb5f6c…` 上通过板载 BMI270 数据面。器件位于 I2C `0x69`；QEMU
记录 CHIP_ID `0x24`、软复位、INIT_DATA/INIT_CTRL、data-ready 和
`0x0C..0x17` 连续数据读取。通过 Device Service `/api/v1` 注入
`0.25/-0.50/0.75 g` 与 `10/-20/30 dps` 后，原样用例的官方
`Imu.getAccel()` / `Imu.getGyro()` 返回
`(0.25,-0.5,0.75)` 与
`(10.009766,-20.019532,30.029296)`，串口成功标记和
`240x135` 绿色 `PASS` frame 均出现；evidence ZIP 在
`purge=0` 停止前取得，PID/历史清理通过。

仓库定向矩阵 `cardputer-adv-imu` 同底固件首轮 PASS，
`attempts=1`、`retry_used=false`、四项 checks 全通过。当前结论
关闭 Backlog 中“Cardputer-ADV 当前参考样本 IMU 全零”，历史
`66/67` 失败仍只对旧 runtime/commit 有效。本结果不证明物理 IMU
精度、噪声、温漂、轴向装配、电气特性或其它固件 SHA。见
[证据](evidence/2026-10-29-cardputer-adv-imu/README.md) 和
[机器摘要](evidence/2026-10-29-cardputer-adv-imu/summary.json)。

## 2026-10-29：Core2 legacy pre-boot phase profile

`run_pause_sweep.py` 新增显式 `--pc-sample-ns`、`--uart-trace` 和
`phase_profile`，修复此前 UART parser 未实际启用 trace、外部 PC
sampling 仍被记录为 `NOT RUN` 的工具缺口。公开
`UIFlow_Core2 v1.15.4` 在 QEMU `fccfa931…`、`qemu-wifi`、
`icount shift=5` 的 80 秒 WDT-off 诊断中记录 banner `2.7724 s`、
BOARD NAME `54.9924 s`、APIKEY `54.9971 s`、boot.py start/done
`77.8622/78.3712 s`。1,599 个 50 ms PC 样本中，CPU0 的
`0x4026306e` waiti 形态 31.0%，`0x40087980..8e` handoff 簇 60.4%；
SSI 聚合计数为 103,058 transactions、3,181,984 RX bytes（平均约
30.9 bytes/transaction），最后记录的 command/payload counter 为
`0xBB/64`。verbose trace 采样间隔 1024，仅捕获 108 个 begin event
（95 个 `0x05` status read、2 个 `0xBB` 64-byte read、10 个 `0x00`、
1 个 `0x02`），全量 command/length 分布仍未知。

同固件 normal-WDT 仍在 `7.2536 s` stage-0、`17.2536 s` stage-1 reset；
TG1 在 reset 前 14,998 次 feed、最大间隔 3.927 ms、0 timeout。
“所有 high-priority memw/retw 立即切核”“仅 CPU1 首次立即切核”
“cross-core 写时退出 TB”“SPI TRANS_DONE 时退出 TB”四类负控均执行后
丢弃，均未改善 BOARD/APIKEY 或 normal-WDT 启动预算。`RUNTIME-03`
保持 `OPEN`；下一项先补 controller 级 command/length/RX-byte 聚合直方图，
再判断 guest driver 请求分布、interrupt delivery 与缺失的 controller/DMA
bulk path。全部为 virtual-device validation；物理
Flash/cache、RF、电气和硬件时序为 `NOT RUN`。见
[phase profile 证据](evidence/2026-10-29-core2-preboot-phase-profile/README.md)
和[机器摘要](evidence/2026-10-29-core2-preboot-phase-profile/summary.json)。

## 2026-10-29：Core2 legacy SSI transaction profile

新增 `0071-esp32-ssi-transaction-profile.patch`，在默认关闭的 handoff
metrics 中记录完整 16-bit SSI command、RX payload length bucket 和
completion→next-command virtual-time gap，并只在显式 freezes 时输出。
runner 对 command 总数、RX-length 总数和 gap 总数分别与 transaction
计数交叉校验。QEMU 重建后 SHA256 为 `fbc2850c…`，patch SHA256 为
`3c53c5a7…`。

同一 `UIFlow_Core2 v1.15.4` `4d2d648b…` 在 WDT-off、`qemu-wifi`、
`icount shift=5` 下执行有无 50 ms PC sampling 两轮 80 秒控制。无采样
轮记录 `104,302` transactions：`0x05` RDSR `49,489`、`0xBB` Dual-I/O
64-byte Fast Read `49,586`、`0x00` `5,135`，其余 command `92`；
RX length `1` 为 `53,054`、`64` 为 `49,586`。`104,301` 个
completion→next-command gap 合计 `79,699,109,375 ns`，最大值
`2,693,165,726 ns`，主要分布为 `1-10 us` `50,581`、
`100 us-1 ms` `23,800`、`1-10 ms` `25,819`。开启 PC sampling 的
控制得到 `104,975` transactions 和 `79,694,773,694 ns` gap 总量，
分布形状一致，排除采样单独制造该请求形态。

新 QEMU 的 normal-WDT 控制仍在 `7.253601472 s` stage-0、
`17.253695649 s` first reset；TG1 在 reset 前 `14,998` feed、
最大间隔 `3.926687 ms`、零 timeout，和 instrumentation 前边界基本
重合。该结果证明约十万次小 transaction 是 controller 边界真实收到的
guest command 序列，且主要虚拟时间位于相邻 command 之间；仍不能命名
具体 legacy guest driver/IRQ 函数或关闭 startup UI/非空应用帧。
`RUNTIME-03` 保持 `OPEN`。全部为 virtual-device validation；物理
Flash/cache、RF、电气和硬件时序为 `NOT RUN`。见
[证据](evidence/2026-10-29-core2-ssi-transaction-profile/README.md) 和
[机器摘要](evidence/2026-10-29-core2-ssi-transaction-profile/summary.json)。

## 2026-10-29：Core2 legacy SSI command correlation

新增 `0072-esp32-ssi-command-correlation.patch`，在 `0071` 上增加有界
command-length、per-command gap 和 command transition 稀疏表；每张表都有
overflow 计数。QEMU 重建后 SHA256 为 `4aa418e6…`，patch SHA256 为
`107cc478…`。

同一 public `UIFlow_Core2 v1.15.4` 在 WDT-off、`qemu-wifi`、
`icount shift=5` 的 80 秒控制中记录 `105,346` transactions 和
`105,345` 个 gap。联合结果包括 `0x05/1` `50,071`、`0xBB/64`
`49,882`；主要 transition 为 `0xBB->0x05` `49,582`、
`0x05->0xBB` `49,600`，确认 status/64-byte read 交替循环。
command-length、per-command gap 和 transition 总数分别严格等于
transaction 或 `transaction-1`，overflow 全为 `0`。

按当前 command 归因的 gap：

- `0x05`：`65,670,563,678 ns`，占 `82.398%`，平均
  `1.3115489 ms`；
- `0x00`：`13,849,241,407 ns`，占 `17.377%`；
- `0xBB`：`152,263,360 ns`，占 `0.191%`，平均约 `3.05 us`；
- 其余 command：`28,533,432 ns`，占 `0.036%`。

因此主要预算位于 64-byte Fast Read 后、下一次 status read 前的 guest
工作区，而不是 controller 收到 status command 后的单次数据操作。
normal-WDT 控制仍在 `7.249439872 s` stage-0、
`17.249440926 s` first reset；TG1 reset 前 `14,999` feed、最大间隔
`3.926688 ms`、零 timeout，说明 instrumentation 没有改变失败边界。
具体 guest driver/IRQ 函数尚未定位，`RUNTIME-03` 保持 `OPEN`。全部为
virtual-device validation；物理 Flash/cache、RF、电气和硬件时序为
`NOT RUN`。见
[证据](evidence/2026-10-29-core2-ssi-command-correlation/README.md) 和
[机器摘要](evidence/2026-10-29-core2-ssi-command-correlation/summary.json)。

## 2026-10-29：Core2 legacy SSI command issuer PC

新增 `0073-esp32-ssi-command-pc.patch`，在 `0072` 上增加有界稀疏
command/CPU/issuer-PC 表及 overflow 计数；仅显式 freeze 时输出，不改变
SPI、调度、watchdog 或 accelerator。冻结后的 QEMU SHA256 为
`e2efbc67…`，patch SHA256 为 `3655b5b3…`。

同一 public `UIFlow_Core2 v1.15.4` 在 WDT-off、`qemu-wifi`、
`icount shift=5` 的 80 秒控制中记录 `105,161` transactions。command/
CPU/PC 表总数同为 `105,161`，overflow 为 `0`。`0x05` 共 `49,972`
次，其中 `49,961` 次来自 `0x4006222c`，该地址位于 IDF ESP32 ROM
`esp_rom_spiflash_read_user_cmd=0x400621b0` 与
`esp_rom_spiflash_read_status=0x4006226c` 之间；`0xBB/64` 共
`49,783` 次，其中 `49,452` 次来自应用 segment 5 的
`0x40093b57`（load `0x400924d8`、offset `0x167f`）。没有 matching
legacy ELF/MAP，因此不能命名精确应用函数。

同一 QEMU SHA 的 normal-WDT 控制在 `7.253606494 s` 触发 stage-0、
`17.253607230 s` 首次 reset；TG1 reset 前 `14,998` feed、最大间隔
`3.926687 ms`、最后 feed 距 reset `0.813376 ms`、零 timeout。
`RUNTIME-03` 保持 `OPEN`。并发诊断另暴露并修正 runner 的
`free_port() -> serve.py` 端口竞态：`run_wdt_liveness.py` 和
`run_pause_sweep.py` 现可显式传 `--service-port`。首轮缺 stderr 控制
保留为失败证据，不参与结论。全部为 virtual-device validation；物理
Flash/cache、RF、电气和硬件时序为 `NOT RUN`。见
[证据](evidence/2026-10-29-core2-ssi-command-pc/README.md) 和
[机器摘要](evidence/2026-10-29-core2-ssi-command-pc/summary.json)。

## 2026-10-29：正式 GitHub Pages 部署与公开 CoreS3 验收

原仓库已启用 GitHub Actions Pages 来源，并在 main 提交
`8e47c6ba83c042398d767a8d56ff47c16b927181` 手动运行
`publish=true`、前缀 `/m5stack-esp-emulator/`。固定源码 C/QEMU 构建、
LittleFS 组合、静态导出和 Actions 内真实 CoreS3 guest 验收完成；
构建 `13m53s`，部署 `14s`。正式地址
<https://m5agent.github.io/m5stack-esp-emulator/> 返回 HTTP 200，
公开 manifest 声明 `1922` 个资产、`service_url` 为空且
`firmware_bundled=false`。

部署后从正式 HTTPS 地址独立执行同一真实 C/QEMU 验收器，21 项检查全部
PASS：共享内存、实际 RGB 帧、触摸正反例、PIR 双向状态、QMP 暂停/继续、
四档布局、停止/重开、Worker/iframe 清理、无服务/本机模拟器请求及无 JavaScript
错误。公开报告 SHA256 为
`3251b33ef5fb76340a48f8cbd3e780ee3b9ce86caf613f176b58a90ffa6bee33`；
运行时/固件身份、Actions 链接与边界见
[正式部署证据](evidence/2026-10-29-github-pages-production/README.md)
和[机器摘要](evidence/2026-10-29-github-pages-production/summary.json)。
结论限定为 browser virtual-device validation；默认墙钟调度、长期稳定性、
网络、音频、其它设备/固件/Unit、Flash 持久化和物理硬件仍 `NOT RUN`。

## 2026-10-29：StopWatch / StickS3 / Core2 UIFlow2 全接口复测

三台当前原厂 UIFlow2 `v2.5.3` 在 QEMU `fccfa931…` 上并发执行：
system runtime 各 `50 PASS + 1 STATE_PASS`、shared corrections 各
`7/7`；sockets `23/23`、MQTT `42/42`、network `14/14`、EzData
`17/17`、EasySocket `57 + 1 N/A`。StopWatch/StickS3 audio player
`15/15`、recorder `12/12`；三台 ESP-NOW/native ESP-NOW loopback
分别通过 `12 + 5 STATE_PASS + 1 CONFIGURED_UNVERIFIED` 和
`21 + 21 STATE_PASS + 3 CONFIGURED_UNVERIFIED`。已选 peripherals、
IMU、电源、StopWatch IOE/PM1、StickS3 IR 和 Core2 Speaker/Mic 组完成
串口、host-action、frame/QOM 或 units 交叉核对。

StopWatch/Core2 各执行 28 类、505 个 M5UI 文档方法，分类均为
`407 STATE_PASS + 80 PENDING_FRAME_OR_INPUT + 3
PENDING_FRAME_OBJECT_REMOVAL + 11 DOCUMENTATION_MISMATCH +
1 EXPECTED_UNSUPPORTED + 3 FAIL`，最终 `28/28` 帧非黑。stock 三失败为
Canvas triangle descriptor、Image float scale 和 integer Spinbox step；
StopWatch candidate 得到 `4/4` 状态和 `2/2` frame oracle，Core2
candidate 得到 `4/4` 状态但全屏刷新仍条带/坐标错误。StickS3 当前镜像
不导出 `m5ui`。

BLE 测试身份对齐后，StopWatch/StickS3 分别用 `M5-STOPWATCH-UNIFIED`、
`M5-STICKS3-UNIFIED` 扫描仍无可连接 advertisement，Core2 在
`UNIFIED_CORE2_IO_CONFIG_READY` 前超时；stock GATT 保持
`BLOCKED_MODEL`。本轮修复 M5UI runner 的设备尺寸/旋转、最长 120 秒
program 预算、完整 BLE identity 和 Core2 blocker 文案。平台回归
`1406` 项 `OK`、`1` skip；生成器、compileall、scoped Ruff 和 diff check
均 PASS。全部为 virtual-device validation；Core2 legacy `RUNTIME-03`、
stock BLE、外部/加密 ESP-NOW、RF/timing 和物理硬件仍 `NOT RUN`。见
[证据](evidence/2026-10-29-three-board-uiflow2-full-retest/README.md)
和[机器摘要](evidence/2026-10-29-three-board-uiflow2-full-retest/summary.json)。

## 2026-10-29：Core2 M5UI panel DMA 双写修复

`0074-esp32-spi-panel-dma-dedup.patch` 修复 classic ESP32 SPI panel 的
同笔 DMA 双消费：`DMA_LINK` descriptor 已把完整像素写入 panel 后，
`SPI_CMD` 事务又通过 64-byte CPU data register 及其重复 tail 写入一次。
`M5SW_PANEL_RAMWR_TRACE` 在修复前测得 48 个 `320x10` RGB565 strip 应写
`6,400` bytes、实际写 `12,736` bytes，20x60 image window 应写 `2,400`
、实际写 `4,736`；修复后 54 个 RAMWR window 全部 `written == expected`。

同一 hash-pinned Core2 M5UI candidate 在 frozen QEMU `9bf74439…` 上由
triangle/image `2 FAIL` 变为 `2 FRAME_PASS`，4 个状态 oracle 继续
`4/4 PASS`。最终 frame SHA256 为 `5a074d29…`，画面完整且无条带。
MADCTL=true、rotation=0 和 READY 后延迟重取帧三个控制都未消除修复前
条带，排除 rotation/oracle/capture timing 解释。同一 QEMU 的三设备
并发 smoke 中，StopWatch/StickS3/Core2 system runtime 各
`50 PASS + 1 STATE_PASS`、shared corrections 各 `7/7 PASS`，所有
session 均取 evidence ZIP 后以 `purge=0` 停止。当前限定为
virtual-device validation；物理 ILI9342 DMA/SPI timing、电气和真机视觉
仍 `NOT RUN`。见[证据](evidence/2026-10-29-core2-m5ui-dma-dedup/README.md)
和[机器摘要](evidence/2026-10-29-core2-m5ui-dma-dedup/summary.json)。

## 2026-10-29：Core2 stock UIFlow2 BLE via native HCI

此前 `run_protocols.py` 把 Core2 stock BLE 强制送入 `core2-unified`，
没有上传 `core2-native-hci` 所需 matching ELF，导致 timeout 被错误归类为
stock GATT 模型阻塞。runner 现在使用 `core2-native-hci`，要求显式
`--core2-elf` 并上传 artifact；ACK oracle 改为要求同一条 peer log 内
完成 connection、GATT discovery、subscription、exact write 和 exact
notification，不再依赖 guest 完成后才会出现的 host-only cycle tail。

同一个 stock `UIFlow2 v2.5.3` base `b228c0e2…`、matching ELF
`5bec056b…` 和 frozen QEMU `9bf74439…` 上，Core2 `ble-nus` 三个独立
session 均为 `8/8 PASS`。peer 实际发现 `M5-CORE2-UNIFIED`，订阅
`6e400003…`，写入 `M5_CORE2_UNIFIED`，并收到精确通知
`ACK:M5_CORE2_UNIFIED`；所有 session 均取得 evidence ZIP 且 runtime
PID gone。Core2 `m5ble-server` 为 `21 PASS + 1 ERROR`，唯一错误是 stock
API `Server.get_client` 的 `TypeError("'set' object isn't subscriptable")`，
继续作为 SDK/API 缺陷保留。

该结果只关闭当前 Core2 stock BLE NUS/native-HCI 路径；StopWatch/StickS3
stock internal-controller、BLE 安全、RF、共存、时序和物理硬件仍
`NOT RUN`/开放。见[证据](evidence/2026-10-29-core2-stock-ble-native-hci/README.md)
和[机器摘要](evidence/2026-10-29-core2-stock-ble-native-hci/summary.json)。

## 2026-10-29：Core2 UIFlow2 `m5ble.Server.get_client` 候选修复

Core2 stock `m5ble-server` 的唯一 API 错误定位到
`Server._connected_devices` 是 `set`，而 `get_client(index)` 直接执行
`self._connected_devices[index]`。`0025` 按 `connect_handle` 对连接对象
排序后应用零基索引，不改变内部集合和其他 BLE 方法。生成器先叠加
`0021` 的 UUID32 decoder 修正，最终 candidate SHA256 为 `d82c1aec…`。

同一 stock base `b228c0e2…`、matching ELF `5bec056b…` 和 frozen QEMU
`9bf74439…` 上，最终两个并发 Core2 native-HCI session 均从 stock
`21 PASS + 1 ERROR` 转为 candidate source `22/22 PASS`。两轮 peer 均实际
完成连接、GATT discovery、CCCD 订阅、写入 `M5_CORE2_UNIFIED` 并收到
`ACK:M5_CORE2_UNIFIED`；`get_client(0)` 返回回调中的同一连接对象。
报告保持 stock firmware lane 与 candidate source lane 分离，两个 session
均取得 evidence ZIP、以 `purge=0` 停止并验证 runtime/companion PID gone。

首次候选注入轮因测试夹具错误查找模块级不存在的 `M5BLE` 符号而保留为
`KeyError: M5BLE` 诊断，不计入功能结果。并发矩阵另保留两次断连后
`deinit()` timeout：stock `BLEUARTServer` 为 `7 PASS + 1 TIMED_OUT`，
candidate `m5ble.Device` 为 `21 PASS + 1 TIMED_OUT`；两次 GATT/ACK 均已完成。
协议 probe 在显式断连后等待 `2000 ms` 让自动重广告和 BLE task 收口，随后
两轮 stock `ble-nus` 均为 `8/8 PASS`、两轮最终 candidate 均为
`22/22 PASS`，且与同一 Core2 M5UI 矩阵并发。该 settle 只修正测试时序，
不声称任意负载下固件 `active(False)` 都有有界完成时间。该结论只覆盖 Core2 当前
base/ELF/QEMU/native-HCI；StopWatch/StickS3 stock controller、BLE
pairing/security、RF、共存、controller bit-exact 和物理硬件仍
`NOT RUN`/开放。见[证据](evidence/2026-10-29-m5ble-get-client-candidate/README.md)
和[机器摘要](evidence/2026-10-29-m5ble-get-client-candidate/summary.json)。

## 2026-10-29：StopWatch / StickS3 / Core2 UIFlow2 接口再次复测

在 frozen QEMU `9bf74439ddbe7225a64eb437290043729fb032525756adb834565ec412f8c197`
上重新并发执行三台当前 stock UIFlow2 `v2.5.3`。system runtime 各
`50 PASS + 1 STATE_PASS`、shared corrections 各 `7/7`、board display
分别为 StopWatch `468x468`、StickS3 `135x240`、Core2 `320x240` PASS。
Sockets、EasySocket、MQTT、network、EzData 与 ESP-NOW/native ESP-NOW
继续保持通过；StopWatch/StickS3 的 audio player/recorder 为
`15/15`、`12/12`，Core2 当前镜像不导出这两个模块。

三台 stock 仍稳定复现 `requests2.urlencode`、八个 Modbus async
`Loop.sock_recv` 和 TLS epoch 缺陷；相同 stock base 上的 requests2
candidate 各 `2/2`、Modbus async candidate 各 `50/50`、TLS candidate
各 `5/5`。Core2 stock `m5ble-server` 保持 `21 PASS + 1 ERROR`，叠加
`0021` UUID32 与 `0025` sorted-client accessor 后为 `22/22 PASS`。
Core2 `ble-nus` 在 GATT/ACK 后增加 2 秒 teardown settle 后重新
`8/8 PASS`；首轮并发下的单次 deinit timeout 作为时序 control 保留。

StopWatch/Core2 各执行 28 个 M5UI 类、505 个 widget 方法，另加
`m5ui.init/deinit`，共 507 个结果且没有未观察方法。分类均为
`409 STATE_PASS + 80 PENDING_FRAME_OR_INPUT + 3
PENDING_FRAME_OBJECT_REMOVAL + 11 DOCUMENTATION_MISMATCH +
1 EXPECTED_UNSUPPORTED + 3 FAIL`；stock 三失败仍为 Canvas triangle、
Image float scale 和 Spinbox integer step。StopWatch/Core2 candidate
均为 `4/4` 状态和 `2/2 FRAME_PASS`，Core2 frame SHA256
`5a074d29…` 与此前 `0074` 结果一致。

三台通用硬件 probe 各得到 `115 CALL_OK + 66 API_ASSERTION_PASS +
1 OBSERVED`；StopWatch 的 M5IOE1/M5PM1/vibration、StickS3 的
peripherals/IR、Core2 的 INA3221/IMU/AXP192/Mic/Speaker 均重跑。
M5PM1 缺失 fixture 的 ImportError 和 Core2 默认 AXP2101 路径的
QOM 503 都保留为 harness control，不写成固件失败；补 fixture 与
`M5SW_CORE2_PMIC=axp192` 后均通过。全部为 virtual-device validation，
真机、RF、安全和物理 timing 仍 `NOT RUN`。见[证据](evidence/2026-10-29-three-board-uiflow2-interface-retest-r2/README.md)
和[机器摘要](evidence/2026-10-29-three-board-uiflow2-interface-retest-r2/summary.json)。

## 2026-10-29：最新 QEMU 三设备 UIFlow2 接口复测

在 QEMU `05a43941c087642f274a4521c495edde88269ec1f99187742b509cc98ac49d59`
上重新并发执行三台 stock UIFlow2 `v2.5.3`。全部报告实际加载的 runtime
哈希一致；system runtime 各 `50 PASS + 1 STATE_PASS`、shared corrections
各 `7/7`，board display 分别为 StopWatch `468x468`、StickS3 `135x240`、
Core2 `320x240`。Sockets、EasySocket、MQTT、network、EzData 和
ESP-NOW/native ESP-NOW 继续保持通过；StopWatch/StickS3 audio player/recorder
为 `15/15`、`12/12`。

三台 stock 仍复现 `requests2.urlencode`、八个 Modbus async 和 TLS epoch
缺陷；对应 candidate 分别为三台各 `2/2`、`50/50`、`5/5`。Core2 stock
`m5ble-server` 保持 `21 PASS + 1 ERROR`，`0021+0025` candidate 为
`22/22 PASS`；stock `ble-nus` 使用 `core2-native-hci` 和 matching ELF
为 `8/8 PASS`。StopWatch/StickS3 stock GATT 继续为 `BLOCKED_MODEL`，
client 组为 `NOT_RUN / BLOCKED_FIXTURE`。

StopWatch/Core2 各执行 29 个 M5UI session、507 个结果且没有漏测；分类仍为
`409 STATE_PASS + 80 PENDING_FRAME_OR_INPUT + 3
PENDING_FRAME_OBJECT_REMOVAL + 11 DOCUMENTATION_MISMATCH +
1 EXPECTED_UNSUPPORTED + 3 FAIL`。Stock 三失败保持，candidate 均为
`4/4 STATE_PASS + 2/2 FRAME_PASS`，frame SHA256 分别保持
`19523193…`、`5a074d29…`。三台 hardware matrix 各
`115 CALL_OK + 66 API_ASSERTION_PASS + 1 OBSERVED`，设备本地
StopWatch M5IOE1/M5PM1/vibration、StickS3 IR TX/RX 和 Core2
INA3221/IMU/AXP192/Mic/Speaker 均重跑。

Core2 network 在三设备首轮冷启动并发时出现过一次 re-activate 后立即 scan
未看到 fixture AP；隔离重跑与随后 `4/4` 三设备并发重复均为 `14/14 PASS`。
StickS3 TLS candidate 首轮缺少 native UART-REPL bootstrap，修正后
`5/5 PASS`。两者均保留为测试控制，不写成模拟器稳定回归。平台套件
`1432` 项 `OK`、`1` 项既有 skip，四个生成器检查和 `git diff --check`
PASS；三个隔离服务、QEMU 和 BLE peer 全部清理。全部为
virtual-device validation，真机、RF、安全、声学/光学/电气和 legacy
`RUNTIME-03` 仍 `NOT RUN`/开放。见
[证据](evidence/2026-10-29-three-board-uiflow2-interface-retest-r3/README.md)
和[机器摘要](evidence/2026-10-29-three-board-uiflow2-interface-retest-r3/summary.json)。

## 2026-10-29：当前 QEMU 三设备 UIFlow2 接口复测 r4

在 QEMU `dd4b1b34a4003a6fe84263974efade9d8d85e584fcd7397bc0f13b2d77337435`
上再次并发执行三台 stock UIFlow2 `v2.5.3`。全部报告实际加载的 runtime
哈希一致；system runtime 各 `50 PASS + 1 STATE_PASS`、shared corrections
各 `7/7`，board display 分别为 StopWatch `468x468`、StickS3 `135x240`、
Core2 `320x240`。Sockets、EasySocket、MQTT、network、EzData 和
ESP-NOW/native ESP-NOW 继续保持通过；Core2 network 在三设备首轮并发即
`14/14 PASS`，相对 r3 首轮 `13/14` 改善。StopWatch/StickS3 audio
player/recorder 为 `15/15`、`12/12`。

三台 stock 仍复现 `requests2.urlencode`、八个 Modbus async 和 TLS epoch
缺陷；对应 candidate 分别为三台各 `2/2`、`50/50`、`5/5`。Core2 stock
`m5ble-server` 保持 `21 PASS + 1 ERROR`，`0021+0025` candidate 为
`22/22 PASS`；stock `ble-nus` 使用 `core2-native-hci` 和 matching ELF
为 `8/8 PASS`。StopWatch/StickS3 stock GATT 继续为 `BLOCKED_MODEL`，
client 组为 `NOT_RUN / BLOCKED_FIXTURE`。

StopWatch/Core2 各执行 29 个 M5UI session、507 个结果且没有漏测；分类仍为
`409 STATE_PASS + 80 PENDING_FRAME_OR_INPUT + 3
PENDING_FRAME_OBJECT_REMOVAL + 11 DOCUMENTATION_MISMATCH +
1 EXPECTED_UNSUPPORTED + 3 FAIL`。Stock 三失败保持，candidate 均为
`4/4 STATE_PASS + 2/2 FRAME_PASS`，frame SHA256 分别保持
`19523193…`、`5a074d29…`。三台 hardware matrix 各
`115 CALL_OK + 66 API_ASSERTION_PASS + 1 OBSERVED`，设备本地
StopWatch M5IOE1/M5PM1/vibration、StickS3 IR TX/RX 和 Core2
INA3221/IMU/AXP192/Mic/Speaker 均重跑。

Core2 网络 profile 要求显式 `M5_CORE2_RADIO_QEMU`；缺少时 `503` 被保留
为测试控制。StopWatch TLS candidate 使用默认 `dupterm`、StickS3 使用
`native` UART-REPL bootstrap，各自 `5/5 PASS`；候选 M5UI 以
`program_transport=uart-repl` 创建可见 base session 后通过。全部为
virtual-device validation，真机、RF、安全、声学/光学/电气和 legacy
`RUNTIME-03` 仍 `NOT RUN`/开放。见
[证据](evidence/2026-10-29-three-board-uiflow2-interface-retest-r4/README.md)
和[机器摘要](evidence/2026-10-29-three-board-uiflow2-interface-retest-r4/summary.json)。

## 2026-10-29：Core2 legacy RDSR 与 CAS 关联诊断

`0075-esp32-legacy-status-cas-correlation.patch` 在既有 handoff freeze
上增加三组有界诊断：`RDSR(0x05)` 返回状态及其前序 `0xBB/64`
地址/数据前缀；两次 status read 之间的 cache counter delta；以及
`s32c1i` 的 PC/caller/lock/old-owner/跨核 holder-PC 聚合。稀疏表和
固定数组都有 overflow，输出只在显式 pause 时发生。另保留一个默认关闭的
`M5SW_XTENA_CONTENDED_CAS_YIELD`，只作为失败 CAS 的 TCG-slice
负向控制。

同一 public `UIFlow_Core2 v1.15.4` normalized SHA `4d2d648b…`、
QEMU `d60e6fb0…`、`runtime=qemu-wifi`、`icount shift=5` 的 20 秒
WDT-off 诊断得到 12,093 次 `RDSR`：`0x00` 4,278 次、`0x02` 7,815 次，
bit0 WIP/BUSY 全为 `0`。11,904 次 status read 紧跟 `0xBB/64`；
这些 status gap 合计 `17.074056543 s`，占窗口 `85.370%`。所有 status
上下文均为 PS intlevel 0 和 `interrupt_request=0`。cache sync 与
state-update counter 在大多数区间继续变化，但 illegal-read 为 `0`。

同窗口记录 6,288,123 次 `s32c1i`、537,482 次成功和 5,737,336 次真实
跨核竞争。`0x3ffbf2cc` 单独占 5,482,913 次 CAS、253,241 次成功；
old-owner 常态为 free、`0xABAB` 或 `0xCDCD`，没有证明 QEMU CAS
返回值损坏。最高 failed-CAS 调用是 CPU0 `A0=0x8009655c` 在
site `0x40095b2e` 等锁 `0x3ffbf2cc`。holder-PC 以 256-byte 桶记录，
热点覆盖 `0x400958xx-0x400961xx`、`0x40096dxx` 和
`0x40097axx-0x40097bxx`；没有 matching legacy ELF/MAP，不能命名
精确函数。

normal-WDT 与 failed-CAS slice-yield 都在约 `17.249 s` 触发
`TG0` stage-1 system reset，TG1 持续 feed 且零 timeout。两次 serial
仍只有 MicroPython banner、没有 REPL prompt，frame 仍是 302-byte
black PNG；因此 failed-CAS yield 被否定为修复，`RUNTIME-03` 保持
`OPEN`。全部为 virtual-device validation；物理 cache/PSRAM timing、
RF、电气和真机均 `NOT RUN`。见[证据](evidence/2026-10-29-core2-legacy-status-cas/README.md)
和[机器摘要](evidence/2026-10-29-core2-legacy-status-cas/summary.json)。

## 2026-10-29：浏览器共享帧、host poll 与正常时钟 LVGL 候选

在主线 `322130288ea4fb2c2aab49b689e232bb2beef7f7` 基础上，固定 QEMU
来源、43 层补丁和 146 个修改文件完整重建 WASM
`9c94a9407893fa7d953d1bf1932769ff52e90b3b1455f98a90185ff2bf05cba1`。
`0014` 从真实 QEMU display surface 读取有界共享 RGB565 快照，校验一致性
后只传 dirty update；`0015` 修正 SDK 3.1.50 忽略 poll timeout 的 host
pthread 空转，没有改 guest 时钟、WDT 或 vCPU 指令执行。

性能对照顺序运行于同一 Apple M4 Pro、Chrome 156 与 ANGLE Metal，
旧、新 runtime 使用相同 stock/div8 fixture Flash
`78961297e751ec9c743b4cdf89cc2c137e7e2c801dda3ead9df2ea45d59fbd3f`。
CPU `100%` 为一个逻辑核；早期软件 renderer 和并行编译样本未用于对照。

| 同固件测量 | 旧 runtime | 共享帧 + host 等待修复 |
| --- | ---: | ---: |
| 运行 CPU 平均 | 132.05% | 49.95% |
| 暂停 CPU 平均 | 105.60% | 4.78% |
| 停止 CPU 平均 | 3.02% | 2.62% |
| 静态画面请求/s | 1.30 | 30.99 |
| 静态画面传帧/s | 1.30（重复像素） | 0（无重绘） |
| 触摸松开到计数像素，中位数 | 1317.66 ms | 966.82 ms |

运行 CPU 下降约 `62.2%`；静态请求率不代表动画 FPS，触摸仍有明显延迟。
真实 SDK poll/pipe/pthread 的六项 host controls 另验立即就绪、有限/无限
等待和跨线程唤醒；这些 controls 本身不执行 guest。

正常时钟使用独立 Flash
`e9500994f4c0e1708ec35f5a46146225ac330d210a2427e1fc537c33635d9554`、
div1 和显式 `0026` SDK Python 调度候选。候选在已有 VM callback 内直接执行
LVGL、累计实际 guest elapsed ticks，并在 `finally` 清除 guard；未修改 stock
frozen SDK，也未实现 C Timer 第一层 coalescing。严格同 guest 回归 `25/25`
覆盖实际 RGB565/可读字形、负触摸、两次 pressed/released/clicked、PIR
`0→1→0` 与 QOM/画面变化、LVGL timer 星标动画、暂停恢复、停止前 evidence
和历史；exit `0`，五个 Workers 清零、显式 disposal 完成且 iframe 移除。
SDK 固定 preimage 的八项回归、fixture 六项、composer 七项与真实 Chromium
包装十九项分别通过，不混作 guest 功能检查。

候选持续动画的独立 20 秒窗口实际像素变化约 `8.90/s`、轨迹速度
`99.77 px/墙钟秒`（源码目标 `100 px/guest秒`），guest/LVGL 与 host 速率
约 `0.9997`、调度错误为 `0`。该负载运行 CPU 为 `161.97%`，触摸松开到
回调/计数像素中位数约 `867/1247 ms`；它与旧静态 fixture 不同，不能作为
同固件 CPU 或输入提速对照。QMP/channel ACK 约 `35 ms`，较长延迟仍位于
ACK 之后到 UART 观察到 guest release 之前，当前证据不能唯一归因到
触控控制器、guest 读取、LVGL 或 UART 观察中的某层。

这些均为本地 browser virtual-device validation；正式 Pages 仍为既有版本，
native 设备组、其余板型/固件/Unit、长期稳定性及物理硬件不继承通过。
原始 Flash/ROM/帧/日志在 ignored/local archive，完整运行、构建和报告哈希见
[性能与板型证据](evidence/2026-10-29-wasm-performance-devices/README.md)、
[性能机器摘要](evidence/2026-10-29-wasm-performance-devices/summary.json)与
[正常时钟 LVGL 候选](evidence/2026-10-29-browser-lvgl-wallclock/README.md)。

## 2026-10-29：浏览器四板五个固定 fixture 的逐板公开 UI 准入

相同 WASM `9c94a940…cba1` 下，public-v4 导出先串行完成 CoreS3
stock/div8、CoreS3 wallclock candidate、AtomS3R 和 StickS3 四个 fixture，
合计 `84/84` 检查通过。该导出 manifest SHA256 为
`baab0f78c82de2bd93013fa937934443ae363c37b212e241db4bb67e443e4bcb`，
aggregate 报告 SHA256 为
`97eb67cc97d1ab56493f66e910bd3dce65ff6f02f011a708f862e8d697c5b345`。

Core2 候选公开 UI 验证通过后，registry promotion 为 public，另导出
public-v5 并单独重验 Core2，`17/17` 检查通过。该导出 manifest SHA256 为
`187cf38ad80dc400af07d7d2ef6f35e9b9e73eaf167c9241fb76558f4204ea72`，
Core2 报告 SHA256 为
`ff67399261a7cb7e4c700d8009fe164d01f962fecf90ac3e39962e5677e550e8`。
v4→v5 仅三个元数据/fixture 资产变化，其余 1929 个资产与执行 JS/runtime
保持一致。`84+17` 是两次明确导出的检查总数，不能写成 v5 全聚合运行。

| 新增设备 | 实际 framebuffer | 完整组合 Flash SHA256 | 真实公开 UI 输入 |
| --- | --- | --- | --- |
| AtomS3R | 128×128 | `39c8204958c09516407ee6743d532777b7ac81f7650d2fbf7c1038587b361a80` | focused model button press/release |
| StickS3 | 135×240 | `a8a88bf4fd2736d4bfd2f4c629b4040c0d38ca8d1ec54156dd74b34cd5a38632` | focused model button press/release |
| Core2 | 320×240 | `5d252ee60ce0f6a481b13ccdf6f911ac0c41687b888ef273dc7c455e62a5b2c2` | DOM touch press/release |

新增三板均在 div1 下使用原固件驱动、本地 LittleFS 组合与同 guest 帧/输入；
Core2 使用保留固件 console 的专用 boot。每个 fixture 分别核对实际画面、
输入结果和退出清理，公开 profile 必须同时存在于本次 runtime 的
`compiled_profiles`；machine help、编译入库或 native PASS 不能单独准入。
六个剩余 Xtensa candidate、C6 RISC-V、P4、Linux ARM64、stock 菜单、
网络/音频/其它 Unit、任意固件和物理硬件均未继承。正式 Pages 仍为旧版本。
分批报告、runtime/ROM/固件身份与检查结果见
[性能与逐板证据](evidence/2026-10-29-wasm-performance-devices/README.md)和
[逐板准入摘要](evidence/2026-10-29-wasm-performance-devices/board-admission-summary.json)。

## 2026-10-29：ESP-NOW 两个独立 guest 的明文外部 peer 交换

新增
`0076-esp32-external-espnow-peer-bridge.patch`，SHA256
`de39dd922d15bc2ad3827a13293d86dc2a2f0dafcfe2036783730dfab8037c62`。
桥接只在两个 controller 都配置成对的 loopback UDP 端口时启用，只转发
802.11 management action frame；发送仍经 guest 正常 controller TX DMA，
接收仍经目标 controller 正常 RX DMA，不合成 Python payload/callback。
同一 guest 的 `0067` loopback 与该 lane 明确互斥。最终 QEMU SHA256 为
`df0e20f176494a9de8e32361dbc865688c5e72791207793d0bdb0b5a947b616a`。

StopWatch↔StickS3 的两个独立 session 分别收到对方 payload
`57/57` 与 `58/58`，bridge TX/RX 均为 `58/58`。Core2↔StopWatch 的
Core2 收到 `14/14`，StopWatch 收到 `44/44`；Core2 较慢的 UIFlow2 初始化
由 12 秒有界收敛窗口覆盖，4 秒窗口只作为 harness 过短失败保留在 ignored
运行记录。四个 session 均使用 `purge=0` 停止，terminal state 为
`stopped`、QEMU PID 已消失，停止前取得 serial/frame/evidence ZIP。

该结果关闭 `RUNTIME-06` 的“两个独立 guest 完成未加密 action-frame
交换”里程碑，但任务仍为 `PARTIAL`：PMK/LMK/CCMP、错误 key、
peer add/update/delete、replay、loss/retry、超过两个 peer 的 fabric、
channel/rate、bit-exact controller、RF/antenna、电气时序和真机均
`NOT RUN`。全部为 virtual-device validation。见
[证据](evidence/2026-10-29-espnow-external-peer/README.md)和
[机器摘要](evidence/2026-10-29-espnow-external-peer/summary.json)。

## 2026-10-29：ESP-NOW external peer 的 key-bound AES-CCMP

新增 `0077-esp32-espnow-external-ccmp.patch`，SHA256
`4a0aa4fa4d92ddf00d02e62136c4bc881b4a5b6e73edeb78a835feb94a74e095`。
该 patch 在 `0076` 的 independent-guest bridge 边界执行真实 AES-CCMP：
PMK 以 AES-128-ECB wrap LMK，plaintext LMK 不进入 controller state；TX
移除 guest hardware envelope 后以新 PN/8-byte MIC 加密 action body，RX 在
正常 DMA 注入前验证 MIC，认证失败直接丢弃。最终 QEMU SHA256 为
`5340171ca484ce7ee3b13a0538a35c5f22fcd3a2ff726fa7a902424ff4d7d179`。

StopWatch↔StickS3 完成明文回归、正确 key、错误 LMK 和 wrong-PMK/same-LMK
四条路径；Core2↔StopWatch 完成正确 key 与错误 LMK。十二个独立 session 中，
正确 key 均双向收到对方 payload；两条错误 LMK 场景的两个方向均为
`EXPECTED_DROP`、`rx_packets=0`，同时 bridge TX/RX 仍大于零，证明数据已到达
peer controller 后才因 MIC 失败被丢弃。wrong-PMK/same-LMK 按 ESP-NOW 语义
继续 PASS，因此不能把它当作错误 payload key 负控。所有 session 均
`purge=0` 停止，terminal state 为 `stopped`、QEMU PID 已消失并保留 history。

PMK/LMK 现在从 API snapshot 和 persisted session JSON 脱敏为
`<redacted>`。早期“原样搬运 guest protected envelope”控制在错误 LMK 下仍
PASS，因此被拒绝；只有实际 CCMP/MIC 实现进入本轮结论。

该结果关闭 `RUNTIME-06` 的 key-bound CCMP fixture 正负控，但任务仍为
`PARTIAL`：guest `set_pmk`/`add_peer` key-state 传播、key rotation、
peer add/update/delete、replay、loss/retry、超过两个 peer 的 fabric、
channel/rate、bit-exact controller、RF/antenna、电气时序和真机均
`NOT RUN`。全部为 virtual-device validation。见
[证据](evidence/2026-10-29-espnow-external-ccmp/README.md)和
[机器摘要](evidence/2026-10-29-espnow-external-ccmp/summary.json)。

## 2026-10-29：ESP-NOW external CCMP PN anti-replay

新增 `0078-esp32-espnow-external-ccmp-replay.patch`，SHA256
`b30c56272dba2fd6e4000ee8b12f82a08e57ccadf8bc8e0d0d42488b5baa1adc`。
该 patch 只允许 MIC 验证成功的 encrypted frame 推进单 peer receiver PN；
equal/older PN 在 `espnow_peer_wrap_rx_envelope` 和 normal RX DMA 之前
丢弃。Session realize/cleanup 与 wrapped key state 一起重置 PN。最终 QEMU
SHA256 为 `be7c376550829427b0fc72ada75f9d06e2246feaa64b2c222904d5a17a3c4076`。

replay fixture 使用 UDP proxy 转发真实 bridge datagram；在两个方向都已
通信后，仅对一帧 left→right datagram 额外发送一次。两个方向各转发 `58`
帧、`replay_sent=true`，StickS3 receiver 的 trace 从 `58` 增至 `59` 并记录
一次 `[espnow-peer] RX drop: CCMP PN replay`；双方正常 peer payload 仍为
`57/58`，没有重复到达 guest callback。wrong-LMK 回归两侧仍
`rx_packets=0`，Core2↔StopWatch encrypted 回归为 `15/44`。

六个 session 均 `purge=0` 停止，terminal state 为 `stopped`、QEMU PID
已消失并保留 history。该结果关闭单 peer monotonic replay fixture，但
`RUNTIME-06` 仍为 `PARTIAL`：多 peer/乱序 replay window、PN wrap 与
key rotation、guest key-state 传播、peer lifecycle、loss/retry、
channel/rate、bit-exact controller、RF/antenna、电气时序和真机均
`NOT RUN`。见[证据](evidence/2026-10-29-espnow-external-ccmp-replay/README.md)
和[机器摘要](evidence/2026-10-29-espnow-external-ccmp-replay/summary.json)。

## 2026-10-29：ESP-NOW native peer add/delete/modify 生命周期

stock UIFlow2 `espnow.ESPNow` lifecycle runner 在 QEMU
`be7c3765…` 上验证独立 guest 的 encrypted peer 生命周期。
StopWatch↔StickS3 与 Core2↔StopWatch 均完成 `add_peer` 后
`peer_count=[1,1]`、双向 PRE 同步、`del_peer` 后 `[0,0]`、删除后
`get_peer`/`send` 的 `OSError` 负控、重新 `add_peer`/`mod_peer` 后
`[1,1]`，以及 post-resume encrypted payload 双向交付。

四个 session 的 `get_peer_not_found`、`send_rejected`、`modified`、
`pre_synced`、`post_resumed` 全为 true；均 `purge=0` 停止、runtime PID
消失并保留 history。Core2 首轮暴露 runner 单向屏障竞态：StopWatch 收到
Core2 PRE 后立即删除，较慢 Core2 尚未看到回向 PRE；delete/re-add/modify
本身已 PASS。runner 改为首次匹配后继续发送 PRE 1.5 秒再删除，两个设备对
最终均 PASS。

该结果关闭 stock native guest 的 encrypted peer add/delete/modify
生命周期，但 `RUNTIME-06` 仍为 `PARTIAL`：guest key-state 写入 QEMU
bridge、key rotation、m5espnow wrapper、多 peer/乱序 replay window、
loss/retry、channel/rate、bit-exact controller、RF/antenna、电气时序和
真机均 `NOT RUN`。见[证据](evidence/2026-10-29-espnow-peer-lifecycle/README.md)
和[机器摘要](evidence/2026-10-29-espnow-peer-lifecycle/summary.json)。

## 2026-10-29：M5ESPNow wrapper peer lifecycle

stock `m5espnow.M5ESPNow` wrapper 在同一 QEMU `be7c3765…` 上完成
StopWatch↔StickS3 与 Core2↔StopWatch 的 external encrypted peer 生命周期：
`set_pmk_encrypt`、`set_add_peer`、`get_peer_list(1)`、bidirectional PRE
barrier、`set_delete_peer`、peer list/count 清空、delete 后 `send_data`
no-op、re-add、peer list 恢复和 post-resume 双向 payload。

四个 session 的 `initial_count/readded_count=[1,1]`、
`deleted_count=[0,0]`、`deleted_peer_list_empty`、
`send_after_delete_noop`、`peer_list_restored`、`pre_synced`、
`post_resumed` 均为 true。M5ESPNow wrapper 在 peer 缺失时静默跳过
`send_data`，与 native `send` 的 `OSError` 行为按 API 分开记录。所有
session 均 `purge=0` 停止、runtime PID 消失并保留 history。

该结果关闭 stock M5ESPNow wrapper 的 peer add/delete/re-add 生命周期，
但 `RUNTIME-06` 仍为 `PARTIAL`：guest key-state 写入 QEMU bridge、
key rotation、多 peer/乱序 replay window、loss/retry、channel/rate、
bit-exact controller、RF/antenna、电气时序和真机均 `NOT RUN`。见
[证据](evidence/2026-10-29-espnow-m5espnow-lifecycle/README.md)和
[机器摘要](evidence/2026-10-29-espnow-m5espnow-lifecycle/summary.json)。

## 2026-10-29：ESP-NOW external CCMP 64-frame replay window

新增 `0079-esp32-espnow-external-ccmp-window.patch`，SHA256
`c4f40a614412db0b0c642f448820bb1acb8cf9bbe980df4e20e15d5c74556e0c`。
该 patch 将单 peer 严格 monotonic PN 检查升级为 64-frame authenticated
bitmap：新 PN 向前移位窗口，window 内未见 PN 接受一次，duplicate 和窗口外
PN 在 MIC 成功后丢弃；MIC 失败不推进 state。最终 QEMU SHA256 为
`ef88746915960fe26a275cccfefcbb506cbc0f7d322747faad81a4a0916661cd`。

`ReorderProxy` 在两个方向均已通信后暂存一帧 left→right datagram，收到下一
帧后先发第二帧再发 held first frame。双向各转发 `58` 帧、`reordered=true`、
held frame released、proxy error 0；receiver `replay_drops=0`，StopWatch/
StickS3 peer payload 为 `57/58`。duplicate replay 负控仍令 StickS3 RX `59`
且记录一次 replay drop；Core2↔StopWatch encrypted 回归收到 `14/44`。

六个 session 均 `purge=0` 停止、runtime PID 消失并保留 history。该结果
关闭单 peer bounded reordering，`RUNTIME-06` 仍为 `PARTIAL`：multi-peer
replay window、PN wrap/key rotation、guest key-state 写入 bridge、
loss/retry、channel/rate、bit-exact controller、RF/antenna、电气时序和
真机均 `NOT RUN`。见
[证据](evidence/2026-10-29-espnow-external-ccmp-window/README.md)和
[机器摘要](evidence/2026-10-29-espnow-external-ccmp-window/summary.json)。

## 2026-10-29：ESP-NOW stock guest controller key-state

新增 `0080-esp32-espnow-guest-key-state.patch`，SHA256
`c827a3e6e76f591b319379342e099a5cd4ffd086029fb514cb99c61a72e2babc`。
匹配固件的 `mt_set_lmk -> ic_set_key -> hal_crypto_set_key_entry` 路径
确认 classic ESP32 key store 位于 `0x3ff74400`，ESP32-S3 位于
`0x60034400`；entry stride `40` bytes、key data offset `8`，本轮 stock
固件使用 extended slot `24` 和 valid bit `0x01000000`。

模型只在 16-byte LMK 全部写入且 valid bit 已置位后启用 external bridge
key。runtime-env 不包含 PMK/LMK。StopWatch↔StickS3 与
Core2↔StopWatch 的正控均为 PASS，双端 `guest_key_ready=1`，正常 peer
payload 分别为 `58/59` 与 `15/45`。不同 guest LMK 负控中双端均
`EXPECTED_DROP`、`rx_packets=0`，MIC failure 发生于 RX DMA 前。

delete/re-add/modify 后把双端 LMK 轮换为新共享值，两设备对的
pre-sync、peer 恢复和 post-resume 均为 true；每个 session 观察到四次
key-ready 状态和两次 clear，证明 replacement 重置 active key/replay
state 而不是继续沿用旧 fixture。十二个 session 均 `purge=0` 停止、
runtime PID 消失并保留 history。最终 QEMU SHA256 为
`d2f25608dce3d4b4ff8951b1b89a778d52a57286bfb460f7959ddec696e48796`。

该结果关闭单 peer stock guest key-state 和 key rotation，`RUNTIME-06`
仍为 `PARTIAL`：multi-peer key routing/每 peer replay window、
3+ peer fabric、PN wrap、loss/retry、channel/rate、bit-exact controller、
RF/antenna、电气时序和真机均 `NOT RUN`。见
[证据](evidence/2026-10-29-espnow-guest-key-state/README.md)和
[机器摘要](evidence/2026-10-29-espnow-guest-key-state/summary.json)。

## 2026-10-29：ESP-NOW 三 guest shared-LMK fabric

新增 `0081-esp32-espnow-peer-fabric.patch`，SHA256
`b86d3561d503139a4ae8dbda6c4699534b478113ff681784012e562d4d8cf7ca`。
该 patch 在 QEMU 二进制
`de8d5b07a31861bf3aae0731ad21da772753cb1bd1388f5b678bdcf23a0ef9b1`
上增加 opt-in 三 guest UDP broker。每个 controller 在 CCMP 前写入自己的
synthetic public MAC；broker 在 MIC 后不改写 transmitter/address3，RX
保留 broker 提供的 source peer。replay window 按 authenticated
source-peer MAC 分片，共 8 个 slot、每 slot 64 frame，且 MIC 验证先于
replay 判定。

StopWatch、StickS3、Core2 三端正控均为 PASS：`peer_count=[2,2]`，
各自收到另外两个 peer 的 payload；TX/RX 分别为 `844/854`、`828/862`、
`880/352`，各自 `guest_key_ready=2`、`replay_drops=0`。broker 观察到全部
六个 directed path，错误为 `0`。

replay 负控复制一帧真实 forwarded frame 后，StickS3 精确记录
`replay_drops=1`，StopWatch 与 Core2 精确为 `0`，三方正常 payload 仍 PASS；
runner 对这组 `1/0/0` 结果做强断言。
两轮各三个 session 均 `purge=0` 停止、runtime PID gone、history retained。
首轮“CCMP 后改写受 AAD 保护的地址”实现造成 MIC 全失败，已丢弃；最终版本
改为加密前注入 public MAC。readiness 也从独立 barrier 改为与持续 payload
交换共用同一个循环，避免慢启动 Core2 错过其它两端。

该结果关闭 `RUNTIME-06` 的三 guest shared-LMK fabric、per-source replay
window 和 fabric replay 负控。任务仍为 `PARTIAL`：per-peer LMK routing、
PN wrap、loss/retry、channel/rate、bit-exact controller、RF/antenna、
电气时序和真机均 `NOT RUN`。见
[证据](evidence/2026-10-29-espnow-peer-fabric/README.md)和
[机器摘要](evidence/2026-10-29-espnow-peer-fabric/summary.json)。

## 2026-10-29：ESP-NOW per-peer LMK routing

新增 `0082-esp32-espnow-per-peer-key-routing.patch`，SHA256
`5405d62fe3e4b6fff9cd1b41129b32d296a56b8a288e927ac19e1770acb88a6c`。
匹配的 UIFlow2 ELF 显示 stock `wDev_Insert_KeyEntry` 把 6-byte peer
address 复制到 key descriptor bytes `3..8`，`hal_crypto_set_key_entry`
再写成 controller key entry 的前 6 bytes；LMK 仍在 entry offset `8`。
classic ESP32 与 ESP32-S3 的 stock 函数分别位于 `0x402e2178` 和
`0x42182fc0`。

最终 QEMU 二进制
`9c36bb527f441b65acc16aff09728ae66e98ea19957a42fbc8bc087d52c9e5e0`
只在 valid、8-byte metadata 和 16-byte LMK 全部写入后使用 slot。fabric
TX 按 receiver peer、RX 按 frame transmitter peer 选择 guest key，每个
slot 保存独立 TX PN；replay window 继续按 source peer 分片。

shared-LMK 回归仍为三端全路径 PASS。pairwise 正控使用 A-B、A-C、B-C
三个不同 LMK，三端均把两个 peer 写入 extended slots `23`、`24`，
`guest_key_ready=2`；六条 directed payload 全部交付。TX/RX 分别为
`848/878`、`856/874`、`900/370`，全部 `replay_drops=0`。

cross-wire 负控只把 role B 对 A 的 LMK 改成 B-C 的 LMK。broker 仍转发
全部六条路径，但 A/B 对错误 peer 的 source 和 payload match 均为 `0`，
A-C/B-C 保持 PASS；A/B trace 分别出现 `470/472` 次 peer-key/CCMP
validation failure，Core2 为 `0`。runner 同时断言 expected link、source
和 payload 矩阵，不能把普通掉帧误判为该负控 PASS。

direct `guest-key` StopWatch↔StickS3 回归也保持。四条 lane 共 11 个
session，全部 `purge=0`、terminal `stopped`、runtime PID gone、history
retained。ESP-NOW controller/patch contracts 为 `47/47 PASS`，patch
forward/current-source/reverse 均 PASS。

该结果关闭 `RUNTIME-06` 的 per-peer LMK routing 和错误 peer-key
fail-closed 路径。任务仍为 `PARTIAL`：PN wrap、loss/retry、channel/rate、
bit-exact controller、RF/antenna、电气时序和真机均 `NOT RUN`。见
[证据](evidence/2026-10-29-espnow-per-peer-key-routing/README.md)和
[机器摘要](evidence/2026-10-29-espnow-per-peer-key-routing/summary.json)。

## 2026-10-29：ESP-NOW CCMP PN exhaustion and rekey

新增 `0083-esp32-espnow-ccmp-pn-exhaustion.patch`，SHA256
`3e9d54b16b0ec3429347bb9d36efe96755935e2cff3d045cf3af3b0b82adcfa9`。
48-bit CCMP transmit PN 到达 `0xffffffffffff` 后 fail closed，不再编码
zero PN。测试 seed 从上限前 64 frame 开始，最终 QEMU 为
`1f3bb7dbbf4b2b32f29e065c02dbe20f08188518c01bd39ec5eb00c724574262`。

StopWatch↔StickS3 先完成 encrypted barrier，再发送 128 个 burn frame。
两端各记录 65 次 PN exhaustion、0 replay drop；安装新 LMK 后 PN 从
zero 重启，post payload 分别为 `164/163`。相同 LMK 重写负控中
`guest_key_ready=1`，各自记录 `183` 次 exhaustion、0 replay drop，
post payload 均为 `0`，证明只重写相同 key 不会绕过 PN 耗尽。

实现同时修正 key 更新顺序：metadata/LMK 和 valid bit 全部完成后才
reconcile；相同 metadata/LMK 保留 TX PN 与 replay state，只有实际 key
变化才清 replay 并从 zero 开始。shared-LMK、pairwise 正控和 B/A
cross-wire 在最终 QEMU 上全部重绑 PASS。13 个 session 均 `purge=0`、
terminal `stopped`、runtime PID gone、history retained。ESP-NOW
controller/patch contracts 为 `51/51 PASS`，patch
forward/current-source/reverse PASS。

该结果关闭 `RUNTIME-06` 的 PN exhaustion 和 new/same-LMK rekey 语义。
任务仍为 `PARTIAL`：loss/retry、channel/rate、bit-exact controller、
RF/antenna、电气时序和真机均 `NOT RUN`。见
[证据](evidence/2026-10-29-espnow-ccmp-pn-exhaustion/README.md)和
[机器摘要](evidence/2026-10-29-espnow-ccmp-pn-exhaustion/summary.json)。
## 2026-10-29：剩余 Xtensa 浏览器准入与独立 engine Worker

同步原仓库 main 至 `96ee9f33` 后，46 层 C/QEMU 固定源码完整重建；WASM
SHA256 `9d2db548e3f4b2622d9839b57311cbab7244775a492d4fff660140c19f68ac93`，
lock SHA256 `b39bba5b0dc1aaa51ac9f98210cbaca3ed324db3251d0a3cf2da3bf281a5ef4f`。
新增六板与既有四板、CoreS3 两例在同一最终公开导出独立执行 11 例，313 项
检查全过；串口/帧/输入/暂停恢复及 engine+五 pthread 在 iframe 保留时退出
均取自各自同一 guest。正式 Pages 新部署、物理硬件与原生全矩阵为 NOT RUN。

实际 C 负控分别保留 QAPI 枚举错误、迟到 systimer deadline 重放及 TCA
未读 FIFO 被 W1C 吞掉 K_INT；45 层 Cardputer N-release 失败不被新 PASS
覆盖。PaperMono 使用固定 raw-point workaround，逻辑校准与 StopWatch 触摸
偏差仍开放。平台 1505 项检查 OK（10 skipped）；最终链接/源码/报告/固件
身份、浏览器序列和边界见
[有界证据](evidence/2026-10-29-wasm-remaining-xtensa/README.md) 与
[机器可读摘要](evidence/2026-10-29-wasm-remaining-xtensa/summary.json)。

## 2026-10-29：ESP-NOW loss/retry、channel/rate 与长稳

新增 `0084-esp32-espnow-loss-channel-rate.patch`，SHA256
`91ef766541a9802336d5a3efaefc38fd28f5d7ea55107e605e2ec37fdf2594fc`。
bridge 在真实 action frame 外增加 8-byte、versioned channel/rate
envelope；RX 在 action/CCMP/DMA 前拒绝截断、错误 magic/version、异 channel
和不支持的 rate，并把 authenticated frame 的 channel/rate 写入 controller
RX metadata。最终 QEMU 为
`54e7a7f7cd0ff6f5a1d6343c06563388f49c2b0abbca4cafb850876e57ed1254`。

第一次测试将 `add_peer(channel=6)` 用在仍连接 channel 1 AP 的 stock
driver 上，guest 自身以 `Peer channel is not equal to the home channel`
拒绝发送。最终路径先完成 Wi-Fi 基线，再 disconnect/re-activate STA 到目标
home channel，随后使用 stock ESP-NOW。该失败 control 保留，不能视为 bridge
PASS。

受控 UDP proxy 在双向流量建立后丢弃 StopWatch→StickS3 前两帧；应用重试后
两端 payload PASS，发送各 `58` 次且没有 `OSError`。channel 6 正控两端
`58/58` TX/RX，channel 1↔6 负控两端各 `40` 次 channel drop 且正常 RX
packet 为 `0`。channel 6 上以 11/24 Mbps 混合发送，接收端 metadata
互见对端 rate。60 秒 soak 中 A/B TX/RX 为 `528/527` 和 `527/528`，
payload matches 为 `526/527`，duplicate、unexpected source 与 TX error
均为 `0`。

direct encrypted、replay proxy、reorder proxy、shared/pairwise 三 guest
fabric、B/A cross-wire 与 PN exhaustion/new-LMK rekey 在最终 QEMU 上全部
重绑 PASS。全部最终 session 使用 `purge=0`、terminal `stopped`、runtime
PID gone、history retained。patch forward/current-source/reverse PASS。

该结果关闭 `RUNTIME-06` 的 virtual-device loss/retry、channel/rate 与长稳
边界。bit-exact controller/baseband、RF propagation、天线、实测 channel/rate、
电气时序和 physical hardware 仍为独立 `NOT RUN`。见
[证据](evidence/2026-10-29-espnow-loss-channel-rate/README.md)和
[机器摘要](evidence/2026-10-29-espnow-loss-channel-rate/summary.json)。

## 2026-10-29：Worker claim response-loss idempotency

Device Service API/OpenAPI 升至 `1.49.0`。durable queue 的 claim 增加可选
`claim_idempotency_key`；持久内容只包含 worker identity + key 的 SHA256、
request hash、job ID 和 lease ID，不保存 raw key。相同 request 在当前 lease
仍有效时返回原 job/lease 和 `claim_idempotent_replay=true`；相同 key 对应
不同 request 返回 `409 claim_idempotency_conflict`，lease 过期或 ownership
改变返回 `409 claim_idempotency_stale`。空 no-job poll 不持久化。

真实 HTTP fixture 注册 worker、提交两个 job，并让真实 `WorkerAgent` 发起
claim。第一次服务端已签发 lease 后，客户端故意丢弃成功响应；WorkerAgent
自动重注册并复用同一 key 重试，获得原 job/lease。同一 state directory
重启后，直接 replay 仍为同一 job/lease，第二个 job 保持 queued；新 key
才领取第二个 job。`jobs.json` 不含 raw key、mode 为 `0600`，service log
不含 token。11 项 checks 全部 PASS；平台为 `1529 OK + 1 skipped`，
runtime coverage、peripheral catalog、QEMU profiles、project snapshot、
compileall 与 Node contracts 均 PASS。

该结果关闭 `NET-04/SVC-01` 的单 control-plane claim response-loss 子缺口；
物理跨主机 executor/reattach、跨主机 queue/session/evidence 持久存储、
真正网络黑障矩阵、QEMU guest/controller 状态和 worker 未拥有的外部 side
effect 仍 `NOT RUN`。见
[证据](evidence/2026-10-29-worker-claim-idempotency/README.md)和
[机器摘要](evidence/2026-10-29-worker-claim-idempotency/summary.json)。

## 2026-10-29：Lease-bound remote evidence store

Device Service API/OpenAPI 升至 `1.50.0`。认证 worker 的 evidence ZIP
现在按 job、live lease、worker instance 和 generation 派生 immutable
evidence ID，并以 ZIP SHA256 内容寻址保存。`POST /evidence` 只接受
`application/zip`；`X-M5-Job-Id`、`X-M5-Lease-Id` 和
`X-M5-Evidence-SHA256` 联合绑定 request。相同 bytes/lease 的响应丢失重试
返回原 evidence ID；不同 bytes 返回 `409 evidence_conflict`。metadata 和
content 使用 `0600` 原子文件，默认保留 90 天，并进入 `/storage` 和
`/storage/prune`。

真实 HTTP fixture 使用 2 MiB ZIP：WorkerAgent 第一次已成功上传后被注入
响应丢失，自动重注册并复用同 bytes 重试，返回原 evidence ID。control-plane
同 state directory 重启后，metadata 与 content 的 SHA/bytes 仍一致；不同
bytes 被 409 拒绝。job result 必须同时携带正确 `evidence_id` 和
`evidence_sha256`，错误 evidence ID 在终态写入前 409 fail closed。queue
和 metadata 不含 raw ZIP payload，service log 不含 token。17 项 checks
全部 PASS。平台套件 `1535 OK + 10 skipped`，Node contracts、runtime
coverage、peripheral catalog、QEMU profiles、project snapshot、OpenAPI/YAML、
compileall 和 `git diff --check` 均 PASS。

该结果关闭 `NET-04/SVC-01` 中 single control-plane 的 lease-bound evidence
response-loss/persistence 子缺口。物理跨主机 executor、共享文件系统之外的
queue/session/evidence 复制、对象存储持久化、QEMU guest/controller 状态、
外部 side-effect fence 和 physical hardware 仍 `NOT RUN`。见
[证据](evidence/2026-10-29-lease-bound-evidence-store/README.md)。

## 2026-10-29：Core2 post-reset teardown

`run_service_teardown.py --stop-mode after-reset` 扩展 `CORE2-02` teardown
覆盖。每个 attempt 先在 ready session 内冻结 frame、32-node QOM、WiFi/
public DNS/HTTP、外部 NUS GATT、serial、pcap 和 evidence ZIP，然后向同一
session 发出 guest `system_reset`。0.25 秒 reboot-in-flight 窗口内 QEMU PID
和 session 仍为 running，HTTP/BLE companion 仍归属该进程；随后 stop 返回
`stopped` 且无错误，HTTP/BLE companion 为 terminated，BLE/QEMU PID 消失，
worker active lease 归零，下一 attempt 仍能创建并完成同样 workload。

三个独立连续 attempt 均 PASS，23/23 checks 每轮一致通过。输入在首次 lease
前绑定，运行期间 firmware/ELF/QEMU/runners 无漂移：

- firmware `c3eaa35b…`；
- ELF `5bec056b…`；
- QEMU `54e7a7f7…`；
- HLI `45/45`、36 events、9 ACLs、errors/queue/reset/panic 为 `0`；
- frame SHA256 `fa98d48f…`，QOM `32` nodes，pcap/evidence 每轮保留。

该结果只扩展 virtual-device teardown 模式，不证明 bit-exact controller/
baseband、物理 cache/PSRAM timing、RF、跨主机迁移或真机。见
[证据](../tests/uiflow2/core2_native_hci/evidence-2026-10-29-core2-post-reset-stop-recovery-3x.json)。


### 2026-10-29 / Atom 与 Stick 主机内部运行接入

AtomS3、AtomS3 Lite、StickC、StickC Plus SE 和 Plus2 各自原厂固件的原生
显示/LED、输入及选定外设通过；五款纯浏览器独立验收 117/117，WASM
`ab1691d6…`；AtomS3/Plus2 同 VM live Run/异常恢复 22/22。正式 native42
`70bd68ee…` 的既有完整矩阵 68/68；同步 main（PR #28/#29）后平台与干净克隆各
1566 项（1556 通过、10 条件跳过），Node/来源门禁通过；API 1.51 的两板
显式 default-deny ACL 16/16 与 capacity 正控通过。五款加入默认公开准入，
共 15 款；公开导出 16 case 为 439/439，18 次正常停止、104 个 Worker target
全部关闭，无 fallback、服务请求或页面错误。随后同步 main@84bc88ed（PR #31），
其两阶段退出检查按 CoreS3、AtomS3、Lite 三类测试器补验 70/70，旧 16 case
的准确测试器哈希单独保留；最终导出只修正十个目录 JSON 的限制说明，
其余 2101 个资产不变，已执行与最终元数据 manifest 分别记录。
经典 Atom 三款启动失败、原 StickC Plus 缺镜像、Dial 旋钮 deferred GPIO
callback 状态合并继续开放；50ms 操作点不作为修复。所有结果为 virtual-device，
未部署 Pages、未执行物理硬件验证。详见[限定结果与哈希](evidence/2026-10-29-expanded-hosts/README.md)。

## 2026-10-29：Device Service runtime ACL

Device Service API/OpenAPI 升至 `1.51.0`。新增外部 operator-owned runtime
ACL：policy 文件必须是最大 64 KiB 的 regular UTF-8 JSON，不允许 symlink；
unknown field/device/operation/entrypoint/path 在 listener 启动前拒绝。配置后
按设备对 `serial.read`、`input.write`、`guest.reset`、`program.read`、
`program.execute`、`program.interrupt`、`filesystem.write` 和 `flash.read`
执行 allowlist，未声明 device/operation 默认 deny；未配置时返回
`NOT_CONFIGURED` 并保留历史 local-control 兼容行为。

program execution 另行要求 `main.py`/`main.mpy` 入口点 allowlist。完整 package
在执行前逐个检查 canonical guest path，deny 优先，支持 exact path 和 trailing
`/` directory prefix。实际 HTTP runner 使用 production `RuntimeACL`、
`DeviceService`、`DeviceSession`、Handler 和 package preflight，确认 session/
capacity 暴露 semantic policy SHA256；program status 正控可读；program
execute、serial read、input、reset、flash read、program interrupt 和 denied
package path 均在 console/QMP/flash I/O 或 revision 发布前返回
`403 runtime_acl_denied`。denied operation 写入 policy-bound event，allowed
package 路径到达预期的 unavailable-console gate；snapshot/evidence 对 denied
program、serial/log 和 flash 数据显式脱敏，serial marker wait 也不能绕过
read ACL；无效 policy 由 CLI 在 listener 启动前拒绝。真实服务进程还完成
有效 SIGHUP 换 policy hash，以及后续无效 SIGHUP 保留旧 policy 的负控。
23/23 checks PASS。

该结果是 `host-runtime validation`，不是固件 guest filesystem ACL。任意 native
firmware 运行后的文件权限、guest 对 ACL 的强制执行、QEMU 沙箱、guest
quiescence 和 physical hardware 仍为 `NOT RUN`；`FW-01` 继续保留完整许可/
法律审批和 guest filesystem 权限范围。见
[证据](evidence/2026-10-29-runtime-acl/README.md)和
[机器摘要](../tests/firmware/evidence-2026-10-29-runtime-acl.json)。

## 2026-10-29：Core2 for AWS ATECC608 and DMA command phase

新增 `0085-core2-atecc608.patch`，SHA256
`797420fcb1b487f06e8e5fa1cec746ec0fd47a2316f18d10fd28e928c0872059`。
Core2 machine 在 board I2C bus 的 7-bit address `0x35` 增加 ATECC608A
slave，实现 wake/idle/sleep、CryptoAuthentication count/opcode/parameter/CRC
framing、config/lock-word Read、Info revision 和 CryptoAuthLib `0x8005`
CRC16。fixture 使用 locked deterministic config、revision `00 00 60 02`
与 zero-filled data zone，不含生产 key 或证书。

同一公开 `Core2_For_AWS` artifact
`22ee8c0f5d3c9640be370cb1a89496ed265b685d573b0e41d62320cf6288ff3a`
经 service 归一化为
`104062aa0e6f52470f0c7f409d202af5d2dad5c3e5ee8f7e65815508a512ef3c`。
最终 QEMU `a802d6a358b6bccb1e9d856b6179ca7245101751a627b7b6f3ddadc3a73fb5b0`
通过真实 `/api/v1` 连续三个独立 session：

- 串口从 `atcab_init returned f0` / `abort()` 推进到
  `atecc608: ok: 60 02`；
- 跟踪命令为 32-byte config Read、lock-word Read 和 Info；
- 三轮 live frame 均为 `320x240`、`76,800` nonblack pixels、`160`
  colors，frame SHA256 均为 `f3739940…`；
- evidence ZIP 有效，全部以 `purge=0` 停止，history 保留、QEMU PID
  消失且 worker lease 释放。

同一 guest 暴露的 classic ESP32 DMA link-start 分段写入和 DC command/data
分类也在 `0085` 中修复；否则初始化命令会被当作像素数据，应用没有可见帧。
该结果关闭 `RUNTIME-04` 的 bounded virtual-device 初始化/identity/应用帧
门禁。样本仍因独立 BMI270 错误保持 `PARTIAL`；ECDSA 生成/签名、生产
slot/trust root、side-channel、电气和 physical hardware 为 `NOT RUN`，
Core2 legacy `RUNTIME-03` 不继承。见
[证据](evidence/2026-10-29-core2-atecc608/README.md)、
[机器摘要](evidence/2026-10-29-core2-atecc608/summary.json)和
[runner](../tests/firmware/core2_atecc608/run_service.py)。

## 2026-10-29：Unit Relay/Relay2 hard-reset 输出边界

新增 `0087-unit-hard-reset-output-boundary.patch`。共享 ESP32/ESP32-S3 GPIO
hold reset 现在先清寄存器并建立复位后route/电平，再通知 reset observer，
最后才通过既有 output listener/IRQ 发布变化；Relay/Relay2 从实际post-reset
pad重定previous level并清零transition。顺序保证 high→hard-reset-low 不会
被记成新的 guest edge，Unit-local reset与GPIO reset无论先后都保持同一基线。

同一 AtomS3R UIFlow2 guest `ab4dd742…` 在 pre-fix QEMU `9aca9a8d…` 与
fixed QEMU `e318b2b7…` 上做 A/B。pre-fix单Relay reset后transition仍为`2`，
Relay2仍为`1/1`；fixed reset观测为单Relay `0`、Relay2 `0/0`，随后
gpio-1由`0/0`到`1/0`，gpio-2再到`1/1`。fixed/pre-fix每路均在停止前请求
evidence并以`purge=0`停止；fixed Relay2证据SHA256为`67acff27…`，pre-fix
为`cc259eff…`；fixed/pre-fix单Relay分别为`6ac5a022…`与`91b17622…`。

为使该Unit runtime能从干净源重建，同一轮在
`patches/qemu-unit-runtime/0003`–`0006` 增加 `0065/0066/0069/0070` 的窄范围
forward port；历史Core2诊断patch保持原字节。新源码 receipt、forward/reverse
apply与完整 `xtensa-softmmu`构建均通过；最终平台回归为
`1558 tests OK, 10 skipped`，runtime coverage/peripheral catalog/QEMU
profiles/project snapshot均PASS。该结果是
`virtual-device validation`，只关闭Relay/Relay2数字GPIO hard-reset边界；
机械触点、线圈、负载、电气、FlashLight reset、其它Unit及physical hardware
仍`NOT RUN`。见[证据](evidence/2026-10-29-unit-hard-reset-output-boundary/README.md)、
[机器摘要](evidence/2026-10-29-unit-hard-reset-output-boundary/summary.json)和
[runner](../tests/units/run_relay_reset_probe.py)。

## 2026-10-29：Core2 legacy contended-CAS hold intervals

新增 `0086-esp32-legacy-cas-episode-profile.patch`，SHA256
`4e86512c3d19a30c23ffd22824a69fc7d5d2f10d0db5aa7a2e81668090b608f8`。
该 patch 在既有 freeze-only handoff trace 中按 CPU/lock 聚合跨核
`s32c1i` episode，记录失败 attempt、区间时长、最大 attempt gap 和最后
holder CPU；桶与 lock slot 数量固定，overflow 单独计数。首版 episode
采样在 no-I/O translation block 中读取 `QEMU_CLOCK_VIRTUAL`，触发
`Bad icount read` 并终止 VM；最终版本跳过该不安全状态，不改变 guest
指令、CAS 结果、中断、watchdog 或默认调度。

同一 public `UIFlow_Core2 v1.15.4` normalized Flash
`4d2d648bd8707a1789d540366015a1b90dc816b66a04163048626ea29e333ed4`
在 QEMU `0a63c37f…` 上执行两个独立 10 秒 exact-time freeze：

| 控制 | 区间 | 总时长 | 最大 | `0x3ffbf2cc` 区间/时长/最大 | 最大失败尝试 |
| --- | ---: | ---: | ---: | --- | ---: |
| normal WDT | `238` | `9.316534114 s` | `631 ms` | `162 / 6.743534018 s / 482.823328 ms` | `53` |
| WDT-off | `253` | `7.825981502 s` | `581 ms` | `166 / 6.600981470 s / 581.176638 ms` | `65` |

两轮最后 holder 均为 CPU1；normal-WDT 中 `0x3ffb7ab0` 另有 `31`
个区间，累计 `2.559000096 s`、最长 `631 ms`。因此主锁预算来自多轮失败
CAS 形成的长持有区间，而不是孤立单次碰撞，且关闭 WDT 不会消除该模式。
所有 session 均以 `purge=0` 停止、history 保留且 QEMU PID 消失。

BIN 指令/控制流与 public `m5stack/esp-idf` v3.3.5 commit
`03810c4a065a1ecdd24a803b2c9dc4e834c7dab5` 对比：`0x3ffbf2cc`
对应 `xTaskQueueMutex`，主要 waiter 是 `xTaskIncrementTick` 和
`vTaskSwitchContext`；`0x3ffb7ab0` 对应某个 `Queue_t + 76` 的 mux。
这些是 source-structure 匹配，不是 matching application ELF/MAP 的
符号查找。

对既有 default-off failed-CAS yield 再做 10/15 秒 episode A/B：

| 控制 | 区间 | 总时长 | `xTaskQueueMutex` | `Queue_t+76` |
| --- | ---: | ---: | ---: | ---: |
| 10 s baseline | `253` | `7.825981502 s` | `6.600981470 s` | `1.133000000 s` |
| 10 s failed-CAS yield | `64` | `1.400290688 s` | `0.446291456 s` | `0.953999232 s` |
| 15 s baseline | `597` | `6.090325855 s` | `5.236325055 s` | `0.825000736 s` |
| 15 s failed-CAS yield | `101` | `5.383785888 s` | `0.849786112 s` | `4.533999776 s` |

yield 在 10 秒大幅降低 scheduler-mutex 等待，但 15 秒时总预算转移到
queue mux，episode 总时长仍约 `5.4 s`；既有 normal-WDT reset 边界不变。
因此“yield 完全无效”被修正为“等待重新分配但未闭环”，不能作为产品修复。

该结果只修正诊断并完成 `virtual-device validation`；仍没有 matching legacy
ELF/MAP，不能确认 exact queue object，也不能区分 host-vCPU 调度延迟与
guest 长临界区，也没有证明 Xtensa atomics 语义错误。normal-WDT stage-1
reset、startup UI、setup/REPL、完整应用帧和 physical hardware 仍不通过，
`RUNTIME-03` 保持 `OPEN`。见
[证据](evidence/2026-10-29-core2-legacy-cas-episodes/README.md)和
[机器摘要](evidence/2026-10-29-core2-legacy-cas-episodes/summary.json)。

## 2026-10-29：Core2 contended-CAS RR scheduling attribution

新增默认关闭的 `0088-xtensa-contended-cas-fair-yield.patch`。真实跨核
failed S32C1I 会退出当前 TCG slice，并把单线程 RR 的下一个 quantum 从
`100 ms` 缩短到 `1 ms`；guest CAS、lock owner、`-icount shift=5`、WDT
deadline 和 peripheral data plane 不变。`M5SW_XTENSA_CONTENDED_CAS_FAIR_YIELD`
未设置时保持原调度。

同一 public `UIFlow_Core2 v1.15.4` SHA 和同一 QEMU binary 的 5 秒
WDT-off A/B 中，control/candidate 的 S32C1I 为
`1,070,625→91,465`、跨核 contended 为 `984,964→2,702`、episode
count 为 `212→16`、episode time 为 `2.239772672→1.017736288 s`。
CPU0 freeze PC 从 `0x40087986` 的 handoff-spin 簇移到
`0x400951fe`。SSI `0x05` 为 `2,078→2,086`、`0xBB/64` 为
`2,386→2,394`，说明 Flash 工作类别和进度近似不变。

20 秒 WDT-off 控制仍显示 candidate 降低 CAS
`4,219,480→545,962`、contended `3,700,764→13,758`、episode time
`15.330116502→10.449083200 s`，两轮 SSI 计数完全相同。`100 us`
对照虽然进一步压低 episode time，但 CPU0 仍停在 handoff-spin 簇，
因此保留 `1 ms`。

normal-WDT control 在 `17.249535709 s`、candidate 在
`17.248020126 s` 触发同一 TG0 stage-1 reset；serial 均为
`TG0WDT_SYS_RESET`，均未到 `BOARD NAME`、setup/REPL 或应用帧。
因此该结果证明默认 `100 ms` RR 是跨核 spin 的重要放大器，但没有关闭
`RUNTIME-03`。MTTCG 与当前 deterministic `-icount` 不兼容；移除
`-icount` 后仍复位且不属于可复现验收 lane。见
[调度证据](evidence/2026-10-29-core2-contended-cas-scheduler/README.md)和
[机器摘要](evidence/2026-10-29-core2-contended-cas-scheduler/summary.json)。

## 2026-10-29：FlashLight cold constructor 四host

`run_flashlight_route_probe.py` 在 QEMU `e318b2b7…` 上为 CoreS3、AtomS3R、
StickS3、StopWatch 各创建一个独立 UIFlow-live session，并挂接 U152
Flash/Torch fixture。每个 guest 在同一 PID 依次运行原厂
`FlashLightUnit` constructor、`flash(BRIGHTNESS_100,TIME_220MS,False)` 和
off Run。

四台均在 constructor 后进入可信 `ready-low`：
`output-known/pad-synchronized/gpio-route-supported=true`，没有借用旧高电平
或 host 伪造低读数。原 API 后模型观察到一次上升沿并解出
`100% / 220ms`、`decoded-programs=1`；off Run 后回到 `ready-low`。三次
execution 保持同 PID，未增加 ESP-ROM reboot banner；每轮均在停止前请求
evidence 并以 `purge=0` 停止。

四份 evidence ZIP SHA256 分别为 CoreS3 `23b10c5f…`、AtomS3R
`3e30a300…`、StickS3 `ca96473c…`、StopWatch `5f7ec5b1…`。mounted
`test_flashlight_unit_web.mjs` 使用 CoreS3 actual QOM snapshots 回放真实
controller state，输出 `mounted Web=ACTUAL-QOM-SNAPSHOT`；实时轮询会话
仍 `NOT RUN`。最终平台回归为 `1559 tests OK, 10 skipped`，runtime
coverage/peripheral catalog/QEMU profiles/project snapshot与两项 Web
fixture均PASS。该结果关闭 `UNIT-HOST-37` 的 cold constructor/低基线数字
边界，不关闭动态 S1、EN PWM、完整 OEN/IOMUX、bit-exact 时序、光度/热/
电气或 physical hardware。见
[四host证据](evidence/2026-10-29-flashlight-cold-route-four-host/README.md)和
[机器摘要](evidence/2026-10-29-flashlight-cold-route-four-host/summary.json)。


## 2026-10-29：StackChan Arduino 上传与 S3 NVS 读取错位

同一独立 Arduino NVS 固件在旧 native/WASM 均复现 set/commit 成功但分区
读取偏移 +2，重新打开和复位后 NOT_FOUND。按实际 Flash 模型修正 S3 QIOR
phase 后，新 native `dc98b0fd…` / WASM `8f4e45bc…` 各 8 项通过，三阶段
完整 Flash SHA 跨 runtime 完全一致。三份固定官方 Dance 的上传对照 29 项
通过，但原样 torque=0 不动如实保留；显式开启后实际 UART1/SCS 位置和
3D 关节一致，NVS 零位实际读回。默认示例 v6 的运动/复位/关机 9 项通过，
最终仅调整 PWR 松开提示的 v7 另以 Arduino 上传完成 10 项，包括自然 exit0、
无错误提示和移除 iframe 前 Worker 关闭。Plus2 USB 原 API 睡眠及电池 HOLD
关断 native 13 项通过，正 EXT0、RTC 硅片等价性、其它新 runtime 板型、
完整共享控制器矩阵和硬件均不继承。平台 1590 项、10 skip；四个 validator
通过。详见[有界证据](evidence/2026-10-29-stackchan-arduino-nvs/README.md)。


该轮最终 fork Pages 发布任务 `40870676825` 成功，payload
`f0e11cd365c45289cc3a68a59f3aca05064e5c2b`，源码
`2c1be6919b542cded3f47061953228790a6c369d`，公开 manifest
`eed692b4cbdc23269b86c381737fd726d94b3efb95cac316b3cbb39ac03bae64`。
公网首页/public.js/runtime.json/完整 WASM 的 SHA 全部匹配；本轮未另跑
部署后的线上 guest，不将 HTTP 制品核验表述为公网功能复测。

## 2026-10-29：Core2 legacy IPC/flash handoff stack attribution

在同一 public `UIFlow_Core2 v1.15.4` SHA、same QEMU
`75e7fa97…`、`runtime=qemu-wifi`、`icount shift=5` 和 normal WDT
下，通过三个独立 lease 在 `17.200000 s` 做 bounded register/stack/object
freeze。三次 serial 均为 507 bytes、SHA256 `e9962765…`，没有
`BOARD NAME`、`APIKEY` 或 setup/REPL。

CPU0 分别位于 `0x40087988`、`0x40087984`、`0x4008798e`，寄存器
`A0=0x80088a31`、`A9=0x3ffc7ec8`、`A12=0x3ffbf2cc` 三次一致；
稳定栈帧含 `0x400889c4`、`0x40087950` 和 `0x800840a0`。BIN 控制流与
public ESP-IDF `cache_utils.c`/`ipc.c` source shape 匹配为
`spi_flash_op_block_func` 等 complete flag，并由 `ipc_task` 分发；
CPU1 三次 PC 分别 `0x40084312`、`0x4008448a`、`0x40095c5c`，另一次
捕获到 `xQueueGenericSend` 的 `A0=0x801ec834` IPC 返回点。

该结果再次拒绝双核永久 deadlock：CPU0 在每个 flash 操作的 block callback
中等待，CPU1 继续推进跨核 IPC 和启动工作。由于没有 matching private
legacy ELF/MAP，函数名只作为 BIN-bound source-shape 结果，不作为 exact
linker symbol。

同时修正诊断解释：默认 trace 每 1024 个 event 才保留一条，
`transaction-begin` 与后续采样 `transaction-end` 不能配对。runner 新增
`--trace-sample` 并在每个 snapshot 记录有效值；2 秒 `sample=1` 控制得到
13 个 begin、13 个 end、11 个 receive-data，13 对 begin/end 全部为同步
`0 ns`，从而排除“单个短 Flash 命令事务耗时约 0.4 秒”的误读。

normal-WDT reset、startup UI、setup/REPL、非空应用帧和 physical hardware
仍未通过，`RUNTIME-03` 保持 OPEN。下一步应直接量化 per-flash-operation
CPU0 park time 和 CPU1 boot phase，而不是继续猜测匿名 vtable。见
[证据](evidence/2026-10-29-core2-ipc-handoff-attribution/README.md)和
[机器摘要](evidence/2026-10-29-core2-ipc-handoff-attribution/summary.json)。

## 2026-10-29：Core2 legacy flash handoff episode budget

`0089-xtensa-handoff-pc-trace-io-boundary.patch` 修复 BIN-bound PC trace
在 no-I/O translation block 中读取虚拟时钟导致的 `Bad icount read`。匹配
PC 的 TB 现在通过 `translator_io_start()` 结束，helper 同时保留
`can_do_io` fail-safe。pre-fix control 在约 `2.351 s` 直接终止；修复版
QEMU `7d9b1f43…` 完成两次 50 秒 wall-time、normal-WDT 运行。

两次运行都在约 `17.25 s` 触发 `TG0WDT_SYS_RESET`，reset 前分别完成
`12,645/12,693` 个完整 handoff。CPU1 `spi_flash_op_block_func` wait：

| run | total | mean | p50 | p95 | max | reset budget |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | `9.851852864 s` | `779.110 us` | `782.400 us` | `813.312 us` | `6.655552 ms` | `57.1%` |
| 2 | `9.828771008 s` | `774.345 us` | `781.824 us` | `804.704 us` | `6.781792 ms` | `57.0%` |

“complete 到下一次 block wait”另占 `5.047361117/5.071124609 s`，两段
合计约 `86.4%` reset 预算。最大单次 wait 始终小于 `6.8 ms`，而累计
episode 频率约 `733-736/s`。因此当前不支持“某个 handshake 永久或长时间
不返回”的解释，下一优化入口是正常 handoff 周期的频率或累计成本。

两次 serial 都没有 `BOARD NAME`、`APIKEY`、setup/REPL，302-byte frame 仍为
同一黑帧 SHA。该结果是 diagnostic tooling fix 加 virtual-device 预算归因；
`RUNTIME-03`、startup UI、非空应用帧、物理 cache/Flash timing 和真机仍
`OPEN/NOT RUN`。见
[证据](evidence/2026-10-29-core2-handoff-episode-budget/README.md)和
[机器摘要](evidence/2026-10-29-core2-handoff-episode-budget/summary.json)。

## 2026-10-29：SVC-03 首批无状态解析边界

完成 `SVC-03` 的第一个无语义移动：`ServiceError` 移到
`platform/tools/device_service_errors.py`；`parse_int`、`parse_size`、
`parse_capture_pcap`、`is_sha256`/`_is_sha256` 移到
`platform/tools/device_service_parsing.py`。`device_service.py` 继续
re-export 同名对象，因此现有调用方和公开导入路径不变。

新增 `test_device_service_parsing.py` 锁定：

- `ServiceError` 的 code/message/status/extra 与 `payload()` 结构；
- decimal/prefixed integer、size、pcap bool-only parser 行为；
- lowercase 64-hex SHA256 契约；
- `device_service.py` 与解析模块的 symbol identity。

该步骤没有修改 `/api/v1` 路由、错误码、session JSON、evidence ZIP、
历史恢复或运行时参数；也没有改 store、adapter、状态机或 orchestration。
`SVC-03` 继续 `进行中`，下一项是继续提取其余请求解析、运行参数构造和
设备规格加载。

## 2026-10-29：SVC-03 runtime boundary 与 Core2 unified stability

`SVC-03` 继续按无状态边界拆分：`device_service_runtime.py` 接管
`PRIVATE_RUNTIME_ENV`、QEMU PSRAM runtime policy、
`runtime_psram_mismatch()` 和 `redacted_runtime_env()`；`device_service.py`
保留 same-object re-export。新增 `test_device_service_runtime.py` 锁定
Core2 native 8 MiB QOM policy、普通/缺失/非法 memory、mismatch payload、
私有 runtime env 脱敏和 public symbol identity。

目标 unified lease 暴露出两个 service harness 问题：

- profile QOM 注入曾固定等待 20 秒，短于 Core2 的 session readiness；
  现在跟随 `self.ready_timeout`，Core2 unified/native profiles 默认 180 秒；
- unified external peer 在订阅后只等待 2 秒便写 GATT。慢 guest 已执行
  Python RX handler，但 TX path 尚未稳定时，peer 会报 notification timeout。
  共享 unified write delay 现在为 10 秒，reconnect per-cycle budget 同步
  调整为 16 秒。

正确合成的 firmware `c3eaa35b…`、matching ELF `5bec056b…`、最终 QEMU
`568079f3…` 与当前 service hash 上，`core2-native-hci` 三个独立 lease
均为 PASS：WiFi DHCP/HTTP、公网 DNS/HTTP、Bumble NUS discovery/subscription/
write/`ACK:M5_CORE2_UNIFIED`、3,888-byte 同 SHA frame、32-node QOM、
8 MiB effective PSRAM、HLI `45/45`、36 events/9 ACLs、零 errors/queues/
drops、pcap、manifest、ZIP、stop 和清理完整。旧 QEMU `54e7a7f7…` 的同一
10 秒 settle 也为 `3/3 PASS`，用于排除单 QEMU binary 偶然性。

全量 platform 为 `1581 PASS + 1 skip`；runtime coverage、peripheral catalog、
QEMU profiles、snapshot、Ruff `E9/F`、compileall 和 diff check 均 PASS。
全部为 virtual-device validation；物理硬件、RF、BLE 安全/配对、bit-exact
controller 和 Core2 legacy `RUNTIME-03` 不继承。见
[证据](evidence/2026-10-29-svc03-runtime-boundary/README.md)和
[机器摘要](evidence/2026-10-29-svc03-runtime-boundary/summary.json)。

## 2026-10-29：Core2 legacy handoff issuer 与 phase 归因

在 `0089` 的 icount-safe PC trace 上增加 `0x40093b57` fast-read issuer 和
`0x4006222c` ROM status-read issuer，并把它们绑定到每个 initiator handoff
区间。30 秒 wall-time normal-WDT 控制到达约 `10.97 s` virtual，记录
`8,234` 个完整 episode：

| episode 内容 | 数量 | 总等待 | mean | p50 | max |
| --- | ---: | ---: | ---: | ---: | ---: |
| 一条 fast read + 一条 status read | `6,806` | `5.857184128 s` | `860.591 us` | `891.776 us` | `1.1048 ms` |
| 无这两类 issuer | `1,342` | `1.192171392 s` | `888.354 us` | `887.904 us` | `4.750784 ms` |
| 仅 status read | `48` | `0.042949728 s` | `894.786 us` | `888.832 us` | `1.020256 ms` |

无 Flash 命令的 episode 成本与 64-byte fast-read episode 基本相同，排除
数据长度/单一 Flash 命令为主要预算。随后在 initiator source-shape 路径
加入内部 PC，`1,974` 个完整 episode 的平均 phase 为：

- `0x40087a25 -> 0x40087a31`（initiator 经 IPC source shape 返回）：
  `615.595 us`；
- can_start poll exit：`2.181 us`；
- vTaskSuspendAll source shape：`1.322 us`；
- priority change source shape：`34.083 us`；
- 两级 cache-disable source shape：`101.104 + 52.053 us`；
- block wait 到 complete setter：`63.733 us`。

因此下一次修改应针对跨核 IPC handoff/wakeup 延迟，或减少每次读都触发一次
handoff；不是继续调 Flash 数据面。两个负控也已排除：
`100 us` contended-CAS RR quantum 和临时 `can_start` immediate-yield
都没有降低 block wait 或 reset 边界，未保留代码。

所有名称仍是 BIN-bound source shape；normal-WDT startup、UI、REPL、非空
帧、物理 cache/Flash timing 和硬件仍 `OPEN/NOT RUN`。见
[证据](evidence/2026-10-29-core2-handoff-issuer-phases/README.md)和
[机器摘要](evidence/2026-10-29-core2-handoff-issuer-phases/summary.json)。

## 2026-10-29：运动命令、S3 复位与 v7 浏览器后续验证

`0096` 区分重复 torque 与新运动命令，并接受官方 SCSCL 分步恢复角限的有界
中间态；`0097` 恢复 S3 复位后的软件 I²C 探测桥交接；`0098` 实现 IDF 的 S3
RXFIFO 复位脉冲。控制器源码回放均保留旧版失败负控。`0098` 覆盖真实旧 ACK
清除、ReadPos 应答、RX timeout IRQ 和 MMIO 逐字节读取，但尚未证明它是旧轮
孤立 `ReadPos=-1` 的原因。

独立完整构建的 native v7 `6b79beccc37cb5d0…`（53 patch / 130 源文件）完成
单轮 **68/68 PASS、278 checks**，956.3 秒，每项一次、无重试。132 份 guest
源码、两份 runner 和 runtime 哈希未变，205 个证据文件哈希独立核对通过，
本轮 QEMU 残留为零。五项 C6 使用另外冻结的既有完整 13 文件 runtime，不继承
Xtensa 修复。原始 summary SHA256 为
`909e9d1103690301db4ae8306066722bf47117b5e1874bf217042378ba93c707`；
57,776-byte [有界摘要](evidence/2026-10-29-motion-command-followup/peripheral-v7.summary.json)
SHA256 为 `9e4e99ecffda8134ddb5edffd3b5f48d8058d3da552d843c20dd27de52bf44f9`。
最终 Python 平台回归 `1613 tests OK, 10 skipped`，221.490 秒，日志 SHA256
`7e3dec7a73281145ef84da8ba2525d5d67ef1c57f0b52b726d2f2ee3f2fcc7dd`。

WASM v7 `d65cb046b0f759fc…` 为完整 62 patch / 158 源文件构建，本地 v12
manifest `962697a23a4826ab…` 含 2115 个资源、19 public / 0 candidate，
无捆绑固件/ROM、无服务地址。固定该导出的 StackChan SCS、校准/RESET、
生命周期、三段显式扭矩 Dance、原样未开扭矩负控五项严格路径通过。每项都在
`context.close` 之前确认零 live CDP Worker，累计精确 30 个 Worker；UART、
QOM、实际帧和独立几何读回保持同实例绑定。

PWR 正常 DOM 路径实际长按 6011.285 ms 后 guest SHUTDOWN/exit0、iframe0、
五个 pthread 退出且无 banner；但独立 CDP 等待 30 秒仍有一个 engine target，
附着后的常量求值 5 秒超时，完整退出断言 **FAIL**，修复仍在评估。owner
self-close 意图和最终强制 browser cleanup 不授予 PASS。本轮整体保持
**PARTIAL**。四款经典 Atom/Stick 的 v7 默认参考入口见下方独立结果，
不得继承旧 runtime 的本地上传结果。

旧轮 PM1/C6 失败、ReadPos fallback、v7 attempt1 原样 Dance WASM 越界和
旧 PWR 退出失败均保留；后续通过不改写旧结果或证明其原因。实际反向目标间隔
3082 ms 不构成 100 ms guest 中途反向验证；Matrix 空间灯序/IMU 轴向、速度
控制/PWM 机械运动、用户原上传固件及物理硬件均不由以上结果覆盖。见
[证据说明](evidence/2026-10-29-motion-command-followup/README.md)、
[主摘要](evidence/2026-10-29-motion-command-followup/summary.json)和
[StackChan v7 摘要](evidence/2026-10-29-motion-command-followup/stackchan-v7.summary.json)。

## 2026-10-29：Core2 per-vCPU icount fairness budget

`0090-icount-percpu-fairness-cap.patch` 给 multi-vCPU deterministic icount
加入经校验的 per-vCPU virtual-time cap；Core2 的共享 accelerator 配置默认
发送 `M5SW_ICOUNT_MAX_PERCPU_NS=10000`，设置
`M5_CORE2_ICOUNT_MAX_PERCPU_NS=0` 可关闭。该变更只限制 vCPU 切换预算，
不改变 guest 指令、WDT 配置、Flash/SSI 数据面或外设模型。

最终 QEMU `568079f3…`、同一 public legacy 固件 SHA、`runtime=qemu-wifi`、
`icount shift=5` 和 normal WDT 的同 trace A/B：

| 指标 | uncapped | `10 us` cap |
| --- | ---: | ---: |
| CPU1 initiator `can_start → IPC return` mean | `563.667 us` | `56.249 us` |
| peer `spi_flash_op_block_func` wait mean | `728.443 us` | `184.689 us` |
| handoff completed in trace window | `5,783` | `5,607` |
| first TG0 timeout | `7.253607 s` | 未到该 virtual time |

uncapped 运行在 `7.253606495 s` 记录 TG0 stage-0 timeout；capped trace
只到约 `5.39 s` virtual，因此不能把“该短窗未出现 timeout”解释为 WDT 已
修复。独立的 90 秒 wall-time capped 长窗到达 `17.242875841 s` 后仍触发
TG0 stage-1 reset，serial 没有 `BOARD NAME`/`APIKEY`/REPL，frame 仍是
302-byte 黑帧 SHA `57580743…`。

同一最终 QEMU 的 Core2 UIFlow2 设备组为 `6/6 PASS`，默认
`core2-peripherals` case 另行 `1/1 PASS`。因此该结果关闭“双 vCPU icount
固定预算放大正常 IPC handoff”这一调度子问题，并证明候选产品路径无回归；
它不关闭 `RUNTIME-03` 的正常启动、显示、REPL、非空应用帧或物理边界。
见[证据](evidence/2026-10-29-core2-icount-percpu-budget/README.md)和
[机器摘要](evidence/2026-10-29-core2-icount-percpu-budget/summary.json)。

## 2026-10-29：冻结 v12 预览部署

本轮 Pages [workflow](https://github.com/yuyun2000/m5stack-esp-emulator/actions/runs/40892573994)
成功部署 payload `6899687c1fc7208274c03de7fb6cc88218ceb708`。静态源码固定在
`88a41651efadc9f64d70a7f78949d105efb038d9`；后续 `9907eee3…` 另合入
主线 `ed612f3b…`，不将其新增原生 Core2 调度补丁授给冻结 WASM。公网 manifest
SHA256 `962697a23a4826aba73a6cebdd6df65987d903329950eb9e43c3d6b6187bdf88`
与本地一致，另核首页、public/owner 脚本、profile、runtime manifest、完整 WASM
及对应源码包，共八项 HTTP 200/字节一致。仅授予部署与完整性 PASS，不授公网
guest 或硬件 PASS。自然 PWR Worker 清理仍 PARTIAL。见
[部署摘要](evidence/2026-10-29-motion-command-followup/deployment-v12.summary.json)。

## 2026-10-29：经典四板默认参考入口收尾

固定 v7/v12 下，Atom Lite、Matrix、Matrix v1.1 分别在原始门槛内以
236.83/237.51/238.02 秒首轮通过，独立读取原 RMT/USER 和模型 LED，无屏
负控及关闭 context 前 CDP Worker 归零。原 StickC Plus 的相同
`69567208…` 完整固件首次在 240 秒 ready 门槛超时，未到首个应用标记；
不能据此认定 M5.begin 或显示控制器失败。该失败未被覆盖。仅一次独立
480 秒 ready 预算诊断在 189.00 秒完成 ready、BtnA、红绿帧/模型纹理及
正常 Stop，context.close 前独立 CDP 为精确 5/0。复核低于原 240 秒，
不能把原失败归因为预算不足或宣称启动稳定性已关闭。所有测试只使用独立
静态站端口，没有访问用户保留的服务。见
[最终有界摘要](evidence/2026-10-29-motion-command-followup/classic-default-v7.summary.json)。
## 2026-10-30：Core2 legacy boot budget 与 WiFi/UI wait

在 public `UIFlow_Core2 v1.15.4` normalized SHA `4d2d648b…`、最终 QEMU
`568079f3…`、matching VFS、`runtime=qemu-wifi/profile=core2-openmac` 下，
只调整 deterministic `-icount` 与既有 per-vCPU cap。`shift=3` + `1 us`
在 normal WDT 下于 `8.384395696/8.385523896 s` 输出 BOARD/APIKEY，
`14.191426034-14.380873848 s` 执行原厂 boot.py；`shift=2` + `1 us`
提前到 `4.659620404/4.660179256 s` 和 `8.340878020-8.504887849 s`。
两者仍未进入 factory UI，frame 均为 `57580743…` 302-byte black PNG。
默认 `shift=5` + `10 us` 保持 `17.242875841 s` normal-WDT reset 边界，
因此 timing 控制没有作为产品配置修改。

`shift=2` + `1 us` 的两个 WDT-off 控制分别在 15/20 秒停在双核 Waiti
`0x4026306e`，serial SHA 均为
`923380826ceb9be6107e6437dcb690be6a67bdccaade80164ab6537b7f458d0d`；
20 秒快照的最后 Flash/cache sync 为 `9.358926093 s`，SSI/cache counter
不再增长。FRC timer trace 仍记录到 `9.277506536 s` callback，排除全局
timer 停止。

显式 UART 诊断在 guest virtual `9.267433433 s` 捕获
`wifiWebCfg.py:84 _thread_task -> menu/wifi.py:22 -> m5stack_ui.py:526`
的现有等待栈。该输入只用于采样已存在的等待状态，不是产品路径。当前首
阻断因此从 Flash handoff 改为 boot.py 后的 WiFi 配置/UI 生命周期等待；
`RUNTIME-03`、factory UI、REPL 和非空应用帧仍 `OPEN`。全部为
virtual-device validation，真机、RF、物理 cache/PSRAM 和电气边界 `NOT RUN`。
见[证据](evidence/2026-10-30-core2-legacy-boot-to-ui-wait/README.md)和
[机器摘要](evidence/2026-10-30-core2-legacy-boot-to-ui-wait/summary.json)。

## 2026-10-30：Core2 TIMG watchdog feed rescheduling

新增 `0091-esp32-timg-feed-reschedule.patch`。旧模型对每次 watchdog arm
使用 `timer_mod_anticipate_ns()`；该 API 会保留更早的 pending deadline，
因此 `WDTFEED` 将阶段重置到 stage 0 后，旧的 stage-1 deadline 仍可能保留。
新实现改为 `timer_mod_ns()`，只替换 watchdog stage timer，不关闭 WDT、
不修改 timeout/中断配置、不 warp 虚拟时钟。

patch 正向/反向合同、protected-feed 和 status/CAS 回归均 PASS。同一
public legacy 固件 SHA
`4d2d648bd8707a1789d540366015a1b90dc816b66a04163048626ea29e333ed4`
的 `runtime=qemu-wifi` 8 秒虚拟时点产生 `320x240`、`3,651` nonblack pixels、
`36` colors 的 live frame，SHA256 为
`35aedd447284a3e812e6cd9bec3e3167559a50f2c121eb43482dcfc7ab108fcc`。
长窗仍在约 `15.56 s` 触发 TG0 stage-1 `TG0WDT_SYS_RESET`，factory UI、
REPL 和稳定应用帧仍未出现，所以 `RUNTIME-03` 保持 `OPEN`。全部为
virtual-device validation；物理 watchdog/cache/PSRAM 与真机 `NOT RUN`。
见[证据](evidence/2026-10-30-core2-timg-feed-reschedule/README.md)和
[机器摘要](evidence/2026-10-30-core2-timg-feed-reschedule/summary.json)。

## 2026-10-30：Core2 legacy menu after WiFi configuration stub

在包含 classic-panel DMA 修复的 diagnostic QEMU `7d03bb18…` 上，使用
public legacy firmware SHA `4d2d648b…` 的 VFS 诊断镜像
`f4966a4a…`，只把 `wifiWebCfg.config_by_web` stub 为返回 true，不伪造
panel/DMA 像素或 QOM 输入。`runtime=qemu-wifi/profile=core2-openmac`、
`icount shift=2`、uncapped 和 WDT-off 诊断控制下，serial 到达
BOARD/APIKEY、boot.py 与 WiFi stub marker，最终帧为 `320x240`、
`76,760` nonblack pixels、`417` colors，SHA256
`a4f683468cfb9edc70468efaabd23c226abbed7a3cdeaf6a397cab09c52a6078`，
画面包含 UIFlow 标题和 App/Flow/Setup 菜单。

原厂 normalized image 的专用 `wifi` 分区（offset `0xbff000`，size
`0x1000`）为空。stub 绕过真实配置生命周期，因此这是 menu/display
`DIAGNOSTIC_PASS`，不是原厂固件 `RUNTIME-03` PASS。剩余门禁是填充有效
WiFi 配置、运行真实 `wifiWebCfg`/WiFi UI，并在 normal WDT 下稳定完成
startup UI、REPL 和用户应用。全部为 virtual-device validation；RF、
电气和物理硬件 `NOT RUN`。见
[证据](evidence/2026-10-30-core2-wifi-stub-menu/README.md)和
[机器摘要](evidence/2026-10-30-core2-wifi-stub-menu/summary.json)。

## 2026-10-30：SVC-03 network parsing boundary

继续 `SVC-03` 的无状态请求解析拆分。新增
`platform/tools/device_service_network.py`，移动
`parse_network_policy` 和 `parse_dns_cname_records`；`device_service.py`
继续 re-export 同名对象，因此调用方、错误码、implicit endpoint merge 和
bounded CNAME binding 语义不变。

新增 `test_device_service_network.py` 锁定 policy/CNAME 行为及 public
symbol identity。定向 parser `7/7`、network boundary `6/6`、network
focused `90/90` PASS；全量平台 `1,589` 项为 `1,588 PASS + 1 skip`，
runtime coverage、peripheral catalog、QEMU profiles、project snapshot、
compileall 和 diff check 均 PASS。该步骤没有修改 HTTP、network sandbox、
session state、evidence 字段或硬件路径；物理硬件、RF 和电气验证仍
`NOT RUN`。见
[证据](evidence/2026-10-30-svc03-network-parsing/README.md)和
[机器摘要](evidence/2026-10-30-svc03-network-parsing/summary.json)。

## 2026-10-30：Core2 legacy deviceCfg WiFi overlay

Core2 `qemu-wifi` 现在识别 classic UIFlow `deviceCfg` schema、长度和
checksum，并只把请求的 SSID/password 应用到 session-isolated Flash 的
`config` 分区；非匹配固件的字节保持不变，事件只记录 hashed SSID、
base/effective Flash SHA 和 password 是否提供。标准 QEMU
`54e7a7f7…` 的 service 路径记录了 `legacy_wifi_config_applied`，并由
原始 `4d2d648b…` 得到 effective Flash `b30f3014…`；同一 effective
Flash 在 WDT-disabled 诊断控制下渲染真实 `Connecting to myssid` UI
（`320x240`、`75,373` nonblack、`305` colors、PNG SHA
`df9ba184…`）。diagnostic QEMU 的默认 WDT 控制仍到达 BOARD/APIKEY/boot
markers 后触发 `Cache disabled but cached memory region accessed`，黑帧
不变，因此只关闭配置/取证前置，`RUNTIME-03` 保持 OPEN（virtual-device
validation；物理硬件、真实 cache/PSRAM、RF、DHCP 和网络连接均 `NOT RUN`）。
见[证据](evidence/2026-10-30-core2-legacy-wifi-config-overlay/README.md)和
[机器摘要](evidence/2026-10-30-core2-legacy-wifi-config-overlay/summary.json)。

## 2026-10-30：Core2 WiFi IRQ cache handoff gate

`0092` 把 DPORT 的 per-CPU instruction-cache-ready 状态接入 ESP32
INTMATRIX，并在 cache disabled 窗口只暂存 WiFi MAC level；cache 恢复后
保留的 level 重新驱动 CPU output，因此 IRQ 被延迟而不是丢弃。cross-core、
timer 和 cache-illegal-access source 保持不门控，patch 不关闭 WDT、不修改
timeout 或 warp 虚拟时钟。

修复前 diagnostic QEMU `54d31e90…` 在同固件到达 BOARD/APIKEY/boot markers
后进入 `Cache disabled but cached memory region accessed` 并保持黑帧。
修复后 QEMU `a4cfa2b8…` 以默认 per-vCPU budget、normal WDT、`shift=2`
再次到达 BOARD/APIKEY/boot markers，不再出现该 panic，并得到
`320x240`、`75,559` nonblack pixels、`512` colors 的原厂 API Key 页面；
PNG SHA256 `737df08a…`。随后仍进入 `TG0WDT_SYS_RESET`，所以只关闭 WiFi
IRQ/cache-handoff 子问题，`RUNTIME-03` 保持 OPEN。同 patch 的 Core2
UIFlow2 设备组 `6/6 PASS`，每例 attempts 1 且无 retry。全部为
virtual-device validation；物理硬件、cache/PSRAM、RF 和电气测试
`NOT RUN`。见
[证据](evidence/2026-10-30-core2-wifi-irq-cache-gate/README.md)和
[机器摘要](evidence/2026-10-30-core2-wifi-irq-cache-gate/summary.json)。

## 2026-10-30：Core2 classic WiFi station timing and data path

`0093-esp32-classic-wifi-virtual-time.patch`（SHA256 `ecf75318…`）将
classic ESP32 beacon、injected frame 和生成的 802.11 timestamp 从
QEMU realtime 改为 virtual time；`0094-esp32-classic-wifi-station-data.patch`
（SHA256 `bead73ed…`）让 `ASSOCIATED`/`STA_DHCP`/`STA_ASSOCIATED`
station data 统一经过 Ethernet/slirp，host reply 也回到 guest station。
Device Service 同时将 SSID/password/auth 环境传给 classic 与 S3 WiFi
模型。

最终 QEMU `3e61aa64…` 上，stock Core2 UIFlow2 WiFi probe 五轮独立首启动
均为 PASS：scan count 为 `3`、识别 `myssid`、连接成功、DHCP 得到
`10.0.2.15`、完成 controlled HTTP 并输出
`CORE2_WIFI_RESULT: PASSED`。`M5SW_CLASSIC_WIFI_TRACE` 记录双向
`host-tx`/`host-rx` 和 `STA_ASSOCIATED`，证明数据经过控制器模型而不是
host-side fake。evidence SHA256 为 `b2559537…`。同一 binary 的 Core2
UIFlow2 设备组 `6/6 PASS`，每例 attempts 1 且无 retry，matrix summary
SHA256 为 `3533de10…`。

同一 legacy public firmware `4d2d648b…` 在 `shift=2`、诊断 `1 us`
per-vCPU cap、normal WDT 下到 BOARD/APIKEY/boot start/boot done，并显示
`320x240`、`75,559` nonblack、`512` colors 的 API Key 页面；随后仍
`TG0WDT_SYS_RESET`。同一最终 binary 的 WDT-disabled 诊断控制无复位运行到
guest virtual `457.794095092 s`，保留 `reconnect start/finish` 和同一
API Key 页面，说明 WiFi/UI 路径本身持续可用；该控制不是产品修复。
因此该里程碑关闭 classic WiFi station timebase 与双向 DHCP/数据面缺口，
`RUNTIME-03` 的 normal-WDT/startup/application 验收仍 OPEN。全部为
virtual-device validation；物理硬件、RF、电气和物理 cache/PSRAM timing
均 `NOT RUN`。见
[证据](evidence/2026-10-30-core2-classic-wifi-station-time/README.md)和
[机器摘要](evidence/2026-10-30-core2-classic-wifi-station-time/summary.json)。

## 2026-10-30：SVC-03 device-spec boundary

继续 `SVC-03` 的无状态边界拆分。新增
`platform/tools/device_service_specs.py`，移动 `DeviceSpec`、
`load_device_specs`、catalog/matrix/profile 路径、QEMU backend 路径与
ROM override、Core2 radio 后端选择和 network/runtime profile constants；
`device_service.py` 继续 same-object re-export，调用方、HTTP payload、
session/evidence 字段和 QEMU 行为不变。

新增 `test_device_service_specs.py` 锁定 14 个 catalog entry、Core2/Tab5/
CardputerZero 边界、绝对/相对 backend path、Core2 radio executable
fail-closed 和 public symbol identity。定向 `5/5 PASS`。该步骤只移动代码
边界；QEMU、firmware、runtime、物理硬件、RF 和电气验证均 `NOT RUN/不变`。
见[证据](evidence/2026-10-30-svc03-device-specs/README.md)和
[机器摘要](evidence/2026-10-30-svc03-device-specs/summary.json)。

## 2026-10-30：Core2 legacy WDT level delivery

`0095-esp32-legacy-wdt-level-delivery.patch`（SHA256 `df008a1f…`）修正
`0035` 对 classic ESP32 TIMG WDT level 的错误门控。公开 ESP-IDF 3.3.5
（`03810c4a…`）的 task watchdog 设置 `WDTCONFIG0.LEVEL_INT_EN` 并通过
`esp_intr_alloc(ETS_TG0_WDT_LEVEL_INTR_SOURCE)` 注册 ISR，但不写
`INT_ENA.WDT`。`0095` 保留 `INT_ST = INT_RAW & INT_ENA` 和非 WDT source
的 mask，仅让 WDT level 在 `LEVEL_INT_EN=1` 时跟随 raw status，WDT edge
路径不变。

最终 QEMU `001a9385…`、public firmware `4d2d648b…`、`runtime=qemu-wifi`、
matching `deviceCfg` overlay、`icount shift=2`、默认 `10 us` per-vCPU
budget 和 normal WDT 下完成三次独立 Device Service 运行，`3/3 PASS`。
三次保留 trace 尾部分别覆盖 guest virtual `315.55-335.55 s`、
`310.55-330.55 s`、`320.55-340.55 s`；每个相邻 stage-0 事件间隔
`5.001124 s`。trace 中 `int_ena=00000002`、`int_raw=00000004`、
`int_st=00000000` 时均出现 WDT level raise，随后 guest 写 `WDTFEED`
并以 `INT_CLR=00000004` 清除；原 `15.55 s` stage-1 reset 未再出现。
三次都完成 BOARD/APIKEY/boot-start/boot-done，保持 `320x240`、
`75,559` nonblack、`512` colors 的 API Key startup UI；其中两次完成
reconnect，第三次完成三轮 reconnect。同一最终 QEMU 的 Core2 UIFlow2
设备组 `6/6 PASS`，每例 attempts 1 且无 retry，summary SHA256
`6eaa6069…`。另一 normal-WDT session 在 boot-done 后捕获真实
`Wi-Fi Connect` / `Connecting to myssid` 页面（`75,373` nonblack、
`306` colors、PNG SHA256 `cf7ad5ab…`），但 Ctrl-C 输入没有产生 REPL
prompt。全部为 virtual-device validation；setup/REPL 独立交互、完整
factory application、物理硬件、RF、电气和物理 cache/PSRAM timing 仍分别
登记。`RUNTIME-03` 的 virtual-device stock startup 验收据此关闭；
setup/REPL 与任意 legacy application 转 `API-01`。见
[证据](evidence/2026-10-30-core2-legacy-wdt-level-delivery/README.md)和
[机器摘要](evidence/2026-10-30-core2-legacy-wdt-level-delivery/summary.json)。

## 2026-10-27：AIFlow simulator skill consumer

本机 consumer 通过 Device Service 可见 Preview 完成 CoreS3/PIR 三文件程序、
Unit off/on→guest串口与320×240帧、RuntimeError检测与同session恢复；关闭前ZIP
与history保留已验。LAN bridge保留鉴权且未重启原服务；无模型sandbox代理/端口
限制已验证。精确范围见[调用侧记录](plans/2026-10-27-aiflow-simulator-skill.md)。
这是virtual-device和local integration验证，不代表局域网AIFlow已部署或真机验证。


## 2026-10-29：通用与 AIFlow Agent skills 分发

仓库新增通用 `m5stack-esp-emulator` 与保留上游名称的 AIFlow 专用
`uiflow2-simulator`，各自可独立复制/打包；显式 endpoint/Token、白名单、幂等恢复、
归属/帧/证据/清理契约及隔离服务限定验证见
[本轮记录](plans/2026-10-29-agent-skills.md)。不修改原 AIFlow 服务、控制器或
8787 用户测试服务，不把客户端契约通过扩大为其它固件族或硬件 PASS。

同日补充两套 Skill 的 ENV III 初始环境、运行中温湿度/气压输入与同 guest
读数/画面/阈值恢复指引；字段和流程经当前 schema、helper 及服务路径审查。
此补充仅为文档与分发包更新，未重新执行 ENV guest，不新增运行/硬件 PASS。

## 2026-10-30：StackChan 跳舞 / Cardputer-ADV Pages 更新

正式站点通过 prepared-site 应急流程更新到 manifest
`3c3cdb2f3ea71b458d48c9b6203282ee14bc205e9edad257cb955094c24a958b`。
部署运行 `41058959787` 的 prepare/deploy 均 PASS；release asset SHA256
`ad0607f0…57026`，完整 WASM `5d6c36…a993`。线上首页与完整 WASM
HTTP 200，manifest、Worker finalize wrapper、Cardputer keymap 和
`stackchan-wasm-dance-div6` profile 与导出逐一一致。

本机 M4 的当前 wrapper 上，StopWatch `24/24`、Sticks3 `25/25`、
StackChan 完整 Flash `c854d3ac…04542` 的 `11/11` 和 Cardputer-ADV
完整 Flash `4faaccde…2bd7b` 的 `36/36` 均通过；Cardputer 覆盖 56/56
物理键。线上 CoreS3 guest 重跑因上游 M5Burner composer HTTP 503 未执行。
最新 regular all-admitted 运行 `41056051554` 在 Sticks3 已 normal
`Worker.terminate()` 且 fallback=0 后仍残留 engine CDP target，因此远端
全板型正式发布保持 `PARTIAL`，本轮应急部署不把它改写为 PASS。物理硬件、
机械、电气、键盘、光学和 RF 均 `NOT RUN`。见
[部署证据](evidence/2026-10-30-pages-stackchan-cardputer-production/README.md)。

## 2026-10-31：StackChan 稀疏舵机状态展示平滑

精确完整 Flash `c854d3ac…04542` 仍只产生 23 个原始状态样本和 30 个有效
SCS 包。浏览器只对 3D 展示按相邻快照的时间间隔做最多 `1.2 s` 插值，原始
QOM、角度标签、DOM ticks、串口和运行记录不增加或改写采样。

合并提交 `68afbd7c` 后，Metal 硬件渲染下两次独立 browser-WASM 运行均为
`12/12 PASS`；2 秒窗口分别输出 15 / 14 个中间姿态，最大单帧视觉步进
`9.03° / 9.34°`，而不是先前直接样本跳变的最大约 `86.9°`。两次都在浏览器
上下文关闭前观察到 engine 与五个 pthread target 实际消失。

正式站点通过 prepared-site 发布 manifest `22b90111…4ae8`，部署运行
`41158906682`。正式 HTTPS 地址在 macOS M4/ANGLE Metal 下完成真实 CoreS3
guest `30/30`：COI/SharedArrayBuffer、LVGL 帧、触摸正反例、PIR、QMP
pause/resume、四档布局、历史、分享重开及两代 12 Worker 清理均通过。
regular source-build 工作流两次在构建机上游依赖 TLS 握手阶段失败，未进入
浏览器验收，因此保持独立 `PARTIAL`，不把 prepared-site 部署改写为该工作流
PASS。物理舵机、机械、电气、LCD 光学和 RF 均 `NOT RUN`。见
[平滑与部署证据](evidence/2026-10-31-stackchan-servo-smoothing/README.md)。

## 2026-11-02：issue #75 CardputerZero RJ45 共面内壁

模型源固定 `1373680d29667f99438a5412b87b955a3ba7702f`；原金属与塑料层
复用同一 keyed hole，深度重叠区的 12 个侧壁共面。独立补丁
`patches/visual-models/0002-cardputer-zero-rj45-clearance.patch`
将金属开孔在每个阶梯边界外扩 0.2 mm；塑料轮廓、接点、材质和端口契约保留。
由 `sync_visual_models.py` 生成模型和 upstream/patch/effective 三层哈希收据。

`npm run --prefix platform/tests test:rj45` 从补丁反向恢复原始模型：
12 壁 × 3 深度的 36 次 raycast 在旧版均共面，新版均相隔 0.2 mm；
旧/新各三角度 WebGL 近景已渲染并人工检查，新版内壁无旧版交错条纹。
`node platform/tests/test_model_shell.mjs --case controller:cardputer-zero
--case preview:cardputer-zero` 的两条实际集成路径均通过，13 张贴图加载正常。
同步工具 16 项契约检查通过；完整检查见本次工作归档。原始截图和报告保留在
本机 ignored evidence。本结果仅为 browser visual geometry，固件、Linux 后端、
Ethernet 协议和物理尺寸均 `NOT RUN`，不继承为硬件 PASS。

## 2026-11-03：性能优化合 main 与正式 Pages 预构建更新

性能 PR #163 合入 `189dc01a5ee42a23ac7e246f8390c2acfe471ffa`，producer
路径修复 PR #164 合入 `10788607feefb9e532c2dd1fe4679adcd6aa0fc2`；后者与
实际构建 head `1b86ed6f…` tree 相同，main CI `41627233963` 两检查通过，
平台 1949 tests、10 skipped。C/QEMU/TCI 保持单一后端，没有合入实验 JIT。

新 runtime `897114f0…` / WASM `3c6b2490…` / site `c5991d73…` 的本地
19 板 20 固定示例、552 检查通过；22 VM、124 个实际 QEMU Worker target
正常归零。旧 `0bd94787…` 产物因本机路径撤回，部分四例不作新包准入；新
producer 重建全部依赖和 QEMU，并重新完成完整门禁。

已审包 `d4be9186…` 上传并独立下载字节一致；prepared-preview
[41629045946](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/41629045946)
部署成功，实际 HTTPS 的 48 个关键路径全 200、无重定向、与冻结出口一致。
该结果不等于线上逐项下载全部 2127 个资产，也不授予 regular publication PASS；
正式 `41617152984` 的第三个 CoreS3 e950 engine 回收失败仍保留。

随后直接从正式 HTTPS 验证：CoreS3 原始 `78961297…` 49/49，StackChan 默认
`407f6260…` 24/24；原始跳舞 `c854d3ac…` 两次 20 秒通过，ready
`5.320070/3.982515 s`，像素更新 `26.696/26.348 /s`，UART 包增量 `169/166`、
位置变化 `163/161`、cue `30/30`，实际渲染绑定与正常退出通过。独立 8 秒触摸阶段
首次启动在 ready 前遇到 Core1 `LoadStorePIFAddrError`，没有帧或输入，触摸和
strict derive 为 NOT RUN；等待 120 秒不是网络加载耗时，没有普通重试或旧结果替代。
六次 VM 尝试、36 个 QEMU Worker target 清理通过，失败启动的资源 PASS 不转功能 PASS。

本轮源码合并、网页部署与关键资源回读完成；线上稳定性仍 PARTIAL，新的启动异常、
正式 hosted engine 清理、Factory/任意固件及长期稳定性继续开放。所有指标为虚拟
设备观察，first 是新 browser/guest/module、非冷网络，像素更新不是完整应用或
物理 FPS，较长 frame/render/state 间隔完整保留。完整 SHA、原件绑定和复现见
[交付证据](evidence/2026-11-03-performance-pages-release/README.md)。

## 2026-11-30 Tab5 UIFlow2 v2.5.4 实时编程

**Virtual-device validation.** [#188](https://github.com/m5agent/m5stack-esp-emulator/issues/188)
原版 `94b6b43c02a95cfac1e7c70a6166ad669f308d0d16389c272de5ca7c2d45ef37`
经尾补 FF 和 VFS 引导合成为
`4a1a262b7722299eb954a5cb651e4f5d7079377b0dfb2b02324e863006710d1c`。
应用分区保持原字节。esp32sim `4cbb3e94091442386cea09aa2f1287725c1b995e` 的
P4 运行物为 `5010d7a39ba25306fbea7443ced7a0dfa73f968584bc84d93d30fadf0cfefc1f`，
板型为 GT911/ILI9881C。通过 Device Service `/program` 下发原
[Tab5 UI 测试](../tests/uiflow2/tab5_ui_test/main.py)。GT911 收到原始坐标 `(199,640)`，
来宾打印 `TAB5_TOUCH 640 520 1` 及 `TAB5_DRAW_AFTER_TOUCH 1`，
720×1280 面板像素发生变化。取证 ZIP 校验通过，租约以 `purge=0` 结束。
原版字节码入口探针恢复了 REPL 所有者，`main.mpy` 运行语义仍为 unsupported。

旧镜像 `4bd7dd79d3847ca8cc299cd619227dd96de4e4b21bee87c76d790e2ec5f88e65`
独立通过 esp-emu 0.50.0 与绑定 ELF 的原 GDB 路径。派生镜像
`04a809b78b1bf8718ed68f501e6c6e5caa7a250484c102d69cf4fbb76a76068f`
取得 1280×720、`(640,520)`→`(199,640)`、7900 个变化颜色通道和原三条串口标记。
该旧基线的 VFS 无法由通用实时编程组合器挂载。

## 2026-12-03 Tab5 原生自动面板选择

隔离 Device Service 虚拟设备会话在同一 Flash 镜像上验证 Monster 和 Maker Fighter 选择 ST7123，官方 UserDemo 选择 GT911。三次均捕获非纯色帧、零重启，并在同一控制器收齐一次点按的按下与释放回执。Monster 仍输出 I²C invalid-state 诊断。固件、运行时和会话身份见[证据摘要](evidence/2026-12-03-tab5-auto-panel/summary.json)。

## 2026-12-03 Fire v2.6 原生设备档案

Fire Kids Clock v1.1.0 原始固件与官方 UIFlow2 Fire v2.5.5 在隔离原生 Device Service 会话出帧，零重启，均接受 A 键。外设数据面仍为 partial。见[验证摘要](evidence/2026-12-03-fire-v26/summary.json)。

## 2026-12-03 PaperDIY TRMNL FastEPD 刷新

同一原版 Flash 在诊断会话中访问 M5PM1 并锁存 45,814 行，旧运行时未完成扫描。启用同一 ET047TC1 面板已有的 FastEPD 行处理后，新会话完成 84 次扫描、3 次刷新并出帧，零重启。见[前后证据](evidence/2026-12-03-paperdiy-fastepd/summary.json)。

- Unit C6L, MeshCore repeater v1.18.0. Native Device Service produced a nonuniform 64×48 OLED frame and reached the repeater banner with zero resets. [Evidence](evidence/2026-12-03-unit-c6l/summary.json)

## 2026-12-03 M5GO 和 ESP32-S3 缓存堆区

官方 M5GO v0.16 与原版 FeiyuOS v0.7.7 均在原生 Device Service 中启动出帧且零复位。每个会话先保存 ZIP 后停止。[镜像与运行时证据](evidence/2026-12-03-m5go-and-cache-heap/summary.json)

## 2026-12-03 初代 M5Paper 与 Unit C6L 按键

初代 M5Paper 使用与原应用匹配的 Arduino 启动基底，Slow Draw v1.0.0 输出 960×540 画面且拨杆唤醒成功。同期修复的 Unit C6L 定时按键已用原版 MeshCore 镜像经 Device Service 验证接受。两个会话先保存 ZIP 后停止。[证据](evidence/2026-12-03-original-m5paper/summary.json)

## 2026-12-03 M5Tough 截图与触摸坐标

使用原版 Wifi_Rig_CTRL 4.21 进行虚拟设备验证。基线菜单倒置，候选版本菜单正向显示，点击左下角 Normal（79, 214）后进入正向的 Scanning 界面。两个会话均先保存证据 ZIP，再以 `purge=0` 停止。[固件与运行时哈希、复现步骤](https://github.com/m5agent/agent-work-logs/blob/39dcc8d923d62c829455abf3a54b6dd61aa811c3/records/esp32sim/2026-12-03-tough-capture-touch/report.md)。

## 2026-12-03 Chain Captain UserDemo V0.2

原生 Device Service 启动官方合并镜像，输出 240×240 画面。Chain IoT 显示 5 个节点，编码器详情的 Value 经 GPIO18/17 UART 注入从 0 变为 192。同一会话保存证据 ZIP 后以 `purge=0` 停止。[镜像、运行时与前后证据](evidence/2026-12-03-chain-captain/summary.json)

## 2026-12-03 TimerCamera 原厂 AP 与 OV3660

虚拟设备验证使用原厂 AP 固件。基线可完成 WPA2 关联、DHCP 与 HTTP 握手，拍摄请求返回 500。修正经典 ESP32 I2S 的 HREF 路由后，原版 `/capture` 返回与输入完全一致的 320×240 JPEG，OV3660 记录 13 次取帧。RTC 唤醒与物理光学未验证。[复现与哈希](https://github.com/m5agent/agent-work-logs/blob/ec4c7350926869fa04351fc46b464f7fc6b51408/records/esp32sim/2026-12-03-timercamera-tab5-review/report.md)。

## 2026-12-03 Tab5 BMI270 I2C 地址

使用原版 Monster Chat 镜像做虚拟设备验证。ST7123 在两次执行中均正常初始化。修正 BMI270 地址为 0x68 后，来宾首次探测即识别 IMU，并在无错误 259 的情况下完成初始化。[复现与哈希](https://github.com/m5agent/agent-work-logs/blob/ec4c7350926869fa04351fc46b464f7fc6b51408/records/esp32sim/2026-12-03-timercamera-tab5-review/report.md)。

### 2026-12-03 Chain Captain browser-WASM

官方 UserDemo V0.2 在隔离导出站点通过浏览器虚拟设备验证。固件产生 240×240 画面，枚举五个 Chain 配件。网页 UART 面板注入后，Encoder 详情从 0 更新为 192。停止后 CDP 中的专用 Worker 从 1 个降为 0 个。[哈希与结果](evidence/2026-12-03-chain-captain-browser/summary.json) · [复测步骤](../tests/firmware/chain_captain/README.md)

## 2026-12-04 Core P4X archive baseline

The [archive baseline](evidence/2026-12-04-corep4x/backend-archive.json) binds all seven firmware images to their backend source commits, native binary hashes and ECO5 ROM hash for direct esp32sim runs. It records the factory UserDemo as PARTIAL. Device Service captures use the [archive replay runner](../tests/firmware/corep4x/run_service.py).

### Device Service

On the pinned native build, the six Arduino examples reported board ID 31 and produced 480 × 480 frames. The factory image booted with the expected Ethernet initialization failure and reached the Function screen after a 300-pixel drag with 64 moves scheduled 16 ms apart in guest time. The record includes the rejected initial factory layout, failed first drag, final firmware and binary hashes, per-case frame hashes and evidence ZIP hashes. Tab5 and CoreS3 native regression runs exercised boot and display. [Device Service evidence](evidence/2026-12-04-corep4x/device-service.json)

### Browser WASM

An isolated Pages export ran the display, touch and factory UserDemo in Chrome. The factory 300 px drag at 2× CPU throttle delivered 61 down samples over 1,031 ms of wall time and 594 ms of guest time. The median and longest guest gaps were 10.5 ms and 16.2 ms. The Function screen matched the reference pixels. The workbench fixes an overlapping placeholder so pointer events reach the live canvas. The measured gesture passed with the existing forwarding cadence. Each run stopped its Worker and ended with zero iframes. [Browser evidence](evidence/2026-12-04-corep4x/browser.json)

The review follow-up uses a fresh isolated export of the same pinned WASM.
Core P4X browser input accepts one pointer at a time. Chrome delivered three
simultaneous contacts to the canvas, and the guest reported one active contact
followed by zero. The RTC, fixed fuel-gauge fixture and stationary IMU each
have their own guest assertion in the archive replay harness. The regression
summary includes firmware, export, runtime and framebuffer hashes and cleanup
observations. [Browser review evidence](evidence/2026-12-04-corep4x/browser-review-summary.json)

## 2026-12-05 Core P4X browser multi-contact touch

Virtual-device validation on the isolated static workbench used esp32sim
`e603ab27e56cf1d073d8498ef84672d172f6eea6` and browser WASM SHA-256
`8db166c9c3a9ac7baf7ee215c0246914bd99781e2fd5b8f7801ae513f9630644`.
Chrome CDP supplied overlapping touches to the 480 × 480 canvas. The Arduino
multi-touch firmware SHA-256
`bf74435f2baed7f944d3a6f789b76526f1c9dcd01bee5f4b7a23a8c95da3ab77`
reported `1 → 2 → 3 → 2 → 1 → 0` through CST3530. Workers and workbench
iframes both returned to zero after Stop. The browser summary records the
earlier CDP failures, all fixture hashes and the regression results.
[Browser replay evidence](evidence/2026-12-05-corep4x-browser-multitouch/summary.json)

## 2026-12-07 Browser reference startup

Virtual-device validation used the isolated Pages export and esp32sim WASM
SHA-256 `8db166c9c3a9ac7baf7ee215c0246914bd99781e2fd5b8f7801ae513f9630644`.
Fresh headed Chromium sessions started Core P4X, Tab5, both CoreS3 reference
choices, Core2, Cardputer-ADV and AtomS3 without firmware uploads. Core P4X
displayed the archived 480 × 480 touch example and reported
`Touch clicked at 160, 230` after a browser pointer action. Tab5 displayed
the UIFlow2 v2.5.5 launcher, and its C6 log reported ESP-Hosted RPC response
`0x216` to request `0x116`. CoreS3's default programming environment printed
`M5_UIFLOW_WORKBENCH_READY` with a black framebuffer, and its separate
touch example drew a visible frame. Stop returned dedicated Workers and
iframes to zero for each run. These results cover the browser export.

## 2026-12-07 Tab5 companion archive and browser reference guard

The [firmware archive PR](https://github.com/m5agent/m5stack-firmware-archive/pull/3)
merged into `main` at `a533b674a9aa7289fd98712af829fbf8ca79c02e`. The
existing pin `dfdbfc9979add686f0dfa316ff36e97b351c8be9` is an ancestor.
A cross-origin GET of the pinned Tab5 companion ZIP returned HTTP 200 with
`Access-Control-Allow-Origin: *`. Its 520,312 bytes matched SHA-256
`73fba21169b8a518b7cc9f46681446f8a1e1b769a9084301d7501a2347b487c2`.
The host reference contract rejected three independent changes: removing
the CoreS3 touch download, restoring the Core P4X row without a URL, and
restoring the old Tab5 version pin. The restored contract passed.

## 2026-12-07 Core P4X fallback and rear socket re-review

- Core P4X 的银色机身、玻璃、屏幕和电源键样式以设备 ID 为作用域。
  WebGL 禁用时，Cardputer、Cardputer-ADV、CardputerZero、CoreS3、Core2
  和 Tab5 的机身、玻璃、屏幕及控制样式与
  `7cb945d6202fe71424557b9847956f9378b5ff64` 的 Chromium 快照一致。
  同一合约在旧 PR 提交 `6620559c34554cbe39a38d98a34616ea262c6e4f`
  上复现前三款的背景、边框和阴影差异。
- 模型来源 `b9351686340cdfa1a63111663a8effe147fdab27` 在 Stamp-P4X
  模块上加入纵向 Wi-Fi SDIO 插座和横向 MIPI CSI 插座。位置和朝向以
  C157 官方图 08 为依据，插座外形和触点为视觉重建。
- Virtual-device validation。Chromium 156.0.8078.4 的静态导出清单 SHA-256 为
  `a231bb52cd9a46f0d8b406a95c3329f1c9c54445f06cee4a02a07b2bb38a0d7e`。
  esp32sim WASM 为 `8db166c9c3a9ac7baf7ee215c0246914bd99781e2fd5b8f7801ae513f9630644`，
  Touch 固件为 `ed2f533f17c3e44d41d23457c1b55c8479ea77a8c4f75de3f185f21da9e26332`。
  3D 屏幕和 DOM 屏幕分别向 CST3530 发送 `(239,239)` 和 `(240,240)`
  的按下及释放，串口返回对应坐标。外壳与平面屏幕共享 480 × 480 客体帧，
  两次运行的触摸后帧序号分别为 6 和 5。点击电源键未发送客体命令，
  两次 Stop 后 Worker 和 iframe 均为 0。真机及原生 Device Service
  本轮 `NOT RUN`。

## 2026-12-09 Tab5 原版 DSI RX FIFO

Virtual-device validation，原生 Device Service 使用 esp32sim
`9be2851c700679105026f2bae35e87ce482ed449` 和仓库固定的服务补丁。Tab5
原版 UIFlow2 v2.5.4 / v2.5.5 在 GT911/ILI9881C、ST7123、自动选择和
断触摸的 ILI9881C 诊断档案启动，取得带对应版本号的 720 × 1280 离线主页。

- 两个断触摸的冷启动都经 `GEN_HDR` 发出 VC0 的 DCS 读请求，BTA 置位。
  `CMD_PKT_STATUS` 报告读忙和 RX 空，回包后 RX 可读。来宾从
  `GEN_PLD_DATA` 各弹出三个字 `0x98`、`0x81`、`0x0c`。
- 触摸接通时，原版经 I²C 选择板型。GT911 路径发出 ILI9881C 的
  `ff 98 81` 分页命令，固定 ST7123 和两次 auto 启动均发出 ST7123 的
  `60 71 23 a2` 初始化命令。这些冷启动的 DSI 读计数为 0。
- v2.5.4 在 GT911 档案点按 `(83,755)`，来宾确认按下和释放，画面切换至 ADC。
  ST7123 `0xf4` 和 DCS `0x0a` 回包、BTA 禁用、错误和接收超时由 fork
  的 P4 MMIO 回归断言。

[固件、ROM 和运行时哈希及同会话证据](evidence/2026-12-09-tab5-dsi-rx/summary.json)。
浏览器原版 Tab5、真机、电气 PHY 以及云端连接和配对为 `NOT RUN`。

## 2026-12-10 Tab5 云端授权启动撤权修复

**Virtual-device validation.** 官方 UIFlow2 v2.5.5 Tab5（输入
`979fb10c…`，补零基底 `ac0e5824…`）在修复前运行时 `7d29ed94` 上会话启动即
`revoked: executable_flash_modified`：C6 侧车无 factory 分区且 otadata 擦除，
IDF v5.4.2 bootloader 以 `set_actual_ota_seq` 擦除并写入 `0xd000` 的 OTA
选择项（`[c6] boot: Set actual ota_seq=1 in otadata[0]`），而
`hosted_radio` 把该区当作可执行 Flash。把 C6 资产的 otadata 预置为
`ota_seq=1, ESP_OTA_IMG_VALID` 后同一镜像不再撤权，确认根因是该合法启动写入。

合并运行时 `7dfcf70e49b823fc0df33ba2ea5f3861b94b54bf`（fork PR #60 在
`cf572f7f` 上 rebase 后合并；P4 二进制 `7ca2be12…`，标记
`m5-milestone-tab5-cloud-grant-20261211`）把 OTA 选择区排除出可执行测量，
只保护启动区和全部应用槽。自有端口隔离 Device Service 五个 `uiflow-live` 会话：

| 会话 | 实际镜像 SHA-256 | 云状态 | 串口要点 |
| --- | --- | --- | --- |
| Tab5 官方默认 | `c6406f9f…` | `granted` | `TAB5_WIFI True`、`TAB5_MQTT_REPLY 20020005` |
| Tab5 写空闲 OTA 槽 | `9c7e1478…` | `revoked: executable_flash_modified` | `TAB5_SLOT_INFO (0, 16, 16711680, 65536, 'ota_0', False)` |
| CoreS3 官方默认 | `e6dbb1cf…` | `granted` | `TAB5_MQTT_REPLY 20020005` |
| CoreS3 写空闲 OTA 槽 | `f6855902…` | `revoked: executable_flash_modified` | `TAB5_SLOT_INFO (0, 16, 16711680, 65536, 'ota_0', False)` |
| NanoC6 官方默认 | `48071928…` | `granted` | `TAB5_MQTT_REPLY 20020005` |

Tab5 默认会话启动全程无 `cloud egress revoked`；同一运行时直接
`esp32sim-p4` 会话仍打印 `Set actual ota_seq=1 in otadata[0]` 且不撤权，说明
合法启动写入确实发生。写槽会话使用测试专用镜像，
保留官方启动区与 factory 应用字节，仅在 `0xff0000` 追加 64 KiB 空 OTA 槽，
摘要只登记在本轮策略副本。Rust 窄回归、workspace `2331` 项与 clippy 通过；
完整平台测试结果见证据摘要。物理 Tab5/C6、真实云端
配对、云端下发程序、WebREPL 和复位后 Tab5 重连为 `NOT RUN`。
[会话镜像、运行时、串口标记与证据 ZIP 哈希](evidence/2026-12-10-tab5-cloud-grant/summary.json)。

## 2026-12-11 CoreS3 云端 DoH 解析器回退

**Virtual-device validation.** 两个默认网络 `uiflow-live` 会话均使用 CoreS3
官方 UIFlow2 v2.5.5（原始 BIN `60441fe0dc16ab08865ad3cb4f83bd246a6efae61536103bd915109786bd3833`，
运行镜像 `e6dbb1cf5c027462c83398c3f69ceabf71c73a1708c629c1eac50e849c3b1a2c`），
esp32sim `7dfcf70e49b823fc0df33ba2ea5f3861b94b54bf`，运行时二进制 SHA-256
`5c3d56f00fbde26c839a71464c3677d187e1b8bb610809a4085f8dac7081008e`。

- 首项收到 TLS ClientHello 后静默，连接约 2.45 秒关闭。第 2 项 Cloudflare
  提供可用 DNS 答案，会话记录 `granted` 和解析器序号 2。来宾串口输出
  `DOH_WIFI True`、`DOH_DNS_A 1` 和匿名 MQTT 回复 `DOH_MQTT_REPLY 20020005`。
- 两项均静默时，各连接约 2.45 秒关闭。授权列表为空，会话记录
  `denied/dns_unavailable`，来宾串口输出 `DOH_WIFI True` 和 `DOH_DNS_ERROR -202`。

两例均在同会话导出串口、帧、运行时身份及授权状态后停机并保留历史。
正例与负例证据 ZIP SHA-256 分别为
`56f7ca482a38f08d60ef43bb6c9cfc48421b35731755470c3813a257be1cee30` 和
`403e79fc574af43b512adcad61ced9ef8d74700d6ef09f94a7676605af30630a`。
MQTT 回复为匿名 CONNECT 的拒绝回包。账号配对、其他板型与物理设备为 `NOT RUN`。

## 2026-12-11 Tab5 SC2356 CSI

在 `m5stack-tab5-auto` 的独立 Device Service 会话执行 ESP-IDF
v5.5.5 原驱动夹具。CAM_RST 拉低时 SCCB NACK，释放后芯片 ID 为
`0xeb52`。两种 PPM 图各捕获三帧 1280×720 RAW8。每帧 921,600 字节，
CRC32 分别为 `6ef5091c` 和 `7c9f530f`，SHA-256 均与独立 Bayer 图案
预期一致。CSI 调试日志无 FIFO stall，会话均无复位并已导出证据再释放。
首轮硬件摘要夹具完成三帧 DMA 后卡在 `sha_hal_wait_idle`，改用软件摘要
重新取证（P4 SHA DMA 输入未接线，见[缺口登记](runtime-model-gap-register.md#esp32-p4sha-dma-输入未接线)）。M5TabOS 0.9.2 Camera 到达传感器探测与 RGB565 选择，首帧 PARTIAL。
独立 SCCB 跟踪在点击后 26 秒内只观察到 0x0100 写入 0，CSI DMA 完成数为 0。
[构建与复现](../tests/firmware/tab5_csi/README.md) ·
[固件、运行时、串口和图像哈希](evidence/2026-12-11-tab5-csi/summary.json)

### 2026-12-11 Tab5 CSI 复审复跑（合并运行时）

**Virtual-device validation.** 独立复审在自有 Device Service 实例重跑合并后的
运行时（esp32sim #62 合并提交 `505246cfd0cc42090f537bedc526004b29769efb`，
标签 `m5-milestone-tab5-csi-20261211`；其树与受审的 `cd7478ce` 相同，P4 二进制
SHA-256 `9b6ad2c4ea4cc0d68f375af93ed93e6d1ccf8d718311b55a3159bfc7fa038927`）。
从平台夹具重建的合并镜像仍为
`3720fe7d864464c157787ee3f0ea37147ab9e19aa5288db872afb42d1348093d`。
两张 PPM 图各三帧 921,600 字节，CRC32 `6ef5091c` / `7c9f530f`，逐帧 SHA-256
与独立 Bayer 预期一致，`[csi]` 每次三行 `dw-gdma=complete`、无 FIFO stall，
两会话均无复位，导出证据 ZIP 后 `purge=0` 释放租约与虚拟 Flash。
同一运行时上的 Tab5 默认 UIFlow2 会话（原版 `979fb10c…`）启动到在线主页，
`reset_count=0`，云授权为 `granted`，截图 SHA-256 `449ef0a9…`，会话 `89b7d40c33b74f1ab3c2224e12e28c39`。
会话与 ZIP 哈希见[证据摘要](evidence/2026-12-11-tab5-csi/summary.json)。
真机 DPHY、光学、ISP 画质与 M5TabOS 首帧仍为 `NOT RUN`/`PARTIAL`。

## 2026-12-11 Tab5 SHA DMA、CSI 块长与 USB MSC 写保护

`virtual-device validation`。同一 Tab5 `m5stack-tab5-auto` 候选运行时复跑历史
硬件 SHA 和软件 SHA 镜像，两个图案各三帧匹配独立 CRC32/SHA-256。新版
ESP-IDF v5.5.5 硬件 SHA 夹具另校验六个 PSRAM 缓冲长度。历史
`sha_hal_wait_idle` 卡死仍在上文保留。连续块的截断和两个控制器的中断状态
由总线单测确认，Tab5 驱动夹具复验了完整帧传输。

Arduino 来宾经 DWC2 完成 WRITE(10) 数据阶段，得到 `csw=1 residue=512
sense=07/27/00`，接着读取原 LBA 4 并收到拔盘事件。停机后重新计算完整介质
SHA-256，与上传摘要一致。CSI 和 MSC 取证后均以 `purge=0` 停机，释放租约。
实机、浏览器 WASM 来宾和原版 M5TabOS Camera 预览为 NOT RUN。

[固件、运行时、串口、控制器与证据 ZIP 哈希](evidence/2026-12-11-tab5-accuracy/summary.json)

### 2026-12-11 Tab5 CSI 流控与 SHA IRQ 复审修复

`virtual-device validation`。独立评审在 `28264c1f` 记录 CSI 首帧只写入
8 字节、CRC32 `5f32653d` 和 FIFO stall，以及 SHA IRQ 回调为 0。修复后
复跑同一诊断镜像，首帧为 921,600 字节，CRC32 `6ef5091c`。六个 PSRAM
缓冲长度与五笔中断向量（55、56、64、119、120 字节）的摘要均匹配软件参考，
中断向量各收到一次回调，4097 字节向量经 IDF 分成两次 DMA。

源流控 `TT_FC=4` 分别使用驱动块长和首帧 `BLOCK_TS=0`。两种镜像各用
两个图案，每个图案三帧，921,600 字节的来宾 CRC32 和 SHA-256 均匹配宿主
参考。单独的 ISR 等待探针覆盖 55、56、64、119、120 字节，每笔收到一次
回调。120 字节向量走两个描述符。DMAC 流控的传输拍与地址边界由总线单测覆盖。

MSC 同会话复验失败 CSW、`residue=512`、sense `07/27/00`、LBA 4 写后
读回及拔盘。MODE SENSE(6) 读出写保护位，停机后完整介质摘要与上传一致。
原版 Tab5 UIFlow2 v2.5.5 默认启动显示主界面，`cloud_egress=granted`，
会话零复位。所有会话取证后停机并释放租约。实机、WASM 来宾、CSI 链表、
原版 M5TabOS Camera 预览和常驻部署为 NOT RUN。

第二轮评审在 `a81ba40e` 重建运行时并复跑同一批夹具。描述符就绪后向
`SHA_DMA_START`/`SHA_DMA_CONTINUE` 写 0 不再启动 DMA：两个图案各三帧
921,600 字节的 CRC32 `6ef5091c`/`7c9f530f` 与 SHA-256 不变，五笔中断
向量仍各收到一次回调，随后写 1 的摘要与软件参考一致。同一探针镜像在
`f6f95e2b` 的负控以 `ESP_ERR_INVALID_RESPONSE` 失败。MSC 写保护、
MODE SENSE 和原版 UIFlow2 默认路由在同一运行时复验通过。重放基线已含
合并的 Tab5 Hosted BLE，另跑一次 P4 NimBLE 连接与特征读取（值 `00`），
会话零复位并释放租约。

[同会话固件、运行时、CRC、回调及清理证据](evidence/2026-12-11-tab5-accuracy/review-fix-summary.json)

## 2026-12-12 NET-08 Core P4X A172 与经典 STA

原生 Device Service 虚拟设备验证使用 esp32sim `81ab63e2`。Core P4X
UserDemo `858b1c21…` 通过所选 A172 重建镜像 `4f480808…` 完成 G42
复位、CMD52/53、来宾 SDIO 中断接收和原版扫描。官方 Arduino 示例加入 DNS/SNTP
探针后通过 STA、DHCP、DNS 和 48 字节 SNTP 往返。去掉模块与显式关网负控通过。
Tab5 UIFlow2 v2.5.5 的原有 ESP-Hosted 默认 STA 完成 DHCP 与虚拟 DNS。

TimerCamera 官方 Arduino STA 示例通过 DHCP、DNS 和 SNTP，保存 Flash 的两次
冷启动复验保持 NVS 摘要一致，关网未关联。TimerCam v1.2 原版在相机探测报
`0x20004`，TimerCamRTSP v1.0 原版在 STA 前 panic。M5Stick 与 StickT2
工厂镜像启动通过，板型匹配的公开 STA 样本仍待取得。
[逐会话哈希、复现命令及关闭负控](evidence/2026-12-12-net08-a172-classic/README.md)
