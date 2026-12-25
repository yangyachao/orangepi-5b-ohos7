# Orange Pi 5B 适配 OpenHarmony 7.0 问题报告与技术交接文档

> **最后更新**：2026-12-23 17:27 (UTC+8)
> **交接对象**：Astra / 后续接手工程师  
> **关联思源笔记**：笔记本 `Orange Pi 5B OpenHarmony 7.0 编译与适配全指南`（ID: `20261218081828-ff2b73v`，已同步至第 16 节 `.19-lcd2` 最新状态）

---

> **当前状态（2026-12-23 17:27）**：已完成 `opi5b.20261223.19-lcd2` 完整全量包与全部 6 项旧接口审查修复，覆盖 10.1" LCD2 显示/触控/鼠标旋转/正向横屏启动画面、ES8388 音频 v2.0、蓝牙服务端能力补齐 + MX Anywhere 3S、经典 WMS `windowStatusChange` 监听派发、SystemUI 现代蓝牙/Wi-Fi API 及图库/设置源码补丁。详见第 16 节。

## 1. 项目概览与当前状态（刷写前）

### 1.1 目标硬件
- **开发板**：Orange Pi 5B U4 V1.1
- **SoC**：Rockchip RK3588S（4×A76 + 4×A55 + Mali-G610 GPU）
- **内存 / 存储**：16 GiB LPDDR4X @ 2112 MHz / 128 GB 板载 eMMC
- **无线模块**：板载 AP6275P（PCIe Wi-Fi 6 + UART 蓝牙）
- **实测外设**：
  - 1080p HDMI 物理触控显示器（USB 触控 `ILITEK ILITEK-TP`）
  - 2.4G 无线键鼠（`MOSART Semi. 2.4G Keyboard Mouse`）
  - CH340G USB-TTL 调试串口（1500000 8N1，连接至编译机 `/dev/ttyUSB1`）

### 1.2 当前进展总览（Status Matrix）

| 模块 / 功能 | 当前状态 | 实测验证说明 |
| :--- | :--- | :--- |
| 系统冷启动 & 1080p HDMI 桌面 | **已真机验证通过** | 约 11.6~14s 冷启动进入 1080p 桌面，Mali-G610 GPU 加速 + WebView 正常 |
| USB 触摸屏（`ILITEK-TP`） | **已真机验证通过** | 接好触控线启动后，滑动、点击、开应用正常 |
| 触控开应用 / 移动鼠标防闪屏 | **已真机验证通过** | `hdi_drm_composition.cpp` 恢复同步提交 `DRM_MODE_ATOMIC_ALLOW_MODESET` + 全图层统一 `COMPOSITION_CLIENT` |
| 鼠标指针显示与平滑移动 | **已真机验证通过** | `drm_device.cpp:217` 恢复 `DRM_MODE_CONNECTED` 过滤，HDMI 拿回 `screenId=0`，指针显示平滑 |
| 锁屏 & 电源键 / 触控 / 鼠标唤醒 | **已真机验证通过** | `power_interface_impl.cpp` 拦截 BL31 S3 深度休眠死锁 + `power_config` 调优 |
| 设置 → 关于设备 软件版本号 | **已真机验证通过** | 已修正为 `OpenHarmony 7.0.0.38`（原为 `5.0.2.126`） |
| **AP6275P Wi-Fi 扫描与连接** | **已真机验证通过** | 打通 OH 7.0 HDI Chip 2.0 + `libwifi_hal_default.z.so`（nl80211），实测扫出 **23 个热点** 且用户确认 Wi-Fi 连接正常 |
| 有线网卡（`eth0`） | **已验证 UP** | `rk_gmac-dwmac` 正常识别并 `UP` |
| **自定义开机画面（凯泉 \| OpenHarmony）** | **未生效（仍显示 8 只小企鹅）** | 已生成素材并刷入 `resource.img`/`boot_linux.img`/`system.img`，但实机仍见 8 只小企鹅，详见 **5.2 节 #14**（已锁定两个重点排查点） |
| **下拉控制中心横屏比例异常** | **根因已定位，待重编 HAP** | 预置竖屏 `SystemUI-DropdownPanel.hap` 硬编码 `720` 基准宽度导致 1080p 横屏放大 `2.67×`，详见 **5.2 节 #15** |
| 蓝牙搜索较慢 | **已工作，待硬件/参数观察** | `blue_host` + `bluetooth_service` 每秒可扫出 15+ 条 BLE 广播，见 **5.3 节** |
| USB Type-C OTG `hdc` | **待排查（可选）** | `fc000000.usb` 已绑定 gadget (`0x2207:0x5000`)，需排查 `&u2phy0_otg` VBUS 检测 |
| 最终单文件 `update.img` 整包 | **待开机画面等收尾后统一封版** | 封版前记得先移出 `packages/phone/system/etc/graphic/*.orig` 再重打干净的 `system.img` |

---

## 2. 源码仓库与版本基线

所有源码均部署在编译主机 **`yyc-pc`**（`ssh yyc-pc`，用户名 `kaiquan`，需 sudo 权限，Fedora Linux 45）的 `/home/kaiquan/ohos7/` 目录下：

| 组件 | 本地路径（`yyc-pc`） | 上游仓库地址 | 分支 / Commit / 备注 |
| :--- | :--- | :--- | :--- |
| **OpenHarmony 主仓 Manifest** | `~/ohos7/.repo/manifests` | `https://gitcode.com/openharmony/manifest.git` | Tag: `OpenHarmony-v7.0-Release` (`2cf9dc1e`) |
| **Orange Pi 5B Board** | `~/ohos7/device/board/orangepi` | `https://gitee.com/OpenHarmony-DG/device_board_orangepi.git` | `ea1d42e` (`update version 5.0.2.126`) |
| **Orange Pi 5B Vendor** | `~/ohos7/vendor/orangepi` | `https://gitee.com/OpenHarmony-DG/vendor_orangepi.git` | `f4f0aaa` (`update install_list.json`) |
| **Rockchip SoC** | `~/ohos7/device/soc/rockchip` | `https://gitcode.com/openharmony/device_soc_rockchip` | `0aa6ba1` (`!448 merge master into master`)；`rk3588s/` 引自 OpenHarmony-DG，其 `hardware/display/src/display_device/` 已升级为 OH 7.0 `rk3588` 协议（原版备份在 `display_device.orig/`） |
| **Orange Pi 5B Linux 5.10 内核** | `~/ohos7/kernel/linux/linux-5.10_rockchip` | `https://gitcode.com/ohos-porting-communities/linux_5.10_opi.git` | `1c5178c0a` (`update`)；原纯上游内核备份在 `~/ohos7/kernel/linux/linux-5.10_rockchip.upstream_backup` |
| **Rockchip 刷机与整包工具** | `~/rktools` | `https://gitcode.com/ohos-porting-communities/rktools.git` | `d79f606`（含 `flashtool/flash.x86_64`、`afptool` v2.31、`rkImageMaker` v2.30、`mk_update_img.sh`） |
| **凯泉 Logo 原始素材** | 本机 Mac ``<brand-media-dir>/`` | 本地项目 `iws-oh` | `logo.png` + `openharmony.png`；合成脚本与预览图保存在对话 scratch 目录 ``<bootlogo-work-dir>`` |

> **关键约定**：在 `yyc-pc` 上修改的源码/配置文件均保留了 `.orig`（或 `.oh7.orig`）原始备份，方便 `diff -u` 审计或回滚。**注意**：`packages/phone/system/etc/graphic/` 下目前残留了 `bootpic.zip.orig` 与 `bootvideo.mp4.orig`，正式封版重打 `system.img` 前请先移到 staging 目录外（如 `~/ohos7/out/orangepi_5b/backup_graphic/`）。

---

## 3. 编译环境与快速增量编译/打包方法

### 3.1 容器与编译宿主信息
- **宿主**：`yyc-pc`（Fedora Linux 45，Podman，SELinux 开启 -> 运行容器**必须**加 `--security-opt label=disable`）
- **构建容器镜像**：`localhost/ohos7-builder:latest`
- **重要避坑原则**：
  1. **绝对不要**轻易跑全量 `./build.sh`（耗时极长），也**不要**跑 `gn gen --check=system`（会扫描 10 万+ 头文件耗 4 分钟且在第三方 curl/musl 报错）。
  2. 如果修改了 `args.gn` / `config.json` 并运行了 `gn gen out/orangepi_5b`（不带 `--check=system`，约 25s），直接运行 `ninja` 可能会因传递性 `.stamp` / `||` order-only 依赖触发重建 13,890 个无关的 `es2panda_lib` 宿主目标！
     - **Mini-Ninja 加速技巧（已实战验证，44 秒编完 81 个 Wi-Fi 目标）**：在 `/tmp/mini_build/build.ninja` 中只引入 `out/orangepi_5b/build.ninja` 的 `pool` 定义、`toolchain.ninja` 顶层 `rule`、以及目标 `.ninja` 文件（剥离无关 `.stamp` 与 `||` order-only 依赖），直接 `-C out/orangepi_5b -f /tmp/mini_build/build.ninja` 定点编出目标 `.so`！

### 3.2 定点增量编译 `.so` 并重打包 `vendor.img` / `system.img`（约 10~20 秒）

```bash
podman run --rm --security-opt label=disable \
  -v /home/kaiquan/ohos7:/home/openharmony \
  -w /home/openharmony \
  localhost/ohos7-builder:latest bash -c '
set -e
# 1. 定点编译目标（按需替换）
/home/openharmony/prebuilts/build-tools/linux-x86/bin/ninja -w dupbuild=warn -C out/orangepi_5b -j16 \
  hdf/rockchip_products/libdisplay_composer_vendor.z.so \
  hdf/rockchip_products/libdisplay_composer_vdi_impl.z.so \
  hdf/drivers_peripheral_power/libpower_interface_service_1.3.z.so

# 2. 同步产物到 staging 目录（示例）
cp -a out/orangepi_5b/hdf/rockchip_products/libdisplay_composer_vendor.z.so \
      out/orangepi_5b/hdf/rockchip_products/libdisplay_composer_vdi_impl.z.so \
      out/orangepi_5b/hdf/drivers_peripheral_power/libpower_interface_service_1.3.z.so \
      out/orangepi_5b/packages/phone/vendor/lib64/

cd /home/openharmony/out/orangepi_5b

# 3. 重打包 vendor.img (~4s)
/usr/bin/env ../../build/ohos/images/build_image.py \
  --depfile gen/build/ohos/images/phone_vendor_image.d \
  --image-name vendor --input-path packages/phone/vendor \
  --image-config-file ../../build/ohos/images/mkimage/vendor_image_conf.txt \
  --device-image-config-file packages/imagesconf/vendor_image_conf.txt \
  --output-image packages/phone/images/vendor.img \
  --target-cpu arm64 --build-variant root \
  --build-image-tools-path clang_x64/thirdparty/e2fsprogs clang_x64/thirdparty/f2fs-tools ../../third_party/e2fsprogs/prebuilt/host/bin ../../build/ohos/images/mkimage

# 4. 重打包 system.img (~5s)
/usr/bin/env ../../build/ohos/images/build_image.py \
  --depfile gen/build/ohos/images/phone_system_image.d \
  --image-name system --input-path packages/phone/system \
  --image-config-file ../../build/ohos/images/mkimage/system_image_conf.txt \
  --device-image-config-file packages/imagesconf/system_image_conf.txt \
  --output-image packages/phone/images/system.img \
  --target-cpu arm64 --build-variant root \
  --build-image-tools-path clang_x64/thirdparty/e2fsprogs clang_x64/thirdparty/f2fs-tools ../../third_party/e2fsprogs/prebuilt/host/bin ../../build/ohos/images/mkimage
'
```

### 3.3 快速重编内核（`boot_linux.img` + `resource.img`，约 19 秒）

```bash
podman run --rm --security-opt label=disable \
  -v /home/kaiquan/ohos7:/home/openharmony \
  -w /home/openharmony/out/orangepi_5b \
  localhost/ohos7-builder:latest bash \
  /home/openharmony/device/board/orangepi/orangepi_5b/kernel/rebuild_kernel.sh \
  /home/openharmony/out/orangepi_5b \
  /home/openharmony/out/orangepi_5b/packages/phone/images \
  /home/openharmony/device/board/orangepi/orangepi_5b \
  vendor/orangepi/orangepi_5b \
  /home/openharmony orangepi orangepi_5b orangepi enable_ramdisk
```

### 3.4 单独重编 `hdf_default.hcb`（当修改 `vendor/orangepi/orangepi_5b/hdf_config/uhdf/device_info.hcs` 时）
使用预置/编出的 `hc-gen` 工具将 `hdf_config/uhdf/hdf.hcs` 编译为 `packages/phone/vendor/etc/hdfconfig/hdf_default.hcb`，再重打包 `vendor.img`。

### 3.5 官方单文件 `update.img` 整包重打包（收尾封版时执行）
使用 `~/rktools` 中的 `afptool` + `rkImageMaker -RK3588`（参考思源笔记文档 `05`）打包 `~/ohos7/out/orangepi_5b/packages/phone/images/` 下全部分区至 `~/ohos7/out/orangepi_5b/packages/phone/release/update.img`，并用 `rkImageMaker -unpack` + `afptool -unpack` 反向逐分区比对 SHA256。

---

## 4. 刷机与串口实时排障方法论

### 4.1 硬件调试串口（CH340G，1500000 8N1）
- **设备节点**：`yyc-pc` 上当前为 **`/dev/ttyUSB1`**（如重新插拔可能变回 `/dev/ttyUSB0`，先 `ls -la /dev/ttyUSB*` 确认，需 `sudo chmod 666 /dev/ttyUSB1`）。
- **后台无阻塞采集进程**：`/tmp/op5b_serial_reader.py`（PID 存于 `/tmp/op5b_serial.pid`），持续把串口原始流写入 `/tmp/op5b_serial_log.txt`。
  - **注意**：不要使用 `pkill -f` 杀串口脚本（易误杀 SSH 自身），统一通过 `/tmp/op5b_serial.pid` 管理。
- **串口交互技巧**：
  - OpenHarmony 默认 `ttyFIQ0` 控制台需要发送回车 `\n` 激活 `console` 服务（`# ` 提示符）。
  - 向串口发送命令并截取干净输出：记录发送前 `/tmp/op5b_serial_log.txt` 的字节偏移，写入命令并等待 1.5~2s 后从偏移处读取新增内容（检索重启后的日志需用 `grep -a`）。

