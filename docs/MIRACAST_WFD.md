# Orange Pi 5B · OpenHarmony 7.0 无线投屏（Miracast / Wi-Fi Display）适配与测试指南

本文记录 Orange Pi 5B（RK3588S + AP6275P，SceneBoard LCD2 平板）在 OpenHarmony 7.0 上完整打通 **Miracast / Wi-Fi Display Source（开发板投屏到电视、会议大屏或 Linux/GNOME 接收端）** 的架构、6 项根因修复、构建打包方法，以及 **不依赖电视的 Linux / Fedora GNOME 临时 Miracast 接收端（Sink）验证方案**。

---

## 1. 整体架构

```text
SceneBoard 控制中心（「无线投屏」磁贴）
  └─ UIExtension: com.ohos.ohcast / CastSearchUIAbility  (apps/ohcast)
  └─ ServiceExt : com.ohos.ohcast / CastSourceServiceAbility
        │  multimedia.sharingwfd (NAPI)
        ▼
  sharing_service (foundation/CastEngine/castengine_wifi_display)
   ├─ WfdSourceScene  ── Wi-Fi Direct P2P 发现/建组 (wifi_manager_service + libwpa.z.so)
   ├─ WfdSourceSession ─ RTSP Server :7236 (M1–M7 握手 + M16 10s 心跳)
   ├─ ScreenCaptureConsumer ─ RenderService 虚拟屏 MakeMirror → HCODEC 硬件 H.264 (1080p@60fps) + AAC
   └─ WfdRtpProducer ── RtpEncoderTs (MPEG-TS / RTP PT=33) → UdpClient (UDP 单播)
        │
        ▼
  AP6275P Wi-Fi 6 内核驱动 (bcmdhd.ko 101.10.591.68.32 + dhd_static_buf.ko + nvram_ap6275p.txt)
```

---

## 2. 已修复的 6 项核心问题

| # | 模块 / 文件 | 现象与根因 | 修复方式 |
|---|---|---|---|
| 1 | `device/board/orangepi` (`patches/06_sceneboard/device_board_bcmdhd_modules.patch`) + `scripts/lcd2/vendor-lcd2` | 预置 2023 年 OH4.0 `bcmdhd.ko`（`101.10.361.20`）与 OH7 内核 `5.10.160` ABI 不匹配，导致 `p2p-wlan0-*` 收到损坏/全零 EAPOL 帧（`len 9`），WPS 必定超时 | 在 `make-ohos.sh` 中随内核源码编译并 strip `bcmdhd.ko`（`101.10.591.68.32`）与 `dhd_static_buf.ko`（`CONFIG_BCMDHD_STATIC_BUF_IN_DHD=n`、`CONFIG_BCMDHD_REQUEST_FW=n`）；`vendor-lcd2` 同步安装小写 `nvram_ap6275p.txt` 并做 `debugfs` 逐字节回读校验 |
| 2 | `wfd_source_scene.{h,cpp}` (`patches/06_sceneboard/wfd_source.patch`) | `WifiP2pCallbackStub::RegisterCallBack()` 同进程内仅接受首次注册，第二次打开投屏会话后 `OnP2pConnectionChanged` 回调命中 `scene is nullptr`，DHCP 成功后未启动 RTSP `7236` | 将 `WfdP2pCallback` 改为进程级单例，通过 `SetScene()` / `LockScene()` 线程安全切换当前 `WfdSourceScene` |
| 3 | `event_descriptor_listener.h` + `udp_client.{h,cpp}` (`patches/06_sceneboard/wfd_source.patch`) | `g_defaultEvents` 默认包含 `FILE_DESCRIPTOR_OUTPUT_EVENT`，TCP/UDP socket 恒可写且 RTCP 端口 ICMP 错误未清 `SO_ERROR`，造成 `OnSessionWriteable` / `OnClientWriteable` / `OnClientException` 100% CPU 死循环 | 将 `g_defaultEvents` 改为 `FILE_DESCRIPTOR_INPUT_EVENT \| SHUTDOWN \| EXCEPTION`；`UdpClientEventListener::OnException()` 调用 `getsockopt(SO_ERROR)` 清除待处理错误，并降级回调日志至 `MEDIA_LOGD` |
| 4 | `wfd_source_session.cpp` (`patches/06_sceneboard/wfd_source.patch`) | `HandlePlayRequest()` 只向 `ScreenCaptureSession`（`MODULE_CONTEXT`）发了 `EVENT_WFD_NOTIFY_RTSP_PLAYED`，漏发给 `WfdSourceScene`（`MODULE_INTERACTION`），导致 UI 卡在「正在启动镜像…」且控制中心磁贴不亮 | 同步向 `MODULE_INTERACTION` 发送 `WfdSceneEventMsg`（`EVENT_WFD_NOTIFY_RTSP_PLAYED`，带 `sourceMac_`），触发 `ConnectionState::PLAYING` 与 `EVENT_CAST_CONNECTED` |
| 5 | `wfd_rtp_producer.cpp` (`patches/06_sceneboard/wfd_source.patch`) | `OnRtcpTimeOut()` 每 1024 帧递增一次计数，连续 3 次未收到 RTCP RR 即上报 `ERR_PROSUMER_TIMEOUT` 强行断流；而标准 Miracast 电视（如小米电视）走 RTSP M16 心跳、不回 RTCP RR，导致约 30–40 秒自动断连 | 保留 RTCP SR 发送，移除 RTCP 超时断流逻辑，统一由 RTSP M16 10 秒保活检测连接存活 |
| 6 | `apps/ohcast/` + `patches/06_sceneboard/{wifi_p2p,wfd_channels}.patch` | 原系统缺少 `com.ohos.ohcast`，以及 P2P 建组信道扫描、过期设备清理与状态栏副标题截断问题 | 补齐自研系统应用 `apps/ohcast`（`OHCast.hap`），优化 P2P 组网扫描与发现快照，缩短副标题避免省略号截断 |

