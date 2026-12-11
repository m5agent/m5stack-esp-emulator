# UIFlow2 v2.5.5 SDK 绑定复验

2026-12-11 · virtual-device validation。两台均通过 Device Service 的
`uiflow-live` 执行相同探针。LittleFS bootstrap 保留应用分区字节，原厂
冻结模块从对应原版 BIN 执行。UART1 经 esp32sim 串口控制器接独立 RTU
对端。HTTP、Modbus TCP 与 TLS 经真实 Wi-Fi 关联及 DHCP 后走
`review-sta` 的 Unix socketpair，`host_ip_backends=0`。

| 设备 | 原版 SHA-256 | 规格 |
| --- | --- | --- |
| StopWatch | `2d97255a3f1429234606a5e7e68cbe16f5856068c310043979e9eb6c10507513` | S3，16 MiB Flash，466×466 帧 |
| StickS3 | `b6e024fe156b7d4d418b2d3674b94687d7d66fb88dcd7e4b2c8c3672b8b162eb` | S3，8 MiB Flash，135×240 帧 |

平台 `daba1b3d1943734fb2a05c1dbfa50601916bd538`，esp32sim
`0117a782376a7e91905c79df710de3fc90282528`，可执行文件 SHA-256
`5edf8c0d3c950053f3c8df13045c0952e14f76d238dee0fac76e091dcaf592ae`，
S3 ROM SHA-256
`c0ce0f338d1de1bdc6efbef1591779a2a42c1ab7d759d3c6ae8ae63a7dd34cfd`。
详见[夹具与复现命令](../../../tests/uiflow2/api_sweep/sdk_v255/README.md)。

## 首轮证据

两台原版均先达到 REPL，首次提交脚本被服务拒绝，原因是夹具漏传
`expected_execution_id`。两份中止租约均保留证据 ZIP，随后改用空初始执行 ID。
首个完整探针见[原始判据摘要](stock-first-probe.json)。保留其中的三个夹具判据问题。
同步 Modbus 使用 unit 1，首版对端只为该读取域接收 unit 0。
TLS 错钟确实收到证书过期错误，但首版负控漏捕获 `ValueError`，未继续第二种包装。
Image 得到 `384/384`，画面内部从 20×20 增长到 29×29，首版要求边缘必为
30×30。后续将原点、两轴、内部像素和原生缩放值均列为判据。

归档主线 `a533b674a9aa7289fd98712af829fbf8ca79c02e` 的 Core2 只有
v2.5.3 记录。本轮 Core2 v2.5.5、物理硬件和 RF 均为 `NOT RUN`。

## 原版复跑

[两板机器摘要](stock.json)保留每个 API、会话、证书、帧、对端与 ZIP 的身份。

| 接口与输入 | StopWatch / StickS3 原版观测 |
| --- | --- |
| requests2 对 `{"a&":"中 +🚀"}` 编码、表单 POST，另以 `中文🚀` 作为原始文本 POST | 两台输出未转义的 `a&=中 +🚀`。HTTP 对端只收到声明长度的 7 字节表单与 3 字节文本。传入 list 抛 `TypeError`，缺失路由返回 404 |
| Modbus TCP→RTU function 03 请求、响应、异常及 CRC | 两台转换均报 `function code 0 is not supported`。固定请求 `010300000002c40b` 可解析，改坏 CRC 后解析返回空 |
| Modbus TCP 同步、八个 async 读写、无回应负控 | 两台同步读回 `[1000,1001]`。八个 async 入口与无回应负控均报 `Loop.sock_recv` 缺失，独立对端保留 MBAP 请求 |
| Modbus RTU async function 03 | 两台通过 UART1 收发真实字节并读回 `[1000,1001]`。将回复末字节由 `3d` 改为 `3c` 后抛出 `NoneType.data`，未读回寄存器。对端静默时分别约 406 和 458 ms 返回空列表 |
| TLS `SSLContext.wrap_socket` / `ssl.wrap_socket` | 两台在 Unix epoch、2026 年时钟均收到 TLS 1.2 的 HTTP 正文。2036 年两入口均报告证书过期，对端收到过期告警且未见 HTTP 请求 |
| BLE 两个 UUID32 解码器，`05 05 78 56 34 12` | 两台均报 `buffer too small`。UUID16 和无服务字段对照通过 |
| Canvas triangle，内部点和外部点 | StopWatch 两点仍为黑色，退化三角形无填充对照通过。StickS3 未导出 M5UI |
| Image scale `1.5`，20×20 输入 | StopWatch 双轴为 `384/384`，同原点帧内 29×29 实色区域通过，错类型拒绝。StickS3 未导出 M5UI |
| Spinbox 在值 10 设置步长 5，再触发加键短按 | StopWatch 原生步长为 5，值读回 15 且帧区域改变，`None` 被拒绝。StickS3 未导出 M5UI |