### 4.2 Maskrom 单分区热刷（无需擦除 `userdata`）
开发板进入 Maskrom 模式（按住板上 `MaskROM` 键插 Type-C 数据线到 `yyc-pc`）后：
```bash
FLASH=/home/kaiquan/rktools/flashtool/flash.x86_64
IMG=/home/kaiquan/ohos7/out/orangepi_5b/packages/phone/images

sudo "$FLASH" LD                          # 确认 Vid=0x2207, Pid=0x350b Mode=Maskrom
sudo "$FLASH" DB "$IMG/MiniLoaderAll.bin" # 加载 Loader
# 按需选择以下分区热刷：
sudo "$FLASH" DI -resource "$IMG/resource.img"
sudo "$FLASH" DI -boot_linux "$IMG/boot_linux.img"
sudo "$FLASH" DI -vendor "$IMG/vendor.img"
sudo "$FLASH" DI -system "$IMG/system.img"
: > /tmp/op5b_serial_log.txt
sudo "$FLASH" RD                          # 自动复位重启
```
- 单刷 `vendor.img`（256 MB）仅需约 **11~12 秒**；刷 `resource` + `boot_linux` + `system` 约 **55~65 秒**。

### 4.3 本次实战沉淀的高效排障手法
1. **57s `sysrq` 重启抢救法**：在 `bootevent.samgr.ready`（约 `t=6s`）立刻发 `\n` 唤醒串口 `console`，抢在 4 次崩溃触发 `DoRebootPanic` 前读 `/data/log/faultlog/faultlogger/cppcrash-*`。
2. **精准域级 `hilog` 抓取**：`hilog -r` 清缓冲 -> `hilog -b D -D <domain>` 临时开 Debug（如 `0xD002804` PointerDrawingManager、`0xD001406` RenderService、`0xD001560` WifiFrameWork）-> 触发动作（或用 `/system/bin/uinput -M -m 640 480` 模拟鼠标）-> `hilog -x | grep ...` 精准抓取 -> 恢复 `-b I`。
3. **`hidumper` 注意事项**：在串口 `uid=0` 下直接执行 `hidumper -s 1120` 会返回 `request error`，优先使用 `hilog -x`、`param get`、`ps -ef`、`ifconfig -a`、`/proc/bus/input/devices`。

---

## 5. 完整问题报告与根因/修复清单

### 5.1 已解决并真机验证通过的问题（#1 ~ #13）

| # | 问题现象 | 根因定位 | 修复方案与涉及文件 | 状态 |
| :--- | :--- | :--- | :--- | :--- |
| **1** | OH 7.0 全量编译报错（依赖/白名单/相机/reboot_loader/toybox/hdc/flashd/security_config） | OH 6.0 移植仓直接接入 OH 7.0 构建系统 | 补全 `camera/vdi_impl/v4l2/BUILD.gn`、`startup/reboot_loader/BUILD.gn`、同步 `vendor/orangepi/orangepi_5b/security_config/*.json` 与白名单，裁剪无用组件（保留桌面/HDMI/WebView） | **已验证** |
| **2** | 切换 `linux_5.10_opi` 内核后 Clang 编译失败 | `!CONFIG_HCK` 分支 `lite_hck_code_sign.h` 缺 `#undef` + `CONFIG_WERROR=y` | `kernel/linux/linux-5.10_rockchip/include/linux/hck/lite_hck_code_sign.h` 补 `#undef`；`rk3588s_standard_defconfig` 关 `CONFIG_WERROR` | **已验证** |
| **3** | 内核启动在 `dw_hdmi_qp_bind+0x66c` 空指针崩溃（仅亮红灯无绿灯心跳） | `build_kernel.sh`/`rebuild_kernel.sh` 用旧版 DTS 覆盖了 `linux_5.10_opi` 配套 DTS，缺少 `hdmi@fde80000` 第 2 组 HDCP14 `reg` (`0xfde90000`) | 停止覆盖 `rk3588s.dtsi` / `rk3588s-orangepi-5b.dts` / `rk3588s-orangepi-5-lcd.dtsi` | **已验证** |
| **4** | `TryAddPermissionToKernel ret=1 (-EPERM)` 且 `access_tokenid` 报 `-EINVAL` | `linux_5.10_opi` 的 `access_tokenid.c` 停留在 OH 6.0，拒绝 `pid=1` root 且不兼容 OH 7.0 SPM ioctl | 同步 OH 7.0 主线 `drivers/accesstokenid/access_tokenid.c`（允许 `GLOBAL_ROOT_UID`、未知 ioctl 返回 `-EOPNOTSUPP`、静默 tty `21523` 刷屏） | **已验证** |
| **5** | eMMC 变成 `mmcblk1` 导致 `init.rk3588.usb.cfg` 读 `mmcblk0` CID 失败 | `rk3588-linux.dtsi` 中 `mmc0`/`mmc1` 别名未固定指向 `sdhci` | `arch/arm64/boot/dts/rockchip/rk3588-linux.dtsi` 固定 `aliases { mmc0 = &sdhci; mmc1 = &sdmmc; }` | **已验证** |
| **6** | `foundation` 连续 4 次 `SIGSEGV` 触发 57s `DoRebootPanic` | **上游 OH 7.0 `libselinux` Double-Free Bug**：`build_selinux=false` 时 `label_file.c:1011` `closef()` 释放 `data` 后未置 `rec->data = NULL` | 修复 `third_party/selinux/libselinux/src/label_file.c`（置空 `rec->data`）及 `selinux_restorecon.c` `index == 0` 早退 | **已验证** |
| **7** | 画面永远卡在 8 只 Linux 小企鹅（`failed to get display by id: 0`） | `composer_host` 报错 `[LoadVdiAdapter:114] pointer is null`：OH 7.0 改用 `dlsym` 直接加载 `extern "C"` 符号，旧版 `rk3588s` VDI 为 OH 6.0 接口 | 将 OH 7.0 `device/soc/rockchip/rk3588/hardware/display/src/display_device/*` 同步至 `rk3588s/.../display_device/`（原版备份 `display_device.orig/`） | **已验证** |
| **8** | 鼠标层被丢弃且图层合成打架 | `hdi_gfx_composition.cpp` 把 `COMPOSITION_CURSOR` 交给未实现的硬件，且 ≤4 层走 RGA `ClearRect`+`BlitLayer` | `hdi_gfx_composition.cpp` 强制所有图层走 `COMPOSITION_CLIENT`（Mali-G610 GPU 统一合成）并加 `case COMPOSITION_CLIENT: break;` | **已验证** |
| **9** | 触控打开应用 / 移动鼠标时全屏剧烈黑闪 | 同步自 `rk3588` 的 `hdi_drm_composition.cpp:305` 用了 `DRM_MODE_ATOMIC_NONBLOCK`，与 `GetGemBuffer()` 立刻 `drmModeRmFB()` 冲突导致扫描中删 FB 黑闪 | `hdi_drm_composition.cpp:305` 恢复同步提交 `DRM_MODE_ATOMIC_ALLOW_MODESET` | **已验证** |
| **10** | 锁屏/息屏后无法唤醒（按电源键也不行） | 息屏后写 `mem` 进 `/sys/power/state` 触发 `PM: suspend entry (deep)` -> `BL31` 唤醒时在 `ERROR: Can't wait pll(0xfd812020) lock` 死锁 | 1) `drivers/peripheral/power/interfaces/hdi_service/src/power_interface_impl.cpp` `StartSuspend()` 拦截深度休眠；<br>2) `vendor/orangepi/orangepi_5b/power_config/` 配置 `power_suspend.json` (`action: 0`)、`power_wakeup.json` (`click: 1`)、`power_mode_config.xml` (5 分钟息屏 `300000ms`) | **已验证** |
| **11** | **鼠标看不到指针 / 圆点** | `drm_device.cpp:217` 缺 `connector->connection != DRM_MODE_CONNECTED` 过滤，未接线的 DP/eDP 抢占 `screenId=0`，把 HDMI 挤到 `screenId=1`，而 `PointerDrawingManager` 始终画在 `screenId=0` | `device/soc/rockchip/rk3588s/hardware/display/src/display_device/drm_device.cpp:217` 恢复 `DRM_MODE_CONNECTED` 过滤并移除调试日志 | **已验证** |
| **12** | **Wi-Fi 搜不到任何网络（AP6275P）** | 存在**三层联动问题**：<br>① `wifi_scan_service_impl.cpp:160` `Scan()` 漏判 `GET_WIFI_PEERS_MAC` 权限，导致 `com.ohos.settings` 被拒；<br>② `orangepi_5b/config.json` 沿用旧版 `wifi_feature_with_hdi_chip_supported = false` 且 `device_info.hcs` 缺少 `wifi_chip_device` (`chip_interface_service`)，导致 `RegisterSupplicantEventCallback failed`；<br>③ `drivers_peripheral_wlan_feature_vendor` 默认 `"hardware"` 试图加载不存在的 `libwifi_hal_hw.z.so` | 1) `wifi_scan_service_impl.cpp:160` 补 `GET_WIFI_PEERS_MAC` + `install_list_permissions.json` 给设置预授 `LOCATION`；<br>2) 在 `vendor/orangepi/orangepi_5b/config.json` & `args.gn` 开启 `wifi_feature_with_hdi_chip_supported=true`、`drivers_peripheral_wlan_feature_enable_HDF_NL80211=true`、`drivers_peripheral_wlan_feature_vendor="default"`、`drivers_peripheral_wlan_p2p_name="p2p-dev-wlan0"`；<br>3) 在 `hdf_config/uhdf/device_info.hcs` 添加 `wifi_chip_device` (`libchip_hdi_driver.z.so` / `chip_interface_service`) 并重编 `hdf_default.hcb`；<br>4) 重编并合入 `libwifi_manager_service.z.so`、`libwifi_ap_service.z.so`、`libwifi_scan_ability.z.so`（system）与 `libwifi_hal_default.z.so`（80KB nl80211 原生 HAL）、`libchip_controller_chip_interface_service_2.0.z.so`、`libwifi_hal.z.so`、`libwifi_driver_client.z.so`（vendor）-> **实测扫出 23 个热点并成功联网** | **已验证** |
| **13** | **关于设备软件版本显示 `OpenHarmony 5.0.2.126`** | `device/board/orangepi/orangepi_5b/cfg/etc/param/arm{,64}/ohos.para` 沿用旧版默认值 | 更新为 `const.product.software.version=OpenHarmony 7.0.0.38` | **已验证** |

---

### 5.2 待 Astra 重点排查与处理的问题（#14 ~ #15）

#### #14 自定义开机画面（凯泉 | OpenHarmony）未生效，开机仍看到 8 只小企鹅
- **已完成的工作**：
  - 使用 ``<brand-media-dir>/`{logo.png,openharmony.png}` 合成了适配纯黑底色的 `凯泉 | OpenHarmony` 联合启动图（OpenHarmony 黑色文字反色为 `#F5F8FC` 纯白，凯泉深蓝微提亮，中置细竖分隔线），预览图与生成脚本位于本机 ``<bootlogo-work-dir>``。
  - 已替换 `logo.bmp` & `logo_kernel.bmp`（`1024×600` 24-bit RGB BMP）到 `device/board/orangepi/orangepi_5b/kernel/` 与 `out/kernel/src_tmp/linux-5.10/`，重编并刷入 `resource.img`（`0766a1de...`）与 `boot_linux.img`（`ff6485c7...`，`debugfs` 已确认镜像内包含 `1843254` 字节新版 BMP）。
  - 已替换 `/system/etc/graphic/bootpic.zip`（90 帧 30fps 800×800 渐显呼吸动画）与 `bootvideo.mp4`（3s 1080p H.264），重编并刷入 `system.img`（`7f75dacc...`）。
- **真机现象**：用户反馈重启时**依然只看到小企鹅画面**，未看到凯泉/鸿蒙新 Logo。
- **已初步定位的两条核心线索（建议 Astra 按序核查）**：
  1. **内核阶段被 `CONFIG_LOGO=y` 强行画上 8 只小企鹅**：
     - 核查 `out/kernel/OBJ/linux-5.10/.config` 确认当前开启了 `CONFIG_FRAMEBUFFER_CONSOLE=y` + `CONFIG_LOGO=y`（`CONFIG_LOGO_LINUX_CLUT224=y`），且 `extlinux.conf` 未加 `logo.nologo`。
     - 串口日志显示 `[ 3.629231] Freeing drm_logo memory: 7208K`：也就是说 U-Boot 加载了 `logo.bmp`，但在 HDMI 显示器冷启动握手亮屏（约 3~4 秒）前，Linux `fbcon` 就已经用 8 只小企鹅覆盖了帧缓冲！
     - **排查/修复方向**：在 `device/board/orangepi/orangepi_5b/kernel/config/rk3588s_standard_defconfig` 关闭 `CONFIG_LOGO`（或同时在 `make-ohos.sh` / `remake-ohos.sh` 的 `extlinux.conf` 内核参数加上 `logo.nologo vt.global_cursor_default=0`），并确认 U-Boot 的 `resource.img` 分区中打包进去的 `logo.bmp` 格式是否被 Rockchip U-Boot BMP 解析器接受（例如检查是否需要 RLE / 8-bit 还是 24-bit bottom-up BMP，以及串口 U-Boot 阶段有无 `bmp` 报错）。
  2. **用户态 `bootanimation` 阶段（`t=8.71s ~ 11.62s`）疑似未渲染新版 `bootpic.zip`**：
     - 串口确认 `bootanimation`（pid 643）在 `t=5.84s` 启动、`8.71s` `started`、`11.62s` `finished`、`14.15s` 退出码 `0`。
     - 对比 `zipinfo` 发现：**原版 `bootpic.zip.orig` 包含显式的 0 字节目录项 `OH_bootAni compressed/`（stored）**，而我们用 Python `zipfile` 生成的 `bootpic.zip` 没有单独写入目录项！此外还需确认 `BootPicturePlayer` 是否对 `OH_bootAni_00000.jpg` 的路径遍历、JPEG 编码（baseline vs progressive）或 `config.json` 换行符（CRLF vs LF）敏感，以及系统当前走的是 `bootpic.zip` 还是 `bootvideo.mp4` 路径。
     - **快速验证命令**（串口直接测试，无需重刷）：
       - 重启后立刻执行 `hilog -x | grep -iE "bootani|bootpic|bootvideo|BootPicture|BootVideo"`；
       - 或在系统起来后直接观察 `/system/etc/graphic/` 权限和手动跑一次 `/system/bin/bootanimation` 看 `hilog` 报错。

