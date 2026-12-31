# Orange Pi 5B · HDMI SceneBoard 离线构建与验证

## HDMI PC 物理键盘输入叠字与双倍退格修复（`KikaInput` v1.1.14）

2026-12-31，原 Orange Pi 5B `.48` HDMI 电脑模式，3840×2560、50 Hz。仅接入 `--hdmi` 链路（`hdmi_pc_apps.py`），LCD2 保持 `1.1.13` 原样不受影响。

- **根因**：上游 `KikaInput` 的 `entry/src/main/ets/model/KeyboardController.ets` 在 `inputHardKeyCode()` 中对物理按键调用 `insertText(keyValue)` 或 `processFunctionKeys()`（`deleteForward(1)` / `moveCursor()`）后返回 **`false`（未消费按键）**；OpenHarmony 7.0 的 ArkUI 与 ArkWeb 会将未消费的物理按键再处理一次，导致外接物理键盘每按一次字母/数字/空格即输出叠字（`a` → `aa`）、每按一次退格删除两个字符。
- **修复与验证**：
  - 新增 `scripts/sceneboard/ime/hardkey.patch`（通过 `scripts/sceneboard/ime/prepare.sh <副本路径> --hardkey` 应用，版本递增至 `1001014` / `1.1.14`）：英文模式（`!chinese`）不再重复调用 `insertText` / `processFunctionKeys`，直接返回 `false` 交由系统与应用原生处理（完整保留 `CapsLock`、`Shift+符号`、`Ctrl+C/V/A`、`Shift+方向键`）；中文拼音模式拦截 `a-z` / 退格 / 空格 / `1-9` 选词 / 回车 / `Esc` 并返回 `true`，在 `inputStart`/`inputStop` 清理修饰键状态。
  - 通过 `hdmi_pc_apps.py` 保持与原包一致的证书链与 Profile 签名（SHA-256 `606320f9f58ecb0f53f826ccc9b57a954567da71c9862332a9b03d562d1a6bbd`，已写入 `scripts/sceneboard/hdmi_pc_apps.sha256`）。
  - 实机验证：在 IWS（ArkUI `TextInput`）键入 `a b c 1 2 Shift+a Shift+2` 精确输出 `abc12A@`，单次退格精确删 1 字符为 `abc12A`；在 PC 浏览器地址栏键入 `ohos7` 精确输出 `ohos7`，全程零叠字、零新增崩溃。

## HDMI 4K 浏览器（毛玻璃 / WebGL Three.js）与高负载合成大块闪烁根治（Mali-G610 EGL 同步）

2026-12-31，原 Orange Pi 5B `.48` HDMI 电脑模式，3840×2560、50 Hz。备份后原子更新 `/system/lib64/platformsdk/libEGL.so` 并重启，重启后根分区保持只读，保留用户数据，不影响 LCD2。

- **根因**：
  1. 反汇编 Rockchip 闭源驱动 `libmali-g610-ohos.so`（`rk_so_ver: v2`）确认其 OpenHarmony winsys 对所有 EGL 窗口面强制启用 `egl_color_buffer_set_early_display(buf, 1)`，在 `eglSwapBuffers*` 时不等 GPU 完成当前帧即向 `NativeWindowFlushBuffer` 提交缓冲区。
  2. 在 4K 分辨率下，当浏览器渲染大量 `backdrop-filter: blur(20px)` 离屏模糊（多 FBO 切换）或大尺寸 WebGL Three.js 3D 场景（单帧 GPU 耗时 20–61 ms，超过 50Hz / 20ms VSync）时，无论是浏览器的 `RosenWeb` 还是 `render_service` 的 `ScreenNode`（`3840×2560`），均存在 GPU 尚未完成所有 `32×32` 硬件瓦片回写即被消费/扫描的竞态，表现为页面整块卡片、侧边栏或 3D 画布瞬时消失露出底层背景并紧接着下一帧恢复（实机 50Hz DRM 硬件扫描最高抓到单帧 69%–75% 画面闪失）。
- **修复与验证**：
  - 新增 `patches/06_sceneboard/egl_swap_finish.patch`（接入 `scripts/setup.sh`）：在 `foundation/graphic/graphic_2d/frameworks/opengl_wrapper/src/EGL/egl_wrapper_display.cpp` 的 `SwapBuffers`、`SwapBuffersWithDamageKHR` 与 `SwapBuffersWithDamageEXT` 调用底层驱动前通过线程安全懒解析的 `glFinish()` 完成当前上下文同步；`scripts/sceneboard/compose_lcd2.py` 与 `readback.py` 仅在 `--hdmi` 链路注入并逐字节回读 `/system/lib64/platformsdk/libEGL.so`，新增单测 `scripts/sceneboard/test_egl_swap_finish.py`。
  - 实机验证：正式版 `libEGL.so`（SHA-256 `6eea3ad2d26b774beb881b1fae9ea41e93d7e89225557534baee53c716b1ae6e`）重启生效且 `/` 恢复只读后，在默认系统参数下对 `three-demo`（静止渲染 + 连续拖拽旋转 3D 地形）与 IWS 泵房全域总览页（20 个 `blur(20px)` 毛玻璃 + SVG 液态玻璃折射 + 高频悬停）跑满 50Hz DRM 硬件扫描回归均实现 **`aba_flickers = 0`**，桌面与 3D 交互流畅，零新增崩溃。

## HDMI PC 控制中心与任务栏鼠标移动外围阴影闪烁修复

2026-12-31，原 Orange Pi 5B `.48` HDMI 电脑模式，3840×2560、50 Hz。备份后原子更新 `/system/app/SceneBoard/SceneBoard.hap` 并重启，重启后根分区保持只读，保留用户数据，不影响 LCD2。