---

## 3. 构建、签名与打包复现

1. **应用补丁**：`bash scripts/setup.sh <OHOS_ROOT> --display lcd2 --sceneboard` 会自动应用 `wifi_p2p.patch`、`wfd_source.patch`、`wfd_channels.patch` 与 `device_board_bcmdhd_modules.patch`。
2. **编译共享库与内核模块**：
   - 内核与 Wi-Fi 模块：`scripts/lcd2/ninja-lcd2 -j8 kernel`（自动产出 `bcmdhd.ko` 与 `dhd_static_buf.ko`）
   - 投屏框架与 Wi-Fi 组件：`scripts/lcd2/ninja-lcd2 -j8 castplus/sharing_framework/libsharing_service.z.so castplus/sharing_framework/libsharing_network.z.so castplus/sharing_framework/libsharingwfd_client.z.so castplus/sharing_framework/libsharingwfd.z.so thirdparty/wpa_supplicant/libwpa.z.so communication/wifi/libwifi_manager_service.z.so`
3. **重编并签名 `OHCast.hap`**（macOS DevEco Studio + 构建容器签名）：
   ```bash
   bash scripts/hap-build/ohcast-mac.sh
   # 在 OpenHarmony 构建环境中签名到 scripts/sceneboard/lcd2/OHCast.hap：
   python3 scripts/hap-build/sign-ohcast.py <OHOS_ROOT> \
     apps/ohcast/entry/build/default/outputs/default/entry-default-unsigned.hap \
     scripts/sceneboard/lcd2/OHCast.hap
   ```
   更新 `OHCast.hap` 后需同步更新 `scripts/sceneboard/suite.py` 中的 SHA-256，并运行 `python3 -m unittest discover -s scripts/sceneboard -p "test_*.py"` 与 `node scripts/tests/ohcast.cjs`。