#### #15 下拉控制中心横屏比例异常（超大截断）
- **真机现象**：在 1920×1080 横屏显示器上下拉控制中心，WLAN / 蓝牙卡片巨大且底部被截断（图见会话附件 `media_1797571332108_e1de8554.jpg`）。
- **已确认根因**：
  - 系统 DPI（`160`）本身完全正常（桌面图标、设置页面比例正常）。
  - 根因是 OpenHarmony 预置的竖屏手机版 `applications/standard/hap/SystemUI-DropdownPanel.hap`，对应源码 `applications/standard/systemui/product/phone/dropdownpanel/src/main/ets/pages/common/StyleManager.ts` 硬编码了 `STANDARD_DISPLAY_WIDTH = 720`，按 `rect.width / 720` 等比缩放所有卡片——在 1920 横屏上直接被放大了 **`1920 / 720 = 2.67 倍`**！
- **修复方向**：
  - 使用 DevEco Studio / Hvigor 修改 `StyleManager.ts`（改为以 `Math.min(rect.width, rect.height)` 为基准，或改用平板/PC 形态 `product/pc/controlpanel`），重新编译并系统签名 `SystemUI-DropdownPanel.hap`，替换 `packages/phone/system/app/com.ohos.systemui/SystemUI-DropdownPanel.hap` 后重打包 `system.img`。

---

### 5.3 其他待观察 / 可选优化项

1. **蓝牙搜索偏慢**：
   - 实时 `hilog` 证实 `blue_host` + `bluetooth_service` 正常工作，每秒可收到 15+ 条 BLE 广播（`GapRecvLeExtendedAdvertisingReportEvent`）。
   - 原因：经典蓝牙 Inquiry 协议单轮默认约 10.24 秒、设置页会过滤无名 BLE 设备，且当前黑色 IPEX 贴片天线藏在金属外壳内部有信号衰减。建议移出天线实测。
2. **USB Type-C OTG `hdc` 通道（可选）**：
   - `/config/usb_gadget/g1/UDC` 已绑定 `fc000000.usb`（`0x2207:0x5000`），`dr_mode = "peripheral"`，曾报 `not attached`。如需免串口 `hdc`，排查 `rk3588s-orangepi-5b.dts` 的 `&u2phy0_otg` `rockchip,typec-vbus-det` / `extcon`。
3. **日志降噪（非阻塞，可选）**：
   - `display_buffer_vdi_impl.cpp` 的 `RegisterBuffer`/`SetMetadata`/`GetMetadata` 返回 `DISPLAY_NOT_SUPPORT (-5)` 在 `render_service` 中打印冗余错误日志，不影响显示与性能。
4. **封版清理与最终整包 `update.img`**：
   - 待 #14（及按需 #15）解决后：
     1. 将 `packages/phone/system/etc/graphic/{bootpic.zip.orig,bootvideo.mp4.orig}` 移出 `packages/phone/system/`；
     2. 重打包干净的 `system.img`；
     3. 用 `~/rktools` 重新打包官方单文件 `~/ohos7/out/orangepi_5b/packages/phone/release/update.img`、两个 `.tar.gz` 发布包及 `SHA256SUMS`，并反向 `unpack` 核验所有分区 SHA256。

---

## 6. 当前分区镜像与修改文件索引（`yyc-pc`）

### 6.1 当前开发板已刷入并运行的分区镜像（`~/ohos7/out/orangepi_5b/packages/phone/images/`）

| 分区镜像 | 大小 | 构建时间 | SHA256 | 说明 |
| :--- | :--- | :--- | :--- | :--- |
| `resource.img` | 3.8M | 12-18 13:41 | `0766a1ded7fd7ce4e4dbce9bdc41be7cce40b0cf78a51f0bdb54fe7f936eb57a` | 已刷机（含新版 `logo.bmp`，受 #14 影响待查） |
| `boot_linux.img` | 64M | 12-18 13:41 | `ff6485c7d43436f017bd439a87f4643cf6cc89428a36e63b8914690c25e16bb3` | 已刷机（含新版 `logo.bmp` & `logo_kernel.bmp`） |
| `system.img` | 1.5G | 12-18 13:41 | `7f75dacc8824b60b820789469af6b97b8b71697d9da950afbae44e81ad842b9d` | **已刷机验证**（含 #12 Wi-Fi 权限+HDI服务 + #13 版本号 `7.0.0.38` + 新版 `bootpic.zip`/`bootvideo.mp4`；注意残留 2 个 `.orig` 待清理） |
| `vendor.img` | 256M | 12-18 13:45 | `ffaf7639c6dff3f1de48ef5fbed2ae3f331b2c5a6e9a0a342a9ade84d9582245` | **已刷机验证**（含 #8/#9 防闪屏 + #10 防休眠死锁 + #11 鼠标 `screenId=0` + #12 `hdf_default.hcb` & `libwifi_hal_default.z.so` nl80211 全栈） |

### 6.2 全部修改文件清单（均保留对应 `.orig` / `.oh7.orig` 备份）

- **内核（`~/ohos7/kernel/linux/linux-5.10_rockchip/`）**：
  - `arch/arm64/boot/dts/rockchip/rk3588-linux.dtsi`
  - `arch/arm64/boot/dts/rockchip/rk3588s-orangepi-5b.dts`
  - `arch/arm64/kernel/traps.c`
  - `drivers/accesstokenid/access_tokenid.c`
  - `include/linux/hck/lite_hck_code_sign.h`
- **Board / SoC（`~/ohos7/device/`）**：
  - `board/orangepi/orangepi_5b/BUILD.gn`
  - `board/orangepi/orangepi_5b/camera/vdi_impl/v4l2/BUILD.gn`
  - `board/orangepi/orangepi_5b/startup/reboot_loader/BUILD.gn`
  - `board/orangepi/orangepi_5b/cfg/etc/param/arm/ohos.para` & `arm64/ohos.para`
  - `board/orangepi/orangepi_5b/kernel/{build_kernel.sh,rebuild_kernel.sh,make-ohos.sh,remake-ohos.sh,patch_hdf.sh}`
  - `board/orangepi/orangepi_5b/kernel/config/rk3588s_standard_defconfig`
  - `board/orangepi/orangepi_5b/kernel/{logo.bmp,logo_kernel.bmp}`（原版备份 `.orig`）
  - `soc/rockchip/rk3588s/hardware/display/BUILD.gn`
  - `soc/rockchip/rk3588s/hardware/display/src/display_device/{drm_device.cpp,hdi_drm_composition.cpp,hdi_gfx_composition.cpp}`（整个原 OH 6.0 目录备份在 `display_device.orig/`）
- **Vendor 配置（`~/ohos7/vendor/orangepi/orangepi_5b/`）**：
  - `config.json`（+ `out/orangepi_5b/args.gn` 同步 Wi-Fi HDI Chip 2.0 开关）
  - `hdf_config/uhdf/device_info.hcs`（新增 `wifi_chip_device` -> 重编 `hdf_default.hcb`）
  - `power_config/{power_suspend.json,power_wakeup.json,power_mode_config.xml}`
  - `preinstall-config/install_list_permissions.json`
  - `security_config/{critical_reboot_process_list.json,high_privilege_process_list.json,sanitizer_check_list.gni}`
- **系统框架 / HDI 修复（`~/ohos7/`）**：
  - `third_party/selinux/libselinux/src/label_file.c`
  - `base/security/selinux_adapter/framework/policycoreutils/src/selinux_restorecon.c`
  - `drivers/peripheral/power/interfaces/hdi_service/src/power_interface_impl.cpp`
  - `foundation/communication/wifi/wifi/services/wifi_standard/wifi_framework/wifi_manage/wifi_scan_sa/wifi_scan_service_impl.cpp`

---

## 7. 上轮交接清单（历史记录）

1. **优先解决 #14（开机画面仍见 8 只小企鹅）**：
   - [ ] 关闭内核 `CONFIG_LOGO`（`rk3588s_standard_defconfig`）并在 `extlinux.conf` 加上 `logo.nologo`，检查 U-Boot 串口日志确认 `logo.bmp` 是否在 U-Boot/DRM 阶段正确加载；
   - [ ] 通过串口抓 `bootanimation` 的 `hilog`，定位为何 `t=8.71s~11.62s` 未显示新版 `bootpic.zip`（重点核查 zip 目录项 `OH_bootAni compressed/`、JPEG 编码与 `bootvideo.mp4` 优先级）；
   - [ ] 移走 `packages/phone/system/etc/graphic/*.orig` 备份文件。
2. **按需评估 #15（下拉控制中心横屏比例）**：
   - [ ] 如需完美横屏控制中心，使用 DevEco Studio 重编并签名 `SystemUI-DropdownPanel.hap`（修改 `StyleManager.ts` 缩放基准或改用 `product/pc/controlpanel`）。
3. **最终封版打包与归档**：
   - [ ] 全部确认无误后，使用 `~/rktools` 重新打包官方单文件 `release/update.img`、两份 `.tar.gz` 发布包及 `SHA256SUMS`，并反向 `unpack` 逐分区核验 SHA256；
   - [ ] 将最终封版 `update.img` 的 SHA256 回填至思源笔记 `Orange Pi 5B OpenHarmony 7.0 编译与适配全指南`（`20261218081828-ff2b73v`）文档 `01` 与 `05`。

## 8. 2026-12-18 横屏与系统应用修复（opi5b.20261218.01）

本节更新第 7 节的交接状态。前文镜像哈希为上一轮基线。系统仍显示 OpenHarmony 7.0.0.38，增量版本变化用于触发 BMS 的升级扫描。

- 开机画面。实拍 8 只企鹅对应 Linux fbcon 按 CPU 数绘图。板级 kernel/brand.ppm 由既有 logo.bmp 去黑边并转为 224 色以内的 P3 格式，全量和增量内核脚本均将其复制到临时内核的 logo_linux_clut224.ppm。extlinux 传入 `fbcon=logo-count:1,logo-pos:center`。OH 启动阶段原配置同时指定视频和图片，BootAnimationOperation 优先视频。本版将 sys_prod 的 bootanimation_custom_config.json 改为图片序列与原有声音，移出 system 中的旧备份文件。
- 横屏控制中心。phone_dropdownpanel 在 1080p 下最大宽度 960 vp，WLAN 与蓝牙双列，快捷键随宽高排 4～6 列，内容可滚动。保留竖屏逻辑，未改 DPI。
- 状态栏。原 ClockIcon 依赖事件，本版增加整分钟定时刷新、重新可见时刷新和组件退出时回收计时器。联网校时使用系统 time_service，板端已读到 persist.time.auto_time=ON 和 Asia/Shanghai。
- 浏览器。修复前 wlan0 已有地址，域名解析和公网 ping 正常。旧预装清单指向不存在的 com.ohos.nweb。改为 com.ohos.arkwebcore，按 Dayu210 配置补齐与实际 ArkWebCore 签名一致的能力项。
- 输入法。修改 applications/standard/app_samples/code/Solutions/InputMethod/KikaInput。参考用户提供的华为平板横屏截图，宽屏按键使用百分比宽度、四排 60 vp 键帽、324 vp 面板、字母数字符号切换及光标左右移动。未增加语音或中文词库。关闭示例中记录按键和光标周围文本的调试输出。
- 构建。Mac 端使用 DevEco 随附 Hvigor、隔离的 OpenHarmony SDK 26.0.0.38 与 yyc-pc 的系统 API 声明。SystemUI 构建副本使用 modelVersion 6.0.0，compileSdkVersion 为 26.0.0，target 和 compatible 保持 12。三个 release HAP 已在 yyc-pc 签名并验签，签名证书和 profile 与对应原包一致。Mac 重建脚本与配置备份在 ~/opi-fix/opi-build-files/（脚本已检查语法，未独立复跑）。源码已同步至 yyc-pc，预置包与 staging 同步更新。
- 回退与校验。yyc-pc 的 ~/opi-fix/before/ 保存刷前镜像、HAP 与源文件，~/opi-fix/ 下有 ui.patch、pack.sh、SHA256SUMS 及校验日志。三个分区通过 e2fsck -fn，已从镜像读回对比内核、HAP 和预装清单。未更新 release/update.img。
 
| 本轮分区 | SHA256 |
| --- | --- |
| boot_linux.img | 374b372e9aa2f96e2d0c882699e878ecb73e48d10825d4b3c0afec5c160ce922 |
| system.img | 9514007ffa78f82e0dcd803a96282f53664317727a9a1d75db5be29f3ba91231 |
| sys_prod.img | d5779f301a32011d2cc776d65ccafdd129f17693f228d0097c17ec7e7348c490 |

### 刷写与验收结果

- 仅刷写上表三个分区，保留 userdata、vendor 和 resource。三个分区均返回 Download image ok，复位后 bootevent.boot.completed=true。串口确认单图居中参数、8.39 秒启动动画、11.82 秒结束动画。用户确认联合 Logo 正常且不再见企鹅，控制中心、键盘、顶部时间及网页正常。
- BMS 已识别 com.ohos.arkwebcore，浏览器已映射 libarkweb_engine.so，出现独立 render 进程。冷启动初期系统曾显示 2021 年，HTTPS 证书日期报错。默认 1.cn.pool.ntp.org 有接收超时，板端已设置持久参数 `persist.time.ntpserver=ntp.aliyun.com,ntp.tencent.com,1.cn.pool.ntp.org`。日志出现 ntp updated，板端和编译机时间一致，14:12:47 Chromium 记录 HTTPS 页面 HTTP 200。
- 三服务器设置在本轮刷写后生效。为后续全量构建添加板级 cfg/time/time.para 并仅在 orangepi_5b 选用，GN 格式检查通过。上表 system.img 本身仍是原单服务器默认值。全新清空数据后的校时、断电再启动及最终整包未验证。未修改 HTTPS 证书校验。


---

## 9. 2026-12-18 Rev.3 系统硬伤专项排查、修复与全新刷机验收

本节为最新封版基线（**Rev.3**），在完成全量整包刷机与空数据首启后，通过无线 `hdc` 逐项实机验收通过。

### 9.1 新增解决的 P0 / P1 系统问题

1. **应用安装 `installd` `EXDEV (errno: 18 / code: 9568389)` 修复（P0）**
   - **根因**：`/data/service/el1/public` 首启打 `fscrypt` 策略失败而 `/data/app/el1/bundle/public` 已加密，f2fs 上跨加密上下文调用 `rename()` 返回 `-EXDEV`，导致 `bm install` / `hdc install` / DevEco 一键部署回滚。
   - **修复**：在 `foundation/bundlemanager/bundle_framework/services/bundlemgr/src/installd/installd_operator.cpp` 的 `InstalldOperator::RenameFile()` 中对 `errno == EXDEV` 增加二进制流拷贝 + `fsync` + `chmod` + `unlink`（目录走 `MoveFiles` + `DeleteDir`）兜底，补丁归档于 `patches/02_system/foundation_bundlemanager_bundle_framework.patch`。
   - **验收**：全新刷机后首次执行 `hdc install -r` 安装 `iws-oh`（23 MB）直接返回 `install bundle successfully.`。