- **根因**：
  1. `RenderService` 的 `RSRenderNode::CollectAndUpdateLocalShadowRect()` 仅在 `dirtySlots_` 包含 `SHADOW` 的当帧将外扩阴影区域并入 `selfDrawRect_`，后续任意属性刷新都会把 `selfDrawRect_` 重置为窗口内框；同时 `RSSurfaceRenderNodeDrawable::CalculateVisibleDirtyRegion` 仅与 `Bounds` 生成的 `visibleRegion` 求交。实机 `RSTree` 确认 `status_bar_control_center33`（`ShadowRadius=35.1`、`dY=10`）与 `SCBSmartDock6`（`ShadowRadius=12.0`、`dY=-2`）的 `oldDirty` 均缺失外扩阴影区，导致鼠标移动或计时器触发局部脏区重绘时，外围阴影在多缓冲间反复显隐（实测录屏控制中心外围阴影闪烁 119 帧、任务栏顶部阴影闪烁 10 帧，且关闭控制中心后桌面残留灰框）。
  2. 此前仅清理了 `SCBStatusBarWrapper.ets` 的初始阴影配置，而 `StatusBarPanelManager` 与 `SCBSmartDock` 仍通过统一底层组件 `SCBSystemScene.ets` 的 `onShadowChange` 与 `.shadow(...)` 动态施加外扩 `SURFACE_NODE` 阴影。
- **修复与验证**：
  - `patches/06_sceneboard/hdmi_pc.patch` 在 `staticcommon/basecommon/windowscene/src/main/ets/common/ets/SCBSystemScene.ets` 移除系统窗口节点外扩 `.shadow(...)` 并在 `onShadowChange` 清零，保留控制中心（`SCBControlPanel.ets`）、状态栏二级面板（`SCBSceneLayout.ets`）与任务栏（`DockBackgroundView.ets`）自身的清晰 `1px`/`1vp` 边框；新增单测 `scripts/sceneboard/test_system_scene_shadow.py`（全量 34 项单测与 HDMI 离线合成/69 HAP 回读均通过）。
  - 实机验证：`RSTree` 确认 `status_bar_control_center33` 与 `SCBSmartDock6` 均为 `shadow=(None, R=None)` 且 `oldDirty == bounds`；实机在最大化白色「设置」窗口上方打开控制中心并悬停多个按钮与面板边缘，控制中心左侧/顶部外围及任务栏顶部像素差均为 **`0`（`max_diff=0`）**，关闭控制中心前后桌面像素差 **`0`**（无残留阴影框），零新增崩溃。
  - 本次 `SceneBoard.hap` SHA-256 为 `e2899f72fd499607e8a74c37bb9dd5675e066dde81d75a903a56999f5c62950b`。

## HDMI 4K 原生无损开机 Logo 与动画清晰度升级

2026-12-31，原 Orange Pi 5B `.48` HDMI 电脑模式，3840×2560、50 Hz。备份后原子更新 `/system/etc/graphic/bootpic.zip` 与 `/vendor/bin/early_boot_ring` 并重启，重启后 `/` 与 `/vendor` 均保持只读，保留用户数据，LCD2 竖屏路径完全不受影响。

- **根因**：
  1. 早期启动阶段（`0s ~ 7.8s`）的 `/vendor/bin/early_boot_ring` 在 `3840×2560` 的 `/dev/graphics/fb0` 上沿用了 `800×800` 空间中的 `693×112` 位图并通过整数最近邻放大 `3.2×` 绘制，且 Logo 占比（`2218 px`）与后续 `bootanimation` 不一致。
  2. `bootanimation` 阶段（`7.8s ~ 24s`）使用的旧版 `bootpic_hdmi.zip` 仅为 `1440×1440` 有损 4:2:0 JPEG（且 Logo 仍由低清位图放大生成），而 `BootPicturePlayer::OnDraw` 默认使用 `SamplingOptions()`（`FilterMode::NEAREST`）将其最近邻拉伸 `1.78×` 至 `2560×2560`，导致边缘锯齿、色度模糊与压缩振铃。
- **修复与验证**：
  - 使用 4962×3509 原图下采样凯泉徽标 + 同心圆解析矢量 OpenHarmony 徽标 + `HarmonyOS_Sans.ttf` 4× 超采样字标 + 4× 超采样圆角同心加载环，生成真正 `2560×2560` 1:1 像素对齐的 24 位无损 WebP（VP8L）`prebuilt/graphic/bootpic_hdmi.zip`（315 帧 / 9 圈、`ZIP_STORED`、`11.31 MiB`，零缩放、零 JPEG 振铃与色度模糊）。
  - 新增 `scripts/early_boot_ring/early_boot_logo_4k.h`（同源 `1549×256` 无损 4K RLE）并更新 `scripts/early_boot_ring/early_boot_ring.c` 与 `scripts/setup.sh`：横屏 HDMI 模式在 `2560` 高度下 1:1 像素直写（其他横屏分辨率双线性插值），并将加载环中心/半径/圆角头精确对齐 `bootpic_hdmi.zip`（`(1280, 1738)`、`R=64`、`HW=5.25`），`portrait` 分支（LCD2）逐字节保持不变；通过 GN 重新编译 `/vendor/bin/early_boot_ring` 并同步至 `prebuilt/graphic/early_boot_ring`。
  - 实机验证：从 DRM 主平面（`plane 57 -> fb 239`，`3840×2560`）直接抓取 `bootanimation` 阶段硬件扫描输出像素，Logo 与同心圆环 1:1 清晰锐利、无锯齿无压缩伪影，`early_boot_ring → bootanimation` 交接延迟 `0.17 ms`、`bootanimation` 退出码 `0`，零新增崩溃；新增单测 `scripts/sceneboard/test_hdmi_boot_assets.py`（全量 30 项单测与 HDMI 离线合成/回读均通过）。
  - 本次产物 SHA-256：`bootpic_hdmi.zip` 为 `1dfc3919a1c28973756b78b1d0f2f4f21985e73a68562e2746a8eda5211a7cc8`，`early_boot_ring` 为 `e915a43f7422a0df3c333987d9e759724e52191f03bae5c9a939a3f23e744139`。

## HDMI PC 模式任务栏自动隐藏与切回解锁补显修复

2026-12-31，原 Orange Pi 5B `.48` HDMI 电脑模式，3840×2560、50 Hz。备份后原子更新 `/system/app/SceneBoard/SceneBoard.hap` 并重启，重启后根分区保持只读，保留用户数据，不影响 LCD2。