## S3 实际广播与连接首轮

[首轮摘要](ble-first.json)使用平台
`bba5fab3229269fce53ef368759bfcb3a7148b42`、合并运行时
`0a4a25b7161719c38fbcd5bd8e289bd8c8b24928`、可执行文件 SHA-256
`59158368297f72c3a94eeb49cd480528cb2a32ada88e77cb3edf902df6dcba43`。
StickS3 原版从实际 ADV_IND 发出 `0201060a094d3553444b4c494e4b050578563412`，
两个解码器仍报 `buffer too small`。虚拟中央成功连接、读回
`53444b5f424c455f56414c5545`、断开，原版恢复广播。
首次回调夹具按两个参数接收，固件实际交付一个元组，回调报
`TypeError`。该次未调用 `get_client`，保留证据并调整回调取参。
StopWatch 请求返回 409，当前 Device Service 未开放该板的 S3 BLE 会话。

[原版 BLE 重放](ble-stock.json)使用同一镜像和模型。连接回调与断开回调的
句柄均为 `1`，中央再次验证上述 GATT 值，断开后恢复广播。
连接后的索引 0、越界索引 1、断开后的索引 0 均抛出
`TypeError: 'set' object isn't subscriptable`。同会话的两个 UUID32
解码器仍对已实际发出的 AD 字节报 `buffer too small`。

## 同版本构建

构建使用厂方 v2.5.5 release 源 `2d611096d6fa7b8729d16129e175490e06b010c6`，
ESP-IDF `b774170ff46c393eeb5e495ea37936038d3f4f4f` 与 Xtensa GCC
`14.2.0 esp-14.2.0_20260121`。该 release 源已有 TLS epoch、Image 浮点缩放
和 Spinbox 整数步长实现的修正。候选另外应用 0001 的 Canvas hunk、
0002、0021、0022、0023 和 0025。两种构建的设备 sdkconfig SHA 对应一致。
[构建凭据](builds.json)保留子模块、候选源码前后 SHA、工具链、ELF 与 BIN。

| 设备 | 无候选补丁重建 BIN SHA-256 | 候选 BIN SHA-256 |
| --- | --- | --- |
| StopWatch | `791f889dbbdb5716daa4a04469f4b98ba94d25e782e1349e3e4d5dc38e6b6858` | `f050171ec250721dab53216983ff167e9f3a06deb03ec6d1ffca6fe6b3d5f654` |
| StickS3 | `7e9c7f475ca0c7f7147dd911891f7f935cc25d573f92345c405160d511ecf3ce` | `105049221398623e93b0555ccae35b9d14d703bd353f37e4af7113dcb20688bf` |

缓存镜像先后出现空入口、CMake 路径缺失及裁剪后的空 C/C++ 标准库。
最后一次使用 ESP-IDF 清单校验过的完整 Linux ARM64 工具链，编译器及汇编器
五个散列与旧容器里的对应非空工具一致。无候选补丁的两个 BIN 均完成链接和
打包，候选通过相同 board 配置增量生成并重新打包。完整失败日志留在私有原始证据库。

## 重建与候选对照

[无补丁重建](rebuilt.json)复现两台原版的 API 判定。
[候选](candidate.json)使用同一证书、网络、UART1 对端和输入。
[StickS3 BLE 对照](ble-built.json)使用上述合并的 S3 模型。