2. **OH 7.0 USB 管理器（SA 4201）超时与「设置 → USB 调试」死锁修复（P0）**
   - **根因**：`vendor/orangepi/orangepi_5b/hdf_config/uhdf/device_info.hcs` 沿用 OH 6.0 配置，缺少 OH 7.0 `usb_service` 强依赖的 `usb_device_interface_service` 与 `usb_port_interface_service`（以及 `usb_serial_ddk_service`、`scsi_peripheral_ddk_service`），导致 `WaitUsbdService()` 超时、`LoadSystemAbility(4201)` 失败并在设置 App 触发 `UsbSrvClient::GetCurrentFunctions` 互斥锁 `THREAD_BLOCK_6S`。
   - **修复**：参照 OH 7.0 官方 `rk3568` `device_info.hcs` 补齐 4 个 HDF 设备节点并重编 `hdf_default.hcb`（已推 `vendor_orangepi` `84ee645`）。
   - **验收**：`usb_host` 进程已加载全部 4 个驱动库，`usb_service`（SA 4201）开机自启且 `hidumper -s 4201` 毫秒级响应，`/data/log/faultlog/faultlogger/` 为空（0 崩溃 / 0 卡死）。

3. **`system.img` 分区空间由 1.5 GB 扩容至 2.0 GB（P0）**
   - **根因**：原 `system_image_conf.txt` 限制为 `1610612224`（94% 已满、仅余 96 MB），而 `parameter.txt` 实际为 `system` 预留了 `0x400000` 扇区（2048 MB）。
   - **修复**：将 `vendor/orangepi/orangepi_5b/image_conf/system_image_conf.txt` 扩至 `2097152000`（2.0 GB），`e2fsck -fn` 洁净。
   - **验收**：真机 `df -h /` 为 `1.9G` 总量 / `1.3G` 已用 / **`538M` 可用（73%）**；`/data` 自动扩容至 **111 GB**。

4. **默认全开开发者模式 + USB 调试 + 无线 TCP `hdc`（P1）**
   - **修复**：在 `device_board_orangepi` 的 `arm64/arm ohos.para` 中默认写入 `const.security.developermode.state=true`、`persist.sys.usb.config=hdc`、`const.hdc.secure=0`、`persist.hdc.mode=all`、`persist.hdc.mode.usb=enable`、`persist.hdc.mode.tcp=enable`、`persist.hdc.port=5555`（已推 `device_board_orangepi` `e0f525f`）。
   - **验收**：全新刷机后接入 Wi-Fi（无需任何板端命令），Mac 直接 `hdc tconn <板子IP>:5555` 连接成功。

5. **无电池开发板模拟电量由 `11%` 改为 `100% / Full`（P1）**
   - **根因**：`drivers/peripheral/battery/interfaces/hdi_service/src/power_supply_provider.cpp` 默认模拟电量硬编码 `"11"`，状态栏长期低电且可能拦截 OTA / 后台任务调度。
   - **修复**：改为 `"100"` / `"Full"` 并重编 `libbattery_interface_service_2.0.z.so`（归档于 `patches/02_system/drivers_peripheral_battery.patch`）。
   - **验收**：`hidumper -s 3302 -a "-i"` 返回 `capacity: 100, chargingStatus: 3 (Full), pluggedType: 2 (AC)`，桌面右上角显示绿色 `100%`。

6. **HDMI 音频声卡精确匹配修复（P1）**
   - **根因**：`/proc/asound/cards` 实际声卡名为 `rockchiphdmi0`，而 `alsa_adapter.json` 误写为 `"rockchiphdmi"`，`alsa_lib_common.c` 使用严格 `strcmp` 导致无法命中。
   - **修复**：更新 `vendor/orangepi/orangepi_5b/hals/audio/alsa_adapter.json`，将 `primary` 与新增 `hdmi` 适配器均指向 `rockchiphdmi0`，`es8388` 独立保留（已推 `vendor_orangepi` `84ee645`）。

7. **后台常驻日志刷屏清理（P1）**
   - `foundation/filemanagement/storage_service/.../quota_manager.cpp`：`QuotaManager::GetFileData` 遇到 `ENOENT` 降级为 `LOGD`，消除每 60s `dmesg` 刷屏。
   - `base/startup/appspawn/standard/appspawn_kickdog.c`：检测 `/sys/kernel/hungtask/userlist` 不存在时跳过 10s 定时器，消除每 10s `hilog` 刷屏。
   - `base/tee/tee_client/services/teecd/build/standard/init/teecd.cfg`：移除 `early-fs` 启动项（注：后续如需完全禁止 `boot` 阶段启动，可在 `services` 节点追加 `"ondemand": true`）。

### 9.2 Rev.3 封版镜像与校验和（已发布至 GitHub Release `v7.0.0.38-opi5b-20261218`）

| 产物 | 大小 | SHA256 | 说明 |
| :--- | :--- | :--- | :--- |
| `system.img` | 2.0 GB | `e8dc7b05aec2c9633cd11688740388241216d828b2b8f7b6b2dd679ca9309834` | `e2fsck -fn` 洁净，扩容 2.0 GB + EXDEV 修复 + 默认全开调试 + 日志降噪 |
| `vendor.img` | 256 MB | `fb21f161bc01031ad9395a66e1851c02f608213c9049d6be8e92424e1bed7557` | `e2fsck -fn` 洁净，含 OH 7.0 USB/SCSI HDF + HDMI ALSA + 100% 模拟电量 |
| `update.img` | 3.8 GB | `58dee6220665be62b9578148a6c079f9556bde934da88a6f4ecc9f43dc3e8ba5` | 反向解包逐分区 SHA256 100% 一致，已实机全包刷写验收 |
| `orangepi_5b_ohos7.0_update_20261218.tar.xz` | 554 MB | `dc4e80ea8ac7bf70380fa1f6959a6a36c9c667465f7847e1d00d73c57dcab5b5` | GitHub Release 官方下载包 |

### 9.3 配套鸿蒙应用验证（`iws-oh` `main` `cceb911`）

- 已完成 `iws-oh` 迁移至 OpenHarmony 7.0（SDK 26.0.0），`oh7` 分支已快进合并至 `main` 并清理旧分支；
- 打通沈阳现网 `wss://gis.kaiquan.com.cn:6093` Socket.IO v4 实时泵房遥测（通过 `WebSocketRequestOptions.supportOriginPort: true` 解决 OH `libwebsockets` 剥离端口导致 HTTP 403）；
- 3D 模块升级为 `iws-web` 智慧海岛城市完整模型（合并 20 个 GLB 分包 + 内置 14 层夜景自发光几何体 + 高斯径向路灯光斑），使用纯原生 `@kit.ArkGraphics3D` `Scene` + `FORWARD` 管线 + HDR `BloomSettings` 在 Mali-G610 实机流畅渲染白天/夜景双模式。

## 10. 2026-12-18 平板适配检查点（opi5b.20261218.03）