- **根因**：
  1. `feature/smartdock/pcsmartdock/src/main/ets/default/manager/PcDockVisibilityMgr.ets` 中注释明确要求将未开源的自动隐藏开关写死为 `false`，但两处代码误写为 `this.isAutoHide = true`，导致进入 PC 模式后 `AppStorage('isDockAutoHide')` 恒为 `true`。这导致分屏与平板切回 PC 时的全屏应用（`windowMode = FULLSCREEN`）被强制判定为 `layoutFullScreen = true`，触发 `dockVisibleCallback(false)` 隐藏 `SCBSmartDock`、拉起 `SCBSmartDockMask` 热区，并使最大化/分屏避让区忽略任务栏高度（窗口拉满至 `2560` 盖住任务栏）。
  2. `product/pcbase/src/main/ets/SceneBoard/systemscene/SCBSmartDock.ets` 的 `onLock()` 在 `isLock` 翻转为 `false` 时未检查并补显任务栏，若 `showDockViewWithAnimation()` 在锁屏态提前到达并被跳过，解锁后可能停留在隐藏态。
- **修复与验证**：
  - `patches/06_sceneboard/hdmi_pc.patch` 将 `PcDockVisibilityMgr.ets` 两处 `this.isAutoHide` 修正为 `false`，并在 `SCBSmartDock.ets` 的 `onLock()` 解锁分支补齐 `this.dockVisibleState && !viewMgrPolicy.isViewShowing(ViewType.SMART_DOCK)` 时的自动补显兜底；新增单测 `scripts/sceneboard/test_dock_visibility.py`（全量 28 项单测与 HDMI 离线合成/69 HAP 回读校验均通过）。
  - 实机验证：
    - **PC 分屏（`Win+Left`）**：修复前 `SCBSmartDock6 ZOrd=-1` 隐藏、`SCBSmartDockMask5 ZOrd=901`、`browser0` 高度 `2560`；修复后 `SCBSmartDock6` 保持常显（`ZOrd=902`，`[0,2428,3840,132]`）、`SCBSmartDockMask5 ZOrd=-1`、`browser0` 高度精准避让至 `[0,0,1908,2428]`。
    - **`PC → 平板（设置全屏）→ PC` 往返**：解锁时触发 `SCBSmartDock: onLock recover hidden dock`，全程零 `dockVisibleCallback: false` / `hide dock` / `SCBSmartDockMask fullscreen-0-true-true`，`SCBSmartDock6` 立即常显且零新增崩溃。
  - 本次 `SceneBoard.hap` SHA-256 为 `ec96b25685f1971adaea76c1992f99eff0b527380070fac1592e06290d99b5e7`。

## HDMI PC 模式任务栏录屏状态胶囊与 `screencapture_config.para` 修正

2026-12-31，原 Orange Pi 5B `.48` HDMI 电脑模式，3840×2560、50 Hz。备份后原子更新 `/system/app/SceneBoard/SceneBoard.hap` 与 `/system/etc/param/screencapture_config.para` 并重启，重启后根分区保持只读，保留用户数据，不影响 LCD2。

- **双层根因**：
  1. 预装录屏应用 `com.ohos.screenrecorder` 按 `deviceInfo.deviceType = tablet` 走平板 SystemLiveView 胶囊路径，未向 PC 任务栏托盘注册 `2in1` 远端插件；而电脑模式不挂载平板顶部状态栏，导致开始录屏后屏幕和任务栏均无录屏状态与停止入口。
  2. `/system/etc/param/screencapture_config.para` 仍将 `const.multimedia.screencapture.screenrecorderbundlename` / `screenrecorderabilityname` 写为旧版 `com.ohos.screenshot` / `com.ohos.screenshot.DialogAbility`，导致 `player_framework` 的 `ScreenCaptureServer::SetSystemScreenRecorderStatus` 不识别 `com.ohos.screenrecorder`，`media.getScreenCaptureMonitor()` 的 `systemScreenRecorder` 回调与 `isSystemScreenRecorderWorking` 始终不触发（同时导致控制中心「屏幕录制」开关无法同步高亮）。
- **修复**：
  - `patches/06_sceneboard/hdmi_pc.patch` 在 PC 任务栏右侧 `DockStatusBarComponent.ets` 订阅 `media.getScreenCaptureMonitor()`，录屏进行中在右下角托盘箭头左侧显示华为 PC 风格红色录屏胶囊（`28 vp`、`#E84026`、停止方块 + 实时 `MM:SS` 计时，悬停加深 `#D6361E`），点击即调用 `com.ohos.screenrecorder.ServiceExtAbility` 停止并保存录屏，空闲态不占宽度。
  - `scripts/sceneboard/compose_lcd2.py` 与 `readback.py` 仅在 `--hdmi` 链路将 `screencapture_config.para` 改为 `com.ohos.screenrecorder` / `com.ohos.screenrecorder.DialogAbility`，新增单测 `scripts/sceneboard/test_screen_recorder.py`（全量 27 项 Python 单测及 HDMI 离线合成/69 HAP 回读校验均通过）。
- **实机验证**：
  - 空闲态任务栏无录屏胶囊；点击控制中心「屏幕录制」开始录屏后，控制中心开关与 PC 任务栏同时收到 `systemScreenRecorder` `STARTED(0)` 事件，任务栏右下角出现红色录屏胶囊 `[3124,2466][3272,2522]` 并实时跳秒（`00:03` → `00:07`）；点击胶囊触发 `stop screenrecorder from PC dock capsule success` 与 `STOPPED(1)` 事件，录屏保存至媒体库且胶囊立即消失，零新增崩溃。
  - 本次 `SceneBoard.hap` SHA-256 为 `df9f20c246e59ea908291029e6280aecbe31bd33cf76ab73dcecc0d985f0a358`，`screencapture_config.para` SHA-256 为 `424c4cfdc784a7427962bdea4064b51e544dc74bc7ea9803f24939a78580eb9d`。

## HDMI 带音轨视频播放音频路由修复（`audio_policy_config.xml`）

2026-12-31，原 Orange Pi 5B `.48` HDMI 电脑模式，3840×2560、50 Hz。备份后原子更新 `/chip_prod/etc/audio/audio_policy_config.xml` 并重启，重启后 `/chip_prod` 保持只读，保留用户数据，不影响 LCD2。