4. **合成与校验**：`scripts/lcd2/pack-lcd2 <OUT_DIR>` 会调用 `vendor-lcd2`（打包并回读校验 `libwpa.z.so`、`bcmdhd.ko`、`dhd_static_buf.ko`、`nvram_ap6275p.txt` 和 79 份 ALSA 配置）与 `compose_lcd2.py`（打包并回读校验 50 项系统关键文件含 `libsharing_network.z.so` 和 `OHCast.hap`）。

---

## 4. Linux / Fedora GNOME 笔记本临时 Miracast 接收端（Sink）测试方法

> **为什么不用 `gnome-network-displays`？**  
> GNOME 官方的 `gnome-network-displays` 只实现了 **Miracast Source（电脑投给电视）**，不支持作为 **Miracast Sink（电脑接收平板画面）**。在无空闲电视或需要抓取 EAPOL / DHCP / RTSP / RTP 协议报文与解码画面帧时，可在支持 Wi-Fi Direct 的 Linux / Fedora GNOME 笔记本（如 Intel `iwlwifi`）上按以下方法启动一个**临时配置** 的临时 Miracast Sink。

### 4.1 前置依赖（Fedora）

```bash
sudo dnf install -y dnsmasq gstreamer1-plugins-base gstreamer1-plugins-good \
  gstreamer1-plugins-bad-free gstreamer1-plugin-openh264 python3-gobject tcpdump
```

确认无线网卡支持并发 `managed + P2P-GO`：

```bash
iw list | grep -A 8 "valid interface combinations"
```

### 4.2 关键注意事项（Fedora / NetworkManager 坑点）

1. **`NetworkManager` 会秒删外部创建的 `p2p-*` 接口**：当 `wpa_supplicant` 通过 D-Bus 建出 `p2p-wlp*-*` GO 接口时，NetworkManager 会认为它不受管并立刻调用 `RemoveInterface` 拆组。测试期间需用 `kill -STOP $(pidof NetworkManager)` 临时挂起 NM（宿主 Wi-Fi 和 SSH 存在中断风险），并用 `trap "kill -CONT $NMPID" EXIT` 确保退出时必恢复。
2. 使用独立且未占用的防火墙区域，仅绑定本次 P2P 接口并临时放行 UDP 67、1028，设置规则超时。
3. 退出时恢复原 WFDIEs、NetworkManager 和防火墙状态，停止临时 DHCP、解码进程并移除本次新建的组接口。暂停 NetworkManager 前应设置独立的超时恢复任务，SSH 可能中断。

### 4.3 临时 Miracast Sink 核心工作流

通过 `wpa_supplicant` 系统 D-Bus（`fi.w1.wpa_supplicant1`）完成完整 Miracast Sink 协议栈：

1. **广播 WFD Primary Sink IE**：向 `/fi/w1/wpa_supplicant1` 写入属性 `WFDIEs`（`00000600111c440032`，即 Primary Sink + Session Available + RTSP 端口 `7236` + 最大吞吐 `50 Mbps`）。
2. **配置 P2P 设备信息与 WPS**：设置 `WPS.ConfigMethods = "push_button virtual_push_button ..."`、`P2PDeviceConfig`（`DeviceName = "GNOME-Sink"`、`PrimaryDeviceType = 00070050f2040001`、`GOIntent = 15`、`ListenRegClass = 81`、`ListenChannel = 11`），调用 `P2PDevice.Find({})`。
3. **仅接受已核对的开发板**：监听 `GONegotiationRequest` 信号，核对请求方 P2P 地址，忽略其他设备，调用 `P2PDevice.Connect({"peer": peer_obj, "wps_method": "pbc", "go_intent": 15})`。
4. **启动 GO 网络与 DHCP**：监听 `GroupStarted` 信号拿到新建接口名 `<ifname>`，配置 `192.168.49.1/24`、放行防火墙，并启动独立 `dnsmasq`（`--interface=<ifname> --bind-interfaces --port=0 --dhcp-range=192.168.49.10,192.168.49.50,12h --dhcp-leasefile=/tmp/sink.leases`）。
5. **RTSP M1–M7 握手与 M16 保活**：从 `/tmp/sink.leases` 读到开发板 IP（如 `192.168.49.11`）后，TCP 连接 `<source_ip>:7236`：
   - 收到 `OPTIONS`（M1）→ 回 `200 OK` 并发送 M2 `OPTIONS * RTSP/1.0`；
   - 收到 `GET_PARAMETER`（M3）→ 返回 `wfd_video_formats`、`wfd_audio_codecs: LPCM / AAC`、`wfd_client_rtp_ports: RTP/AVP/UDP;unicast 1028 0 mode=play`；
   - 收到 `SET_PARAMETER`（M4/M5 `wfd_trigger_method: SETUP`）→ 拉起 GStreamer 播放器并发送 M6 `SETUP`；
   - 收到 M6 `200 OK`（含 `Session` 与 `Transport`）→ 发送 M7 `PLAY`；
   - 后续每 10 秒收到 M16 `GET_PARAMETER` 心跳 → 回复 `200 OK`。