[主仓库代码 d524754](https://github.com/yangyachao/orangepi-5b-ohos7/commit/d52475405c63a3d51c3bb8b5a7057d16599a8bc5) 基于 af68791。改动集中在 patches/04_apps_ui、prebuilt/hap 与 scripts/setup.sh，板级和 vendor 变更以主仓库补丁交付。Rev.3 发布包未改，本次尚未制作或发布整机镜像。

### 实机结果与版本选择

- 在 Rev.3 上备份并固化了六个 HAP 和 ohos.para。重启后 HDC 恢复，设备类型为 tablet，兼容 default、phone、tablet，Wi-Fi 已连接，IWS 仍注册，未清空用户数据。原件在板端 /data/local/tmp/opi-rev3-backup 和 yyc-pc 的 ~/opi-fix/r3/rev3-originals。回退前先核对版本，按原路径成套还原六包和参数文件、同步后重启。另装的新应用需单独处理。
- 新浏览器 com.ohos.browser 读取 bindWindow-pad，横屏启动。悬浮层曾令浏览器读到 topVp=0，改回原生系统栏窗口后日志为 topVp=26.0。1920×1080 实测状态栏高 26 px，导航窗口 540×40 px 居中。桌面与设置页图标切换明暗，Dock 按图标数收窄。最后一次三包修订经热加载、签名验证和写入校验，尚未再次冷启动。
- 对比 applications/standard/hap 的 9735e31 与 OpenHarmony-7.0-Release 分支 ad83a76。独立状态栏、三键导航、下拉面板、锁屏、音量、系统对话框、桌面未见新版二进制变更。新版有 SceneBoard、通知管理、主题、设置、浏览器、时钟、播放器、提示、更新、音乐及 SettingsData 变更。当前保留经典窗口管理，用独立 SystemUI 源码适配，选用新版设置、浏览器。不能仅凭包名判断交互已经可用。
- 文件管理基于 filepicker 改为宽屏双栏。日历、录音、计算器、新浏览器已在板上另装，补丁加入预装路径。保留原浏览器和计算器，可能有重复入口。未替换底层 ArkWeb。已检查 7 个预置包摘要、6 份补丁反向适用性和脚本语法。完整构建仍需在干净的 v7.0 基线上执行，勿直接在有本地改动的源码树覆盖应用补丁。

### 剩余问题与建议顺序

1. **文件管理热启动**。冷启动能列出目录，按 Home 后重开曾只见桌面。临时可强停 com.ohos.filemanager 后重开。先比对 onForeground、窗口可见性和 RenderService 图层，再查 MainAbility 的窗口回调及重复加载。用桌面图标和最近任务分别往返验证。
2. **系统栏与手势**。冷启动后检查浏览器、设置、键盘弹出、竖横屏往返、锁屏唤醒和深浅壁纸。核对时间是否遵循 24 小时制，顶部下拉、Dock 和三键热区是否冲突。核对设置页与下拉开关的持久化键，验证侧滑返回、上滑回桌面、悬停多任务。当前未验证按壁纸局部亮度自动取色。
3. **系统应用与图库**。首轮 20 个入口有 16 个接受启动，独立蓝牙、dhardwareui、locationdialog、privacycenter 报 10104001。逐个核对 bm dump、预装清单、模块入口和签名，区分无桌面入口的服务。图库已能打开空相册，需导入测试照片验证缩略图、预览与媒体服务。播放器退出时出现 JS 崩溃，先查故障栈及缺失模块。时钟安装报 9568344，查签名和预装授权，保留旧版。新浏览器确认收藏迁移、默认链接和下载后再处理重复入口。
4. **蓝牙鼠标**。MX Anywhere 3S 仍未验证。鼠标切到空闲通道并长按至快闪，同步采集 BLE 广播、设置扫描过滤和 HID over GATT 配对日志。新版设置须复核是否保留原有 BLE 发现逻辑。
5. **发版前**。隔离构建并验证 system 镜像与预装清单，回归联网、IWS、触控和应用数据保留。SceneBoard 应在独立分支联调窗口服务、输入、桌面、通知和主题，保留当前可回退版本。

## 11. 2026-12-23 平板桌面启动修复 opi5b.20261223.06

上一版 .05 切到 product/pad 后缺少 bootevent.launcher.ready。桌面进程存在、动画已播放完毕，显示仍停在联合 Logo。确认桌面已运行后经 HDC 补发信号恢复。新版 EntryView 在 onPageShow 首次成功上报后停止重复上报，保留 phone_launcher 模块名兼容已有安装。关闭曾引发最近任务切换崩溃的远程动画，联动设置中的三键与手势状态。

已编译并验证签名，经 HDC 替换 Launcher、更新预装清单和版本号，撤回未用的新版图库签名配置。原件在板端 /data/local/tmp/r5/backup/。未擦除 userdata，未刷 vendor，根分区已恢复只读。两次软件重启，桌面就绪分别为 10.599 和 10.635 秒，系统完成分别为 10.989 和 11.014 秒，均自动进入锁屏，上滑可进桌面。断电冷启动和全量镜像构建待验。

在应用 launcher_tablet.patch 的独立源码副本中，用 scripts/hap-build/pad-profile.json5 作为 build-profile.json5，使用同目录 hvigor-config.json5 替换 hvigor 下配置，oh-package.json5 的 modelVersion 设为 6.0.0。使用 26.0.0 系统 SDK，执行 hvigorw --mode module -p module=phone_launcher@default -p buildMode=release assembleHap --no-daemon，使用原桌面签名配置签署 product/pad 输出。打包前检查 tablet.sha256 和板级资源依赖。

浏览器和计算器已覆盖安装。时钟、录屏、悬浮导航已注册，后两项交互入口待验。新版图库因应用身份不一致保留旧包，后续用匹配身份构建。文件管理热启动需复测，计算器竖屏和 SceneBoard 迁移仍待处理。

## 12. 2026-12-23 平板版 opi5b.20261223.07 打包与实机烧录

### 镜像和恢复

- 基于 202d01d 的平板桌面，在 yyc-pc 的独立目录 `~/opi-fix/r6/` 复用现有编译产物重打 system。沿用经典窗口管理。只刷了 system，保留 boot_linux、sys_prod、vendor 和 userdata。未生成全量 update.img，也未执行干净源码全编译。
- 新镜像 `phone/images/system.img`，2,097,152,000 字节，SHA-256 `26d48e0cd465dce6b00837cb574da8a37e5bdb082562327f874172736cbc595d`。e2fsck 只读检查通过，反查镜像中的 13 个 HAP、预装清单及版本参数通过。烧录后从设备读回与镜像等长的数据，逐字节比对一致。
- 本机刷前 .06 完整 system 分区备份为同目录 `before.img`，2,147,483,648 字节，SHA-256 `3769bc52148109c7edfc5616f60ca275e3902fcc2d369d648cd7c81b4f095244`。回退前在该目录用管理员权限校验 `sha256sum -c before.sha256`。进入 Maskrom 并加载 MiniLoaderAll.bin，核对本板 GPT 的 system 起始扇区 0x3d000、长度 0x400000 后，使用 flash.x86_64 的 `DI -system before.img`，读回核对再重启。勿用 baseline-system.img 代替实机备份。镜像、备份和串口日志仅留在编译机。

### 实机验收与后续

- 启动参数上报桌面就绪约 10.97 秒、系统就绪约 15.24 秒。自动退出联合 Logo，锁屏上滑进入平板桌面，根分区恢复只读。首次联网前锁屏短暂显示 2021 年 08:00，联网后已自动校时。Wi-Fi、HDC 和外网连通测试通过。
- 刷前刷后 53 个包名一致，含 IWS。浏览器、计算器、日历和录音机的运行包路径已切至 /system/app。核对 4,898 个系统文件，除启动时从数据分区挂载的 ICU 文件外均与打包目录一致，该 ICU 文件与刷前一致。尚未逐个验证应用功能和私有数据。
- 后续先查文件管理热启动和图库照片预览，再验证录屏、悬浮导航入口、计算器横屏及 MX Anywhere 3S 配对。新版图库应用身份不匹配，保留现有图库。SceneBoard 单独联调，当前镜像未启用。

## 13. 2026-12-23 平板完整全量包 opi5b.20261223.09（鼠标单击直启 + 空数据首启设置修复）

### 修复内容

1. **平板桌面鼠标单击直接启动应用**：
   - **现象**：切换 `product/pad`（`isPad = true`）后，上游 `AppItem.ets:207` 与 `FolderOpenComponent.ets:615` 针对 `SourceType.Mouse` 走 PC 双击逻辑，鼠标单击仅选中图标（300ms 内双击才启动）。
   - **修复**：更新 `patches/04_apps_ui/launcher_tablet.patch`，将桌面图标与文件夹内图标点击事件统一改为鼠标/触控单击均直接调用 `launchApp()`（保留鼠标右键菜单与拖拽）；使用隔离 SDK 26.0.0 重编并以原 OpenHarmony Release 证书链签名验签，替换 `prebuilt/hap/Launcher.hap`（SHA-256 `8d69483b142cbc819b49747f3a4abbc74f6fe2e7ce6afaeeaa46235c96656ec0`）。

2. **空数据全量首启 `com.ohos.settings` 缺失修复（关键暗坑）**：
   - **现象**：此前 `.03`～`.07` 仅单刷 `system.img` 保留旧 `userdata`；首次打完整 `update.img` 全量烧录清空 `userdata` 后，桌面无「设置」图标，控制中心点击设置报 `16000001`。
   - **根因**：7.0.2 新版 `Settings.hap`（54 MB）相比旧版（2.5 MB）新增 9 个 `service` 类型特权 Extension，按 BMS `privilege_extension_ability_type.h` 规则需在 `/system/etc/app/install_list_capability.json` 中为 `com.ohos.settings`（签名 `EB5DBE52EE8DD7206DDE612E7484E88CE264E74958704D0712BFA774C87F4DA1`）声明 `"allowAppUsePrivilegeExtension": true`，否则空数据首启扫描被 BMS 拒绝安装。
   - **修复**：在 `patches/04_apps_ui/vendor_tablet.patch` 与 `install_list_capability.json` 补齐 `com.ohos.settings` 特权扩展授权；板端实机验证补齐并重启扫描后，`com.ohos.settings`（6.1.1.600）立刻安装就绪且正常打开联网。

### 全量包产物与实机验收

- 重打 2.0 GB `system.img` 并用 `scripts/pack_update_img.sh` 封装完整单文件 `update.img`，反向解包全部 12 分区 SHA-256 100% 一致：
  - `system.img`（2.0 GB，`e2fsck -fn` 洁净）：`20a775abd2d081dc796ed99655b4e4ebae29ab39cff8f773f31a698602e6ef07`
  - `update.img`（3.8 GB，完整全量包）：`663b8e5284f1e9618278f73c4d38d40d684f9b9298f4131c57d7f6e099eb1f8c`
- **全量刷机后实机验收**：
  - 系统版本 `OpenHarmony 7.0.0.38`，设备类型 `tablet`，NTP 自动校时成功，`/` 1.9G（已用 1.4G / 余 432M），`/data` 自动扩容至 111G；
  - 51 个系统预装包（含 `settings`、`launcher`、`browser`、`calculator`、`calendar`、`clock`、`filemanager`、`floatingnavigation`、`screenrecorder`、`soundrecorder`、`arkwebcore`）全部就绪；
  - USB SA 4201 正常，电量 `100% Full / AC`，`hdc install -r` 重装三方应用一次性成功。

## 14. 2026-12-23 全量 7.0.2 应用升级、经典 WMS/DMS 根治与平板桌面精修（opi5b.20261223.15）

### 本轮全部升级与核心修复（均已真机实拍验收）

1. **全套系统应用升级至 OpenHarmony 7.0.2 (`ae8e1353`) 最新版并清理旧重复应用**：
   - 升级/新增 12 个 7.0.2 应用并按真实 profile 证书指纹全量对齐 `install_list_capability.json` 与 `install_list_permissions.json`：`SettingsData`、`Photos`（42 MB 双栏新版图库）、`CalendarData`、`Contacts`、`Mms`、`CallUI`、`Camera` + `cameraPicker`、`UpdateApp`、`PrintSpooler`、`Players`、`Tips`；
   - 彻底清理 4 个旧重复应用（`org.ohos.browser.cm`、`com.example.distributedcalc`、`ohos.samples.clock`、`com.ohos.distributedmusicplayer`）、冲突的旧 `MobileDataSettings.hap` 及 13 条无效 `install_list` 僵尸项；全量空数据首启 48 个预装包一次装齐、0 崩溃。

2. **根治经典 WMS 热启动隐身 Bug（同步解决「设置热启动透明误弹键盘」与「文件管理热启动回桌面」）**：
   - **根因**：经典 WMS 下 `settings0` / `filemanager0` / `photos0` 等应用冷启动无 `leashWinSurfaceNode_`，热启动时 `StartingWindow::AddNodeOnRSTree` 传入空 `RSUIContext`，`WindowNodeContainer::AddAppSurfaceNodeOnRSTree` 又因 `!leashWinSurfaceNode_` 直接报错返回 `false`，导致窗口在前台获焦接收触摸但未挂回 `RenderService RSTree`。
   - **修复**：在 `patches/02_system/foundation_window_window_manager.patch` 修补 `starting_window.cpp` 与 `window_node_container.cpp`，重编 `libwms.z.so`。实测设置、文件管理、图库冷启 → Home → 热启全部正常渲染。

3. **根治经典 `WindowImpl::GetWindowStatus()` 报 `801` 导致 42 MB 新版图库崩溃**：
   - **根因**：7.0.2 新版图库（及多项 `sceneboard/` 应用）调用 `window.getWindowStatus()` / `on('windowStatusChange')`，经典 `WindowImpl` 未重写基类方法直接返回 `WM_ERROR_DEVICE_NOT_SUPPORT (801)`。
   - **修复**：在 `window_impl.h/.cpp` 实现 `GetWindowStatus()`（按 `WindowMode` 映射 `FULLSCREEN`/`FLOATING`/`SPLITSCREEN`）及监听器空实现，重编 `libwm.z.so`，归档于 `patches/02_system/foundation_window_window_manager.patch`。实测新版图库冷/热启动 0 崩溃，双栏界面完整显示。

4. **平板桌面图标统一圆角 + 修复 Dock 左侧缺失图标**：
   - **根因**：`CommonConstants.ts:34` 仍写 `MODULE_NAME = 'pad_launcher'`，与 `module.json5` 的 `'phone_launcher'` 不匹配，导致 Dock 左边「全部应用」和「最近任务」两项功能图标加载为空白；同时 7.0.2 分层图标输出满幅正方形，`AppIcon.ets` 未做圆角裁剪。
   - **修复**：修正 `CommonConstants.MODULE_NAME = 'phone_launcher'`，更新 `PadPresetDockItem.ts` 为 6 个常驻图标（全部应用、最近任务、浏览器、文件服务、图库、设置），在 `AppIcon.ets` / `OverlayAppIcon.ets` / `UninstallDialog.ets` 统一增加 `borderRadius(iconSize * 0.225)` + `clip(true)`；重编签名 `Launcher.hap`（`e128ee625661801b544bca8da20bd3273eaf2565b895cfe1e308746dae5c6c09`）。实机截屏验证全部图标统一圆角、6 图标常驻 Dock 完整饱满。

5. **物理横屏显示与窗口方向全链路保护 + 计算器默认华为平板科学计算布局（`.15` → `.16`）**：
   - **根因 1（窗口 90° 侧躺）**：7.0.2 `com.ohos.calculator` 在 `CalculatorAbility.reLoadWindow()` 中无条件调用 `setPreferredOrientation(PORTRAIT)`。此前仅拦截 `DisplayManagerService::SetOrientationFromWindow()` 虽保住了屏幕与导航栏，但 `wmserver` 仍在 `WindowNode` 中保存了 `Orientation::VERTICAL (1)`，从桌面点击图标触发 `remote_animation` 时，`AdjustFixedOrientationRSSurfaceNode` / `IsExpectedRotatableWindow` 将 `calculator0` 窗口矩形反转为 `[0, 0, 1080, 1920]` 并对 `surfaceNode` 执行了 90° 预旋转。
   - **修复 1（系统层 `libwms.z.so` + `libdms.z.so`）**：在 `wmserver/src/window_node.cpp`、`window_controller.cpp`、`starting_window.cpp` 中增加原生横屏归一化（`!displayInfo->GetIsDefaultVertical()` 时将竖屏 `RequestedOrientation` 归一化为 `Orientation::UNSPECIFIED`），重编 `libwms.z.so` 并合入 `patches/02_system/foundation_window_window_manager.patch`。冷/热启动及桌面动画下 `calculator0` 均稳定保持 `Orientation: 0`、`[0, 0, 1920, 1080]`，导航栏稳定保持 `[690, 1040, 540, 40]`。
   - **修复 2（`Calc_Demo.hap` 华为平板科学计算默认布局）**：7.0.2 `Calc_Demo.hap` 内置完整的 7 列科学计算器平板布局，但 `scienceFlag` / `showSciencePanel` 默认为 `false`，且右上角模式切换仅在 `md_md` 断点原地刷新。调整 `ets/modules.abc` 默认开启科学计算面板并允许横屏原地切换模式，以官方 `OpenHarmony Application Release` 证书重新签名（`aff73c76f4bcc7c8bad8db111b9b772737e3cdfd4b8c3436355582c2eebebd5e`）。实机验证冷/热启动默认即 7 列科学计算器，右上角菜单可在科学/标准模式间原地无缝切换。

6. **锁屏排版重叠、锁屏时间制与「关于本机」卡片重叠修复（`.16` → `.17`）**：
   - **锁屏重叠与时间格式（`SystemUI-ScreenLock.hap`，`bf0490f26142b59e004a6506807743fc3957cc8faa4ed8aa158d1718cf12bd63`）**：移除 `slidescreenlock.ets` 中硬编码 `123vp` 高度限制并优化 `dateTime.ets` / `float.json`（`96fp` 字号、`108fp` 行高、清晰行距）；修复 `screenlock/.../TimeManager.ts` 覆盖系统 24 小时制设置及 12 小时制 `12 % 12 = 0` 问题，补丁归档于 `patches/04_apps_ui/applications_standard_screenlock.patch`。
   - **设置 → 关于本机卡片重叠（`Settings.hap`，`97e994da222778470b734c5239a627d4908aea4414d0ed902c202f6ed00a1623`）**：重绘 3.34:1 横屏宽幅版 `video_bg.png`（`2206×660`）并将 OpenHarmony Logo 居中上移留足底部安全区，以 `OpenHarmony Application Release` 证书重签并同步 `install_list_capability.json` / `install_list_permissions.json` 指纹。实机截屏验证锁屏（24 小时制、日期与农历清晰分离）与关于本机均零重叠。

### 最终完整全量包（`opi5b.20261223.17`）

- `system.img`（2.0 GB，官方 `build_image.py` 生成，`e2fsck -fn` 洁净，`421802/512000` blocks）：`2d3a534f7a76de01b51e2eb1d7853f2c816feebad822bc6b96a6d4586e5971c3`
- `update.img`（3.8 GB，反向解包全 12 分区 SHA-256 100% 一致）：`c8c89d9960e26875fbe53b171c33c7c34323296f8b016e30ba8460ba8692e170`

## 15. DSI 平板现状与待办（2026-12-23 14:55）

**接手先看这里。** 实机为 `opi5b.20261223.17`，经典窗口管理，HDC 最近地址 `192.168.8.129:5555`。用户确认 DSI 显示与触摸正常。面板物理尺寸为 800×1280 像素，桌面逻辑尺寸为 1280×800，触控为 Goodix。GitHub main 代码核对基线为 `6035b91`。本轮只读检查，未改代码、刷机或切换设备设置。

**不要把第 14 节的 HDMI 整包当作 DSI 恢复包。** 两者显示同一个 .17 版本号，但启动镜像与显示库不同。当前 `yyc-pc:~/opi-fix/releases/` 下仅见 `hdmi-20261223.17`。第 12 节的 .06 备份也不能恢复当前 DSI 组合。

### 待办和验收标准

| 优先级 | 已知情况 | 下一步与通过条件 |
| --- | --- | --- |
| P0 版本归档 | DSI 实机可用，未找到对应的完整发布包。现有 HDMI 构建无法单凭版本号还原现场。 | 先保存当前分区备份、源码差异和校验清单，分别归档 HDMI 与 DSI。核对实际编译的设备树、面板、DSI 驱动、显示合成、WMS/DMS 和触控映射。隔离构建、反解核验分区，在备用介质验证断电启动、休眠唤醒、四角触控与 HDC，保留可回退版本。 |
| P1 蓝牙鼠标 | 历史反馈搜索慢、搜不到 MX Anywhere 3S。已存在 BLE HID 扫描补丁。检查时经典蓝牙与 BLE 都关闭，未复现配对。 | 鼠标切空闲通道进入快闪，记录开始搜索到列表出现的耗时。按下文逐段查日志，验证配对、移动、点击、滚轮及重启回连。 |
| P1 音频路由 | 实机只枚举到 `rockchipes8388`，但 `/vendor/etc/hdfconfig/alsa_adapter.json` 中 primary 仍指向 `rockchiphdmi0`。存在配置差异，尚未证实无声。 | 先测系统提示音、浏览器与本地播放、录音回放和耳机切换，核对实际打开的声卡。若选错，按屏幕产品分别设置默认路由并回测 HDMI。 |
| P1 系统交互 | 录屏和悬浮导航的包已注册，入口和操作未验收。当前状态栏高 26 px，导航窗口在手势模式下为零尺寸。 | 检查控制中心录屏入口、授权、停止、保存和回放。验证悬浮球开关、拖动与返回。切换三键与手势并重启，检查 Dock 边缘误触、上滑悬停、键盘收起、深浅背景图标对比度及系统栏遮挡。 |
| P1 应用回归 | .16/.17 已有启动验收，DSI 上仍缺完整功能记录。IWS 已注册，当前故障目录为空。 | 用测试文件验证文件管理搜索、复制、重命名，图库导入、缩略图、预览和视频播放。复核浏览器下载、IWS 页面与触控、设置及计算器冷热切换。其余桌面应用逐一记录启动、主要操作、返回及故障日志。 |
| P2 外设与架构 | 网络 HDC 可用。USB 控制器检查时为 `not attached`，尚不能判定 USB 故障。经典 WMS 的窗口状态监听为兼容实现。 | 接已知可用的数据线验证 USB HDC。检查分屏与窗口状态回调是否真实触发。SceneBoard 在独立配置验证多任务、输入法、通知和主题，避免覆盖目前可用的经典版本。 |

### 蓝牙排查依据

设置页调用 `startBluetoothDiscovery()`。仓库 `patches/03_drivers_hal/foundation_communication_bluetooth.patch` 在经典发现返回成功后调用 `StartInputScan()`，限定 `com.ohos.settings` 进程，按 HID 服务、外观或名称含 Anywhere 筛选。板端 `libbluetooth.z.so` 与 `libbluetoothmanager.z.so` 均与 r8 中含扫描日志的库一致。是否命中此路径仍需实测。依次查 `Settings BLE scan request`、`Settings HID scan start`、`Settings BLE HID discovered`，再查设置列表过滤及 HID over GATT 连接。旧记录中收到 BLE 广播不能代替指定鼠标配对验证。

### 现场文件索引

以下相对路径位于 `yyc-pc:~/opi-fix/`。启动分区按文件长度读回比对，三个动态库与实机文件摘要匹配。下表为编译机文件的 SHA-256，仅列已确认的五项，不能代替完整分区备份。

| 路径 | SHA-256 |
| --- | --- |
| `lcd_r4/boot_linux.img` | `1605e778b5b84976eb988dc25e6962050234f1d2b204f143d895074a22edd2a9` |
| `lcd_r4/resource.img` | `a2691d26c2cf255a316d565e9a8f39810568aa919f4d4dd7c3bd83685d127c77` |
| `lcd_r1/libdms.z.so` | `853171540999fc510e5f32cd904e07cbb1f683aac607d984bbece14400bafd74` |
| `lcd_r1/libwms.z.so` | `060c4fefbfc337c6bc3171b1db219ff5b4321adf87ebd471485207753f5ea0ad` |
| `lcd_r2/libdisplay_composer_vendor.z.so` | `6eab0ddcb1c000b8e590f50fa68ed819c4933dee2c03f2d743f6c4b141f55065` |

### 已关闭的历史问题

按既有验收记录，联合 Logo 卡住、旧控制中心截断、桌面鼠标需双击、空数据首启缺设置、文件管理和设置热启动透明、新版图库启动崩溃、计算器侧转、Dock 图标缺失、锁屏日期重叠和关于本机卡片重叠均已有修复。第 10 至 12 节中的旧待办按本节更新。图库能打开与照片导入预览分开验收，HDMI 版通过的项目仍需在 DSI 版回归。

<a id="lcd2-polish-20261223"></a>

## 16. 2026-12-23 LCD2 10.1" MIPI DSI 全面适配与 P1 项逐一修复验收

### 16.1 本轮已完成并实机验收通过的项目

1. **10.1" MIPI DSI（`LCD2` / `dsi1`）完整驱动与横屏链路归档**：
   - 内核与面板驱动（`patches/05_lcd2/kernel_linux_5.10_lcd2.patch`）：`dw-mipi-dsi2-rockchip.c` 将 LP Escape 时钟分频调整为 `10 * 2`（9.75 MHz）；`panel-innolux-afj101-ba2131.c` 切换为 ILI9881C `800×1280` 完整初始化序列（`0x11` 后 120ms 等待）；
   - 设备树（`overlays/lcd2/rk3588s-orangepi-5-lcd.dtsi`）：启用 `dsi1` + `dsi1_in_vp3` + `pwm6` 背光 + `i2c2` Goodix GT9271（`touchscreen-inverted-x` + `touchscreen-swapped-x-y` + `1280×800`）并关闭冲突的 `dp0`；
   - 显示合成与窗口锁横（`overlays/device/soc/rockchip/rk3588s/hardware/display/src/display_device/` + `patches/02_system/foundation_window_window_manager.patch` + `overlays/lcd2/display_manager_config.xml`）：补齐 RK3588S VP2/VP3 `Cluster2/3` & `Esmart2/3` 图层与 `DRM_VBLANK_HIGH_CRTC_SHIFT`，DMS 放行原生竖屏面板经 `buildInDefaultOrientation=2` 旋转后的横屏锁向；
   - **鼠标光标与移动方向修复**（`patches/02_system/foundation_multimodalinput_input.patch`）：修复经典 WMS 下 `MouseTransformProcessor::GetDisplayDirection()` / `CalculateOffset()` 仅在 SceneBoard 生效导致 `DIRECTION90` 屏幕鼠标轴向反转的问题。

2. **ES8388 板载音频与麦克风录音全链路根治（4 层嵌套故障）**：
   - 移除 `alsa_adapter.json` 中导致 `AudioParseAdapter` 报 `Sound card unknown!` 中止解析的非法 `"es8388"` 项；HDMI 默认 `primary -> rockchiphdmi0`，LCD2 overlay 设为 `primary -> rockchipes8388` + `simple_mixer_ctl_volume`；
   - 解决 `/vendor/lib64/libasound.so` 硬编码读取 `/vendor/etc/audio/alsa/share/alsa.conf` 缺失路径的问题；
   - 将 `/chip_prod/etc/audio/audio_policy_config.xml` 从 OH 6.0 `version="1.0"` 升级至 OH 7.0 `version="2.0"`，并将 `primary_input` `bufferSize` 从 `8192` 调整为 `16384` 修复录音帧长不足报错；
   - 整机重启后 `audio_host` 稳定持有 `rockchipes8388`，录音机录制并保存真实波形 `.m4a` 0 报错。

3. **SystemUI 状态栏、导航栏与控制/通知中心手势返回精修**（`patches/04_apps_ui/applications_standard_systemui.patch`）：
   - `SystemUI-StatusBar.hap`：`34vp` 高度、`12vp` 侧边距，完整触摸热区；
   - `SystemUI-NavigationBar.hap`：监听 `floatingNavigation`（`USER_PROPERTY`）并同步 `navigationbar_status`，手势模式开机即隐藏；
   - `SystemUI-DropdownPanel.hap`：修复 `onBackPress()` 触发 `hideSelf()`，底部增加白色关闭条（点击/上滑收起），支持空白背景点击与上滑手势关闭，且导航模式切换双向同步。

4. **平板桌面新装应用自动上屏 + 手势/三键实时切换 Dock 高度零飘移**（`patches/04_apps_ui/launcher_tablet.patch`）：
   - 移除 `PageDesktopLayout.ets` 与 `PageDesktopViewModel.ts` 对平板模式屏蔽应用安装回调的限制，新装应用自动上桌面；
   - 在 `EntryView.ets` 通过 `onAreaChange` 实时测算 `safeAreaBottom` 并动态抵消 ArkUI 避让区叠加，实测冷启三键（`y=684..736`）与手势↔三键实时切换（`y=684..736`）0 像素偏差。

5. **录屏与系统应用回归验证**：
   - 在 `overlays/vendor/orangepi/orangepi_5b/preinstall-config/install_list_permissions.json` 补齐 `com.ohos.screenrecorder`（`WRITE_IMAGEVIDEO`、`MICROPHONE`）与 `com.ohos.settings`（`ACCESS_BLUETOOTH`、`APPROXIMATELY_LOCATION`）；
   - 实机回归通过：`ScreenRecorder`（成功录屏保存 `.mp4`）、`Photos`（导入与缩略图）、`FileManager`、`Players`、`FloatingNavigation`。

### 16.2 代码库集成规范（单 `main` 分支）

- `scripts/setup.sh` 新增 `--display hdmi|lcd2` 参数（默认 `hdmi`，`--display lcd2` 自动合入 LCD2 内核补丁、设备树、`display_manager_config.xml` 与 ES8388 `alsa_adapter.json`）；
- 本轮验证通过的 `Launcher.hap`、`SystemUI-{StatusBar,NavigationBar,DropdownPanel}.hap` 及 `tablet.sha256` 已同步归档。

### 16.3 旧接口审查全部 6 项修复 + LCD2 横屏启动画面（`opi5b.20261223.19-lcd2`）

1. **蓝牙服务底层能力补齐**（`patches/03_drivers_hal/foundation_communication_bluetooth_service.patch`，重编 `libbluetooth_server.z.so`）：`GetDeviceUuids()` 合并经典蓝牙 + BLE + HID Host（`0x1812`）；`GetConnectedBLEDevices()` 接入 `IProfileGattClient::GetAllDevice()`；`GetLocalProfileUuids()` 接入 `IProfileManager::GetProfileServicesSupportedUuids()`。
2. **经典窗口管理 `windowStatusChange` 真实监听与派发**（`patches/02_system/foundation_window_window_manager.patch`，重编 `libwm.z.so`）：在 `WindowImpl` 实现监听列表存储、注销、销毁清理及 `UpdateMode()` / `NotifyModeChange()` 状态派发。
3. **图库分块复制算法修复与 `@ohos.file.fs` 迁移**（`patches/04_apps_ui/applications_standard_photos.patch`）：修复 `OperationImpl.ets` 10 MB 整数倍文件丢末块缺陷并补齐短读写循环与 `try/finally` 双句柄关闭，已通过 0 / 1 / 9,999,999 / 10,000,000 / 10,000,001 / 20,000,000 字节逐字节单测。
4. **控制中心蓝牙与飞行模式迁移现代 API**（`patches/04_apps_ui/applications_standard_systemui.patch`，重编签名 `SystemUI-DropdownPanel.hap` & `SystemUI-StatusBar.hap`）：迁至 `@ohos.bluetooth.access` / `@ohos.bluetooth.connection` 与 `@ohos.wifiManager`。
5. **设置蓝牙与时区旧接口迁移**（`patches/04_apps_ui/applications_standard_settings.patch`）：`BluetoothAdapter.ets` 清除全部 `@ohos.bluetooth` 旧调用并适配 `connection.startBluetoothDiscovery()` 的 `void` 返回；`TimeZoneMenuController.ets` 迁至 `@ohos.systemDateTime`。
6. **LCD2 正向横屏启动 Logo 与开机动画**（`overlays/lcd2/{logo.bmp,logo_kernel.bmp,bootpic.zip,bootvideo.mp4}`）：90° 逆时针预旋适配 800×1280 物理竖屏顺时针横装，实现 U-Boot → Kernel → BootAnimation 全程正向横屏，由 `scripts/setup.sh --display lcd2` 自动安装。

### 16.4 独立 LCD2 完整全量包（`opi5b.20261223.19-lcd2`）

- `opi5b-ohos7-lcd2-20261223.19.update.img`（3.8 GB，12/12 分区反解 SHA-256 校验一致）：`4b33d8625fc389960a925554545fb846a68775df70357e5053016d0dc07e4edd`
- `resource.img`：`775632bbae981d91bb695e31a7fb12dbef95d329e3ad8d00a5abe16dbd1503f5`
- `boot_linux.img`：`1605e778b5b84976eb988dc25e6962050234f1d2b204f143d895074a22edd2a9`
- `system.img`（含 1:1 `800×800` 正向旋转 `bootpic.zip`）：`64d5128eb9fdc7806d02695ea5fb91af377426f986f63add54becfc72586f02d`
- `vendor.img`：`6ebdcb129ede4f0ef1cea0019b79e3dcefd072000311b82b49fdc85244861265`
- `chip_prod.img`：`5eb651a6efc641b8cb2ea9830721019d1282a305a47c2265b48b67d3277015c6`

---

## 17. 2026-12-24 复审缺口全闭环与 `.20-lcd2` 发布镜像

针对 `.19-lcd2` 复审发现的 5 项缺口及最新桌面修复（`461db09` / `6f6fd34`），已完成源码修复、重编签名、成品镜像反查与真机回归：

1. **设置蓝牙清旧与关机进页容错**（`patches/04_apps_ui/applications_standard_settings.patch` + `prebuilt/hap/Settings.hap`）：
   - `BluetoothAdapter.ets` `start()` 调整顺序与异常隔离（先完成 `stateChange`/`discoveryResult` 监听注册并按结果置 `isStart`，仅蓝牙开启时查询配对与自动扫描），`updateBondedDevices()` 捕获 `connection.getPairedDevices()` 异常；
   - 清理设置模块全部 11 处残留 `@ohos.bluetooth` / `@ohos.bluetoothManager` 调用（非测试源码 0 残留），同步保留修复后的关于本机横幅 `video_bg.png`；实机验证关蓝牙冷启进设置再开蓝牙搜索正常、0 崩溃。
2. **蓝牙底层服务状态与角色精确过滤**（`patches/03_drivers_hal/foundation_communication_bluetooth_service.patch`，重编 `libbluetooth_server.z.so` + `libbtservice.z.so`）：
   - `GattConnectionManager::GetDevices()` 透传 `role_`；`GetConnectedBLEDevices()` 严格过滤 `GATT_TRANSPORT_TYPE_LE` + `BTConnectState::CONNECTED`，按 `GATT_CLIENT`/`GATT_SERVER`/`GATT` 区分角色，服务不可用返回 `BT_ERR_PROFILE_DISABLED`；`GetDeviceUuids()` 按 BLE/Classic 配对类型区分补齐 `0x1812`（HOGP）与 `0x1124`（Classic HID）。
3. **经典 WMS `windowStatusChange` 状态去重**（`patches/02_system/foundation_window_window_manager.patch`，重编 `libwm.z.so`）：
   - 移除 `WindowImpl::UpdateMode()` 中重复的显式触发，在 `NotifyWindowStatusChange()` 增加 `lastWindowStatus_` 去重。
4. **图库双句柄异常隔离与签名入镜像**（`patches/04_apps_ui/applications_standard_photos.patch` + `applications_standard_hap_build.patch` + `prebuilt/hap/Photos.hap`）：
   - `OperationImpl.copy()` `finally` 块内 `source.close` 与 `target.close` 各自独立 `try/catch`；重编签名 `Photos.hap` 并纳入 `tablet.sha256` 与 `BUILD.gn`。
5. **飞行模式失败状态回滚**（`patches/04_apps_ui/applications_standard_systemui.patch` + `prebuilt/hap/SystemUI-{DropdownPanel,StatusBar}.hap`）：
   - `airplaneComponent.ets` 切换 Wi-Fi 失败时回滚 `flyModelStatus`。
6. **`.20-lcd2` 发布镜像（`opi5b.20261224.20-lcd2`）与解包反查**：
   - `opi5b-ohos7-lcd2-20261224.20.update.img`（3.8 GB，12/12 分区反解 SHA-256 一致）：`e2cde857c667269616c2152a6c6aa1bbb32ab8e477a3d175335ca3481c0cd8ee`
   - `system.img`（2.0 GB）：`2802ec5cdd330b870a249d0c7677dc9c14c1b6a2a18205a836f9f9cfb1ede33a`
   - 直接从 `system.img` 提取 `Settings.hap`、`Photos.hap`、`SystemUI-*.hap`、`Launcher.hap` 及 `libbluetooth_server.z.so` / `libbtservice.z.so` / `libwm.z.so`，全部验签通过、字节码与符号核验无旧接口残留。

---

## 18. 2026-12-25 息屏后亮度不可调与触控唤醒失效修复（`.21-lcd2`）

1. **修复单点触控唤醒被双击开关误覆盖**（`patches/02_system/base_powermgr_power_manager.patch`，重编 `libpowermgrservice.z.so`）：`WakeupController::WakeupParseJsonConfig()` 在 `touchscreen.click != WakeupSources::DOUBLC_CLICK` 时跳过覆写，防止开机将 `"touchscreen": { "enable": true, "click": 1 }` 改写为 `false` 导致息屏后无法唤醒并永久拦截调光（`Cannot set brightness, ignore the change`）。
2. **修复息屏背光开关**（`overlays/device/soc/rockchip/rk3588s/hardware/display/src/display_device/drm_display.cpp`，重编 `libdisplay_composer_vendor.z.so`）：`SetDisplayPowerStatus(OFF/STANDBY/SUSPEND)` 保存当前背光并调用 `mConnector->SetBrightness(0)` 熄灭背光，`POWER_STATUS_ON` 时恢复背光。
3. **修复控制中心滑块点击/横向拖动误收起**（`patches/04_apps_ui/applications_standard_systemui.patch` + `prebuilt/hap/SystemUI-DropdownPanel.hap`）：内层卡片阻断点击冒泡，上滑收起校验纵向位移占比。
4. **`.21-lcd2` 与 `.21-hdmi` 双版本 GitHub Release 正式发布**：
   - **LCD2 版（`opi5b.20261225.21-lcd2`）**：https://github.com/yangyachao/orangepi-5b-ohos7/releases/tag/v7.0.0.38-opi5b-lcd2-20261225.21
     - `orangepi_5b_ohos7.0_lcd2_20261225.21.tar.xz`（625.3 MiB）：`ee46bf5cd2cc518bd4baa57fa1a6af883a65ff03815918cdce510e5f0d363ced`
     - `opi5b-ohos7-lcd2-20261225.21.update.img`（3.8 GB，12/12 分区反解一致）：`9f4a0d4282cfb55c59bbe670cc69192c09a4fe3f7d6bbc20b1ad86caf02717f0`
     - `system.img`：`250eeac4e2de2239454f14fd66d51d797b5f8401e383a9ec9fff78c2f633e0c7`
     - `vendor.img`：`bfcca5f4b9b89c26add73f36e218e801d7d0e9f45a4490c49d220d69f1e09cff`
   - **HDMI 同步新版（`opi5b.20261225.21-hdmi`，同步 `5e71810` 全部通用修复，`buildInDefaultOrientation=0`、`rockchiphdmi0` + 正向启动图/动画）**：https://github.com/yangyachao/orangepi-5b-ohos7/releases/tag/v7.0.0.38-opi5b-hdmi-20261225.21
     - `orangepi_5b_ohos7.0_hdmi_20261225.21.tar.xz`（625.7 MiB）：`23fde36f6a7ec7430849d54aba361c96116fc0345a977f38ab43928929fcaa4e`
     - `opi5b-ohos7-hdmi-20261225.21.update.img`（3.8 GB，12/12 分区反解一致）：`8fe74ab9a9047488e6e809112f89bb75a68c52fe10a06e3b6dab17cece4fe4e5`
     - `system.img`：`32eccd761aebb686b1f0b33fe6331ba4d9429691f7ccf667d758f244d0e58fb6`
     - `vendor.img`：`f0aea8b19e94bddf3b4341117145821290a306c4d6f72642acaf725d5406866d`

---

## 19. 2026-12-25 `.21` 二次复审异常路径加固（`.22-lcd2` / `.22-hdmi`）

1. **修复蓝牙协议初始化误回退与连接失败误报**（`patches/04_apps_ui/applications_standard_settings.patch` + `prebuilt/hap/Settings.hap`）：
   - `BluetoothProfile` 基类移除默认 `a2dp.createA2dpSrcProfile()` 回退，`start()`/`stop()` 改为调用子类 `initConnectionProfile()` 并维护 `isStarted` 状态；`connect()`/`disconnect()` 在空对象时返回 `false`；
   - `BluetoothProfileManager.connectToDeviceId()` 仅在至少一个协议受理请求时返回 `true`，全失败时立即 `finishConnect()` 清理定时器，避免长时间等待超时。
2. **补全蓝牙监听注册状态与失败重试/清理**（`Settings` `BluetoothAdapter.ets` + `SystemUI` `BluetoothService.ts`）：
   - `BluetoothAdapter` 逐项追踪 `stateChange` / `bondStateChange` / `discoveryResult` / 公共事件注册状态，重试只补缺失项、`stop()` 对部分成功状态执行完整反注册；
   - `SystemUI` `BluetoothService.startService()` 在 `access.on('stateChange')` 成功后再置 `mIsStart = true`，`registerListener()` 自动重试未启动服务。
3. **修复背光写入校验与电源状态错误处理**（`overlays/device/soc/rockchip/rk3588s/hardware/display/src/display_device/{drm_connector.cpp,drm_display.cpp}`）：
   - `DrmConnector::SetBrightness()` 校验 `write() == bytes`，失败时关闭重置 fd 且不更新缓存亮度；
   - `DrmDisplay::SetDisplayPowerStatus()` 在背光真实 I/O 失败且 `fb0` 不可用时返回 `DISPLAY_FAILURE`，同时保留无背光接口（HDMI `DISPLAY_NOT_SUPPORT`）兼容。
4. **控制中心飞行模式联动系统状态**（`patches/04_apps_ui/applications_standard_systemui.patch` + `prebuilt/hap/SystemUI-{DropdownPanel,StatusBar}.hap`）：
   - `airplaneComponent.ets` 统一接入 `AirplaneVM` 与 `@StorageLink('Airplane_Status')`，`AirplaneVM.handleClick()` 增加 `try/catch/finally` 防止异常锁死开关。
5. **`.22` 双版本镜像校验与真机冒烟**：
   - `opi5b.20261225.22-lcd2`（12/12 分区反解 + `debugfs` 全通过）：
     - `opi5b-ohos7-lcd2-20261225.22.update.img`：`d16bd6d434f92c76c56a053bb8b8802289e6894e30d40dc359909b136f5ffc37`
     - `system.img`：`09dcc244ebb1f0bf2adb7c045938d3bc9b01d903d95681b9f712ef9b06bd95aa`
     - `vendor.img`：`c15847766bf84e04bb95d9175c66de3727fae719c96e1ea5d3cda55f58a0b1f3`
   - `opi5b.20261225.22-hdmi`（12/12 分区反解 + `debugfs` 全通过）：
     - `opi5b-ohos7-hdmi-20261225.22.update.img`：`77ac3522fad0ebb6a88aca14f03b226cd3348a2400d7715797161924e91df4cc`
     - `system.img`：`308f70826dac07b4cae8634852c1a76a7f9dbe3f3f23da4105eb1620779216c9`
     - `vendor.img`：`cb31c09f2365f2b90e54d03eb51dfc158a3bcdefc523a2909bb50f739b74a35b`

## 20. 2026-12-25 Orange Pi 5B 平板蓝牙、飞行模式与背光修复

基于 f2d5702 更新源码、预装包及开发板四个文件。板端仍显示 opi5b.20261225.21-lcd2，更新前四个文件逐一匹配 .22。未改版本号、未重打全量镜像、未清除用户数据。本次修复不包含在原 .22 发布镜像中。

- 蓝牙使用 commonEventManager.subscribeToEvent，等待确认后开始扫描，订阅失败限次重试，退出后忽略迟到回调并释放订阅。已知设备根据 profileMap 选择协议，仅支持 HID 时不再尝试音频协议，能力未知时保留探测。保留 MX Anywhere 3S 兼容逻辑。
- 第一轮实测发现 5 秒无条件扫描与上一轮冲突，返回 2900099。删除页面隐藏后每 32 秒重启扫描的逻辑，改由单一定时器检查实际扫描状态，暂停、隐藏或退出时停止。最终版 Settings 经独立重启应用加载。
- 飞行模式订阅失败可重试，恢复后重新读取系统状态。LCD 背光节点打开失败返回错误，保留 HDMI 无背光接口兼容。
- 设置与 SystemUI 补丁通过干净源码正向应用和现有源码反向检查。设置补丁包含原有 video_bg.png 的二进制差异。三个 HAP 均经签名验证，证书链和权限配置与原包一致。仓库 14 包 SHA-256 清单通过。回归用例位于 scripts/tests/tablet-events.cjs，从已应用补丁的 OpenHarmony 源码根目录用预置 Node 18 执行。
- 板端备份位于 /data/local/tmp/opi_audit_1225_r10/backup，Mac 本地归档为 OrangePi5B-22-原机四件备份.zip。修复包 OrangePi5B-22-修复组件.zip 内含 SHA256SUMS，属于组件包，不能作为全量镜像烧录。yyc-pc 编译产物位于 ~/opi-fix/lcd_r10。
- 实机在 192.168.8.143:5555 完成四文件更新和重启，确认系统启动完成、系统栏及驱动映射、两个分区只读。最终版设置包 SHA-256 为 822003584029338d65b44841546f365b3336aeac7be8ac9086aba949ef9e0858。最后一次仅替换设置包并重启设置进程，未再次整机重启。板端 restorecon 不可用，SELinux 为 Permissive，已核对文件属主和权限。
- 13:15:39、13:15:53、13:16:07 三轮扫描启动，收到附近设备回调。13:16:19 切至 WLAN 后停止，至 13:16:54 未重启，13:17:01 重进后约 0.33 秒启动，13:17:04 返回桌面后停止。未再观察到 2900099。亮度临时覆盖后背光读数从 197 变为 156，恢复至 197。
- 待验证 MX Anywhere 3S 实际指针、滚轮与冷启动回连，飞行模式真实开关以及 HDMI 实机。无线 HDC 下未切换飞行模式。

### 20.1 `652687c` 复审确认与 `.23-lcd2` / `.23-hdmi` 全量打包及空 `userdata` 实机验收

- **复审确认**：`652687c` 经逐行代码审查与 `scripts/tests/tablet-events.cjs`（Node 18）验证通过，预装包与构建产物 SHA-256 逐字节一致。
- **`.23` 双版本全量镜像（12/12 分区反解 + `debugfs` 全通过）**：
  - `opi5b.20261225.23-lcd2`：
    - `opi5b-ohos7-lcd2-20261225.23.update.img`：`004843ee88ce3a0d84acef7b2ad7bf4a65325b4ca5d9eebdcf4a463cdae3912a`
    - `system.img`：`f2b8e7486c68478f1c426dc4ab892b7a2dff8bcc965da72a8b2eb6a8dbbde088`
    - `vendor.img`：`288e5ae761fbae945a0f4c4d981ca0acf3bf73d15e7a925be1c101a3faa1e39c`
  - `opi5b.20261225.23-hdmi`：
    - `opi5b-ohos7-hdmi-20261225.23.update.img`：`96cef8765f85cbed02568873b7bdb297ea2bc449b2f26bef8827041581c7dc84`
    - `system.img`：`c87a551569890347b16b670e8cc6a4796ba43c77036221016c9205dfa4e51e66`
    - `vendor.img`：`87eccbb54a0227b42757a47e6152f1e547cab3a656b04491e1c7308b055301b8`
- **空 `userdata` Maskrom 全量烧录实机验收**：版本确认 `OpenHarmony-7.0.0.38` / `opi5b.20261225.23-lcd2` / `tablet`，空库首次启动正确保留单点触控唤醒配置，息屏背光归 `0` / 单点触控恢复 `150`（`AWAKE`），核心服务与 `Settings` / `Photos` / `SystemUI` / `Launcher` 全部正常，`/data/log/faultlog/faultlogger/` 0 崩溃。

---

## 21. 2026-12-25 BLE HID 鼠标休眠唤醒与冷启动自动回连修复

针对 `MX Anywhere 3S`（BLE HOGP 鼠标）休眠断线及冷启动后无法自动回连的问题，结合 `/data/bluetooth/log/snoop.log` HCI 抓包与 `bluetooth_service` 源码定位 4 环根因并全部修复（导出至 `patches/03_drivers_hal/foundation_communication_bluetooth_service.patch`，重编 `libbtservice.z.so`，SHA-256 `e9c31deea46a9a0ed33c62fcbbe78cc547f41bc25ce0c80a2b750dfc856fb7f8`）：

1. **修复配对身份地址类型误读为 Public (`0`)**（`ble_config.cpp`、`ble_adapter.cpp`）：
   - `BleConfig::GetPeerAddressType()` 优先读取 SMP 写入的 `PROPERTY_BLE_PEER_IDENTITY_ADDR_TYPE`（Random Static 为 `0x1`），缺失时再回退 `PROPERTY_BLE_PEER_ADDR_TYPE`；
   - 修复 `BleAdapter::OnPairStatus()` 误调 `GetPeerDeviceType()`、以及 `BleAdapter::SavePeerDevices2BTM()` 中 `memset_s(&btAddr, ...)` 误清零变量导致 `BTM_AddLePairedDevice` / `BTM_SetLePairedDevices` 向 Resolving List 与 White List 写入错误地址类型 `0` 的缺陷。
2. **修复共享 GATT `autoConnect` 状态串扰与 `STATE_CONNECTING` 无法取消**（`ble_adapter.cpp`、`gatt_client_service.cpp`）：
   - `BleAdapter::ReadRemoteDeviceNameByGatt()` 改为 `Connect(appID, false)`，不再污染共享 GATT 连接的 `autoConnect`；
   - `GattClientService::impl::Connect()` 在 `STATE_CONNECTED` / `STATE_CONNECTING` 时仅向上升级 `autoConnect=true`、不降级；
   - `GattClientService::impl::Disconnect()` 在 `handle == 0`（`STATE_CONNECTING`）且无其他活跃客户端时允许调用 `manager.Disconnect(device)` 取消底层 `LE_Extended_Create_Connection` 并移除白名单；`BleAdapter::RemovePairWithDisConnect()` 先判空再取值并通知 `HidHostService` 取消回连。
3. **修复 HID HOGP 断线销毁状态机并支持休眠唤醒与冷启动被动自动回连**（`hid_host_defines.h`、`hid_host_hogp.{h,cpp}`、`hid_host_statemachine.{h,cpp}`、`hid_host_service.{h,cpp}`）：
   - `HidHostHogp` 新增 `Connect(bool autoConnect)`、`EnableAutoConnect()`、`CancelConnect()`，重发现前清空 `reports_`，忽略重复 `CONNECTED` 回调，并修复 `SetInputReportNotification()` 遇到非 Input Report 提前 `break` 的隐患；
   - `HidHostStateMachine` 在 BLE HID 成功连接后启用 `autoReconnect_`、开启 GATT `autoConnect` 并持久化地址至 `/data/service/el1/public/bluetooth/hid_ble_devices.txt`；休眠断线时保留状态机并进入被动监听（白名单 `autoConnect=true`），唤醒后自动重发现服务并重建 `/dev/uhid`；主动断开、取消配对与关闭蓝牙时立即取消被动监听并销毁状态机；
   - `HidHostService::StartUp()` 通过单次定时器等待 BLE 与 `GattClientService` 就绪后，与已配对列表求交集自动拉起持久化 BLE HID 设备的被动回连。
4. **实机闭环验收（`opi5b.20261225.23-lcd2` 热替换 `libbtservice.z.so`，未重打 `.24` 全量包）**：
   - `snoop.log` 确认 Resolving List 与 White List 均使用 `addrType=1`（Random）；
   - **连续 2 次休眠断线 → 唤醒自动回连**：断线后 1~2 ms 自动加入白名单并下发 `LE_Extended_Create_Connection`，无需进入设置，晃动鼠标 <0.5s 完成加密并重建 `/dev/input/event5`；
   - **冷启动自动回连**：整机重启开机后 1.5s 自动下发 Resolving List (`idType=1`) + White List (`addrType=1`) + `LE_Extended_Create_Connection`，未进设置直接晃动鼠标 0.42s 完成加密并恢复光标；
   - `/data/log/faultlog/faultlogger/` **0 崩溃**。

---

## 22. 2026-12-25 启动阶段去除虚拟终端光标 & 无缝加载圆环动画

针对开机早期出现方向旋转 90° 的虚拟终端闪烁光标、内核至 `bootanimation` 之间约 6 秒黑屏等待、以及开机动画缺少加载指示器的问题，完成端到端优化并实机验收通过：

1. **隐藏内核虚拟终端闪烁光标**（`patches/02_system/device_board_boot_ring.patch`）：
   - 在 `device/board/orangepi/orangepi_5b/kernel/{make-ohos.sh,remake-ohos.sh}` 及 `boot_linux.img` 的 `/extlinux/extlinux.conf` 中为 `bootargs` 追加 `vt.global_cursor_default=0`。
2. **早期 `/dev/graphics/fb0` 原生真彩色 Logo + 旋转加载圆环**（`scripts/early_boot_ring/{early_boot_ring.c,early_boot_logo.h}`、`prebuilt/graphic/early_boot_ring`、`patches/02_system/device_board_boot_ring.patch`）：
   - 编译 56 KB 零外部依赖原生程序 `/vendor/bin/early_boot_ring`（SHA-256 `40d14f38263bcbe2292e683a6bdc30ad8f7f500414d9975d32f7a0b71e6f23bd`），通过 `init.rk3588.cfg` 在 `pre-init` 最早阶段启动；
   - 运行时读取 `FBIOGET_VSCREENINFO` 自动识别 LCD2（`800×1280` 竖屏 → 90° 逆时针预旋）与 HDMI（`1920×1080` 横屏 → 0° 正向），与 `BootPicturePlayer` 保持同像素坐标绘制真彩色「凯泉 | OpenHarmony」Logo 及同色系旋转加载圆环，不抢占 DRM master，在 `bootevent.bootanimation.started=true` 时由 `init` 毫秒级停止（内置 15s 超时兜底）。
3. **10 秒无缝衔接开机动画**（`overlays/lcd2/{bootpic.zip,bootvideo.mp4}`、`prebuilt/graphic/{bootpic.zip,bootvideo.mp4}`）：
   - 升级为 300 帧 / 10 秒 @ 30fps（与 `early_boot_ring` 像素零跳变对齐），完整覆盖 `bootanimation` 至进桌面的全部启动时长：
     - LCD2 `bootpic.zip`：`e2fc1073f5a9d40cecb9a35f8de49b0211533123cdfb28efa7f76b79aa03f18e`
     - HDMI `bootpic.zip`：`9e0ad3277ec48bf103afa09e0b71a1bb41fafdc5a37365e1329b42e3925163f0`
4. **实机验收**：`/proc/cmdline` 生效 `vt.global_cursor_default=0`，`early_boot_ring`（`pre-init`）至 `bootanimation` 切换延迟仅 **0.39 ms** 并干净退出，实机目视全程无光标闪烁、方向正确、无缝衔接进桌面，`/data/log/faultlog/faultlogger/` **0 崩溃**。

---

## 23. 2026-12-25 浏览器视频硬解播放、持久化下载与文件管理器「打开方式」弹窗全链路修复

针对系统浏览器（`com.ohos.browser` / ArkWeb）播放视频黑屏、下载视频报“推送至文件管理失败”、以及文件管理器点击 MP4 无反应三项连环问题，逐层定位根因并全部修复与实机闭环验收：

1. **硬件解码视频帧黑屏（`EGL_BAD_ALLOC`）修复**（`patches/03_drivers_hal/vendor_orangepi_media_codec_rgba.patch`）：
   - **根因**：实机探测证实 `libmali-g610-ohos.so` 调用 `eglCreateImageKHR(EGL_NATIVE_BUFFER_OHOS)` 对 `PIXEL_FMT_YCBCR_420_SP (24 / NV12)` 无论 `usage` 均返回 `EGL_BAD_ALLOC (0x3003)`，而 `PIXEL_FMT_RGBA_8888 (12)` 返回 `EGL_SUCCESS`；ArkWeb `MediaCodecDecoderAdapterImpl::ConfigureDecoder` 未指定像素格式，`HCodec` 默认选取 `media_codec_capabilities.hcs` 中 `supportPixelFmts` 首项 `24 (NV12)` 导致所有硬解视频帧无法绑定 GL 纹理。
   - **修复**：将 `vendor/orangepi/orangepi_5b/hdf_config/uhdf/media_codec/media_codec_capabilities.hcs` 中全部 9 路 `VideoHwDecoders`（AVC/HEVC/VP9/VP8/MPEG2/H263/M4V/FLV/MJPEG）的 `supportPixelFmts` 调整为 `[12, 24, 20]`（默认输出 `PIXEL_FMT_RGBA_8888`，由 RK3588 OMX IL 调用硬件 RGA `imcrop` 完成 NV12→RGBA8888 转换，同时保留 `24 (NV12)` 兼容显式请求方，`VideoHwEncoders` 保持不动），重编 `hdf_default.hcb`（SHA-256 `a536b983edcd1972287c64cac39c587565b21fdaba25ca2ab4a6179b821f04f2`）。
2. **浏览器持久化下载“推送至文件管理失败”修复**（`patches/04_apps_ui/device_board_tablet.patch`、`patches/02_system/base_startup_appspawn.patch`、`overlays/vendor/orangepi/orangepi_5b/preinstall-config/install_list_permissions.json`）：
   - **根因**：三层叠加导致公共下载目录不可用——（1）未配置 `const.filemanager.full_mount.enable=true`，`Environment.getUserDownloadDir()` 抛 `801`；（2）未配置 `const.startup.appspawn_support_nosharefs.enable=true`，AppSpawn 将 `/storage/Users/currentUser` 挂载为未开启写入支持的只读 `sharefs`；（3）Linux 5.10 `fs/hmdfs/inode_local.c:hmdfs_permission()` 仅校验属主/属组 `file_manager (1006)`，而 `appdata-sandbox.json` 中 `READ_WRITE_DOWNLOAD_DIRECTORY` 未附加 `gids: [1006]` 且 `com.ohos.browser` 未在预装权限清单预授该权限。
   - **修复**：在板级 `ohos.para` 开启 `const.filemanager.full_mount.enable=true` 与 `const.startup.appspawn_support_nosharefs.enable=true`；在 `base/startup/appspawn/appdata-sandbox.json` 为 `READ_WRITE_{DOWNLOAD,DESKTOP,DOCUMENTS}_DIRECTORY` 补充 `"gids": [1006]`；在 `install_list_permissions.json` 按真实签名指纹为 `com.ohos.browser` 预授 `ohos.permission.READ_WRITE_DOWNLOAD_DIRECTORY` 与 `ohos.permission.WRITE_IMAGEVIDEO`。
3. **文件管理器打开文件系统“打开方式”弹窗报 `801` 修复**（`patches/02_system/foundation_window_window_manager.patch`）：
   - **根因**：在 `deviceType=tablet`（非 `default`）下，`com.ohos.amsdialog`（`SelectorDialog_Service` 等系统弹窗）建窗时调用 `await win.hideNonSystemFloatingWindows(true)`；非 SceneBoard 窗口实现 `WindowImpl` 未重写该方法，沿用基类 `WMError::WM_ERROR_DEVICE_NOT_SUPPORT (801)` 导致弹窗在 `loadContent`/`show` 前中止。
   - **修复**：在 `foundation/window/window_manager/wm/include/window_impl.h` 中重写 `HideNonSystemFloatingWindows(bool shouldHide) override { return WMError::WM_OK; }`，重编 `libwm.z.so`（SHA-256 `043f1a343a64d8e09b733aa763dc276e633a7deac2b3a95799803bd16ba1de5d`）。
4. **实机全链路验收**：
   - 浏览器打开直链 MP4 与网页内嵌 `<video>` 均硬件解码流畅渲染、色彩准确，`hilog` 零 `EGL_BAD_ALLOC`；
   - 浏览器下载 MP4 直写公共持久化目录 `/storage/Users/currentUser/Download/com.ohos.browser/`（对应 `/storage/media/100/local/files/Docs/Download/com.ohos.browser/`，字节数 `1,077,057` 完全一致），重启保留且文件管理器可见；
   - 文件管理器点击 MP4 正常弹出“使用以下方式打开（图库 / 媒体播放器）”，选择媒体播放器全屏硬解播放正常，`/data/log/faultlog/faultlogger/` **0 崩溃**。

---

## 24. 2026-12-25 `.24` 双版本全量镜像封装与校验

综合 `02eacb9`（BLE HID 休眠唤醒与冷启动自动回连）、`645955b`（去除启动虚拟终端光标 + 早期无缝加载圆环动画）与 `9f286e4`（硬解 `RGBA_8888` EGLImage + 浏览器持久化下载 + `amsdialog` 弹窗兼容），完成 `.24` LCD2 / HDMI 双版本全量 `update.img` 封装与校验（屏幕录制问题按计划暂搁置）：

- **打包前关键校正**：`system/etc/sandbox/appdata-sandbox.json` 必须基于 OH 7.0 构建系统合并产物（保留 `app-base.sandbox-root`、GPU/render 挂载与符号链接）补入 `gids: [1006]`，不可直接以原始源码 JSON 覆盖；修正后文件 69,329 字节，SHA-256 `8a566c448fcb569910bcacd9d91674b85ba9656cdfdf679f059a5ea1bbd03a86`。
- **双版本全量镜像差异核对**：`lcd2` 与 `hdmi` 的 `system/`、`vendor/` 仅在 5 个预期配置项不同（`bootpic.zip`、`bootvideo.mp4`、`ohos.para`、`display_manager_config.xml`、`alsa_adapter.json`）。
- **校验结果**：4 份 ext4 镜像均通过 `e2fsck -fn`，2 份 `update.img` 均通过 `rkImageMaker` + `afptool` 反向解包 **12/12 分区 SHA-256 全量匹配**，并通过 `debugfs` 逐文件反查 `libbtservice.z.so`、`libwm.z.so`、`appdata-sandbox.json`、`install_list_permissions.json`、`ohos.para`、`bootpic.zip`、`bootvideo.mp4`、`early_boot_ring`（`0755` / `0:2000`）、`init.rk3588.cfg`、`hdf_default.hcb` 及 `boot_linux.img` 中的 `vt.global_cursor_default=0` 全部一致。

| 版本 | 产物 | SHA-256 |
| :--- | :--- | :--- |
| `opi5b.20261225.24-lcd2` | `opi5b-ohos7-lcd2-20261225.24.update.img`（3.8 GB） | `3fb50ca74257703cbc69374d2c1e03239948f08a226e275dcccd57be03d947c7` |
| | `system.img` | `f4e1b9f8d2ba18ac9d28f8defad7f0ef61055c233a16047358d15f9e07836c66` |
| | `vendor.img` | `b9ea03f3e3efccd972f1c0445e5c7e4e8c98fac6ca9b5dbd05fcb960c9af2221` |
| | `boot_linux.img` | `2e1a3ee8df9f31d762c1127ec067e871217e83d6d3fb367c0bdf73475ed13b7f` |
| | `resource.img` | `775632bbae981d91bb695e31a7fb12dbef95d329e3ad8d00a5abe16dbd1503f5` |
| `opi5b.20261225.24-hdmi` | `opi5b-ohos7-hdmi-20261225.24.update.img`（3.8 GB） | `d089155dd5b1fbb787f5f1e1dd81322d63984be1753ac2d0ae39b5bc5b4c2fe6` |
| | `system.img` | `dc354079ff130d870a8875f1edc32b38aebf4fd8ff621c5fc628703a2d91195a` |
| | `vendor.img` | `8c00b3a34e0d9bc25455671361fe1c2a15d13dc57b2d3a58b38c02f2620c58f1` |
| | `boot_linux.img` | `bddd2714f2711e0b7ac779d2285cb759b09dee7b2380025c912568e367e2dff0` |
| | `resource.img` | `d350c912ffcc8c61deca5be4bae927358af02c1fe6f183b5a0f380136444e379` |

- **已知待办**：屏幕录制功能暂搁置，待后续单独排查。