- 此前媒体播放器播放无声测试片正常，但播放带 AAC 音轨的真实视频时弹窗「格式不支持或文件损坏」：`AudioPolicyService` 在 HDMI 接入后将最高优先级输出设备切为 `HDMI`（`DEVICE_TYPE_HDMI = 27`），而 `audio_policy_config.xml` 的 `primary_output` 未声明 `Hdmi_Out`（`DEVICE_TYPE_HDMI` / `PIN_OUT_HDMI`），导致 `AudioCoreService::StartClient` 报 `Cannot find session`（`-62980126` / `AUD_OUTPUT_ERR`）。
- 现已在 `overlays/vendor/orangepi/orangepi_5b/hals/audio/config/audio_policy_config.xml` 的 `primary` 适配器补齐 `Hdmi_Out` 并加入 `primary_output` 的 `supportDevices`，`scripts/hdmi/verify.sh` 增加 `chip_prod.img` 中 `audio_policy_config.xml` 的离线逐字节回读校验，新增 `scripts/sceneboard/test_audio_policy.py`。
- 实机复测 `com.ohos.players` 播放带 AAC 音轨的 4K 录屏视频 `VID_1798677869_008.mp4`：`hidumper -s 3009 -a "-apc"` 确认解析出 `Hdmi_Out (type=27, pin=8)`，`hidumper -s 3001 -a "-p"` 确认音频流 `Status: RUNNING`（`s16le 1ch 48000Hz`），播放进度从 `00:00` 持续推进至 `00:03+`（日志 `initProgress` 连续推进至 59%+），零 `AUD_OUTPUT_ERR` / `EGL_BAD_ALLOC` / 新增崩溃。更新后 `audio_policy_config.xml` SHA-256 为 `88a38f57c4b23d211eafccd0fff43597db7974ff6f36204de70d33a412ae08c9`。

## HDMI PC ↔ 平板模式切换过渡动画

2026-12-31，原 Orange Pi 5B 的 .48 HDMI 电脑模式，3840×2560、50 Hz。备份后新增 `/system/bin/hdmi_mode_transition` 与 `/system/etc/init/hdmi_mode_transition.cfg`，重启后根分区保持只读，保留用户数据，未影响冷启动与 LCD2 镜像。

- 切换电脑/平板模式时 `SceneBoard` 会退出并冷启动，原路径在旧进程退出到新壁纸首帧渲染之间存在数秒黑屏。现由 `init` 条件服务在 `bootevent.boot.completed=true && persist.sceneboard.restart=1` 时于 1 ms 内拉起独立 RS 覆盖层进程（`uid: graphics`、`secon: u:r:bootanimation:s0`、`once: 1`），渲染鸿蒙风格蓝紫径向光晕与平板 ↔ 宽屏显示器双向变形动效，冷启动不触发。
- 过渡层最大不透明度保持 `0.996f` 以避免 RenderService 不透明遮挡剔除，监听 `RSRenderInterface::RegisterOcclusionChangeCallback` 识别新 `SceneBoard` 多窗口首次可见，再通过 `TakeSurfaceCapture` 低分辨率采样验证全屏新桌面像素已实际绘制（非全黑）后平滑淡出并 `DetachToDisplay`，附带 `10.5s` 兜底淡出与 `alarm(13)` 硬超时保护，避免异常时覆盖层残留。
- 50 Hz 无缓存 DRM 主平面（plane 57）逐帧实测：PC → 平板共采样 370 帧（最低亮度 87.7，6.08s 像素就绪淡出）、平板 → PC 共采样 456 帧（最低亮度 70.9，8.49s 像素就绪淡出），双向均为 **0 帧黑屏**；冷启动零误触发，正式 GN/CFI 产物双轮切换均以退出码 `0` 正常结束且无新增崩溃。
- `scripts/setup.sh` 应用 `patches/06_sceneboard/hdmi_mode_transition.patch` 后，重编 `graphic/graphic_2d/hdmi_mode_transition`（`install_enable = false`，不进入 LCD2 镜像），`compose_lcd2.py --hdmi` 与 `readback.py --hdmi` 已接入二进制及 `scripts/sceneboard/hdmi_mode_transition.cfg`，25 项 Python 单测及 HDMI/LCD2 双离线合成回读均通过。本次正式产物 SHA-256 为 `d7462c86719dbe1dd9a0f2361a1280aa79e7ef2e47a11afd695a703a8cb40c7b`。

## HDMI PC 窗口缩放指针

2026-12-31，原 Orange Pi 5B 的 .48 HDMI 电脑模式，3840×2560、50 Hz。备份后只更新 libmmi-server.z.so，保留用户数据。系统分区重启后为只读。

- 输入服务按显示组保存窗口缩放区域，两个命中检查却仍读取旧表。修正查表后，设备枚举状态仍会导致跳过初始化。现按 SceneBoard 窗口数据更新热区，检查八个方向的配置长度，应用回写指针时也沿用相同命中逻辑。
- 文件管理、浏览器、设置在 (500,300,2400,1600) 各测四角、四边和标题栏，共 27 个检查点。通过 HDC 注入移动并读取输入服务的 currentMouseStyle，左上角起顺时针依次为 12、6、11、5、12、6、11、5，标题栏为 0。文件管理右下角拖动中保持 12，窗口放大至 2650×1800 后缩回。最大化后八项热区为零，右边指针为 0。未做实体鼠标目测。
- scripts/setup.sh 应用 mmi_resize.patch 后，重编 multimodalinput/input/libmmi-server.z.so。HDMI 合成和回读脚本已接入该库，22 项单测通过，未重新生成完整镜像。实机库 SHA-256 为 26870ac879a55e689f67bb0e955d11927902285d0c6afa58e7664792c733bb61。
- 复测前将可缩放窗口置于前台且无遮挡。下列命令会移动指针，不点击或改变尺寸。

```bash
python3 scripts/tests/hdmi_cursor.py "$TARGET" filemanager0 500 300 2400 1600
```

## HDMI PC 窗口黑角与还原后拖动偏移修复

