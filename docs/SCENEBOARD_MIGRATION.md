# Orange Pi 5B 平板迁移到 SceneBoard

> 当前上板情况见文末第 31 至 33 节及第 35 节。早期阶段中的设备状态仅描述当时的测试环境。

## 2026-12-26 · SceneBoard 第二阶段，LCD2 预装和镜像验证

- 独立分支 `feature/sceneboard-lcd2`。实机仍为经典版 `.25-lcd2`。实验树 `yyc-pc:~/ohos7-scb24` 沿用 `.24-lcd2-scb-dev` 标识，未刷机。回退完整包保留在 `~/opi-fix/releases/lcd2-20261225.25/`，不能作为单分区镜像写入。
- 上轮 8196 步已完成。按去重后的源码重新生成 GN，确认 `window_manager_use_sceneboard = true`。补齐 Orange Pi 的预装、特权扩展与首次锁定运行、预授权三份清单。按签名配置中的发行证书指纹匹配四个 HAP，限制在 com.ohos.sceneboard。参考板输入监听权限拼写有误，按模块声明使用 ohos.permission.INPUT_MONITORING。
- 独立输出 gncheck 已通过四个 tablet HAP（20000048）、配置、安装路径、权限声明和 SA 4607 校验。服务库应为 libscreen_session_manager.z.so。重复执行和冲突拒绝测试通过。经典 .25 镜像被回读脚本正确拒绝。
- 在 `~/opi-fix/scb24` 查看 finaltargets.log 和 continue26.log。当前在重编会话相关目标。后续队列依次执行 services26.log、verify26.log、images26.log 和 readback26.log，失败即停。指定 images 目标的预演通过，裸跑 ninja 默认目标仍报 Media_Library.hap 缺失。构建目录中已有的旧镜像不可用于刷机。
- 放行前检查实际 system.img 的文件系统、容量、版本、服务、四个 HAP、三份清单和关键库。还需对比 .25 的分区差异、确认启动接管与用户数据兼容，再安排串口保护下的实机测试。重点复测触摸方向、输入法、系统栏、通知、最近任务、鼠标回连。

## 2026-12-25 · 六项修复和 SceneBoard 第一阶段

- 本地 main 已提交 97149b0、91c8d41、83e5666，迁移分支 feature/sceneboard-lcd2 从 83e5666 建立，迁移代码 08974c1。没有推送、烧录或改变当前板端。原 .24 发布镜像不包含本轮新修复。
- 经典 WindowImpl 恢复真实返回值。仅普通应用选择器在收到 801 时继续，权限确认页保留保护要求。经典设备若未确认权限且不支持隐藏悬浮窗，首次选择可能被阻止。窗口库已链接，选择器已生成未签名测试包，首次与再次打开仍需实测。
- 蓝牙仅在明确解绑时删除回连记录。配对快照缺失或连接同步失败时保留记录并退避重试，最多十次。主动断开在本次服务周期内抑制自动重连。蓝牙服务已链接，scripts/tests/ble_reconnect.py 的模拟测试通过。尚未验证实体鼠标睡眠和冷启动。
- 启动补丁对齐板级仓库 e0f525f，保护 _GNU_SOURCE 定义，版本写入与补丁分离。HDMI 和 LCD2 的板级补丁及版本步骤均通过首次与重复执行。早期动画通过 OHOS 编译链接，未实测开机衔接。
- yyc-pc 使用独立树 ~/ohos7-scb24 和日志目录 ~/opi-fix/scb24。基于现有源码与构建目录的写时复制，非全新完整编译。新实验标识 opi5b.20261225.24-lcd2-scb-dev。主树 ~/ohos7 与回退包保留。
- 产品配置已启用 window_manager_use_sceneboard，保留控制流完整性检查。去重后在 gncheck 独立输出验证四个预置 HAP 和配置共 35 步。SceneBoard、NotificationManagement、ThemeComponent、ThemeService 全部支持 tablet，版本 20000048，签名与证书链一致，目标目录 system/app/SceneBoard。配置值 ENABLED。已检查构建依赖、安装元数据及复制内容。
- 窗口会话管理器等目标已在远端启动构建，检查 targets.log 的最后结果。此轮主构建在应用去重前生成，整包前需按最终分支重新生成构建文件。尚未制作可刷镜像，仍需验证预装清单、Home 和系统栏唯一接管、LCD2 触控、输入法、通知与用户数据兼容。

## 从迁移分支复现

仅在独立 LCD2 构建树使用下列命令，首次构建需按 README 准备 SDK。现场已应用补丁的开发树不要直接全量重跑 setup。默认不传 --sceneboard 时保留经典架构。

