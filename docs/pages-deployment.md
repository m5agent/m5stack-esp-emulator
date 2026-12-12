# GitHub Pages 虚拟设备部署

2026-12-09 起，ESP 固件的浏览器验收以 esp32sim 为推进目标。QEMU-WASM 的 ADV IRQ 键盘、QMP 与旧复位专项已退役。本页留存现有 CI、静态发布与旧版诊断的操作说明，具体发布仍以该版本 manifest 和运行证据为准。[现行验收范围](project-backlog.md#ui-02-浏览器范围与-ui-03-正式托管)

[正式站点](https://m5agent.github.io/m5stack-esp-emulator/) ·
[当前公开资产清单](https://m5agent.github.io/m5stack-esp-emulator/public-site-manifest.json) ·
[发布包](https://github.com/m5agent/m5stack-esp-emulator/releases)

2026-11-19 核对的历史发布包为
[pages-20261114-70ef503f](https://github.com/m5agent/m5stack-esp-emulator/releases/tag/pages-20261114-70ef503f)，
对应源码 `70ef503fc2fb8b2c787fa9065e2952f525c40099`，HTTPS 资产清单 `54fc8d8f…`。
[该次发布工作流](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/43511659965)

Pages 提供独立的静态 WASM 交付。本机 Device Service 1.99.5 的 Tab5 原版双麦
及 UIFlow2 云端诊断属于原生服务路径。[当前项目状态](project-status.md) ·
[逐设备浏览器配置](../platform/web/qemu-browser-profiles.json)

正式产物的全量校验与两例 HTTPS 来宾操作见[11 月 14 日交付证据](evidence/2026-11-14-pages-local-qualification/README.md)。
早期发布及失败样本见[部署记录](#部署记录与适用范围)、[11 月 10 日台账](validation-ledger.md#2026-11-10)
和 [11 月 4 日发布证据](evidence/2026-11-04-pages-workbench-release/README.md)。

入口为仓库根 `index.html`，由 `platform/tools/build_public_site.py` 导出。
本机 Device Service 的根路径也提供同一工作台：Unit 接线、代码编辑器和已有
会话入口不再分散。连接服务后，默认 UIFlow 环境通过该服务的 Preview/Run
在同一 guest 中执行；静态 Pages 保留 browser-WASM 路径。已创建会话的接线
不可热插拔，未实现的 browser Unit 不能继承原生支持；见
[统一工作台验收](evidence/2026-11-05-unified-web-workbench/README.md)。
Unit 库独立模型已恢复，同时保留添加到主机。只有同源 loopback 且服务未配置
Token 时，本机 Preview 可免填凭据；远程或已配置认证的服务继续使用 Bearer。
[后续验收](evidence/2026-11-05-unit-preview-local-control/README.md)分开记录模型、原生与浏览器路径。
GitHub Pages 只托管静态文件；C/QEMU、客体 CPU、板级控制器、
LVGL 和 PIR 在访问者浏览器内运行，不需要 Device Service 或本机 Node 服务。
设备、Unit 与补丁链的当前 inventory 见[自动项目快照](project-snapshot.md)。
逐设备准入由 `platform/web/qemu-browser-profiles.json` 的 `admission` 定义，
并与本次 runtime 的 `compiled_profiles` 取交集。已编入二进制的 machine、
候选预览或原生验证均不能自动获得公开准入。已有运行登记但未获浏览器准入的
设备可连接独立 HTTPS Device Service；仅有视觉模型的主机可浏览外观和交互，
尚无固件执行通路。视觉目录、运行登记和浏览器准入是三个不同集合，数量见
[自动项目快照](project-snapshot.md)，具体输入和示例见 profile registry。

源码中的公开配置包含 CoreS3/Core2、StopWatch、初代 Cardputer 和 Cardputer-ADV、
StamPLC、StackChan、PaperColor、PaperMono、PaperDIY、PaperS3、CoreMatrix，以及
已准入的 Atom/Stick 型号。
AtomS3/Lite、StickC/Plus SE/Plus2 的固定示例有
[独立浏览器证据](evidence/2026-10-29-expanded-hosts/README.md)；经典 Atom
三板及原 StickC Plus 的限定默认入口结果见
[后续验证](evidence/2026-10-29-motion-command-followup/README.md)。
Dial 仍为 `candidate`，不会随 machine 编译结果进入默认网页入口。
无屏设备使用同 guest 的 LED/按键控制器读回驱动模型，不申请 framebuffer，
也不用宿主输入猜测 LED。经典 ESP32 使用固定 icount；启动可能需要数分钟，
已有通过不代表实时性能或稳定启动保证。

## esp32sim 浏览器运行

含 `--browser-runtime` 的工作台提供 CoreS3、Cardputer-ADV、Cardputer K132
及[逐板登记的 esp32sim 配置](../platform/web/esp32sim-browser-boards.json)。
双内核导出按设备选择默认内核，运行选项中仍可手动选内核。可用的
「屏幕与按键示例」由官方 UIFlow2 基底及固定源码在浏览器本地组合。
该组合与 QEMU-WASM 的同型号固定示例使用同一 Flash SHA-256。
普通 module Worker 即可运行，文档预览可从不同源的无隔离页面嵌入。
两款板使用其模型输出的 320 × 240 和 240 × 135 RGB565；ADV 竖屏应用会根据
面板 MADCTL 状态旋转展示。CoreS3 的触点由模型屏幕投影转换到来宾坐标，
PWR 触发 PMIC 短按。ADV 键盘使用 TCA8418 键位，方向键映射到 Fn 组合键，
F12 对应 G0。工作台显示串口，可选择开启来宾扬声器 PCM 播放。

```sh
python3 platform/tools/bootstrap_browser_runtime.py --fetch-rom
python3 platform/tools/build_public_site.py --output .work/browser-site \
  --browser-runtime .work/browser-runtime
```

导出可同时附加 `--qemu-runtime` 和对应的 LittleFS 产物。打开运行选项中的
「浏览器内核」选择 QEMU-WASM，或添加 `engine=qemu-wasm`。QEMU-WASM 继续
使用下述隔离流程。可另用 `--legacy-browser-runtime` 装载 PaperS3 和
StopWatch 的独立版本。源码、固定工具链与旧板保留策略见
[esp32sim 来源](../platform/web/vendor/esp32sim/UPSTREAM.md)。

参考固件绑定各板原版 UIFlow2 的版本和 SHA-256。ADV 使用原浏览器配置记录的官方
CDN 镜像，设备目录中的旧 URL 返回 404。CoreS3 与 ADV 的原版参考界面已在当前 pin 验证。较早 pin 的 ADV 黑屏保留于台账。文档 Arduino 示例接受本地合并
`.bin` 或指定 HTTPS 固件 URL。完整合并镜像的分区表位于 `0x8000`。
经典 ESP32 引导程序位于 `0x1000`，ESP32-S3 与 ESP32-C6 位于 `0x0`。
工作台按芯片校验镜像头、Flash 容量和应用分区。esp32sim 导出只从
[Espressif 固定发布](https://github.com/espressif/esp-rom-elfs/releases/tag/20260528)
装入已登记芯片的 ROM ELF，逐个校验 SHA-256，并附 Apache-2.0 许可及来源。
启用此内核的页面运行原版 UIFlow2，网页 MicroPython 编程环境仍由 QEMU-WASM
提供。浏览器 Unit 装配、联网和持久 Flash 不在本次接入范围。

设备列表的「浏览器运行」表示可直接使用参考固件。「上传固件后可在浏览器运行」
会显示已验证的文件名和 SHA-256，选择固件后才启用运行按钮。Pages 发布门禁
读取导出的配置，通过浏览器校验直链，并用导出的 LittleFS 组合器复算示例的
Flash SHA-256。CoreS3 默认启动本地 MicroPython 编辑环境，初始屏幕为黑色。
选择「屏幕与按键示例」可运行归档中的 Arduino 触屏示例。

用独立 HTTP 端口提供导出目录后，可复跑跨域验收。外部固件文件的准确身份见
[验证台账](validation-ledger.md#2026-11-26esp32sim-浏览器工作台)。

```sh
M5_BROWSER_SITE="http://127.0.0.1:$TEST_PORT/" \
M5_DOCS_FIRMWARE="$DOCS_FIRMWARE_DIR" \
M5_UIFLOW_FIRMWARE="$CORES3_UIFLOW253_BIN" \
node platform/tests/test_public_esp32sim_guest.mjs
```

混合导出的逐板复验使用 `platform/tests/test_public_esp32sim_board_guest.mjs`。
默认运行已准入的固定 UIFlow2 组合场景。单独指定 `dial` 或 `nanoc6`
时，分别为 `M5_DIAL_TOUCH_FIRMWARE` 或 `M5_NANOC6_BUTTON_FIRMWARE`
提供该测试锁定的 Arduino 合并镜像。测试保留同一页面的来宾输出和 Stop 前后
的实际 DedicatedWorker 观察。[逐板记录](validation-ledger.md#2026-11-27esp32sim-wasm-逐板验收)

AtomU 和初代 Atom Echo 由 esp32sim 运行。发布用例从固定 UIFlow2 基底
组合测试源码，在同一会话验证 GPIO39 按下和松开、SK6812 颜色回读、
I²S 麦克风静音与 WAV 输入，以及初代 Echo 的非零扬声器 PCM。AtomU
的原版入口使用 M5Burner v0.1。发布包不含这些来宾镜像。
Cardputer K132 的门禁在原 GPIO 矩阵驱动上逐个检查全部 56 个键，
每个键分别用键盘和模型指针操作，记录按下及释放。AtomS3R 的固定
用例要求原按键驱动产生计数，并在 128 × 128 帧上观察到红变绿标记。
StickC Plus2 的默认门禁使用 2 MiB PSRAM，检查原版 UIFlow2 显示，
并在同底版的编程工作台验证 A/B/PWR、IMU 静态样本、RTC 写入与计时
及 GPIO2 蜂鸣器的非零 PCM。

```sh
python3 -m pip install littlefs-python==0.19.0
python3 platform/tests/prepare_public_esp32sim_atom_fixtures.py --output .work/esp32sim-classic-atom-fixtures
M5_CLASSIC_ATOM_FIXTURES=.work/esp32sim-classic-atom-fixtures \
  M5_BROWSER_USE_DEFAULT=1 node platform/tests/test_public_esp32sim_board_guest.mjs atomu atom-echo atoms3r
M5_BROWSER_USE_DEFAULT=1 node platform/tests/test_public_cardputer_k132_keyboard_guest.mjs esp32sim
M5_BROWSER_USE_DEFAULT=1 node platform/tests/test_public_esp32sim_stick_plus2_guest.mjs
```

Tab5 的浏览器配置使用 GT911/ILI9881C。工作台根据 P4 引导程序头选择
rev 0 或 rev 3 构造函数和匹配的 ROM。默认启动从 M5Burner 下载 UIFlow2
v2.5.5，并自动获取 ESP-Hosted 2.0.13 C6 ZIP。运行选项也接受本地 ZIP。
工作台验证 ZIP 和四个固件段的
SHA-256，按副处理器分区写入该会话的 Flash 并装入 C6 ROM。C6 固件和用户
应用均留在会话内存。720 × 1280 的原始面板保留在平面触屏，3D 使用
1280 × 720 纹理并逆变换触控坐标。

发布门禁在 esp32sim 默认内核上运行原版 Tab5 UIFlow2 v2.5.3 和 v2.5.4。
两套固件均选择 P4 rev 0。每套用例验证 Worker 实际收到的 C6 固件和 ROM、
ESP-Hosted 初始化及 RPC、原版启动器的 720 × 1280 画面、ADC 行的触控重绘，
以及 Stop 后 Worker 退出。单独复跑时向逐板测试传入 `tab5 tab5-v254`，
可使用测试锁定的下载或提供 `M5_TAB5_STOCK_FIRMWARE`、
`M5_TAB5_V254_STOCK_FIRMWARE` 和 `M5_TAB5_C6_SIDECAR`。rev 3 的
ESP-Hosted 传输由独立的板级诊断验证。

经典 ESP32 浏览器内核运行 Core2 的 8 MiB PSRAM 与 StickC Plus2 的
2 MiB PSRAM，沿用原生串行内存和 HIMEM 映射。Basic v2.7 由引导程序
Flash 容量选择 4 MiB 或 16 MiB。图像、板型与具体操作的实测边界见
[逐板台账](validation-ledger.md#2026-11-27esp32sim-wasm-第二轮)。

摄像头板展示来宾实际采集的虚拟测试图案。支持麦克风输入的板型可在
客体运行后上传不超过 2 MiB 的单声道或双声道 PCM16 WAV，由板级 I²S
接收端取样。扬声器播放由单独的音频选项控制。
AtomS3R-CAM 和 M12 的逐板复验可用 `build_uiflow_source_image` 将各自
`tests/uiflow2/atoms3r_*_console_test/` 的 `boot.py` 和 `main.py` 写入
8 MiB 镜像。原版 v2.5.4 基底 SHA-256 为
`1b29cc3d838834b3a4713130010815f952cff58619001c76183dd0b0a588f2c1`。
将通过摘要核对的镜像放在 `M5_BROWSER_MATRIX_FIRMWARE` 下对应板型的 `matrix.bin`。

## 本机 Device Service 的浏览器运行

可用同一批已验证的 Xtensa、C61 和 LittleFS 资产导出根路径工作台，在本机
Device Service 站点中同时使用浏览器 WASM 和原生服务。准备三个运行时目录，
将它们分别赋给以下环境变量后导出。

```sh
python3 platform/tools/build_public_site.py --output .work/browser-site --base-path / \
  --service-url '' --qemu-runtime "$QEMU_XTENSA_DIR" \
  --qemu-c61-runtime "$QEMU_C61_DIR" --littlefs-runtime "$LITTLEFS_DIR"
browser_site_sha256=$(shasum -a 256 .work/browser-site/public-site-manifest.json | cut -d ' ' -f 1)
python3 platform/tools/serve.py --browser-site .work/browser-site \
  --browser-site-sha256 "$browser_site_sha256"
```

启动时会校验 manifest 及其声明的资产。请保留整个导出目录，并在切换版本时
为新版重新导出。工作台的浏览器筛选器用于选择本地 WASM，设备 URL 可加
`mode=browser` 直接选择该路径。`/api/v1`、会话控制台和观察页仍在同源，
原生运行依赖该服务实例的后端与固件。没有提供导出时，服务继续提供原生工作台。

选择「自动」运行原版 UIFlow2 参考固件时，若已连接的 Device Service 为该机型
提供默认虚拟 Wi-Fi，工作台将同一份 SHA-256 锁定的镜像交给原生服务。界面可
关闭虚拟 Wi-Fi，云端出站仍由服务按镜像和执行区校验。显式「浏览器运行」时，
原版固件在本地 WASM 启动，默认配网和 UIFlow 云端连接需要原生服务。
服务检查或固件导入失联时，若「自动」模式可在浏览器运行同一镜像，工作台会
切到本地运行并提示联网限制。会话创建结果不确定时，工作台保留原创建请求，
恢复服务后可点「重试停止」确认租约并清理。
支持恢复的服务会签发创建凭证和时限。工作台按服务实例 ID 保留恢复记录，并用
浏览器的独占锁保护原标签页的运行。同一服务的多个地址共享同一个实例 ID。
接管成功的标签页可确认清理。控制凭据轮换后，当前凭据可查询已释放或未创建的
回执。收到这两种回执后，工作台才会移除记录并允许在同一实例创建新会话。
服务失联或无法确认实例身份时，兼容固件可在浏览器本地运行，工作台会提示
原生会话可能仍在运行。浏览器缺少 Web Locks 时，兼容的「自动」启动会改用
本地运行，并保留已有的恢复记录。
上传分块收到进度会续期，重新连接后同一文件可续传。

## 仓库管理员部署

1. 合并 PR 后，在仓库 **Settings → Pages → Build and deployment → Source**
   选择 **GitHub Actions**。工作流不会代替管理员启用 Pages。
2. 打开 **Actions → Prepare public simulator site → Run workflow**，选择 `main`。
   `publish=false` 先构建并验证，下载 `public-simulator-site-preview` artifact
   可审查导出内容。Xtensa 与 C61 各自在 `build_runtimes` 的 macOS job 中从锁定源码
   完整构建。`build` 只接收同一运行轮次的产物，校验并导出，再执行完整串行验收。
   源码构建、验收和 `deploy` 的单 job 预算分别为 90、240 和 10 分钟。
   若重跑工作流，请选择重跑全部 job 以生成本轮的两个构建产物。
   如需重试，可显式使用 `reuse_verified_runtimes=true` 重用
   [固定的全量源码构建](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/46011319479)。
   导入核对对应 job、源码配方、ZIP 和 WASM 摘要，再执行同一完整客体验收。
3. 确认后再次运行，设置 `publish=true`。项目站的 `base_path` 默认
   `/m5stack-esp-emulator/`；若更改仓库名，需要同步前缀。用户站或独立域名根路径用 `/`。
4. `service_url` 默认留空。仅需其它原生设备时配置公开 HTTPS 服务地址；
   **不要**填入 token、带密码的 URL、本机地址或内部端点。
5. 部署 job 完成后打开其 `page_url`。首次访问会注册项目范围内的
   Service Worker 并刷新一次，以启用 QEMU pthread 所需的共享内存。
   选择已准入设备，点击“开始运行”，等待示例画面，再测试相应按键或触摸。
   CoreS3 可选择原始固定示例或独立的 LVGL 调度候选；两者的精确 Flash SHA
   分别绑定正常时钟配置，未知固件保留基础慢放配置。

公开混合导出使用固定 Rust 1.99.1 构建 esp32sim。esp32sim 是浏览器主内核，
QEMU-WASM 已冻结并保留为兼容内核，混合导出继续提供 LittleFS。
工作流用固定 Arduino 与 UIFlow2 镜像验证 CoreS3、Cardputer-ADV 和
Cardputer 的 esp32sim 工作台。Cardputer K132、StickS3、Core2、StamPLC 与两版
Atom Matrix 默认选择 esp32sim。StopWatch 默认使用 esp32sim 的解释器。
StackChan 默认使用带 SCSCL 帧解析修复的 esp32sim 构建。PaperDIY、PaperS3、
PaperMono 与 PaperColor 默认使用 esp32sim。CoreS3、
Cardputer-ADV 与 StackChan 支持 esp32sim 网页 MicroPython 编程。
QEMU-WASM 的工作台可在运行选项中选择。

工作流只接受手动触发。部署要求 `main`、显式 `publish=true`、构建和每个
门禁阻断用例的真实客体验收成功。当前[聚合门禁](../platform/tests/test_public_qemu_admitted_boards.mjs)
根据导出的默认内核判定阻断用例。默认使用 esp32sim 的双内核板型必须通过该内核的
固定来宾用例，CoreS3 使用 Arduino 屏幕、触摸和原版 UIFlow2，用例绑定同一导出、
WASM、测试源码与固件。ADV 的 11 键须逐键完成按下、释放和状态像素读回，且
Stop 后实际 Worker 必须消失。K132 原版来宾以离线主页和菜单的像素标记确认
GPIO0 按下前的就绪和按下后的重绘。StopWatch 必须通过固定触摸用例、固定
MicroPython 编辑器与两版原始 UIFlow2（v2.5.3、v2.5.5）。原版画面以
`OFFLINE` 和 `DEVELOP` 确认启动，按 A 打开设置页，再触摸亮度行验证数值变化。
编辑器填色比较只检查物理可见的 466 × 466 圆形区域。聚合门禁通过
`M5_ESP32SIM_STOPWATCH_EVIDENCE` 读取本次导出的报告。准备路径可在 macOS
上用 `xcrun swiftc platform/tests/stopwatch_stock_ocr.swift -o .work/stopwatch-stock-ocr`
编译识别工具，将其路径赋给 `M5_STOPWATCH_OCR` 后运行
[test_public_esp32sim_stopwatch_guest.mjs](../platform/tests/test_public_esp32sim_stopwatch_guest.mjs)。

默认使用 QEMU-WASM 的板型继续以该内核的完整编辑器、普通输入和固定示例阻断发布。
StackChan 的 esp32sim 阻断用例校验固定画面和触屏、连续八个舵机姿势及
双轴 UART 回读、MicroPython Run/Interrupt、PMIC 按键和三区 Si12T 体感触摸。
PMIC 和 Si12T 用例均在来宾原版驱动中验证键盘和模型指针输入。
Paper 系列的 esp32sim 阻断用例验证固定示例、组合镜像的完整编辑器、原生电子纸刷新
和按键或触屏的按下与释放。PaperColor 刷新用例验证 Spectra 6 的白色→黑色→红色。
PaperMono 与 PaperColor 验证原版 BtnPWR 的 PM1 按下事件和释放后的空闲状态。
PaperS3、PaperMono 与 PaperColor 各有 I2C RTC 写入、读回与走时检查。PaperColor
使用浏览器的 PCM16 WAV 输入和模拟 I2S 麦克风，录制后通过模拟扬声器回放。准备路径运行
[test_public_esp32sim_paper_guest.mjs](../platform/tests/test_public_esp32sim_paper_guest.mjs)
并将同一导出的报告路径传给 `M5_ESP32SIM_PAPER_EVIDENCE`。公开导出未为 Paper
系列装载 SD 镜像。屏幕检查记录虚拟 framebuffer，不包含实体面板刷新时序。
默认使用 esp32sim 的双内核板型仍执行
原有 QEMU-WASM 用例，包括 CoreS3 两个固定示例和 ADV IRQ 键盘，结果作为诊断记录。
独立的用例在前序失败后继续执行，报告保留首次阻断失败，并分别统计阻断与诊断用例。
精确用例由源码规划器与[工作台验收说明](../tests/browser-qemu/uiflow_workbench/README.md)维护。
仅准入 esp32sim 的板型也需在部署后按逐板记录用固定固件回验 HTTPS 工作台。
CI 显式设 `M5_QEMU_GATE_WORKERS=1` 串行执行，不能以本地并发功能检查的耗时
作为启动性能样本。候选预览导出明确标为
`publication_eligible=false`，聚合发布门禁拒绝它。构建 job 只有仓库读取权限，
部署 job 才取得 Pages/OIDC 权限。
发布构建/验收 job 固定在 `macos-15`，浏览器验收要求使用系统 Chrome 的
硬件 ANGLE 渲染；若实际 renderer 回退到 SwiftShader/software 会直接失败。
个别设备模型壳在 ANGLE Metal 下不可用时，页面保留通用屏幕壳并继续通过真实
按钮与原生 framebuffer 验收；该回退不授予对应设备的 3D 纹理 PASS。
正常时钟板型同时运行两个客体 CPU 和 3D 模型；受限的 Ubuntu headless
runner 曾连续两次在 StickS3 按键后触发真实
`Interrupt wdt timeout on CPU1`，`macos-14` 上的 SwiftShader 也复现了
同一资源竞争。硬件渲染路径不降低公开 profile 的 `clockDivisor=1`，不关闭
WDT，也不放宽客体断言。页面在固件下载与客体启动阶段暂停 3D 渲染循环，
客体 ready、失败或停止后恢复，避免模型刷新与双 vCPU 争用；发布门禁只把
客体 ready 预算设为 10 分钟，所有帧、输入、暂停、恢复和清理断言保持原样。
Core2 另按仓库已有的稳定路径使用
`tcg,thread=single,tb-size=128` 与固定 `icount shift=5`；该 profile 是确定性
指令时钟，不再宣称等价于墙钟或物理缓存时序。
较慢的访问者设备仍不在当前正常时钟验收范围内。
不要只复制 `index.html`：模型、字体、WASM、Worker、固件组合器和对应源码包
都必须按 artifact 中的目录结构保留。

仓库另有 `public-site-prepared-preview.yml` 应急预构建流程。它使用已有 release
中的 `public-site-preview-live.tar.gz`，直接部署其中的静态站点。使用前须在同一
完整导出上通过聚合门禁的全部阻断用例、跨源来宾、Canvas 对照及原版 CoreMatrix
来宾，执行并保留全部诊断结果。记录源码、运行时、站点及压缩包摘要，并保留同一
源码的托管 runner 失败证据。
上传后下载压缩包核对摘要，再部署并从实际 HTTPS 地址回读资产清单、校验站点
资产并独立验证来宾。记录中分别列出本机和托管 runner 的结果。

应急包与标准混合导出使用同一 ROM 白名单和校验。esp32sim 的 S3 rev0、
ESP32 rev300 及 C6 rev0 ELF 均来自
[Espressif esp-rom-elfs 20260528](https://github.com/espressif/esp-rom-elfs/releases/tag/20260528)，
许可为 `Apache-2.0`。发布前按[标准引导器](../platform/tools/bootstrap_browser_runtime.py)
核对运行时目录内每个 ELF 的字节数、SHA-256 和 `runtime.json` 来源记录，同时
检查 `ROM_LICENSE` 与 `NOTICE`，在发布记录写明比对结果。ROM ELF 随静态发布资产
交付，禁止提交 Git。发布包禁止包含来宾固件、未登记 ROM 或本机路径。对应源码和许可
随包保留，构建执行路径映射并保留原始 WASM 字节。

标准混合导出的 CoreMatrix 原版固件发布门禁跟随板型链接，要求默认选中 esp32sim，
并验证官方 UIFlow2 v2.5.4 的启动、USB REPL、矩阵画面和按键。固定 QEMU-WASM
配置用同一镜像独立执行诊断，诊断失败不阻止发布。

CoreMatrix C158 的 ESP32-C61 使用单独固定的 RISC-V QEMU 来源、WASM、Worker
和对应源码包。导出器的 `--qemu-c61-runtime` 在主 Xtensa 导出旁添加这个运行时。
聚合门禁按各自目标核对编译板型和 WASM SHA。CoreMatrix 依赖官方镜像的片内
内存启动路径，当前使用 16 MiB Flash。浏览器仅接受已验证的 UIFlow2 v2.5.4
原镜像及其工作台与固定示例组合镜像。8 MiB Quad PSRAM、Wi-Fi 数据面与硬件复位另行验收。

```sh
python3 platform/tools/bootstrap_qemu_browser_runtime.py --target riscv32-softmmu --jobs 2 \
  --cache .work/qemu-c61-runtime-build --output .work/qemu-c61-runtime \
  --sdk-dir .work/qemu-browser-runtime-build/emsdk \
  --downloads .work/qemu-browser-runtime-build/downloads
python3 platform/tools/build_public_site.py --output .work/public-site \
  --base-path /m5stack-esp-emulator/ --qemu-runtime .work/qemu-browser-runtime \
  --qemu-c61-runtime .work/qemu-c61-runtime --littlefs-runtime .work/browser-littlefs
```

## 访问者流程与浏览器要求

默认打开网页即可使用，不要求登录。静态入口不包含账号、OAuth、后端数据库或
共享会话。若产品需要账号鉴权，应另接真实身份服务；静态 Pages 无法安全保存
服务端密钥。

推荐桌面 Chromium，使用 HTTPS、允许本站 Service Worker 和共享内存。
文档站可用 `<iframe allow="cross-origin-isolated" src="…">` 嵌入工作台，父页不需要
COOP/COEP。Service Worker 返回的 `Document-Isolation-Policy` 让桌面 Chromium 137+
隔离 iframe 内的工作台；其他浏览器在 iframe 内显示新标签页打开入口。
[本机跨站嵌入验证](evidence/2026-11-26-docs-embed-isolation/README.md)不包含正式文档站。
浏览器至少需要约 256 MiB 共享 WASM 初始内存，允许增长；最大配置为 2 GiB。
停止会请求客体退出并回收 Worker；页面刷新或关闭后的浏览器资源生命周期
不能替代正常 Stop 验收。历史 StackChan 的 engine target 延迟消失保留为
独立 `PARTIAL`，见[输入与清理证据](evidence/2026-10-30-cardputer-stackchan-input/README.md)；
每次新运行都须重新证明全部 target 自然消失，不能用本地成功覆盖或关闭 hosted runner 的失败。
低内存设备、其它浏览器和后台标签页调度没有相同的验收结论。

当前源码版的“UIFlow / 示例”默认选择“UIFlow2 编程环境”：在各板官方 UIFlow2
基底的 LittleFS 中加入编程启动脚本，调用原 `M5.begin()` 后返回真实
MicroPython REPL，等待用户代码；它不启动原厂菜单或固定显示/按键程序。
已部署版本可能仍提供旧入口，不能从源码变化推断线上已经更新。

选择编程环境、启动并等待就绪后，在 MicroPython 编辑区粘贴源码，或用
“导入 .py”将文本源码放入编辑区，再点击“运行代码”。输出来自当前虚拟设备的
MicroPython；持续执行的程序可点击“中断”。该入口不承诺通用 `.mpy` 上传或
字节码 ABI 兼容。查看原固定演示时，在“启动环境”改选“屏幕与按键示例”；
组合器、精确启动源码与验证入口见[工作台工具说明](../tests/browser-qemu/uiflow_workbench/README.md)。

仅模型或未获浏览器准入的设备不能通过这个编辑器执行固件；不支持 UIFlow2 的
型号也不会获得 UIFlow2 编程承诺。任意上传固件即使有 UART，也不等于已确认
MicroPython；其实际 REPL 握手与固件兼容性仍须验证。

参考固件由浏览器直接从固定官方 CDN 下载，校验 SHA256 后，用源码构建的
LittleFS WASM 在本地组合所选编程启动脚本或固定示例源码，重新挂载逐文件读回并核对完整 Flash。
旧固定示例中，CoreS3 原始示例仍精确匹配 `78961297…bd3f`，以独立的
`cores3-wasm-stock-wallclock`、clock divisor 1 和 one-insn-per-TB 运行；候选示例另加入
`candidate_lvgl_loop.py`，精确匹配 `e9500994…9554`，包含明确的 Python
LVGL 调度候选修复。其他板型的显示/输入 probe 使用各自基底、分区布局和
源码配置；完整 SHA、原文件保留数量及执行身份写入组合收据。
ROM 同样从固定 Espressif 官方地址直接下载并校验。下载需要上游 CORS 可用；
断网、CDN 撤回、SHA 不匹配会明确失败，不替换为主机绘制的演示画面。
URL / 本地 `.bin` 入口按选定板型检查完整 ESP32/S3 合并镜像、芯片与分区边界；
未验证固件不获得兼容性承诺。

触摸经 QMP 绝对坐标和板级触摸控制器到达 LVGL；PIR 经 Unit 模型和 GPIO
到达原固件驱动。串口、帧和本地证据来自同一浏览器实例。停止保留页面最后一帧，
可下载 JSON 运行记录；本机历史仅保留最近五条摘要和串口，不保存 Flash、
跨设备共享状态或刷新后的历史画面。浏览器存储不可用时仍可运行和下载记录。

浏览器运行记录的 `receipt.firmwareInputSha256` 对应送入运行时的固件字节，
`receipt.firmwareRuntimeSha256` 对应实际加载的 Flash。后者与既有
`receipt.firmwareSha256` 一致。`receipt.normalization` 记录补齐方式和字节数。
`boot` 分别记录 WASM/ROM 准备、客体开始执行、首帧序号和应用就绪状态。
只有绑定当前镜像 SHA 的客体就绪标记能确认应用就绪。未知固件的首帧只证明取到了画面。
页面提示已请求下载时，可从浏览器下载列表核对本次会话的 JSON。

## 执行、渲染与退出证据

`public-qemu-runtime.js` 在工作台管理校验后的资产、命令、采帧和运行记录。
`public-qemu-instance.js` 所在的同源 iframe 只接受来自直接父窗口、同源且恰好
携带一个 MessagePort 的首次连接，并向同源父窗口回传该端口及会话标识。
`public-qemu-engine-owner.js` 核对 iframe 来源、同源和当前会话后，在顶层页面
创建 `public-qemu-engine.js` module DedicatedWorker，绑定回调并转交私有端口。
engine Worker 管理原 Emscripten factory、MEMFS 中的 Flash/ROM/eFuse、直接
UART 字符设备、QMP 和 pthread 句柄。顶层 owner 用校验过的同源 pthread Blob
创建实际 Worker，并用各自的私有 MessagePort 中继。引擎和 pthread 是顶层页面
拥有的同级 Worker。iframe 只负责准入，客体执行与工作台的 DOM、输入和 3D
渲染分离。QMP greeting 只说明控制通道存在，必须等 `query-status`
确认 VM running；固件规定了 ready marker 时，还要等待同 guest 串口标记。

正常停止先要求 QMP quit、guest exit code 0 和 pthread 归零，再执行 dispose。
engine 回复确认并关闭私有端口。顶层 owner 等待同一会话的退出和 dispose 收据、
端口关闭通知及 pthread 回收后，再向 engine 发送一次性令牌。engine 在后续任务
回传令牌，owner 解除监听并调用一次 `terminate()`。stock、编辑器和键盘客体测试
在停止前用 Chrome CDP `Target.getTargets` 核对引擎与 pthread 的实际归属及数量。
保留 iframe 的验收会先确认所有 pthread target 消失，再移除 iframe。每条验收
在关闭浏览器上下文前要求实际 DedicatedWorker target 为零。
后一阶段允许最多 120 秒的有界关闭回执，以容纳 macOS Chrome 超过 60 秒的
CDP target 延迟；预算结束时仍必须为零 target，不能把超时或强制回收写成 PASS。
该检查不依赖 Playwright 可能延迟到页面收尾的 Worker close 事件。初始化失败、
错误、握手超时或顶层页面 pagehide 的 `terminate()` 兜底分开记录。异常
dispose 可由 engine 自行关闭。正常清理门禁要求一次已确认的 owner 终止和零次兜底。

原生 RGB565 帧同时交给可见原始屏幕和 `model-shell.js` 的显示纹理。
逐板验收在输入前后等待模型 `frameSeq` 与 native frame sequence 一致，且
viewer render 观察序列已覆盖该帧，再逐像素核对 RGB565 转换后的纹理缓冲区，
包括模型声明的 native raster rotation。该门禁证明同一帧已进入对应 render
序列；不等同于 GPU/光学测量。共享帧路径不自动退回 QMP screendump；显式
诊断采帧与功能准入分开记录。

StackChan 的 SCS `present_position` 来自稀疏 QOM 快照。页面会按相邻快照的
墙钟间隔，为 3D 关节做最多 `1.2 s` 的展示插值，避免每个快照直接跳到新姿态；
原始 QOM、角度标签、DOM ticks 和证据仍保留采样值，不把中间渲染帧当作新增
固件采样。该插值只改善浏览器展示，不证明真机连续运动或机械速度。

## 时间、功能与许可边界

- CoreS3 基础配置保留 `cores3-wasm-vm-div8`：虚拟时间与看门狗到期均
  相对墙钟慢放八倍。只有完整 Flash SHA 匹配的原始 `78961297…bd3f` 或
  候选 `e9500994…9554`，才分别选择 `cores3-wasm-stock-wallclock` 或
  `cores3-wasm-wallclock-sdk-candidate`、clock divisor 1；未知固件保留基础配置。
  Python 调度候选不修复 C timer 第一层的重复入队，也不授予 stock SDK 或
  其他应用稳定性结论。新板型的时钟、ROM 和输入按各自 profile 验证。
- 共享帧来自真实 QEMU display surface，带序列校验，普通采帧不再使用
  QMP/PPM 临时文件。约 33 ms 的取帧周期是传输上限，不是动画 FPS。
  静态画面可零传帧；性能报告分别记录请求、传帧、像素变化与输入延迟。
- 保留双客体 CPU、TCI、原板级与 Unit 控制器、QMP in-band；不提供 QMP OOB。
  网络、音频、其它 Unit、Flash 持久化和任意固件兼容性均需分别验证。
  通用串口文本输入框保持禁用；已确认的 UIFlow2 编程环境单独使用 UART0
  raw-paste 传输源码、接收输出与执行中断，不向任意上传固件承诺 REPL 兼容。
- 纯网页记录属于 `browser-local-qemu-evidence`，没有远程 `/api/v1` lease；
  不将原生服务、其它 guest 或物理设备结果拼接成浏览器 PASS。
- QEMU WASM 及链接依赖保留各自 GPL/LGPL/宽松许可。站点随执行文件提供
  `platform/runtime/qemu/NOTICE` 和 `corresponding-source.tar.xz`，包含修改后的
  QEMU、完整补丁/构建配方、依赖来源及许可；重新分发时必须保留这些材料。
- QEMU-WASM 的产物与仓库不打包板级 ROM、官方固件或派生 Flash。原版固件由访问者
  浏览器取得并校验。混合导出的 esp32sim ROM 遵循上文的来源、许可和哈希校验。

## 本地重建与验收

需要 Python 3.12+、C/C++ 构建工具、autoconf/automake/libtool、bison/flex、
ninja、Git，以及足够的构建磁盘空间。构建器使用隔离目录和固定 Emscripten 3.1.50，
不修改全局 SDK。详细来源见 [C/QEMU 构建配方](../scripts/qemu-wasm-build/README.md)。

```bash
python3 platform/tools/bootstrap_qemu_browser_runtime.py --jobs 2
python3 scripts/browser-littlefs/build.py \
  --emcc .work/qemu-browser-runtime-build/emsdk/upstream/emscripten/emcc
python3 platform/tools/build_public_site.py --output .work/public-site \
  --base-path /m5stack-esp-emulator/ \
  --qemu-runtime .work/qemu-browser-runtime \
  --littlefs-runtime .work/browser-littlefs

npm ci --prefix platform/tests
npm exec --prefix platform/tests -- playwright install chromium
NODE_PATH="$PWD/platform/tests/node_modules" \
M5_PUBLIC_SITE="$PWD/.work/public-site" \
M5_PUBLIC_BASE_PATH=/m5stack-esp-emulator/ \
node platform/tests/test_public_qemu_admitted_boards.mjs
```

验收器只启动随机端口静态文件服务器，无 COOP/COEP 响应头，以覆盖 Pages 的
Service Worker 首控流程。聚合器为每个公开板型启动独立 guest，CoreS3 两例
执行下载/组合、LCD、DOM 触摸正反例、PIR、暂停/继续、停止/重开与四档宽度；
其他板型检查完整标记像素、原驱动输入与清理。原始报告在 ignored
`.work/public-qemu-admitted`。只验 CoreS3 时可显式设置
`M5_QEMU_EXAMPLE=stock-reference` 或 `wallclock-candidate`，运行
`platform/tests/test_public_qemu_guest.mjs`。
`stock-div8` 仍是兼容选择名，已映射到相同的 `stock-reference`，不代表实际慢放。
上述 `test_public_qemu_guest.mjs` 固定示例验收器可设置
`M5_PUBLIC_URL=https://<owner>.github.io/<repository>/` 直接检查已部署站点。
完整 UIFlow 编辑器、普通按键、Cardputer 全键和 StackChan 机身触摸验收器目前
使用 `M5_PUBLIC_SITE` 启动本地静态服务器，不读取该 URL 变量；仅设置它不能证明
这些路径已在线执行。线上复验需要明确的远程适配器，保留原程序、输入、断言和清场，
并核对实际 HTTPS 资产及运行收据。不得把本地子路径测试写成公开部署测试；
实际 URL 和结果写入验证台账。

### 文档例程的 microSD 素材

本地导出可附加 `--qemu-sd-media <目录>`。该目录包含 FAT 卡镜像和
`manifest.json`。清单使用 `schema_version: 1` 和 `examples` 数组，每条
声明 `device`、`firmware_sha256`、`image`、`bytes` 与 `sha256`。
`image` 是目录内的 `.img` 文件名，`sha256` 是原始卡镜像摘要。
镜像按 512 字节对齐，原始镜像及 gzip 上限均为 64 MiB。当前支持已准入的
CoreS3 和 Cardputer-Adv。

按设备和输入固件 SHA-256 命中时，工作台校验素材的 gzip 和原始摘要，
在当前浏览器会话启动前通过虚拟 SPI microSD 挂接可写副本。停止后销毁
副本，下次启动从原素材重新挂载。通过本地文件或公开链接提供对应固件。
esp32sim 的运行收据以 `sd` 记录卡镜像身份，QEMU 的对应字段为 `sdCard`。

发布工作流用 `platform/tools/browser_docs_sd_fixture.py --output <目录>` 重建
CoreS3 Arduino WAV 原始种子。生成器固定文件内容与 FAT 时间，并验证完整镜像摘要。
发布站点按原始固件的输入 SHA-256 挂接此卡。

### 跨站文档嵌入

文档可使用包含 `device`、`mode=browser`、`engine=esp32sim` 及 `sha256`
的项目链接，启动固定的本地 MicroPython 编程环境。`sha256` 是工作台组合
镜像的摘要。浏览器下载官方基底并在本地写入启动文件，等待同一来宾的
`M5_UIFLOW_WORKBENCH_READY` 串口标记后开放编辑器。

```html
<iframe title="CoreS3 MicroPython 编程"
  src="https://m5agent.github.io/m5stack-esp-emulator/?device=cores3&amp;mode=browser&amp;engine=esp32sim&amp;sha256=b9fe8334023c1b1f95e7c51b3a63724e621a6789812083848ed3ea7eaa332d49"
  width="100%" height="840" loading="lazy"></iframe>
```

Cardputer-ADV 使用 `device=cardputer-adv`，组合镜像 SHA-256 为
`b6255f6af5ad10236380eae09a76b44ca174b5c4de391aef16413bdc590952bd`。
父页 CSP 需要允许从模拟器站点加载 iframe。esp32sim 不依赖共享内存，
工作台的「在新标签页打开模拟器」保留设备、引擎与固件选择。

文档可为自托管导出添加 `embed=1`，以紧凑模式显示设备、运行、停止、重置、串口和
完整工作台链接。模型视图适配 iframe 高度。上述示例保留完整工作台布局，
紧凑模式的参数如下。

| 参数 | 用途 |
| --- | --- |
| `device` | 目录设备 ID，如 `cores3`、`cardputer-adv` |
| `mode=browser`、`engine=esp32sim`、`embed=1` | 选择紧凑浏览器模式 |
| `sha256` | 固件 SHA-256。浏览器校验 HTTP 解压后的实际镜像字节 |
| `firmware` | Arduino 等外部镜像的 URL。跨源下载需允许 CORS。省略时摘要必须匹配该设备的 UIFlow2 编程镜像 |
| `parentOrigin` | 可选，URL 编码后的单个精确父页 origin，包含 scheme、host 和非默认端口。支持 HTTPS 及本地开发的 loopback HTTP |
| `network=wifi-ntp` | 可选，外部固件请求已准入的虚拟 Wi-Fi + SNTP |
| `lang` | 紧凑工具栏语言，支持 `en`、`zh_CN`、`ja`，默认 `en` |
| `autostart=0` | 可选，等待运行按钮或 `m5emu:start`，默认自动启动 |

消息使用 `postMessage` 对象和 `version: 1`。双方发送时指定对方的精确
`targetOrigin`。iframe 同时校验发送方 origin 与直接父窗口 `event.source`；
父页应同时校验模拟器 origin 与当前 iframe 的 `contentWindow`。省略
`parentOrigin` 时，仍可通过 iframe 工具栏控制。

| 方向 | `type` | 数据 |
| --- | --- | --- |
| iframe → 父页 | `m5emu:ready` | 消息接口已启用 |
| iframe → 父页 | `m5emu:status` | `status` 为 `booting`、`running`、`stopped` 或 `error`，包含 `message` 和 `codeReady` |
| iframe → 父页 | `m5emu:resize` | `height` 为建议的 iframe 高度，单位为 CSS 像素 |
| 父页 → iframe | `m5emu:start` / `m5emu:stop` | 停止完成后收到带 `command: "stop"` 的 `stopped` 状态 |
| 父页 → iframe | `m5emu:run-code` | `code` 为最多 64 KiB 的 UTF-8 文本，同一 SHA 的 UIFlow2 编程来宾已就绪时才执行 |

重复的状态和高度合并发送，停止确认逐次发送。完整工作台链接保留设备、
固件及网络请求，移除 iframe 控制参数。

文档的发布流程在模拟器导出根目录提供 `docs-network-fixtures.json`。
运行时在创建 Worker 前要求 `version: 1` 清单中存在唯一的
`device` + `firmwareSha256` 匹配项，并检查 `network.kind`、
`network.ssid` 和 `network.psk` 的格式。单独设置 URL 参数不能启用夹具。
仅支持通过准入的非 legacy ESP32/ESP32-S3 配置。虚拟 AP 的 SNTP 初始
epoch 取自 `Math.floor(Date.now() / 1000)`，随后按来宾时间推进。
来宾网络仅在浏览器内模拟，无 NAT、无互联网访问。

静态 HTTPS 托管即可，供 `crypto.subtle` 和 Service Worker 使用，无需
Device Service。父页与模拟器同源时，第三方会话回放脚本可以访问 iframe
并记录持续刷新的设备视图，造成内存上涨和帧率下降。请停用同源页面的会话回放，
或将模拟器部署到独立 origin。紧凑模式已有本地浏览器验证，正式 Pages 部署待验。
[验证记录](validation-ledger.md#2026-12-02-virtual-device-validation-browser-wasm)

### CoreS3 超声波和继电器例程

使用 CoreS3 浏览器工作台加载验收过的 Arduino Ultrasonic-I2C 或 Unit Relay 完整
固件。工作台根据输入固件 SHA-256 自动挂接对应虚拟 Unit，运行收据记录 `unitExample`。
超声波的 Port A 滑块可调整模拟距离，原例程经 I²C 读取并更新屏幕；每次新建会话从
1000 mm 开始。继电器通过客体屏幕切换，工作台同步显示 Port B 的虚拟 GPIO 电平。
支持的固件摘要随工作台的 `public-qemu-unit-examples.js` 提供。
esp32sim 通过运行时清单中的 `m5stack-cores3+ultrasonic-i2c` 及
`m5stack-cores3+relay` 构造同一来宾的附件。

### CoreS3 Unit 8Servos 例程

选择 8Servos 舵机或 RGB 例程，再载入并运行官方源码。官方例程的来宾 LCD
显示 8Servos Unit。工作台显示 Port A 的 I²C 寄存器读数。舵机例程交替写入
通道 3、7 的 45° 和 150°，RGB 例程轮流写入通道 0 的三种颜色。

### Cardputer-ADV LoRa CAP 定位例程

使用 esp32sim 时选择 LoRa1262 Cap 定位或 LoRa868 Cap 定位，载入并运行
官方例程。点击地点 A 或 B，固定 NMEA 定位数据通过 CAP 的 UART2 接收路径
送入来宾。屏幕显示例程解析出的经度、纬度与时间。

### CoreS3 Hall Effect 与 SSR Unit 例程

运行 Hall Effect Unit 原例程，放置和移开模拟磁铁。来宾通过 Port B GPIO8
接收输入，方块颜色随输入改变。SSR Unit 原例程周期切换 GPIO9，
工作台显示虚拟组件检测到的输出电平和跳变次数。

### CoreS3 LoRaWAN 868 RUI3 模块例程

载入并运行官方点对点接收例程。触摸来宾屏幕后，例程开启接收窗口。
用工作台发送文本，来宾通过 M-Bus UART2 接收模块帧并在屏幕显示十六进制载荷。

### CoreS3 Fingerprint2 例程

在 CoreS3 工作台选择 Fingerprint2 基础、模板传输或图像传输例程。
加载并运行官方源码后，使用来宾屏幕操作和工作台的合成样本 A、B。
两种样本供模拟器验证识别和不匹配路径。模板经来宾 LittleFS 和 UART2 传输，
图像由原例程从 UART2 接收后绘制。

### CoreS3 Mini Scales 例程

选择 Mini Scales 或 Mini Scales 校准，启动后载入并运行官方例程。用模拟 ADC
控件改变读数。校准例程按客体屏幕提示更改负载并点击屏幕按钮。来宾在 Port A 通过
I²C 读出数据并写入校准增益。

### CoreS3 Module LLM 语音助手

在 CoreS3 工作台选择 Module LLM 语音助手，载入并运行官方 Blockly 工程生成的
完整 Python。来宾画面显示等待后，点击挂接模块。就绪后输入要呈现给来宾的
模拟 ASR 文本和 LLM 回复，再发送。来宾通过 Port C UART2 接收结果并更新画面。

### CoreS3 EasySocket 例程

在 CoreS3 工作台选择 EasySocket TCP Client 或 Server，载入官方例程。
Client 在本次会话的虚拟网络连接 TCP 对端。原 Client 例程将画面设为纵向，
而发送按钮使用横向布局坐标。若需发送数据，在编辑器中将
`Widgets.setRotation(0)` 改为 `Widgets.setRotation(1)`，再运行。
Server 可接收工作台的文本输入，来宾串口和屏幕显示收到的内容。

### CoreS3 Modbus TCP 例程

在 CoreS3 工作台选择 Modbus TCP Client 或 Server，再载入并运行官方例程。
Client 通过会话内的虚拟服务器读写寄存器。Server 预设的读取和写入按钮使用同会话的
虚拟客户端。来宾界面显示实际收到的功能码和寄存器数据。

### CoreS3 ACSSR Modbus RTU 例程

选择 ACSSR Modbus RTU，载入并运行官方例程。来宾通过 Port C 的 UART2 与
虚拟 ISO485 对端通信。触摸来宾屏幕开关，观察实际线圈状态在 On 和 Off 之间切换。

### CoreS3 Modbus RTU 例程

在 CoreS3 浏览器工作台选择 Modbus RTU Master 或 Slave，启动后载入并运行官方例程。
主站预设连接会话内的虚拟从站，直接读写地址 1000–1004。
从站预设等待虚拟主站的读写按钮。写入 4660 后再次读取可在来宾屏幕核对值。
两种角色均通过 UART2 传输 Modbus RTU 报文。

### CoreS3 WLAN AP、TCP、MQTT 和 Arduino RTC 例程

选择 CoreS3 WLAN AP 或 TCP Client 预设，载入并运行官方例程。WLAN AP 的
虚拟客户端连接来宾创建的热点，屏幕显示实际连接状态。TCP Client 在运行原例程
前加入当前会话的虚拟网络。原程序发送计数，内存中的对端回传带前缀的相同计数。
该网络仅处理已声明的例程连接。
在 TCP Server 预设中，运行原例程后通过虚拟 TCP 客户端发送文本。
来宾从自己的监听套接字读到文本并在屏幕上显示，然后原样回传给会话内的客户端。
MQTT Client 预设在同一会话内通过虚拟 DNS 和 MQTT 3.1.1 对端连接。
加载并运行原例程后，订阅区收到对端发来的文本。点击设备画面的 publish 可向对端发送内容。
该对端只接收官方例程使用的主题 `testtopic/test`。

上传原文使用占位 Wi-Fi 参数的 CoreS3 Arduino RTC 固件
`cf450835c9b8d88f815272158040afee79f0d88cf32b1f46add9bd783b8ab00d`。
浏览器按该摘要挂接当前会话的虚拟热点和固定起点的 SNTP 时钟。
原例程完成联网后会显示外部 RTC、ESP32 UTC 和 UTC+8 本地时间。

### CoreS3 USB Keyboard 和 Mouse 例程

在 CoreS3 工作台选择 USB Keyboard 或 USB Mouse，启动后载入运行官方例程。
点击连接虚拟 USB 主机，让客体通过 USB 枚举。Keyboard 使用虚拟 CardKB 输入，
Mouse 使用设备触屏。点击读取 HID 报文查看虚拟主机从客体端点收到的数据。

### CoreS3 QRCode Module 例程

在 CoreS3 的浏览器工作台选择 QRCode Module 的自动、连续、移动感应或脉冲例程，
启动后通过编辑器载入并运行锁定版本的官方 Python。连续与脉冲例程通过设备电源键
触发扫描。输入可打印的 ASCII 扫码文本，点击「呈现扫码结果」。文本经模型的 UART
交付，原例程更新来宾显示。模块的电源与触发由 M-Bus I²C 扩展器控制。每个工作台
会话独立构造附件。

### CoreS3 FACES III 例程

选择 FACES Calculator3、Keyboard3 或 Gamepad3 后启动 CoreS3 工作台。载入官方
例程并运行。Calculator3 和 Keyboard3 接受单个可打印 ASCII 字符。Gamepad3
的上、下按钮点击一次按下，再次点击释放。按键经模块的 M-Bus I²C 送到来宾，
键盘和手柄通过 GPIO10 提示来宾读取。每次启动独立挂接所选模块。

### CoreS3 ENV 例程

选择 ENV III 折线图或 ENV Pro 温度计后启动 CoreS3 工作台。载入官方源码并运行。
温度与湿度字段更新 Port A 的虚拟 I²C 传感器采样值。原例程从来宾驱动读取
实际寄存器数据，更新屏幕上的读数和图表。

### CoreS3 Audio Module 例程

选择 Audio Module 的 WAV、暂停与继续或录音预设，勾选播放模拟器音频后启动。
载入官方例程，录音可先通过麦克风控件输入 PCM16 WAV。播放例程运行时从锁定的
官方来源获取 `66.wav`，校验摘要后导入来宾 LittleFS。虚拟音频模块使用 M-Bus
I²C 配置编解码器，音频数据经 I²S0 和浏览器播放控件。

### CoreS3 Dual Kmeter 例程

在 CoreS3 浏览器工作台将启动环境设为「CoreS3 Dual Kmeter · UIFlow2 v2.5.3」。
启动后点「载入 Dual Kmeter 官方例程」，在编辑器中运行，再通过温度字段调整读数。
原程序从模拟 M-Bus I²C 模块读取温度并更新屏幕。esp32sim 从声明
`m5stack-cores3+dual-kmeter` 的运行时清单启用此预设，附件的生命周期绑定到当前来宾。

### Cardputer-Adv LoRa Cap 定位例程

在浏览器工作台选择 Cardputer-Adv，将启动环境设为「LoRa Cap 定位 · UIFlow2
v2.5.3」。启动后导入并运行 LoRa1262 或 LoRa868 的官方 GPS Python 例程。
「地点 A」和「地点 B」通过 ESP32-S3 UART2 提供校验和正确的 NMEA 数据，
来宾原程序在屏幕上显示各自的经纬度和 GPS 时间。运行记录包括 UART2 读取字节数。
此预设覆盖模拟定位，LoRa 收发验收见 [#244](https://github.com/m5agent/m5stack-esp-emulator/issues/244)。

### Cardputer-Adv Cap 收发例程

esp32sim 从包含对应 Cardputer-ADV CAP 板型的运行时清单启用配对。
在同一浏览器打开同源的两个工作台标签页，两边选择同一个 Cap 的发送端和接收端。
启动后点击各自的「载入官方例程」。先运行接收端，生成配对码并在两个标签页连接，
再运行发送端。LoRa1262 和 LoRa868 用设备键盘输入文字后按 Enter；CC1101
的发送例程会自行发送。收端画面显示实际从虚拟芯片 FIFO 读取的内容。

### CoreS3 绘图例程

在浏览器工作台选择 CoreS3，将启动环境设为「CoreS3 绘图 · UIFlow2 v2.5.5」。
启动后点击「载入绘图例程」，再运行代码。工作台在浏览器内组合官方固件，
并校验原版 Python 文件。分享链接按组合镜像摘要选择此预设。

### CoreS3 Speaker 例程

在 esp32sim 工作台启动 CoreS3 本地 MicroPython 编程环境，勾选播放模拟器音频后，
导入官方 Speaker Python 并运行。工作台使用
[例程素材清单](../platform/web/uiflow-workbench-resources.json) 绑定原始例程、
组合固件和官方源码版本。首次运行时浏览器直接向官方源获取 WAV，校验后通过
来宾串口写入 LittleFS。进度显示在编辑器中，完成后可点来宾画面的播放控件。
同一来宾再次运行时会核对已装配文件。站点导出只包含清单和导入代码。

同一 CoreS3 组合固件也支持官方 Display 绘图和 M5UI Image Python 例程。
工作台按原始例程摘要从同一官方源码版本获取对应 PNG 或 JPEG，
校验后装配到来宾的 `/flash/res/img/`。

### CoreS3 相机输入

在 esp32sim 工作台运行 CoreS3 后，可为 Camera Display、QR Code Scanner
或人脸检测例程选择本地 PNG 或 JPEG。工作台将图像缩放到 320 × 240，
并送入当前来宾的虚拟相机。二维码与人脸例程使用照片中实际可识读的图案。

### 逐板 fixture 与输入门禁

StopWatch、StamPLC、StackChan、PaperColor、PaperMono 和 Cardputer-ADV
这些板型的固定示例已有逐板及公开导出门禁记录。准入限于固定基底、boot、main、
生成配置和完整 Flash SHA，精确身份见 profile registry 与本次组合收据。
本地验收、原仓库正式站点和 fork 预览各自绑定独立 manifest，不能互相升级结果。

| 板型 | 源码入口 | 同 guest 验收路径 |
| --- | --- | --- |
| CoreS3 | `tests/browser-qemu/cores3_lvgl_pir/`；候选另用 `tests/browser-qemu/cores3_lvgl_wallclock/candidate_lvgl_loop.py` | LVGL、屏幕触摸正反例与 PIR；stock-reference 与 wallclock-candidate 分别取证 |
| Core2 | `tests/browser-qemu/board_display/main.py` + `core2_boot.py` | 保留固件 console，原 `M5.Touch`；不能继承 S3 UART boot |
| AtomS3R、StickS3 | `tests/browser-qemu/board_display/main.py` + `boot.py` | 各板原 `M5.BtnA`、完整 8×8 红到绿标记及按下/松开 |
| StopWatch | `tests/browser-qemu/board_display/stopwatch_main.py` | 原 `M5.Touch`、圆屏内 `(120,88,8,8)` 标记；分别核对 SDK 468×468 与 466×466 帧，颜色只比较圆形可见区域 |
| StamPLC | `tests/browser-qemu/board_display/main.py` | rotation 1、240×135 和原 `M5.BtnA` |
| StackChan | `tests/browser-qemu/board_display/main_stackchan.py` | rotation 1、320×240；前台原 `M5.Touch` 与独立 UART 舵机线程，不继承 Si12T 顶部电极结论 |
| PaperColor | `tests/browser-qemu/board_display/papercolor_main.py` | 400×600、Spectra 6 原 EPD QUALITY 驱动与前面板 `M5.BtnA` |
| PaperMono | `tests/browser-qemu/board_display/papermono_main.py` | 480×800、SSD1677 四灰原驱动；官方 `getTouchPointRaw(0)` hitbox workaround |
| Cardputer-ADV | `tests/browser-qemu/board_display/cardputer_adv_main.py` | 原 `hardware.KeyboardI2C`、I2C/TCA8418 FIFO 解码与 11 键按下/松开 |
| AtomS3/Lite、StickC 系列、经典 Atom | `tests/browser-qemu/board_display/` 下 registry 指定的 main/boot | 分别验证准确示例的显示或 RGB 控制器、原按键驱动；Matrix 仅同色灯阵，不外推逐灯空间顺序或 IMU |

StopWatch 的官方 panel offset 与 QEMU 可见窗口原点均为 6，圆形玻璃还有裁切。
验收保留逻辑/物理尺寸、完整标记和原驱动坐标；计数变化不能关闭触摸校准缺口，
也不能用假定二倍缩放补坐标。AtomS3R 已观察到的两行偏移同样保留为独立校准边界。

PaperMono 仅将官方 raw tuple `(x,y,size,id)` 用于 hitbox，继续输出原
`getX()/getY()`：正点 raw `(240,650,1,0)` 对应 logical `(90,400)`，
负点 `(240,400)` 必须保持零计数和原计数区像素。松开事件标注缓存上次按下点。
这是固定示例的 workaround，stock logical calibration 仍有 SDK 缺口；
独立 `offset_rotation` 候选只有 host C++ 证明，未授予固件或硬件 PASS。
精确源码/API pins 和固定示例 SHA 见
[逐板 fixture 说明](../tests/browser-qemu/board_display/README.md)。

Cardputer-ADV 通过原驱动轮询 IRQ handler 读取 FIFO；11 键为
`a/z/q/b/n/m/1/0/Enter/Space/Backspace`。每键要求串口 keycode 与计数、
计数区画面变化和独立按下/松开像素标记一致；松开不得再次增加计数。
该 UIFlow2 示例本身不证明 GPIO interrupt delivery、Fn 或同时 modifier 组合。
另一个固定 Arduino 原 BSP/image 已验证 GPIO11 IRQ reader、56 个物理键、
双 Shift/grave/Fn-Up 和四旋转/局部更新，见
[Cardputer 输入证据](evidence/2026-10-30-cardputer-stackchan-input/README.md)。
两条固件路径的身份和限制分别保留，不能相互替代。

两款 EPD 使用原 `startWrite()/endWrite()` 外层事务提交 QUALITY 刷新。
`browser_epd_quality_oracles.json` 将 guest SHA、官方驱动和编入 WASM 的
控制器源 SHA 绑定到 palette、16×16 marker 与 30×30 count bit 的逐像素规则。
PaperMono 的 Bayer 四灰和 PaperColor 的 QUALITY pair quantizer 都要按
`primary + exceptions` 的空间位置核对，不能用单色假设或直方图替代；
计数字符 ROI 变化另验，不宣称逐字形相等。`epd_oracle.py --check` 只是
源码推导检查，实际 controller frame、输入、刷新和退出仍由浏览器 guest 验收。
刷新用 guest 虚拟时间记录，不作为物理波形或墙钟性能。

## 部署记录与适用范围

2026-11-14 的[本地完整资格](evidence/2026-11-14-pages-local-qualification/README.md)绑定
源码 `70ef503fc2fb8b2c787fa9065e2952f525c40099`、manifest `54fc8d8f…`；
完整 72/72 及 2,993 项检查通过，另有原版 CoreMatrix guest 与两个 host 前置控制。
包 `8c25e92e…` 长 186,574,444 字节，对应含 manifest 的 2,179 文件导出。
Chrome 前后及 393 次采样一致，原始缺版本字段仍保留 `NOT_RECORDED`。
Prepared 工作流 `43511659965`、deployment `7776988548` 已成功，正式 HTTPS
2,179 个资产/304,564,570 字节逐项匹配，0 错误/重试。随后两例实际 HTTPS
CoreS3 原参考示例与 SDK 候选分别通过 49/49、34/34；触摸、PIR、原始帧与四次冷启/重开
生命周期的正常退出通过，20 次外层 Chrome 采样一致，两个子报告版本缺项保留。
历史 hosted 全门禁 FAIL/PARTIAL 没有被本地资格或线上两例 subset 覆盖，
完整 hosted 门禁 NOT RERUN。42 份既有 runtime 资产未重建，原生 C6 GPIO 变更没有进入 WASM。

2026-11-03 的 [prepared-preview 部署](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/41629045946)
已成功，release `pages-performance-20261103-10788607` 绑定 main
`10788607feefb9e532c2dd1fe4679adcd6aa0fc2`。正式 HTTPS 已回读到新 manifest
`c5991d73…`、runtime `897114f0…`、WASM `3c6b2490…` 与对应源码包；实际请求的
48 个关键路径全部与已审导出字节一致，不宣称其余资产均已逐项线上下载。
同一新导出的本地 19 板 20 例、552 检查及 124 个实际 Worker target 正常关闭通过。
线上 CoreS3/默认 StackChan 及原始跳舞两次观测通过；独立跳舞触摸阶段在 ready 前
发生 Core1 ROM 读取异常，输入未执行，线上整体仍为 PARTIAL，不用其它固件或旧结果补齐。
这是应急预构建发布，正式工作流 `41617152984` 的 CoreS3 e950 engine 回收失败仍
保留为独立缺口；完整身份、线上固件验证与边界见
[本轮交付证据](evidence/2026-11-03-performance-pages-release/README.md)。

正式站点地址为
[公开模拟器](https://m5agent.github.io/m5stack-esp-emulator/)。以下旧轮次保留各自身份，
不代表当前部署产物。2026-10-29 原仓库
[Pages 工作流](https://github.com/m5agent/m5stack-esp-emulator/actions/runs/40719197233)
绑定 main 提交 `8e47c6ba`，完成固定源码构建、真实 CoreS3 guest 验收和
GitHub Pages 部署；部署后从正式 HTTPS 地址独立复验 21 项检查全部通过。
站点 manifest 声明 `1922` 个资产，`service_url` 为空，
`firmware_bundled=false`。运行时、固件 SHA、公开报告 SHA 和边界见
[正式部署证据](evidence/2026-10-29-github-pages-production/README.md)。

2026-10-30 又通过 prepared-site 流程把当前网页更新到 manifest
`3c3cdb2f…`，线上 StackChan 跳舞 profile、Cardputer keymap、Worker
finalize wrapper 和完整 WASM 已逐一回读。该轮 regular all-admitted 运行
在 macOS hosted runner 的 Sticks3 CDP target graph 残留失败，因此这次是
可访问的应急部署，不是远端全板型正式 PASS。当前限制、精确哈希和本机真实
浏览器证据见
[StackChan/Cardputer 部署证据](evidence/2026-10-30-pages-stackchan-cardputer-production/README.md)。
后续 regular publication 仍必须消除该收尾差异并重新执行全设备门禁。

fork 的[体验站点](https://yuyun2000.github.io/m5stack-esp-emulator/)在
2026-10-30 更新到 manifest `a9631395…`，包含新 67-patch WASM 和默认
StackChan 后台 UART 示例。该包的 Cardputer/StackChan 在本地相同导出中验收，
部署后公网首页、生产 Web、完整 WASM 与对应源码包做了独立字节/SHA 核验。
准确身份、后续 main 静态资源等价证明和限制见
[输入修复及部署记录](evidence/2026-10-30-cardputer-stackchan-input/README.md)。
这次 fork 预览没有执行标准 all-admitted 发布门禁，也未作部署后公网 guest
复测；公网文件一致不能写成全设备或公网 guest 功能 PASS。原仓库正式发布
仍由管理员按前述工作流执行，并单独记录正式 HTTPS 验收。

### Core P4X

Core P4X selects `m5stack-corep4x` with the ECO5 P4 ROM and a 480 × 480 touch surface.
Run downloads the [archived Arduino touch example](https://github.com/m5agent/m5stack-firmware-archive/tree/31f7d1dbb9e19f08ca6c4ac286d1f6e131eb2468/devices/corep4x/arduino-docs/touch)
and checks its SHA-256. The example displays the coordinates and increments
its counter on a tap. The six Arduino archive examples use a partition table
at `0x8000`. The hash-pinned factory UserDemo upload uses `0x9000`.

The workbench releases held contacts when the window loses focus or the page
becomes hidden. The visibility change leaves the guest running. Stop, Restart
and device changes wait for release acknowledgements before terminating the
Worker, with a 250 ms timeout. On navigation, the `pagehide` handler dispatches
releases immediately. Acknowledgement is best-effort because the browser may
freeze the page before the Worker replies or the timeout fires.

For isolated validation, build with `bootstrap_browser_runtime.py`, then pass that runtime to `build_public_site.py`. Run the [Core P4X headless guest check](../platform/tests/test_public_esp32sim_corep4x_guest.mjs) with `M5_BROWSER_SITE`, `M5_COREP4X_CASE`, `M5_COREP4X_FIRMWARE` and `M5_BROWSER_EVIDENCE`. The firmware hashes are in the [archive case list](../tests/firmware/corep4x/cases.json).

The isolated export passed all three Core P4X browser checks, including the factory Function swipe with Chrome CPU throttling. The build, firmware, input and cleanup receipts are in the [Core P4X browser evidence](evidence/2026-12-04-corep4x/browser.json).