2026-12-31，原 Orange Pi 5B，.48 HDMI 电脑模式，3840×2560、50 Hz。备份后仅替换 SceneBoard 主 HAP 和 ArkUI 兼容库，两轮重启均保留用户数据，未重新刷写整包。第二轮启动后核对系统分区只读、文件摘要和 PC 模式。

- 首轮只检查最大化标记仍出现外圆角 0、内圆角 32。最终由 SceneBoard 负责 PC 窗口圆角，ArkUI 的标题栏容器与传给 RenderService 的内部区域均取消二次圆角。正常浮窗外半径 32、内半径 0，最大化两者均为 0。此处数字为实测像素。
- HDMI PC 工作区最大化与同 DPI 普通浮窗还原直接更新矩形，取消这条路径的过渡动画。恢复时重置缩放、平移和重力，避免后续鼠标拖动叠加旧动画位移。快捷键还原时在原有状态同步回调中复核圆角，保留分屏和跨 DPI 的还原路径。未回归跨显示器切换和 LCD2。
- 在凯泉智慧云平台和无动画对照页分别采样 125、204 帧。每一页四个角的各自采样值均保持不变。对照页同一段 4 秒鼠标移动时左上角由 94 次变化降至 0。抽样读取 HDMI 主平面的绿色通道，修复前每 4 像素、修复后每 12 像素抽样，均包含左上顶点。未见整页闪白。图表提示框随鼠标进出仍有显隐，未修改站点。任务栏预览快速切换与控制中心闪烁需独立验收。
- 构建时通过 scripts/setup.sh 应用 pc_corners.patch 并重编 arkui/ace_engine/libace_compatible.z.so，配合 hdmi_pc.patch 按下文 HDMI 模式重编、签名 SceneBoard，更新 hdmi_hap.sha256。此次 SceneBoard.hap SHA-256 为 8edfa69873dfd7957b47e1abadeb93169ea06990af5a012c4a184cdc9eaf4836，libace_compatible.z.so 为 3ed2cc1935370d161845ed3493bd0f08ca41325ebded908312687c0e0ee4078f。两个产物均已放入编译机打包输入目录。
- 浏览器用 Win+↑，设置、文件管理用标题栏按钮。每个应用检查初始矩形 (500,300,2400,1600)、最大化 (0,0,3840,2428)、还原、放大至 2650×1800、缩回、移至 (700,420)、移回。21 个检查点的 WMS 和 RS 矩形、内外半径均通过，另测浏览器标题栏也通过。22 项 Python 单测通过。重启后未发现新增崩溃，测试结束已恢复休眠。编译机保留原始两项备份及实测日志。
- 在窗口无遮挡、动画结束时运行只读检查。示例适用于上述分辨率与初始位置，可调整目标、窗口名和预期矩形。

```bash
python3 scripts/tests/hdmi_window.py "$TARGET" browser0 500 300 2400 1600
python3 scripts/tests/hdmi_window.py "$TARGET" browser0 0 0 3840 2428 --maximized
```

## HDMI PC 窗口统一尺寸回归与移除 HiSmartPerf

2026-12-30，原板 .48 HDMI，3840×2560 50 Hz，保留用户数据。之前时钟、短信、播放器等偶发最大化后不能还原。原生窗口客户端发送最大化事件后又写入全屏模式 1，和 SceneBoard 工作区浮窗模式 102 冲突。仅修改 MaximizeEvent 后时钟仍失败。第二版 pc_maximize.patch 将电脑模式主窗口无参数 Maximize 也转入 MaximizeFloating，显式沉浸式请求使用原重载。通过 scripts/setup.sh 的 SceneBoard 路径应用后，重新编译 window/window_manager/libwm.z.so 再合成 HDMI 镜像。

HDMI 合成时移除 HiSmartPerf，并从编译目录取新版 `libwm.z.so`。回读核对 69 个 HAP 和窗口库内容。LCD2 保留原有 70 个 HAP。以下历史包数量沿用发布时记录。

## .48 HDMI 预发布包