```sh
port="$PWD"
bash scripts/setup.sh ~/ohos7-scb24 --display lcd2 --sceneboard
cd ~/ohos7-scb24
./build.sh --product-name orangepi_5b --ccache --build-only-gn
prebuilts/build-tools/linux-x86/bin/ninja -C out/orangepi_5b -w dupbuild=warn -j8 \
  sceneboard.config sceneboard_hap sceneboard_notificationManagement_hap themeservice_hap themecomponent_hap preinstall-config wms_sa_profile
python3 "$port/scripts/sceneboard/verify.py" "$PWD"
prebuilts/build-tools/linux-x86/bin/ninja -C out/orangepi_5b -w dupbuild=warn -j8 images
python3 "$port/scripts/sceneboard/readback.py" "$PWD"
```

在 yyc-pc 复核已有独立输出可执行 `cd ~/opi-fix/scb24 && python3 verify.py ~/ohos7-scb24 gncheck`。该检查覆盖构建图和组件，不能代替镜像、运行时或触控验收。

## 迁移前基线

| 对象 | 已核对的事实 | 迁移影响 |
|---|---|---|
| 实机 | 版本 opi5b.20261225.23-lcd2，Launcher 和 SystemUI 正在运行，缺少 /etc/sceneboard.config 和 /system/app/SceneBoard | 以经典模式做对照。版本号不能证明板上文件与发布镜像完全一致 |
| 产品 | vendor/orangepi/orangepi_5b/config.json 继承 productdefine/common/inherit/rich.json 和 chipset_common.json，前者 window_manager 的 features 为空，现有 build.log 输出 window_manager_use_sceneboard = false | 不要只改同目录的 inherit_rich_opi5b.json，也不要全局修改公共 rich.json |
| 窗口服务 | foundation/window/window_manager/etc/BUILD.gn 控制配置安装。window_scene/interfaces/innerkits/src/scene_board_judgement.cpp 首次读取 /etc/sceneboard.config，首行必须为 ENABLED，结果缓存在进程内 | 编译开关、系统服务、配置和桌面包必须一致。单独热装 HAP 或手工写配置存在黑屏风险 |
| 桌面与应用 | applications/standard/hap/sceneboard/SceneBoard.hap 约 92 MiB。BUILD.gn 启用时新增桌面、主题和通知等依赖，基础依赖仍列有经典桌面与系统栏 | 同时检查包的来源、预装和启动条件。存在文件不代表接管桌面，也不能据此直接删旧包 |

