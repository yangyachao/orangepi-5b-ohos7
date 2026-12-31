# Orange Pi 5B · LCD2 SceneBoard 全量包

当前实机基线为 `.48`，`OPI_RELEASE` 指向 `~/opi-fix/v48`，仅用于核对。打包 `.48` 及后续版本前须先按 [SceneBoard 源码构建](#source-build) 准备签名主模块。打包不读取历史包。

## 编译与打包

主机需要已配置的 SceneBoard LCD2 工作树、Podman 镜像 `localhost/ohos7-builder`、`~/rktools/bin` 下的 Rockchip 工具、Python 3、GNU coreutils 和 e2fsprogs。容器内路径保持为 `/home/openharmony`。新源码按仓库构建说明准备，板级设置使用 `bash scripts/setup.sh "$HOME/ohos7" --display lcd2 --sceneboard`，先完成首次产品构建并生成 Ninja 构建图。

在仓库根目录或已部署的 `~/opi-fix` 运行。编译、同步工具和打包要串行执行。

```bash
set -e
source scripts/lcd2/env.sh
scripts/lcd2/ninja-lcd2                       # 无参数时只预览
scripts/lcd2/ninja-lcd2 -j8 kernel images sceneboard_hap
dest="$HOME/opi-fix/candidate-$(date +%Y%m%d-%H%M%S)"
scripts/lcd2/pack-lcd2 "$dest"
(cd "$dest" && sha256sum -c SHA256SUMS)
```

已完成编译时可直接执行打包步骤。打包不会触发源码重编。内核构建已跟踪 make-ohos.sh、defconfig 和两个 Wi-Fi 模块的产出。ninja-lcd2 在显式指定 kernel 时会检查旧构建图并按需重新生成。若修改未被跟踪的设备树文件后 Ninja 仍未检测到变化，可移走生成目录 `~/ohos7/out/kernel/src_tmp/linux-5.10/boot_linux`，重新执行编译并核对日志中的内核目标。不要同时运行另一份构建。

- 从当前产品 `packages/phone/images` 取 11 个文件，包括 `boot_linux.img`、`resource.img`、`userdata.img`。引导加载器等沿用板厂预编译输入。缺少文件、文件为空或目标目录已存在时停止。
- 从本次产品原生 `system.img` 合成平板系统，校验 70 个模块（含 `com.ohos.ohcast/OHCast.hap`）、52 项关键系统文件（含 `libscene_session_manager.z.so` / `libsharing_service.z.so` / `libsharing_network.z.so`）和首次引导默认值。签名应用和预装策略位于 `scripts/sceneboard`。
- 从 `packages/phone/vendor` 的独立副本生成 `vendor.img`。合入重编的 `libwpa.z.so`、随内核编译并 strip 的 `bcmdhd.ko`（`101.10.591.68.32`）与 `dhd_static_buf.ko`、小写 `nvram_ap6275p.txt` 以及 `third_party/alsa-lib/src/conf` 下的 79 个配置，使用产品原生镜像工具及权限配置，执行文件系统检查并逐文件回读。上游文件数量变化时需复核清单。无线投屏适配与 GNOME 接收端测试方法另见 `docs/MIRACAST_WFD.md`。
- 反向解包比对 13 个输入文件及外层引导文件。仅在脚本成功退出且 `SHA256SUMS` 含 14 条并全部通过后使用产物。全量包含 userdata，刷写会覆盖用户数据。

## 服务器部署和回归

部署时保持 `scripts/lcd2/`、`scripts/sceneboard/`、`scripts/pack_update_img.sh` 的相对位置。服务器根目录 `~/opi-fix` 中的三个快捷入口链接至 `scripts/lcd2/`。同步时使用同一提交的整个工具目录，移除旧版 `panel_layout.py` 和 `test_panel_layout.py`。从部署根目录运行以下命令检查签名包和打包入口。旧 `build-tools` 仅供旧版复核。

```bash
set -e
source scripts/lcd2/env.sh
test -s scripts/sceneboard/source_hap.py
manifest="$PWD/scripts/sceneboard/source_hap.sha256"
(cd "$OPI_BUILD/lcd2-sceneboard" && sha256sum -c "$manifest")
bash scripts/tests/lcd2_pack.sh
```

在 macOS 或 Linux 执行 `bash scripts/tests/lcd2_pack.sh` 可用临时目录测试选取分区、拒绝覆盖及拒绝旧包回退，不访问开发板。实际镜像构建仍在 Linux 编译机上执行。

上板后先核对 `const.product.incremental.version` 和 `uname -a`，再运行 `aplay -L` 和 `arecord -L`，确认不设置环境变量也能列出 rockchipes8388。另需实际播放和录音、冷启动 Logo、触控、首次引导及重启回归。

<a id="source-build"></a>

## LCD2 .48 SceneBoard 主模块源码构建与全量实机验收（2026-12-29）

实机基线已升级至 `opi5b.20261229.48-lcd2-scb-dev`（合并自 `feat/sceneboard-source-lcd2` 并合入多包 `apiReleaseType` 一致性修复）。历史基线保留 `~/opi-fix/v47/update.img`。

### 构建与签名

- LCD2 双模式的切换动画由 `/system/bin/hdmi_mode_transition` 绘制。物理模式为 800×1280、`const.window.screen.scan_type=1` 且 `const.window.phyrotation.offset=90` 时，将画布宽高交换成 1280×800，显示节点负责旋转。HDMI 沿用活动模式尺寸。修改补丁后重编 `graphic/graphic_2d/hdmi_mode_transition`，再合成并回读镜像。板上分别运行 `/system/bin/hdmi_mode_transition p` 和 `/system/bin/hdmi_mode_transition t` 可预览两个方向。实际切换用控制中心，单独写 restart 参数不会让旧桌面退出。
- 上游为 `applications/standard/window_scene_board` 的 `5289e9d97514c8ee5dc186f7570870d33caf0b96`。双模式版从 `product/pad` 构建 `phone_sceneboard`，依次应用 `window_scene_board.patch`、`hdmi_pc.patch` 和 `lcd2_pc_rotation.patch`。最后一项仅用于 LCD2，PC 桌面根节点按平板同样的方式读取 `physicalScreenProperty.displayRotation`，将面板的 90° 安装偏移计入旋转。HDMI 继续使用 `--hdmi-pc`，不应用此补丁。6 个 ArkTS/TS 文件处理逻辑横屏、左右分屏、最近任务、旧任务方向归零及控制中心卡片排布。桌面网格和原生 DMS 继续沿用 .47。通知管理和两个主题模块仍使用原版预编译包。
- 在 Mac 仓库根目录运行 `BUILD_HOST=ohos-builder scripts/hap-build/sceneboard-mac.sh /tmp/lcd2-build-48 --lcd2-pc`，将示例中的 `ohos-builder` 换成可通过 SSH 连接的编译机地址或别名。目标目录必须不存在。加 `--upstream` 可另建未打补丁的对照包。脚本按清单从编译机导出指定提交，忽略其未提交文件。需要先在主机上同步清单里的 window_scene_board 仓库。Mac 使用 DevEco、OpenHarmony 26.0.0 SDK 和 APFS 克隆副本，导入编译机系统接口、上游 SDK 补充声明及 5 份 `oh-uni-package.json`（保持 `apiReleaseType` 为 `Beta`，与同包其余 3 个预编译 HAP 一致，避免清空 `userdata` 全量刷机时 BMS 报 `ERR_APPEXECFWK_INSTALL_RELEASETYPE_NOT_SAME` 导致 SceneBoard 未安装与 `user 100` 未激活）。原版和横屏版均编译成功。
- 将生成的 `SceneBoard-unsigned.hap` 传至编译机，使用下列命令签名。原版 HAP 用于核对身份、权限和 `apiReleaseType`。脚本复用原证书链及 profile，并确认签名前后所有输入文件字节一致。签名会生成 .pages.info。请保留原有签名包，先将新包写到独立目录。每次重签可能改变摘要，验签通过后更新仓库的 `scripts/sceneboard/source_hap.sha256`，并将它同步至打包工作目录。

```bash
# 在编译机的仓库根目录执行，IN 指向本次 Mac 生成并已传输的未签名 HAP
set -eu
out="$HOME/ohos7/out/orangepi_5b/lcd2-sceneboard"
stage=$(mktemp -d)
# 双模式使用 product/pad 的权限和组件清单。--hdmi 在此仅选择签名校验规则。
python3 -B scripts/sceneboard/source_hap.py "$HOME/ohos7" "${IN:?}" "$stage/SceneBoard.hap" --hdmi
mkdir -p "$out"
if test -f "$out/SceneBoard.hap"; then cp "$out/SceneBoard.hap" "$stage/previous.hap"; fi
install -m 0644 "$stage/SceneBoard.hap" "$out/SceneBoard.hap"
(cd "$out" && sha256sum SceneBoard.hap) > scripts/sceneboard/source_hap.sha256
```

- 全量合成只接受与清单一致的签名包，缺失或摘要不符时停止。Ninja 的 sceneboard_hap 仍负责基础镜像的预编译输入，最终合成时由源码包覆盖。已移除 panel_layout.py 的字节码改写路径。切换至 .46 旧树时，setup.sh 对窗口管理和计算器使用增量补丁，已验证新树、旧树、重复运行三种情况。

### 离线校验与全量实机验收

- `~/opi-fix/v48/update.img` 共 4,039,391,818 字节，SHA-256 为 `711940b319e264a227a83bda243b5d7309cc7e72e8b1c23f23b070791d658b58`（`system.img`：`c4ef0897b1e1bd9f1b432ea0ea597ab790f7673f4f023a07873e6cf2fa62b77c`；`vendor.img`：`24c96a72534f6a4074c9c7a9a6dc794b5a533d6399a59bfd97ef627018c02727`）。重新解包与 14 项摘要校验通过，`system` 文件系统只读检查、70 个 HAP 的路径/包名/版本校验及 79 份 ALSA 配置回读通过。
- 从 `system.img` 与实机回读的 `SceneBoard.hap` 与横屏签名包一致，SHA-256 为 `28b1d520f123ebccd2871a20e80e2f9fc4921c15625823cbcff3e29b30568d79`（`md5sum` `26e5bfb295595e4f4e5f84b6a3e2dfe3`）。其中 `modules.abc` 与编译输出逐字节相同，SHA-256 为 `ddaba964873aeee3c4c01f487d52994ea4ac57ee0bcb7737ede4406a64fe186f`。构建使用 SDK `26.0.0.38 Beta`（与原包 `26.0.0.35 Beta` 及同包其余 3 份 HAP 同为 `Beta`），ABC 版本均为 `13.0.1.0`。
- 单元测试 14 项（含 `apiReleaseType` 失配拒绝测试）、预装策略测试 2 项及打包脚本测试通过。全局搜索按当前安排搁置。
- **全量刷机实机回归（清空 `userdata`）**：经 Rockchip Loader 全量写入 `~/opi-fix/v48/update.img` 并串口自动恢复 Wi-Fi 后首启直入锁屏与首次引导；版本 `opi5b.20261229.48-lcd2-scb-dev`，`aplay -L` 枚举 `rockchipes8388`，DMS Server/Client 均为 `Rotation=0` / `DisplayOrientation=1 (LANDSCAPE)`；完成首次引导后确认 8×4 桌面网格（`DESKTOP_LAYOUT_INFO` `column=8, row=4`）、源码编译控制中心布局、浏览器/备忘录/文件管理/日历/IWS 均为正立 `1280×800`、设置与横屏软键盘（`1280×356`）、计算器全屏科学模式；通过一步分屏手势完成「计算器 + 时钟」左右分屏（计算器自动切普通标准模式 `[0,0,636,800]`，时钟 `[644,0,636,800]`）并在 3×2 最近任务中恢复分屏对（注：上游 `5289e9d9` 已移除桌面图标长按 `startSplitFromIcon` 菜单项，分屏走一步分屏手势）；无线投屏验证同意弹窗、开启蓝牙、关闭重开无白板回归，并对 Linux GNOME 临时接收端完成 P2P 建组、RTSP `PLAY OK`、连续 3 次 M16 心跳、1080p 解码帧目视核验与断连清理；全程 `SceneBoard` / `OHCast` / `sharing_service` 零崩溃。

## .46 实机回归（2026-12-29）

原 Orange Pi 5B 经串口进入 MaskROM，刷入 `opi5b.20261229.46-lcd2-scb-dev` 完整包，覆盖 userdata。启动前按镜像长度逐字节回读 11 个分区，全部一致。启动后 84 个文件匹配，两个 Wi-Fi 模块均已加载。用户确认首次欢迎页自动出现并手动完成。已恢复 GL-MT3600BE-9de，HDC 与外网连通，IWS 登录页正常，未登录业务系统。

- 产物位于 `~/opi-fix/v46/update.img`，SHA-256 为 `1b7d69b03c988b17343f79259bc7a1aee5b3d822f95b22b41c2c967b7abb3814`。验证记录见 `~/opi-fix/work46/` 下的 verify.log、check46.log、rt1.log、rt2.log、decoded1.txt、decoded2.txt、can3.txt 和 cancelled3.txt。
- 补齐内核构建依赖和模块输出，修复 OHCast NAPI 回调生命周期、M7 回复前误报成功、建组无法取消及设备标识明文日志。已重签 OHCast 并更新校验值。13 项 Python 测试、OHCast IPC 测试和模拟 NAPI 的 1000 轮 ASan 并发测试通过。

投屏实测见 [Miracast 回归记录](MIRACAST_WFD.md#46-regression)。

## .45 实机回归（2026-12-28）

使用提交 `8604885` 对应的构建流程及现有编译产物生成 `opi5b.20261228.45-lcd2-scb-dev`。本次刷写的 `update.img` SHA-256 为 `ee772c7e64337d7e853b21dd6d80e0bd0790860096d114495945e36aa0627aa9`。

- 全量刷写覆盖 userdata。首次启动前按镜像长度回读 11 个分区，逐字节一致。bootctrl 无独立镜像。
- 首次解锁自动显示欢迎页。完成引导后两次重启均直接进入桌面，Wi-Fi 自动回连。IWS 1.0.2 登录页和背景显示正常，未登录业务系统。
- 77 个系统文件和 63 个包的 69 个模块匹配。17 个应用能打开并获得焦点，部分停在首次提示页。未检测到摄像头设备。
- 首次重启后，联系人快捷方式由占位坐标变为首页第二行第五列，截图中位置未变。第二次重启前后 20 个桌面入口坐标一致。
- 默认 ALSA 配置可枚举 ES8388。直接播放时 audio_host 占用设备，改用 OHAudio 后播放计数持续增加。录音接口按预期返回一秒双声道数据。用户确认蓝牙正常。扬声器听感和麦克风音质待现场确认。
