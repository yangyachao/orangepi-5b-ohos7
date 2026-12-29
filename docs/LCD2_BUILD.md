# Orange Pi 5B · LCD2 SceneBoard 全量包

`.46` 使用 `yyc-pc:~/ohos7` 的平板编译树。当前实机测试基线为 `.46` 全量包。`OPI_RELEASE` 指向 `~/opi-fix/v46`，只用于核对产物，打包不读取历史包。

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
- 从本次产品原生 `system.img` 合成平板系统，校验 70 个模块（含 `com.ohos.ohcast/OHCast.hap`）、50 项关键系统文件（含 `libsharing_service.z.so` / `libsharing_network.z.so`）和首次引导默认值。签名应用和预装策略位于 `scripts/sceneboard`。
- 从 `packages/phone/vendor` 的独立副本生成 `vendor.img`。合入重编的 `libwpa.z.so`、随内核编译并 strip 的 `bcmdhd.ko`（`101.10.591.68.32`）与 `dhd_static_buf.ko`、小写 `nvram_ap6275p.txt` 以及 `third_party/alsa-lib/src/conf` 下的 79 个配置，使用产品原生镜像工具及权限配置，执行文件系统检查并逐文件回读。上游文件数量变化时需复核清单。无线投屏适配与 GNOME 接收端测试方法另见 `docs/MIRACAST_WFD.md`。
- 反向解包比对 13 个输入文件及外层引导文件。仅在脚本成功退出且 `SHA256SUMS` 含 14 条并全部通过后使用产物。全量包含 userdata，刷写会覆盖用户数据。

## 服务器部署和回归

部署时保持 `scripts/lcd2/`、`scripts/sceneboard/`、`scripts/pack_update_img.sh` 的相对位置。服务器根目录 `~/opi-fix` 中的三个快捷入口链接至 `scripts/lcd2/`。旧 `build-tools` 仅供旧版复核。在 macOS 或 Linux 执行 `bash scripts/tests/lcd2_pack.sh` 可用临时目录测试选取分区、拒绝覆盖及拒绝旧包回退，不访问开发板。实际镜像构建仍在 Linux 编译机上执行。

上板后先核对 `const.product.incremental.version` 和 `uname -a`，再运行 `aplay -L` 和 `arecord -L`，确认不设置环境变量也能列出 rockchipes8388。另需实际播放和录音、冷启动 Logo、触控、首次引导及重启回归。

## .46 实机回归（2026-12-29）

原 Orange Pi 5B 经串口进入 MaskROM，刷入 `opi5b.20261229.46-lcd2-scb-dev` 完整包，覆盖 userdata。启动前按镜像长度逐字节回读 11 个分区，全部一致。启动后 84 个文件匹配，两个 Wi-Fi 模块均已加载。用户确认首次欢迎页自动出现并手动完成。已恢复 GL-MT3600BE-9de，HDC 与外网连通，IWS 登录页正常，未登录业务系统。

- 产物位于 `yyc-pc:~/opi-fix/v46/update.img`，SHA-256 为 `1b7d69b03c988b17343f79259bc7a1aee5b3d822f95b22b41c2c967b7abb3814`。验证记录见 `~/opi-fix/work46/` 下的 verify.log、check46.log、rt1.log、rt2.log、decoded1.txt、decoded2.txt、can3.txt 和 cancelled3.txt。
- 补齐内核构建依赖和模块输出，修复 OHCast NAPI 回调生命周期、M7 回复前误报成功、建组无法取消及设备标识明文日志。已重签 OHCast 并更新校验值。13 项 Python 测试、OHCast IPC 测试和模拟 NAPI 的 1000 轮 ASan 并发测试通过。

投屏实测见 [Miracast 回归记录](MIRACAST_WFD.md#46-regression)。

## .45 实机回归（2026-12-28）

使用提交 `8604885` 对应的构建流程及现有编译产物生成 `opi5b.20261228.45-lcd2-scb-dev`。本次刷写的 `update.img` SHA-256 为 `ee772c7e64337d7e853b21dd6d80e0bd0790860096d114495945e36aa0627aa9`。

- 全量刷写覆盖 userdata。首次启动前按镜像长度回读 11 个分区，逐字节一致。bootctrl 无独立镜像。
- 首次解锁自动显示欢迎页。完成引导后两次重启均直接进入桌面，Wi-Fi 自动回连。IWS 1.0.2 登录页和背景显示正常，未登录业务系统。
- 77 个系统文件和 63 个包的 69 个模块匹配。17 个应用能打开并获得焦点，部分停在首次提示页。未检测到摄像头设备。
- 首次重启后，联系人快捷方式由占位坐标变为首页第二行第五列，截图中位置未变。第二次重启前后 20 个桌面入口坐标一致。
- 默认 ALSA 配置可枚举 ES8388。直接播放时 audio_host 占用设备，改用 OHAudio 后播放计数持续增加。录音接口按预期返回一秒双声道数据。用户确认蓝牙正常。扬声器听感和麦克风音质待现场确认。