6. **GStreamer Wayland 实时解码与抓帧验证**：
   ```bash
   sudo -u "$USER" env WAYLAND_DISPLAY=wayland-0 XDG_RUNTIME_DIR="/run/user/$(id -u)" \
     gst-launch-1.0 -v \
       udpsrc port=1028 caps="application/x-rtp,media=video,encoding-name=MP2T,clock-rate=90000,payload=33" \
       ! rtpmp2tdepay ! tsdemux ! h264parse ! openh264dec ! videoconvert ! tee name=t \
       t. ! queue ! autovideosink sync=false \
       t. ! queue leaky=downstream ! jpegenc \
          ! multifilesink location=/tmp/miracast_frame_%02d.jpg max-files=3 sync=false async=false
   ```
   > **提示**：`multifilesink` 必须带 `sync=false async=false`，否则实时 RTP 流时间戳与系统时钟不同步时容易被丢弃导致不落盘。

### 4.4 实机验证记录（2026-12-29）

- **GNOME 临时接收端**：全流程验证通过（控制中心发现列表无截断 → 点击建连 → UI 显示「已投屏 / 正在镜像画面」→ 控制中心磁贴蓝亮 → `openh264dec` 实时解码 `1920×1080@60fps` H.264 画面并导出清晰 1080p JPEG 帧 → 点击断开后可再次发现重连）。
- **小米电视 S100 Pro 实机**：验证成功出画面；修复 `g_defaultEvents` 空转与 `OnRtcpTimeOut` 误断连后，`sharing_service` CPU 占用降至 ~3%（零 `OnSessionWriteable` / `OnClientWriteable` / `rtcp time out` 告警），RTSP M16 10 秒心跳稳定往返（~200ms），`HCODEC` 持续推流稳定运行。
- **使用提示**：`RenderService` 在屏幕完全静止时不会主动向虚拟屏推送首帧，若刚建连时电视短暂黑屏，轻触或滑动一次开发板屏幕即可立刻出画面。

<a id="46-regression"></a>
### 4.5 .46 全量刷机回归（2026-12-29）

本次按上述流程在 yyc-pc 临时重建接收端。使用 GStreamer 无窗口解码和限量 JPEG 采样，未播放音频。60/1 为解码协商帧率，未测持续帧率。M7 响应发送成功后才通知播放状态，验收仍需检查解码帧。

- Fedora GNOME 临时接收端仅允许原板。第一轮解码 1920×1080 后接收端等待后续心跳超时，原因未定。第二轮重新发现并连接，面板显示正在镜像，完成 PLAY，收到连续 3 次 GET_PARAMETER，解码 1080p，手动断开后板端 P2P 接口消失。第三轮接收端不应答，建组中取消后回到可搜索状态。已清除测试帧并恢复网络、广播和防火墙。
- 待测为长时间稳定性、音频和本版电视兼容性。没有连接会议室电视，未发布固件。
