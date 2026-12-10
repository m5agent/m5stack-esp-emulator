# CoreS3 原厂启动菜单与 USB REPL

**Virtual-device validation**。固件来自 [CoreS3 设备目录](../../../devices/esp32-s3/cores3/firmware.json)的 M5Burner UIFlow2 v2.5.5 原版合并镜像，SHA-256 为 `60441fe0dc16ab08865ad3cb4f83bd246a6efae61536103bd915109786bd3833`。Device Service 将 16,121,856 个原始字节原样写入镜像，再以 `0xff` 补到 16 MiB，SHA-256 为 `9867ac7fc10f1a419a932c8369c80dbae2aa88faa2d53f22e66dfb2c9620f091`。板型 `m5stack-cores3`，PSRAM 8 MiB，网络关闭。复现入口见[设备回归](../../../tests/firmware/cores3_stock_repl/README.md)。

## 改动前对照

平台 `762f863c2da9ab41ba0fedeb65a7613443630d23`，运行时源码 `7d29ed945cec3066def4c1d7b05c6375e34c40d4`，运行时二进制 `5bb9be98a923494385ab6bbfb7e6ce7889df20898ed7a94482c43259a91c32ba`。原版服务会话可出 320 × 240 `DEVELOP` 和 `APP. RUN` 画面，FT5x06 报告已随真实触摸被读取。`console` 和固定 USB Serial/JTAG 串流能看到 ROM 启动，菜单操作之后未出现 `>>>`。原版服务 USB REPL 判定为 **FAIL**。此前 WDT 工作用 UART0 和 USB Serial/JTAG 尝试 Raw REPL 也超时，见[历史记录](../2026-12-09-wdt-warm-reboot/README.md#uiflow2-twdt)。

同一镜像和运行时的定向 CLI 对照以 `--script` 在来宾 5.0 s 与 6.0 s 分别触摸 `(161,52)` 与 `(95,192)`，每次接触 120 ms。`--usb-host` 在 7.0 s 接入，枚举 `303a:811a`，配置 CDC-ACM 控制线，向 bulk OUT `0x02` 发送 `print("STOCK_MENU",21*2)`，bulk IN `0x82` 返回 `STOCK_MENU 42` 和 `>>>`。首条命令前未发送 Ctrl-C。该对照定位到服务缺少 USB OTG CDC 主机交互入口，FT5x06 触控、显示、固定 USB Serial/JTAG 控制器和原厂文件系统都可沿用。

## Device Service 复验

两次独立冷启动均为 **PASS**。使用运行时源码 `056cfcfa91bae0913aae136fa75857e1d2d86751`、构建二进制 `ed3e64aaa6dc9bc6650aff3dd750a69e3c8dc1673bbe310ac3a153e7e9d9e84f` 与 S3 ROM `c0ce0f338d1de1bdc6efbef1591779a2a42c1ab7d759d3c6ae8ae63a7dd34cfd`。两个 FT5x06 报告计数依序从 `1→3→5`，`APP. RUN` 帧的 SHA-256 为 `965b9084c41bc8165825587498e42df18375d4c6fff301aa8c3448842e0dd96f`。帧显示 `Ver: UIFLOW2 V2.5.5` 与 `RUN (ONCE)`。选择前未见提示符，第二次触摸后通过 USB OTG bulk IN 收到 `>>> `，执行 35 字节的命令后收到独立结果行并返回提示符。

```text
>>> print("CORE_S3_MENU_REPL", 21 * 2)
CORE_S3_MENU_REPL 42
>>>
```

切换时的 CDC banner 有缺字。该通道由每次 `transfer` 轮询，命令及结果完整。关闭虚拟 USB 后传输返回 409。同一会话先导出 10 成员 ZIP（含 CDC 串口、帧和 QOM），随后保留历史并释放 Flash 和 worker lease。停机后仍可读 CDC 串口，活动租约为 0。[两次复验的哈希与分步结果](summary.json)。

真机、浏览器 WASM 来宾及完整原厂应用为 **NOT RUN**。剩余 API-01 验收见 [Backlog](../../project-backlog.md#api-01-剩余交付)。

## 独立复审

读取多个 USB 包的请求若在后续 NAK 时取消，会丢掉已经应答的数据。原 PR 的
隔离重放复现了横幅缺字，4 KiB 响应只保留了最后 39 个载荷字节。改为逐包完成
读取后，4 KiB 载荷逐字节匹配，多行粘贴输出 `CDC_PASTE 42`。

CDC 仍由客户端发起 bulk IN 轮询。三次冷启动均读到完整 MicroPython 横幅，
但选择 `RUN (ONCE)` 后延迟一秒再读时，前置 traceback 的 `run_until_complete`
路径行仍有缺字。另一次冷启动在第二次触摸后立即开始轮询，收到完整路径行。
这些结果覆盖主动轮询期间的交互，还需单独验证轮询间隔内打印的字节留存。
