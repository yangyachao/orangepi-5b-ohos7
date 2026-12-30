# Orange Pi 5B · HDMI SceneBoard 离线构建与验证

## .48 HDMI 预发布包

[下载完整镜像与 SHA256SUMS](https://github.com/yangyachao/orangepi-5b-ohos7/releases/tag/v7.0.0.38-opi5b-hdmi-scb-20261229.48)。本包仅适用于 HDMI0，刷写会清空 userdata。开发测试签名，SELinux 为 Permissive。解压前核对压缩包摘要，解压后在目标目录执行 `sha256sum -c UPDATE.SHA256`。

- 修复版 `update.img` 共 4,039,391,818 字节，SHA-256 为 `a1c5e8b72cf847b5c04aa32a66d6b005af768b61c77f67307feb71ba1a2eaf07`。
- 完整包已解包对比、校验文件系统及 70 个 HAP。窗口管理库与上板修复版一致。实机测试采用初版全量刷写后更新单库的方式，未再次全量刷写预发布包。
- 重新构建时先通过 SceneBoard 模式的 setup.sh 应用 window_focus.patch，重新编译 `window/window_manager/libscene_session_manager.z.so`，再合成镜像。

## 历史候选包（未含焦点组修复）

原始候选包已上板测试，HDMI 重连修复见文末。HDMI0 为唯一启用的板载 HDMI 输出，DSI 屏与对应 GT9xx 触控节点关闭。完整包包含 userdata，刷写会覆盖用户文件、应用、网络设置和蓝牙配对。使用测试签名，仅供开发验证。

- 系统版本为 `opi5b.20261229.48-hdmi-scb-dev`，构建基于 `d9655e9` 的 SceneBoard 版产品输出。
- 编译机上完整包为 `~/opi-fix/hdmi48/candidate1/update.img`，共 4,039,391,818 字节。
- SHA-256 为 `3b035caaf9611f18d5331ad73db5a75bffdd1b5f09a9b63eb7169f850c9cbc37`。
- 同目录 `SHA256SUMS` 覆盖 13 个输入文件和完整包。构建及复验日志在上一级目录的 `build1.log` 和 `final-check.log`。

## 构建条件

先按 [LCD2 构建文档](LCD2_BUILD.md) 生成 .48 的内核、模块、产品分区和 Beta 签名的 SceneBoard 主模块。使用同一套 OpenHarmony 工作树、Podman 容器和 Rockchip 工具。需要保留内核编译产生的 `out/kernel/src_tmp` 和 `out/kernel/OBJ`。打包使用当前编译产物，无需旧版发布镜像。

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
2. 从产品构建结果合成 system 和 vendor。系统物理旋转偏移为 0，使用横向扫描和横屏开机动画。主声卡为 rockchiphdmi0。独立回读 70 个 HAP、79 份 ALSA 配置及 Wi-Fi 模块。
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
