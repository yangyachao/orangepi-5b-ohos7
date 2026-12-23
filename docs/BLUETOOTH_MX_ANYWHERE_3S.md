## 2026-12-23 MX Anywhere 3S 蓝牙修复与验收

更新第 15 节的蓝牙待办。DSI 实机 .17 重新配对后用户确认鼠标可用。系统已创建 Bluetooth HID Mouse（046D:B037，验收时 event10），HOGP 收到输入并连续转给 UHID。此次只修改蓝牙，未重启、未重新打包整机。重启自动回连、鼠标休眠唤醒及其他型号尚未验收。

### 问题与修复

- 设置通过旧接口启动发现，在独立 connection 模块订阅 discoveryResult。原日志能看到 MX Anywhere 3S 广播，设置列表没有收到对应事件。调整为发现开始时由有订阅的模块启动 BLE 扫描，保留现场已有的分包广播解析及扫描重启修复。
- 首次配对成功但可连接服务为 0。GetDeviceUuids 仅查询经典蓝牙 SDP。设置侧在 UUID 结果为空时，对已识别的 BLE HID 广播补充 0x1812。为设置进程重开后已绑定且不再广播的 MX Anywhere 3S 增加精确型号回退。此次重新配对可连接服务为 1，随后建立输入设备。
- 如遇旧记录仅显示已配对却无指针，先确认鼠标通道正确、设备已唤醒，再检查 HID 服务与输入节点。必要时仅重新配对目标鼠标，勿清空其他设备记录。设备列表刷新时位置会变化，需按名称确认。本次测试误触附近电视的配对请求，已取消，日志确认配对失败。

### 供后续打包

- yyc-pc 源码位于 ~/ohos7/foundation/communication/bluetooth 和 bluetooth_service。工程 patches/03_drivers_hal/ 下的 foundation_communication_bluetooth.patch 和 foundation_communication_bluetooth_service.patch 配套使用，scripts/setup.sh 已登记。两份补丁已核对正反向可应用。
- 本次验证过的四库位于 yyc-pc 的 ~/opi-fix/bt_codex23/verified/，目录内 SHA256SUMS 对应 system/ 下的相对路径。制作镜像时核对 lib64/module/libbluetooth.z.so、lib64/module/libbluetoothmanager.z.so、lib64/module/bluetooth/libconnection.z.so 及 lib64/libbluetooth_server.z.so。前三个已固化，服务端沿用现场 lcd_r5 版本。旧三库备份在板端 /data/local/tmp/bt23x/*.orig。既有 HDMI 整包未包含此次修复。
- 下一次计划重启后检查鼠标能否直接移动、左右键和滚轮是否正常，核对 /proc/bus/input/devices 中的 Bluetooth HID Mouse。若失败，分段核对发现事件、绑定状态、0x1812、HID 连接和 UHID 输入。