参考本地窗口管理 README_zh.md 第 2.3 节及[上游 SceneBoard 说明](https://github.com/openharmony/window_scene_board/blob/master/README_en.md)。上游主干只用于理解架构。首次验证使用当前源码树配套版本，不混用其他发行线的 HAP。自由窗口、分屏、手势和动画分别验收，不承诺开关自动带来商业平板的交互。

## 1. 隔离和恢复准备

保留主仓库和原构建树。Mac 独立工作区为 `~/kaiquan/yyc/orangepi-5b-ohos7-scb`。切勿将实验输出覆盖 ~/opi-fix/releases 下的回退镜像。

- 留存板端分区表、实际改动文件、应用版本和签名、桌面布局与用户数据备份。验证串口能读启动日志，烧录口能进入 Maskrom 并可识别。无线 HDC 断联时必须有独立恢复通道。
- yyc-pc 上的 LCD2 回退包已通过以下校验，尚未演练恢复。它是完整升级包，不能当作 system 分区镜像写入。

```sh
cd ~/opi-fix/releases/lcd2-20261225.23
sha256sum -c SHA256SUMS
# opi5b-ohos7-lcd2-20261225.23.update.img
# 004843ee88ce3a0d84acef7b2ad7bf4a65325b4ca5d9eebdcf4a463cdae3912a
```

## 2. 合并前复查清单

1. 在独立树的产品配置中为 window 子系统的 window_manager 组件合入特性字符串 `window_manager_use_sceneboard = true`，保留已有 features。先核对继承合并结果，避免重复组件。将产品差异纳入移植仓库的板级补丁和 setup 流程。LCD2 与 HDMI 共用 orangepi_5b 产品名，单靠产品名不能隔离两者。合并前提供默认关闭的显式构建选择。
2. 审查 patches/04_apps_ui/applications_standard_hap_build.patch。现有 orangepi_5b 分支会直接指定 tablet/Settings.hap 等包，绕开 hap_src_dir。逐目标记录最终 source、包名、模块、版本、签名和安装位置。优先使用同版 SceneBoard 配套包，按需移植蓝牙扫描、平板布局等已有修复。保留能工作的输入法和 IWS。
3. 检查 SceneBoard、通知管理、ThemeService、ThemeComponent、启动向导、SettingsData 和文件管理的依赖与预装权限，检查默认 Home、锁屏、系统栏、最近任务的启动入口。每项只允许一个实际接管者。先查运行时分流，再调整重复启动项，避免批量删除 SystemUI。
4. 对照 patches/02_system 下窗口和输入补丁。经典 WindowImpl 的 801 兼容处理只在原路径保留。核查 DIRECTION90 是否在输入和窗口服务各旋转一次。保留已有 LCD 背光、触摸、蓝牙 HID、网络和开机画面修复，首轮不同时换内核或重做主题。

## 3. 构建与离线放行

在独立源码树和原构建环境内运行，先按 README 准备匹配的 SDK。以下为计划命令。

```sh
cd ~/ohos7-scb
set -o pipefail
./build.sh --product-name orangepi_5b --ccache 2>&1 | tee build-scb.log
grep -F 'window_manager_use_sceneboard = ' build-scb.log
find out/orangepi_5b/packages/phone -iname '*sceneboard*'
```

- 编译日志必须显示 true，核对生成配置及 window_scene 相关依赖。若仍为 false，回查产品合并和缓存，停止打包。
- 检查 packages/phone/images 下最终镜像内的文件，不能只看暂存目录。确认配置首行、SceneBoard 主包、主题与通知包、服务库、签名权限和预装清单一致。检查同名包升级兼容性、分区容量、文件系统完整性与 SHA-256。
- 与 .23 LCD2 逐分区比较，列出变化、依赖和对应恢复文件。根据差异决定刷写范围，不预设只刷 system。若缺少配套回退分区、签名冲突或容量不足，停止上板。测试包单独命名并存放，禁止覆盖正式包。

## 4. 实机验收

优先使用备用板或克隆介质。正式板写入前确认本次范围和备份。首次启动全程保存串口，按实际 HDC 地址连接。以下只读检查用于初步判断。

```sh
hdc list targets
hdc -t "$TARGET" shell 'param get const.product.incremental.version; cat /etc/sceneboard.config'
hdc -t "$TARGET" shell 'bm dump -a | grep -Ei "sceneboard|systemui|launcher"; ps -A | grep -Ei "sceneboard|systemui|launcher"'
hdc -t "$TARGET" shell 'hidumper -s WindowManagerService -a "-a"'
```

将 TARGET 设为当前设备标识。结合窗口归属、前台任务、焦点及崩溃日志判断实际接管情况。仅看到进程或 ENABLED 不算通过。

| 优先级 | 操作 | 通过标准 |
|---|---|---|
| P0 启动 | 冷启动三次，锁屏唤醒，解锁回桌面 | 无卡 Logo、黑屏、连续重启或双桌面，串口和 HDC 可恢复 |
| P0 输入 | 点四角、拖动、输入密码、切换键盘、操作 MX Anywhere 3S | 触摸与光标同向，点击准确，输入框不被遮挡，鼠标滚轮、休眠唤醒及重启回连正常 |
| P0 系统操作 | 返回、主页、最近任务、通知、控制中心、亮度、音量 | 不丢焦点，无重复面板，亮度实际变化，Wi-Fi 和 IWS 可用 |
| P1 平板界面 | 深浅背景切换、打开应用、切换导航模式 | 顶底栏透明紧凑，图标黑白可读且无方底，Dock 居中不铺满，与导航热区分离。记录手势与三键的配置入口及重启保持情况 |
| P1 应用 | 图库预览、文件管理冷热启动、浏览器下载与重开、视频、打开方式弹窗、蓝牙扫描 | 功能可用，无 801 导致的退出、重复扫描或后台持续搜索，原数据可见 |
| P1 多任务 | 两应用分屏、调比例、自由窗口、退出和恢复 | 核对产品策略是否开放，记录窗口状态回调、焦点、输入法和恢复结果。未开放项单列，不计为通过 |

## 5. 故障处理与合并条件

- 卡启动画面时先保存串口和 hilog，依次检查配置与服务是否一致、包扫描与签名、Home 启动、渲染服务和首帧。能进桌面但双栏或输入错位时，优先检查窗口归属、避让区和旋转变换。
- 启动循环、无法解锁、触摸失效或数据异常时停止测试。按实际分区表恢复本轮改动的整组原分区，确认仍为 LCD2。若只能整包恢复，先明确数据影响并另行确认。禁止擦除 userdata、混刷 HDMI 或仅删除配置文件尝试恢复。
- 恢复后复核版本、桌面、触摸、Wi-Fi、IWS、图库和鼠标。留存镜像哈希、串口日志、窗口列表、截图及逐项结果。
- P0 全部通过、P1 回归有结论且无未处理的关键退化、回退演练成功、经典构建仍可复现后，才考虑合并。默认切换单独决策。建议按产品开关、包与启动、平板交互、验收记录分四次提交，便于定位和回退。

## 28. SceneBoard 首次上板与显示链路排查（2026-12-26）

- 已通过串口进入 U-Boot，再用 rbrom 进入 Maskrom。yyc-pc 能识别一直连接的烧录线。串口负责控制启动，USB 负责传输镜像。直接在 U-Boot 执行 rockusb 0 mmc 0 虽能读分区表，读回内容却为重复 0xCC，禁止沿用这条路径写入。
- 使用对应 MiniLoaderAll.bin 执行 DB 后重新核对分区表。仅本次实机的 system 起始扇区为 0x3d000，容量 0x400000 扇区。实写 0x3e8000 扇区，逐字节读回一致。首刷 trial.img 的 SHA-256 为 b10e4858ce1426ea85469daef08e0f65d3046dfc07a84ab03550f2f83e8e55c9。这个镜像缺少后续显示修复，不可直接作为发布版。未写 userdata、vendor 或其他分区。
- 基于经典 LCD2 .25 的 system 合入独立工作树生成的 SceneBoard 组件，保留已有应用和媒体支持。版本字符串仍为 .24-lcd2-scb-dev。启动事件完成，Wi-Fi 自动恢复，HDC 可连接。经典桌面和 SystemUI 不再注册。
- /system/etc/unirender.config 首行需要 ENABLED_FOR_ALL。实测仅开启 SceneBoard 时渲染树没有桌面子节点。启用统一渲染后，直接读取 DRM 当前帧确认 LCD 已显示设置，但系统截图全黑。补齐 GL 运行时统一渲染的读回分支后，两种画面可分开验证。
- 平板识别还需 const.window.multiWindowUIType=TabletSmartWindow，日志应出现 uiType:pad。窗口配置使用 screenRotation。模拟方向变化可以进入 1280×800，固定角度启动时还需要同步初始逻辑边界。手工触发旋转不算通过。

### 复现 LCD2 上板镜像

在独立工作树运行原有 SceneBoard 准备和构建流程。若先前已构建过，在同一构建环境补齐本分支的 gl_capture.patch、lcd2_screen.patch、render_commit.patch，并增量构建 librender_service、screen_session_manager 和 librender_service_base。保留 .25 LCD2 原始 system.img 作为合成输入。未合成的原始开发构建不能直接替代此镜像。

```sh
python3 scripts/sceneboard/compose_lcd2.py "$OHOS_ROOT" "$CLASSIC_SYSTEM_IMG" "$NEW_SYSTEM_IMG"
```

脚本限定 .25 底包哈希，沿用其余应用、媒体和驱动配置。它检查输入镜像并逐项回读合成产物。实际运行仍须通过上面的验收表。覆盖刷机前应从当前设备重新读取分区表。

## 29. LCD2 SceneBoard 横屏镜像与实机回读（2026-12-26）

- 迁移分支 feature/sceneboard-lcd2，本地源码提交 2efea38。yyc-pc 镜像 ~/opi-fix/scb24/trial26/pad5.img，基于 .25 LCD2 合入 37 个文件，版本标识仍为 opi5b.20261225.24-lcd2-scb-dev。不能只用版本号识别本次构建。
- 开启 UniRender，补齐 GL 截图读回，修正屏幕校正调用与首帧逻辑边界，设置 TabletSmartWindow、物理偏移 90 度和 scan_type=1。保留 LCD 原生 800×1280，桌面及应用逻辑画布为 1280×800。补齐 4606 注册配置，避免加载已移除的 libwms。
- 从串口中断 U-Boot，执行 rbrom，通过 USB 载入 MiniLoader 并复核 GPT 和 ext4 魔数。仅写 system，从 0x3d000 起写入 0x3e8000 扇区，保留其余分区。未新建刷前备份。刷后读回与镜像逐字节一致，SHA-256 为 08289e906b4c6e21b1d112b921fbf78d333bd0c32a2c90f996aea63eff46f260。
- 可用 python3 scripts/sceneboard/readback.py "$OHOS_ROOT" "$NEW_SYSTEM_IMG" --composed 复查离线产物。未合成的开发镜像和首刷 trial.img 不含全部修复。
- pad5 是中间版本。实测桌面、最近任务、控制中心、通知、音量浮层可显示，图库可从桌面启动，浏览器能加载外网页面。键盘虽被窗口服务标为可见，但显示帧与截图都没有键盘。渲染日志确认该进程的单向提交收到 callingPid=0，服务端拒绝绘制。禁止关闭校验。
- 后续提交 22b0c42 通过客户端自身令牌识别非系统 HAP，仅对此类应用同步提交渲染事务。系统应用和原有服务端校验不变。增量构建 librender_service_base，更新合成清单至 38 项。上板重启后设置搜索可输入字母、切换数字，IWS 1.0.2 从本机签名包新装后进入登录页，可显示最近任务预览。未登录业务系统。
- 使用临时虚拟触摸设备向输入栈发送原生点 (80,579)，准确点中横屏 (700,80) 的设置图标。该测试覆盖坐标转换，未覆盖触摸硬件。

## 30. SceneBoard LCD2 中间验证版本 pad6（2026-12-26）

- 本阶段镜像为 yyc-pc 上的 ~/opi-fix/scb24/trial26/pad6.img，SHA-256 为 0169d2e7ec2ca5c1b304c291a8470bfa40119a3db27628a3846e8773776c9bde。第 29 节的 pad5 仅供问题追溯。使用相同的 rbrom、USB DB 和分区范围完成 system 单刷，无刷前备份。写后完整读回 2,097,152,000 字节，经 cmp 和 SHA-256 验证一致。
- 在构建主机上设置 HDC 为工具路径，执行 bash scripts/sceneboard/check_lcd2.sh 192.168.8.159:5555 "$NEW_SYSTEM_IMG"。按实际地址替换目标。该脚本只读检查系统启动完成、只读挂载、SceneBoard 接管、桌面尺寸、输入方向和镜像中的 38 个文件。不能替代交互验收。
- pad6 验证通过一次烧录复位、两次串口软件重启及熄屏唤醒。均恢复 Wi-Fi、HDC 和 1280×800 桌面。虚拟触摸坐标、键盘输入、图库空库、文件管理、IWS 登录页和任务预览通过。蓝牙开启扫描后恢复关闭，未发现 MX Anywhere 3S。
- 控制中心默认未放置亮度和音量。右上角下拉，编辑，上方加号，依次添加亮度音量组合、Wi-Fi 和蓝牙，点对勾保存。当前用户已配置，重启保持。按键控制背光 89→103→89，滑条 89→165→90。此配置属于用户偏好，清空 userdata 后需重新设置。
- 长按计算器图标选择悬浮窗，窗口服务实测尺寸 1011×663。底部上滑可回桌面。仅点击分屏入口未确认两窗口共存。此版本保留部分经典包，后续改用全套上游 SceneBoard 预装。

## 31. 全套 SceneBoard 预装迁移（2026-12-27）

- 源码分支 feature/sceneboard-lcd2，预装与注册基线 dc54960、deb612a。在同一 OH7 工作树中核对 applications/standard/hap/sceneboard 下全部 30 份 HAP（26 个包名），逐一验证签名和 SHA-256。scripts/sceneboard/suite.sha256 固定上游内容。Floatingnavigation.hap 是该目录中的正式组件，三键导航独立进程应保留。移除经典 Launcher 和 SystemUI 的 10 份 HAP 以及对应清单项。
- 设置、图库和文件管理在 SceneBoard 模式下不再使用板级覆盖。浏览器、ArkWeb、输入法等没有独立的 SceneBoard HAP，使用同一系统的通用组件，渲染和窗口均由 SceneBoard 接管。未假定商业平板系统功能全部可用。
- 过渡镜像 pad7 的文件与镜像一致，但 5 个 SceneBoard 配套包及 DLP 缺少扩展权限，设置和计算器仍显示旧证书。不可将文件校验当作注册成功。后续为同版本不同内容的 HAP 更改预装文件名，以触发系统重新解析。扩展权限限定具体包和实测签名。VPN 对话框去除发行配置不允许的 GET_BUNDLE_RESOURCES 及重复声明，用系统查询的调用方包名标识请求，保留前台 UID 检查。
- 复现时应用 scripts/setup.sh 中的 SceneBoard 补丁，除渲染和窗口目标外，还要构建 obj/base/location/location/services/location_ui/LocationDialog.hap 和 obj/foundation/communication/netmanager_ext/frameworks/vpn_dialog/dialog_ui/vpn_dialog/VpnDialog.hap。使用 compose_lcd2.py 合成，readback.py 加 --composed 检查。板端以 check_lcd2.sh 检查系统和镜像，以 check_registry.py HDC目标 检查实际注册，两项都使用环境变量 HDC 指定工具。
- 迁移旧安装记录时，pad8 的 68 个模块中只有 64 个匹配。经典版的设置和计算器签名与原版不同，报 8519755。在 .28 过渡版本中暂时把这两个目录移出预装路径，重启让安装服务处理旧记录，.29 再放回并重启。没有删除整个 userdata，单个应用的偏好和计算历史可能重置。新装无旧签名冲突时不需要这一步。
- 设置和计算器均使用原版。applications/standard/hap 提交 9735e3135a25677c5f2ef0c3d51c2f7e5cd6cccb，Settings.hap 版本 601001600，SHA-256 为 5f49b39a9307c07fb820addce451fb3c043fe7f453e2aa049924e64ec944543b。Calc_Demo.hap 版本 180000115，SHA-256 为 1d3f0c948fcd1fcb39297f43bd451367952bd9f637a1e4518a004de9fc9de787。预装文件名的 SCB- 前缀仅用于触发更新。
- pad9 的 .30 版有 67/68 个模块匹配。VPN 申请 SYSTEM_FLOAT_WINDOW，缺少对应 ACL，系统拒绝注册，错误 8519711。修订后只在该弹窗的开发签名配置中补齐这一项，保留 GET_RUNNING_INFO 等原有请求及 normal 等级。定位弹窗使用 INTERACT_ACROSS_LOCAL_ACCOUNTS。使用 OpenHarmony 开发测试证书，不用于生产发行。
- 输入法 com.example.kikakeyboard 沿用平板改版。上游通用包 SHA-256 以 c53fa568 开头，经典平板版为 60c5d322，.31 的改进版为 696ed81f。旧版实测大小写、退格和切换输入可用，但多个 SVG 图标空白，导航与空格键重叠。宽屏面板改为 356 vp，底部预留 32 vp，图标使用原工程 PNG 资源。仍是字母、数字、符号输入，无中文词库。经典版预装包未更改。
- 复现输入法时先应用既有平板补丁，再对 KikaInput 临时源码副本运行 bash scripts/sceneboard/ime/prepare.sh <副本绝对路径>。已验证重复两次与本次编译源码一致。SDK 26.0.0 release 构建，使用匹配的开发板应用证书及配置签名，更新 ime/kikaInput.hap 和 suite.py 校验值。合成路径为 /system/app/com.example.kikakeyboard/SCB-kikaInput.hap。
- 阶段版本 opi5b.20261227.31-lcd2-scb-dev，yyc-pc 的 ~/opi-fix/scb24/trial26/pad12.img，2097152000 字节，SHA-256 为 22a93dfa08978a056600a0b80ffb8b15aefb27dbadcc08466c5de273469af6af。离线提取并验证 68 个 HAP 的签名和注册清单。只写 system，整段回读与源镜像逐字节一致，重启后 67 个文件匹配，62 个包的 68 个模块全部注册。桌面 1280×800，实测原版设置、图库、最近任务和控制中心可打开。键盘在设置搜索框验证字母、Shift、退格、数字、符号和收起，三键导航位于按键下方。后续版本见第 32 节。

## 32. 浏览器视频、下载和系统打开方式（2026-12-27）

- 在 LCD2 的 .31 版上通过 HDC 操作系统浏览器，打开 https://yangyachao.com/ 和 /orangepi-5b-ohos7。网页内嵌视频画面随时间变化。直接打开 /videos/orangepi-oh7.mp4 后点击播放，拖动进度条能继续播放到 00:23。
- 从视频菜单下载到 Download/com.ohos.browser/orangepi-oh7.mp4。下载日志显示 1077057/1077057，文件与 yyc-pc 另行请求的站点文件逐字节一致，SHA-256 为 19d15054ab17a6f467d97f698ede9186f626ef22d25785f52a71fc48ee69de8f。
- .31 的浏览器下载管理点击打开提示失败。系统匹配到图库和媒体播放器，但 SceneBoard 模式下的 GetSelectorDialogWantCommon 默认查询应用商店，设备未配置该服务，报 QueryAppGalleryBundleName failed、GetSelectorDialogWant failed、2097167。临时设置 abilitymanagerservice.support.appgallery.selector=false 后，授权系统 amsdialog 查询应用列表，选择媒体播放器，确认本地 MP4 进度和画面变化。
- .32 在 scripts/sceneboard/readback.py 的 LCD2_PARAMS 中固化上述开关，由 compose_lcd2.py 注入 /system/etc/param/ohos.para 并校验。沿用内置系统选择器，不强制设置默认播放器。68 个 HAP 与 .31 逐一相同，签名复验通过。镜像位于 yyc-pc 的 ~/opi-fix/scb24/trial26/pad13.img，SHA-256 为 8af3cb55bbf575a63d98007a1ba25c248c5dd4d80ae5e234f13e8b6e382acc84。
- 实机刷写 system 并完整回读，逐字节一致。重启后 selector 参数自动为 false，67 个文件、68 个预装模块验证通过。浏览器下载管理保留原文件，点打开弹出图库和媒体播放器，选择媒体播放器后本地文件能继续播放。没有测试 555.6 MB 固件下载、断点续传和 DRM 视频。
- 屏幕录制须正常完成开机引导。旧版升级后首次设置标志未写，日志 isOobeState 为 true。按用户同意完成原版开机向导，保留简体中文、中国和当前网络，关闭可选应用推荐。未直接修改设置数据库。
- 系统录屏服务和 Win+Shift+R 两种启动方式均已实测，左上红点停止，两次共生成两个 MP4。首段 SVID_20261227_093529_1.mp4 在图库可播放。实测 1280×800、H.264、223 帧、15.78 秒，平均约 14.1 fps，AAC 音轨静音，本段未播放有声内容。桌面和计算器方向正确。桌面上游图标进入 SelectWindowAbility 后白屏，控制中心可选列表缺少 toggle_screen_recorder。

## 33. LCD2 SceneBoard 实机迁移和控制中心录屏（2026-12-27）

- 当前版本 opi5b.20261227.35-lcd2-scb-dev。yyc-pc 的 ~/opi-fix/scb24/trial26/pad17.img 为 system 分区镜像，2097152000 字节，SHA-256 为 0fa0d777128aae31ca4c44b7ea49b6d582d3cb4c165e995fce927b8e7375fe21。开发签名，仅供开发板验证。
- OH7 的 applications/standard/hap/sceneboard 在 9735e3135a25677c5f2ef0c3d51c2f7e5cd6cccb 提供 26 个包的 30 个模块。镜像内这 30 个模块与上游逐字节一致，包括原版设置和计算器。另有平板输入法和控制中心资源包。浏览器、录屏和输入法没有独立 SceneBoard 版。经典 Launcher、SystemUI 未注册也未运行。
- .33 经 MaskROM 写入 system 并完整回读。首次资源包缺图标，.34 补图标后受语言资源覆盖，.35 同时覆盖基础和各语言的 toggle_data_all，加入原有 toggle_screen_recorder。scripts/sceneboard/recorder/build.py 构建纯资源包 TabletToggles.hap，无执行代码。录屏授权弹窗指向 com.ohos.sceneboard 的 com.ohos.sceneboard.systemdialog。
- .34 和 .35 通过 HDC 更新资源包及版本参数，写入后同步并重启。最终根分区只读。未对 .35 做整分区回读。板上 /system/app 的 69 个 HAP 与 pad17.img 提取件逐一校验一致，check_registry.py 核对 63 个包的 69 个模块通过。三次软件启动均进入 SceneBoard，未测试物理断电冷启动。check_lcd2.sh 复核 69 个关键文件、内置选择器、授权弹窗、资源包启用状态和 1280×800 桌面及输入方向。
- 录屏方法为右上角下拉，点深色模式右侧的「屏幕录制」，左上角红点停止，到图库回放。此板已添加并验证重启后保留。新设备完成开机向导后如未显示，点控制中心编辑，展开下方加号，添加屏幕录制并勾选保存。也可用 Win+Shift+R。桌面图标直接打开 SelectWindowAbility 仍白屏，未改写上游应用。
- 控制中心实录桌面、计算器、设置和键盘。样片 SceneBoard-LCD2-35-record.mp4 共 3155602 字节，H.264 1280×800，视频 21.65 秒，284 帧，平均 13.1 fps。全片解码通过，时间戳递增。此段无声，另录浏览器播放的 623 Hz 测试音并从音轨检出同频峰值，确认系统内录，未测麦克风。
- 实测计算器悬浮窗、与设置上下分屏、拖动分隔条、退出分屏、通知、最近任务、锁屏解锁、音量及亮度调节后恢复。文件管理、时钟、浏览器、备忘录、媒体播放器、日历可打开，IWS 到登录页。分屏时键盘可能挡住部分内容，可点收起。实机操作通过 HDC 完成，发布前仍需物理断电、手指触控及 MX Anywhere 3S 睡眠回连复验。

## 35. LCD2 .36 修复 IWS 背景图和跨网络漫游断线（2026-12-27）

- .35 上覆盖重装 IWS 1.0.2 后仍报 9001005。安装包与本地签名包一致，内部 background.png 和 main.webp 均与源码一致。模块路径为空时，ArkUI 拼出 /，误判成已解包目录，导致查找磁盘上的 rawfile 失败。rawfile.patch 使资源适配器在有 HAP 的情况下排除根目录，保留有效解包路径。未改 IWS 代码或清除数据。
- 原 Wi-Fi 日志出现 DualBandSelector 选中其他 SSID、StartConnectToBssid、15 秒后 DealApRoamingStateTimeout，随后板端主动断开并重连。连续发生时每轮约 24 秒，期间也有长时间稳定连接。wifi_roam.patch 在优选 5 GHz 时按当前网络编号、SSID 和密钥管理方式过滤候选，发起切换前复核当前网络编号及 SSID。不同名称的 5 GHz 网络需手动选择，此限制仅作用于这一路自动漫游。
- 在 SceneBoard 分支运行 scripts/setup.sh 时应用两个补丁。增量编译 arkui/ace_engine/libace_compatible.z.so 和 communication/wifi/libwifi_manager_service.z.so，然后按第 31 节流程运行 compose_lcd2.py。yyc-pc 上 ~/opi-fix/scb24/trial26/pad18.img 的 SHA-256 为 0ed2451bee0d2736f2dfc86ec0b2335a40a1a2eae864acc805cf8ae5efafa39e。离线回读和 e2fsck 通过。实机通过 HDC 更新两库和 ohos.para，串口重启，未整分区重刷。开发板 restorecon 命令不可用，SELinux 为 Permissive，未验证强制模式。重启后根分区只读，71 个文件匹配镜像，63 个包的 69 个模块注册通过。
- 登录页、主页、泵房均恢复背景图，图表和 3D 模型可见，切后台返回后仍在线。两次读取泵房页面，三路流量从 6.60、4.60、2.63 变为 6.20、5.10、2.40 m³/h。首次联网后短测未再出现上述漫游超时，仍需长时间观察，并实测同名双频热点切换。


## 2026-12-28 · 计算器默认横屏科学计算模式与源码维护（.44）

- **上游源码**：`openharmony/applications_calculator`，固定修订 `e9d89020de9bcebc7b25217933f0af7bb40d2b09`，通过 `scripts/sceneboard/calculator.xml` 写入 OpenHarmony 构建树的 `.repo/local_manifests/calculator.xml`，检出路径为 `applications/standard/calculator`。
- **本仓维护位置**：
  - 补丁：`patches/04_apps_ui/applications_calculator.patch`（`18.0.0.116` / `180000116`）
  - Local manifest：`scripts/sceneboard/calculator.xml`
  - 签名成品包：`scripts/sceneboard/lcd2/Calc_Demo.hap`（SHA-256 `5603aad50fc204adfc06bc3be3638a4c2b4ec6ff5a610d3cb1bd56305ab0c6e5`，保留上游证书链与 profile）
  - 本地开发目录：`apps/applications_calculator/`（已加入 `.gitignore`，避免嵌套 `.git` 与构建缓存入库）
- **主要改动**：
  1. `CalculatorAbility.ets`：平板启动请求 `window.Orientation.LANDSCAPE`；新增 `avoidAreaChange` 动态监听与 `getWindowDecorHeight()` 读取；修复 `unRegisterWindowCallBack` 解绑空回调的问题。
  2. `main.ets`：`scienceFlag`、`isScienceMode`、`showSciencePanel` 默认改 `true` 并在 `aboutToAppear`/`onPageShow` 同步；平板支持横屏原地切换科学 ↔ 标准模式；顶部不再在 `floatingOrSplit` 下强行归零，悬浮窗按装饰条高度（回退 `36 vp`）避让关闭键并重算内容区高度。
- **复现与重编**：

```sh
git clone https://gitcode.com/openharmony/applications_calculator.git apps/applications_calculator
git -C apps/applications_calculator checkout e9d89020de9bcebc7b25217933f0af7bb40d2b09
git -C apps/applications_calculator apply ../../patches/04_apps_ui/applications_calculator.patch
# 使用 DevEco Studio / hvigorw 构建 phone@default (release) 后，
# 按 scripts/sceneboard/panel_layout.py 同样的证书链与 profile 用 hap-sign-tool.jar 重签。
```

- **注意事项**：升级已有设备若此前持久化过 `scienceFlag=false`，需手动切换一次科学模式或清理计算器应用数据后生效；分屏模式下左侧科学键字号偏小与分屏浅色状态栏文字颜色为已知待优化项。