[下载完整镜像与 SHA256SUMS](https://github.com/yangyachao/orangepi-5b-ohos7/releases/tag/v7.0.0.38-opi5b-hdmi-scb-20261229.48)。本包仅适用于 HDMI0，刷写会清空 userdata。开发测试签名，SELinux 为 Permissive。解压前核对压缩包摘要，解压后在目标目录执行 `sha256sum -c UPDATE.SHA256`。

- 修复版 `update.img` 共 4,039,391,818 字节，SHA-256 为 `a1c5e8b72cf847b5c04aa32a66d6b005af768b61c77f67307feb71ba1a2eaf07`。
- 完整包已解包对比、校验文件系统及 70 个 HAP。窗口管理库与上板修复版一致。实机测试采用初版全量刷写后更新单库的方式，未再次全量刷写预发布包。
- 重新构建时先通过 SceneBoard 模式的 setup.sh 应用 window_focus.patch，重新编译 `window/window_manager/libscene_session_manager.z.so`，再合成镜像。

## HDMI 原生华为电脑模式（实验分支）

已发布的 .48 预发布包不包含这项改动。此分支改为使用 `window_scene_board` 源码自带的原生 **`product/pad` 双模式（`@ohos/pcbase` + `@ohos/pcsmartdock` + `SCBAppCenterView` + `ControlCenterComponentPcMode`）** 配合 OpenHarmony 7.0 C++ 窗口管理器的原生 `WindowUIType::PC_WINDOW` 管线，完整呈现华为电脑版交互体验，并支持在控制中心一键切换「电脑模式 ↔ 平板模式」（亦支持 `Ctrl+Win+Left` 快捷键）：

- **默认原生电脑模式 + 4K Retina 高分适配**：通过 `ohos.para` 注入 `const.window.support_window_pcmode_switch=true`、`persist.sceneboard.ispcmode=true`，通过 `ohos.para.dac` 授予 `persist.sceneboard.` 写权限（`root:root:0777`）以支持无崩溃模式切换重启（`persist.sceneboard.restart=1`），并在 `display_manager_config.xml` 中设置 `<dpi>320</dpi>`（在 3840×2560 显示器上以 `Density=2` / `1920×1280 vp` 渲染，字号、图标与任务栏比例清晰锐利）。
- **原生 PC 桌面与任务栏**：左对齐列排桌面图标、底部通栏磨砂 PC SmartDock（应用中心 Launchpad、多任务视图、常驻与运行中应用圆点指示、右下角 PC 系统托盘含音量/Wi-Fi/电量/时间/通知与 PC 控制中心）。
- **原生 PC 窗口标题栏、圆角裁切、最大化/还原与实时重排缩放**：保留标准 `window_manager_config.xml`（不启用 `<freeMultiWindow>`，避免覆盖 `PC_WINDOW` 标题栏），并为 HDMI 浮窗启用 `<cornerRadius><float>defaultCornerRadiusL</float></cornerRadius>`（`16 vp` 硬件圆角裁切，消除浮窗四角方框/黑角，最大化至 Dock 上方时自动切为直角无缝贴边）；每个窗口均具备原生华为 PC 标题栏，支持拖动标题栏移动、`RESIZE_EACH_FRAME` 拖边拖角实时重新排版缩放（`Scale=1.0`）、工作区最大化与一键还原保留标题栏（含历史全屏自愈、受限最大尺寸窗口拦截、`lastRect` 保护与 60ms 还原模式二次同步），以及最小化至 PC Dock 点击恢复。
- **PC 控制中心无线投屏、阴影防闪烁、布局对齐与任务栏交互修复**：PC 控制中心补全 `SubPageLayout` 子面板挂载与关闭/销毁回调，并将 PC 模式无线投屏入口接入手机/平板同款投屏搜索与控制通道，支持打开搜索、关闭面板与反复重开（无白板问题）；移除 PC 二级弹窗系统窗口上在 UniRender 脏区重绘时闪烁的外扩 50vp 大阴影并改为圆角裁切 + `1px` 细描边；修正亮度/音量滑块图标垂直偏下与左右未对齐问题，并将 PC 模式 5 列快捷开关恢复为华为 PC 原生 `48 vp` 直径 / `24 vp` 图标与 `20 vp` 左右留白；修复 PC SmartDock 右键菜单「关闭窗口」/「关闭所有窗口」仅调用托盘退出而未关闭普通应用会话的问题。
- **4K HDMI 高清开机动画**：新增 `prebuilt/graphic/bootpic_hdmi.zip`（`1440×1440`、`ZIP_STORED` 300 帧，4× 超采样标准同心圆圆角加载环与清晰桌面比例 Logo），仅在 `--hdmi` 合成与回读时替代原 800×800 `bootpic.zip`，不影响 LCD2。
- **PC 版预装浏览器与计算器**：基于 OpenHarmony 7.0 源码原生 `browser/product/pc`（`patches/06_sceneboard/browser_hdmi_pc.patch`）与 `calculator/product/pc`（`patches/06_sceneboard/calculator_hdmi_pc.patch`）构建，仅在 `--hdmi` 链路替换 `/system/app/com.ohos.browser/Browser.hap`（`versionCode 10000002`）与 `/system/app/com.ohos.calculator/SCB-Calc_Demo.hap`（`versionCode 180000118`），保持原有 `moduleName`/`abilityName` 与签名指纹兼容，不影响 LCD2：
  - **PC 版浏览器**：桌面级沉浸式多标签栏（与系统右上角窗口四键齐平融合，无双标题栏）、桌面导航栏/地址栏/书签/下载/历史/设置与桌面版网页渲染。
  - **PC 版计算器**：标准计算器（`362×772 vp`）与科学计算器（`708×772 vp`）通过右上角菜单平滑切换并同步 `setWindowLimits` + `resize`，隐藏标题栏最大化按钮（仅留最小化与关闭），修正了重启后窗口宽度与持久化 `scienceFlag` 不同步及 `phone` 模块 Worker 路径问题。
- **双模式无损兼容**：`product/pad` 主模块保留模块名 `phone_sceneboard` 与 `PluginWorker` 路径，可直接替换或全量打包，不影响 LCD2 产物和配置；切换回平板模式后自动恢复 8 列平板桌面、平板悬浮 Dock 与平板控制中心，并持久化到下一次冷启动。

在 Mac 上按 LCD2 构建文档准备环境，指定编译机别名和全新目录。脚本依次应用通用补丁与 `patches/06_sceneboard/hdmi_pc.patch`，另可通过 `hdmi-pc-apps-mac.sh` 编译 PC 版浏览器与计算器。

```bash
BUILD_HOST=ohos-builder bash scripts/hap-build/sceneboard-mac.sh /tmp/hdmi-pc --hdmi-pc
scp /tmp/hdmi-pc/SceneBoard-unsigned.hap ohos-builder:hdmi-pc-unsigned.hap

BUILD_HOST=ohos-builder bash scripts/hap-build/hdmi-pc-apps-mac.sh /tmp/hdmi-pc-apps
scp /tmp/hdmi-pc-apps/Browser-unsigned.hap /tmp/hdmi-pc-apps/SCB-Calc_Demo-unsigned.hap ohos-builder:
```

在 Linux 编译机的本分支仓库根目录执行以下命令。`source_hap.py --hdmi` 与 `hdmi_pc_apps.py` 校验元数据并以原应用签名链重签，同步摘要到 `scripts/sceneboard/hdmi_hap.sha256` 与 `scripts/sceneboard/hdmi_pc_apps.sha256` 后合成并回读 HDMI 离线 `system.img`，保留 LCD2 独立产物与摘要。

```bash
set -e
stage=$(mktemp -d)
out="$HOME/ohos7/out/orangepi_5b/hdmi-sceneboard"
mkdir -p "$out"
python3 -B scripts/sceneboard/source_hap.py "$HOME/ohos7" "$HOME/hdmi-pc-unsigned.hap" "$stage/SceneBoard.hap" --hdmi
python3 -B scripts/sceneboard/hdmi_pc_apps.py "$HOME/ohos7" browser "$HOME/Browser-unsigned.hap" "$stage/Browser.hap"
python3 -B scripts/sceneboard/hdmi_pc_apps.py "$HOME/ohos7" calculator "$HOME/SCB-Calc_Demo-unsigned.hap" "$stage/SCB-Calc_Demo.hap"
install -m 0644 "$stage/SceneBoard.hap" "$stage/Browser.hap" "$stage/SCB-Calc_Demo.hap" "$out/"
(cd "$out" && sha256sum SceneBoard.hap) > scripts/sceneboard/hdmi_hap.sha256
(cd "$out" && sha256sum Browser.hap SCB-Calc_Demo.hap) > scripts/sceneboard/hdmi_pc_apps.sha256
python3 -B scripts/sceneboard/compose_lcd2.py "$HOME/ohos7" "$stage/system.img" --hdmi
```

- 以下为窗口黑角修复前的历史签名 HAP 摘要。
  - `SceneBoard.hap`：`6095b42916c704c217ee5b6d1e181147f62b67e241443b4a409dc9e7fbeac6a1`
  - `Browser.hap`（PC 版）：`3021b7f21f1502ee88e7a1cf7ebb17e6d56b9aec73ae95c09fecf5d2b1aa1175`
  - `SCB-Calc_Demo.hap`（PC 版）：`34d2bc47034e75dfcb565e3f3bc00ed2d1aa53e644446af55014f8ca2d8be74e`
- 离线 `system.img` 已通过 `e2fsck`、70 个 HAP 一致性（含 PC 版浏览器 `10000002` 与 PC 版计算器 `180000118`）及 `ohos.para` / `ohos.para.dac` / `display_manager_config.xml` / `window_manager_config.xml` / `bootpic_hdmi.zip` 全项回读校验，21 项本地与远端单测全部通过。
- 实机已采用备份原文件后原子替换主 HAP、4 份系统配置及 `/system/etc/graphic/bootpic.zip` 并重启（根分区恢复 `ro`）的方式完成全项验证：4K Retina（`3840×2560`、`Density=2`、`50 Hz`）原生华为 PC 桌面、PC 控制中心（顶栏 `Wi-Fi` + `蓝牙` + 媒体卡片 + 亮度/音量 + `电脑模式`/`无线投屏` 等 10 项开关）、无线投屏面板打开/搜索/关闭/重开无白板、多应用 PC 标题栏与 `RESIZE_EACH_FRAME` 实时重排、标题栏最大化至 Dock 上方并一键还原保留标题栏、PC 任务栏右键「关闭窗口」、深色模式/截屏/音量/应用中心/多任务视图、一键切换平板模式及平板冷启动、再一键切回华为电脑模式全部实机截屏通过，全程零新增崩溃，Wi-Fi 与用户应用完整保留。外接 HDMI 显示器亮度由显示器 OSD 调节；单键 `F11` 全局快捷键暂未触发（若需沉浸全屏快捷键后续可改用组合键）。回退需恢复备份的原 HAP、4 份系统配置与原 `bootpic.zip` 并重启。尚未全量刷写此实验版完整 `update.img`。

## 历史候选包（未含焦点组修复）

原始候选包已上板测试，HDMI 重连修复见文末。HDMI0 为唯一启用的板载 HDMI 输出，DSI 屏与对应 GT9xx 触控节点关闭。完整包包含 userdata，刷写会覆盖用户文件、应用、网络设置和蓝牙配对。使用测试签名，仅供开发验证。

- 系统版本为 `opi5b.20261229.48-hdmi-scb-dev`，构建基于 `d9655e9` 的 SceneBoard 版产品输出。
- 编译机上完整包为 `~/opi-fix/hdmi48/candidate1/update.img`，共 4,039,391,818 字节。
- SHA-256 为 `3b035caaf9611f18d5331ad73db5a75bffdd1b5f09a9b63eb7169f850c9cbc37`。
- 同目录 `SHA256SUMS` 覆盖 13 个输入文件和完整包。构建及复验日志在上一级目录的 `build1.log` 和 `final-check.log`。

## HDMI 系统播放器与音频修复（.48 PC 候选包）

本次沿用 .48 版本号，已发布的 .48 镜像未更新。候选包 `update.img` 为 4,039,391,818 字节，SHA-256 为 `8c376cec58ae49a360bfdd9b610b7c17e2631ee035afa30526913bbeb414513f`。实机仅更新解码配置，完整包通过离线解包和独立校验，未全量刷写。

1. 在标准 SceneBoard 源码准备完成后、编译板级音频库前执行 `bash scripts/hdmi/prepare-audio.sh "$HOME/ohos7"`。无硬件混音器时允许初始化，缺少硬件音量控制时播放端缓存音量值。还需现场核对音量与静音。增量编译目标为 `device_orangepi_5b/rockchip_products/libaudio_render_adapter.z.so` 和同目录的 `libaudio_capture_adapter.z.so`。
2. 使用下文打包命令。HDMI 专用脚本从板级产物取两份库，在临时目录编译 HCS，保留原工作树。H.264 High 的等级改为 Level 6，每帧上限限制为 38,400 个 16×16 块。原 Level 5.1 的 36,864 块在宽 3840 时最多容纳 2448 行，超出后播放器曾回退至 NV12 软解并出现 EGL_BAD_ALLOC。仅提高 HCS 块数不能解除等级限制。
3. 在 Linux 编译机运行 `bash scripts/tests/hdmi_media.sh` 检查干净基线重放、重复应用和 HCB 一致性。打包与独立复验均检查 `scripts/hdmi/media.sha256`。校验失败先排查旧库、配置及编译版本，核实产物后再更新摘要。
4. HDC 用 viewData 冷启动 com.ohos.players，分别播放 1280×720、3840×2160、3840×2560 的 4 秒 24 fps H.264 无声测试片。三档均读到 OMX.rk.video_decoder.avc、RGBA、播放中彩色画面及 completed，采样日志未见 EGL_BAD_ALLOC。未覆盖音画同步、长时间播放、HEVC 或所有 Level 6 码流。

## 构建条件

先按 [LCD2 构建文档](LCD2_BUILD.md) 生成 .48 的内核、模块、产品分区，再按上文生成 HDMI 专用的 Beta 主模块。使用同一套 OpenHarmony 工作树、Podman 容器和 Rockchip 工具。需要保留内核编译产生的 `out/kernel/src_tmp` 和 `out/kernel/OBJ`。打包使用当前编译产物，无需旧版发布镜像。

在包含本次 HDMI 脚本、补丁、音频配置和启动资源的仓库根目录执行，输出目录必须尚未创建。编译和打包应串行执行。

```bash
set -e
dest="$HOME/opi-fix/hdmi48/candidate-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$(dirname "$dest")"
bash scripts/hdmi/pack-hdmi "$dest"
bash scripts/hdmi/verify.sh "$dest"
```

## 验收范围

1. 复用同一内核 Image，在临时目录内恢复 HDMI0 路由、PHY 和音频，重新编译设备树。校验 boot_linux 与 resource 中的设备树及横屏 Logo，检查 extlinux 的内核文件。
2. 从产品构建结果合成 system 和 vendor。系统物理旋转偏移为 0，使用横向扫描和横屏开机动画。主声卡为 rockchiphdmi0。独立回读 69 个 HAP、79 份 ALSA 配置及 Wi-Fi 模块。
3. Rockchip 工具反解完整包，逐一比对 13 个输入文件和外层引导文件。独立复验脚本检查 14 项摘要、三个文件系统、设备树节点、音频配置、系统版本及模块。将 HDMI 和 LCD2 的镜像交叉交给另一种配置验证，均因版本不匹配被拒绝。

## HDMI .48 全量刷机与实机测试

原 Orange Pi 5B 通过串口进入 MaskROM，核对原板、完整包和 LCD2 回退包后全量刷写，包含 userdata。板端版本为 opi5b.20261229.48-hdmi-scb-dev。完整包 SHA-256 为 3b035caaf9611f18d5331ad73db5a75bffdd1b5f09a9b63eb7169f850c9cbc37。GPT 与 11 个分区镜像对应范围回读一致，记录见编译机 ~/opi-fix/hdmi48/flash1/verify.log。

- 首次启动现场反馈黑屏或无信号。HDMI 断开重连期间 SceneBoard 发生两次 SIGSEGV，窗口尺寸变为 0×0。匹配 Build ID 的符号定位到 window_focus_controller.cpp 第 94 行 AddFocusGroup。第 151 行读取默认组使用下标，可能在移除后插入空指针。建议改为查找，重建空组并验证主屏尺寸恢复。尚未修复，不能判定热插拔通过。
- 保持 HDMI 连接重启后，HDMI0 输出模式为 3840×2560 50 Hz。板端截图确认欢迎页、完成引导和 8 列桌面。图标集中在中央，需优化高分辨率缩放。再次重启后滑动解锁进入桌面，引导未重复。一次休眠唤醒后 SceneBoard PID 不变。
- Wi-Fi 已恢复，公网 ping 2/2，重启自动回连。IWS 1.0.2 重启前后均能显示登录页及背景，未登录业务系统。HDMI 声卡已枚举。实体显示器恢复出画、实际出声、键鼠与分屏尚待确认，暂不作为稳定版发布。

## HDMI .48 焦点组崩溃修复与回归

- 默认显示器移除后，原查询通过下标插入空焦点组，重连时 AddFocusGroup 解引用空指针。window_focus.patch 让查询只读、添加时初始化缺失或空组，移除时直接更新成员集合。scripts/setup.sh 已接入。补入两个 OpenHarmony 单测用例，未运行完整系统单测。主机抽取相关方法并替换平台依赖做 UBSan 对照，原版复现空指针，修复版完成 10000 轮默认屏重连和共享组移除。
- 编译机 ~/opi-fix/hdmi48/focus/ 保存 original.so、fixed.so、回读文件与日志。修复库 SHA-256 为 430641e82a0a6db9390349ebc970b0cba05d742a45c2075aee99a13948e81696。原板仅替换 /system/lib64/platformsdk/libscene_session_manager.z.so，原库保留在同目录同名加 .hdmi48orig 后缀，回退可在根分区临时可写时用原库原子替换并重启。新旧库回读一致性分别通过，根分区已恢复只读。重启后通过 inode 核对 SceneBoard 加载新库。
- 现场确认拔插后恢复出画，SceneBoard PID 保持 1857，未新增崩溃，窗口保持 3840×2560，IWS 登录页正常。软件模拟观察到 DRM disconnected → connected，但显示服务事件记录仅见开机连接，无法确认本轮实机经历与首次故障完全相同的移除和重建序列。
- 系统合成清单增至 52 项，合成和回读均使用本次编译的窗口管理库。focus/system.img 已通过 70 个 HAP、系统回读、库逐字节比对及 e2fsck 检查。旧 candidate1/update.img 未改动，不含本修复。本次单库测试后另行封装了文首预发布包。高分辨率桌面缩放另行处理。

### 可选的 RSCode 原生子进程诊断

仅开发环境使用 `scripts/hdmi/pack-hdmi 新目录 --node-probe`，验收时同样传入
`scripts/hdmi/verify.sh 同目录 --node-probe`。常规 HDMI 包不带此策略。
诊断镜像仅为独立 Node Probe 开启签名标识白名单，普通子进程配额为 1，
全局多进程模式保持关闭。该参数按应用 token 计数。
诊断 HAP 单独安装，release profile 的 `bundle-info.app-identifier` 须与
`scripts/sceneboard/node_probe_policy.py` 的 `PROBE_ID` 一致。
不要用空标识或给正式应用复用此标识。

在 HDMI .48 原板上，连续启动三次、关闭诊断应用再启动一次，均返回
`Node returned zero`。探针验证 Node v22.23.4 和固定 JS 运算，扩展宿主另行测试。

主包 0.5.19 使用另一套互斥的开发选项。打包和验收分别使用
`scripts/hdmi/pack-hdmi 新目录 --rscode-node` 和
`scripts/hdmi/verify.sh 同目录 --rscode-node`。白名单仅含主包签名标识
`com.yangyachao.rscode`，不预装应用。单独安装后先用
`bm dump -n com.yangyachao.rscode` 核实 appIdentifier，再用
`aa start -b com.yangyachao.rscode -a NodeDiagnosticAbility` 检测能力、运行固定脚本。
旧包 `com.example.rscode.ohospreview` 的沙箱独立，保留旧包即可保留原草稿。