| 接口 | 无补丁重建 | 候选 |
| --- | --- | --- |
| requests2 编码与 POST | 复现未转义表单与两个长度截断 | 两台表单为 `a%26=%E4%B8%AD+%2B%F0%9F%9A%80`，对端完整收到表单和 10 字节 UTF-8 文本，请求体 SHA-256 一致。错误类型与 404 对照通过 |
| Modbus TCP→RTU transform | 三种转换均报 function code 0 | 两台请求、响应、异常分别为 `010300000002c40b`、`01030403e803e9bb3d`、`018302c0f1`，CRC 对照通过 |
| Modbus TCP async | 八个接口与静默负控均报 `Loop.sock_recv` 缺失 | 两台八个读写接口均通过，正常同步读取为 `[1000,1001]`，静默约 400–401 ms 返回空列表 |
| Modbus UART1 RTU async | 有效回复读回 `[1000,1001]`，静默返回空列表，坏 CRC 抛 `NoneType.data` | 两台有效读回和约 455 ms 静默超时通过，坏 CRC 仍抛 `NoneType.data` |
| TLS 两种包装 | 两台正确时钟通过，2036 年拒绝证书 | 同样通过。对端收到有效 HTTP 请求和错钟的拒绝告警 |
| BLE UUID32 | 两台固定输入失败，StickS3 实际广播的字节触发同一失败 | 两台固定输入均解码；StickS3 两个解码器均从实际广告识别 `78563412` |
| StickS3 BLE `get_client` | 实际连接与断开句柄均为 1，正常、越界与断开后查找均报 set 下标错误 | 实际连接回调句柄和 `get_client(0)` 返回对象的句柄均为 1，越界和断开后为 `IndexError`，中央再次读取特征值并确认恢复广播 |
| StopWatch Canvas triangle | 样点 `[0,0]`，帧内黑色 | 样点 `[65280,0]`，帧内为 RGB `[0,255,0]`，外部及退化三角形保持黑色 |
| StopWatch Image float scale | 原生 `[384,384]` 和 29×29 实色区域通过 | 同样通过；非法类型拒绝 |
| StopWatch Spinbox step | 原生步长 5，短按增至 15，帧变化 | 同样通过；`None` 拒绝 |

两个普通候选会话共有 73 项 PASS，两个坏 CRC 负控仍为 ERROR。
StickS3 候选 BLE 有 7 项 PASS、1 项连接后状态观测。全部六个新增会话
收到 guest 完成标记、先下载证据 ZIP 再停止，进程均已退出。
StickS3 三份镜像均未导出 M5UI。StopWatch 的端到端 BLE 与
`get_client` 因准入 409 为 `NOT RUN`，固定 UUID32 字节测试已执行。
候选修复仍待 UIFlow2 SDK 维护者交付正式镜像。未修复候选的 RTU 坏 CRC 异常
保留在上表；修复候选见独立复核。

## 独立复核（评审方）

评审者在自己的 Device Service 实例上，用平台 `57177407`（#471 后 main）锁定的 esp32sim
`b34c768a…`、可执行文件 SHA-256 `15a74ae5…`、S3 ROM `c0ce0f33…` 重跑
StopWatch 原版与候选、StickS3 候选，以及两个候选的 BLE 会话。普通会话经
`unix-socketpair` 的 `review-sta`（`host_ip_backends=0`，host egress
`deny`）和模拟 UART1 对端；全部会话先下载 evidence ZIP，再以 `purge=0`
停止，进程均已退出。

| 复核项 | 观测 |
| --- | --- |
| requests2 表单与 UTF-8 POST | 原版仍为未转义表单，对端只收到 7 与 3 字节（FAIL）；候选对端收到 30 与 10 字节，SHA-256 与请求体一致（PASS）。404 对照通过 |
| Modbus TCP→RTU | 原版 function 03 三帧均 `function code 0 is not supported`；候选 `010300000002c40b`、`01030403e803e9bb3d`、`018302c0f1` |
| Modbus TCP async | 候选同步与异步读写、静默超时通过，对端保留 MBAP 请求 |
| Canvas triangle | 原版样点 `[0,0]`、帧内黑色；候选 `[65280,0]`、帧内 RGB `[0,255,0]`，外部与退化三角形为黑 |
| RTU async 坏 CRC | 原版与未修复候选抛 `NoneType.data`，随后有效读回 `[1000,1001]`；0027 候选返回空列表并继续有效读回，静默返回空列表 |
| StickS3 / StopWatch BLE | 两板候选从实际广告 `0201060a094d3553444b4c494e4b050578563412` 解码 UUID32，连接回调句柄 1，`get_client(0)` 同对象，越界与断开后 `IndexError`，中央读回 `53444b5f424c455f56414c5545`，断开后恢复广播 |

StopWatch 的首轮 409 来自 #468 的 `S3_BLE_BOARDS` 只列 CoreS3 与 StickS3；
本分支补入 StopWatch 后，同一 UUID32 端到端会话通过。RTU 修复候选额外应用
`0027`，StopWatch BIN SHA-256 为
`79b95acaa72a6e2ea26e045bc405df94ae2acd78898e34100cb05000b2008346`，其余工具链、ELF、sdkconfig
与 config.env 见[构建凭据](rtu-fix-build.json)。[复核摘要](independent-review-summary.json)
保留每个会话、执行 ID、固件、运行时、ZIP、UART 对端行和帧 SHA-256。物理
设备、RF 与浏览器 WASM 仍未复核。
