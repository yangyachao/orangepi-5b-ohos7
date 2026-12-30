# Orange Pi 5B — OpenHarmony 7.0 (`OpenHarmony-v7.0-Release`) 完整适配工程

将 **OpenHarmony 7.0 (`OpenHarmony-v7.0-Release`)** 标准系统（Standard System, `arm64`）完整移植并真机点亮到 **Orange Pi 5B（香橙派 5B，RK3588S）** 的多仓库工程、补丁集、定制系统应用与打包脚本。

> **HDMI0 SceneBoard 显示器** · [构建与测试记录](docs/HDMI_BUILD.md) · [下载 .48 全量预发布包](https://github.com/yangyachao/orangepi-5b-ohos7/releases/tag/v7.0.0.38-opi5b-hdmi-scb-20261229.48)，刷写会清空用户数据。
>
> **LCD2 SceneBoard 平板** · [从当前编译树生成全量包并验证各分区](docs/LCD2_BUILD.md)
>
> **项目主页 / 详细教程**：https://yangyachao.com/orangepi-5b-ohos7  
> **预编译完整镜像下载（GitHub Releases）**：[v7.0.0.38-opi5b-20261218 (`554 MB`, Rev.3，含单文件 `update.img` 与校验和)](https://github.com/yangyachao/orangepi-5b-ohos7/releases/tag/v7.0.0.38-opi5b-20261218)  
> **硬件实测平台**：Orange Pi 5B U4 V1.1（RK3588S 4×A76 + 4×A55 + Mali-G610 GPU，16 GiB LPDDR4X，128 GB eMMC，AP6275P Wi-Fi 6 / Bluetooth）

---

## 1. 真机验证通过功能清单

| 模块 / 功能 | 状态 | 说明 |
| :--- | :---: | :--- |
| **冷启动 & 1080p HDMI 桌面** | ✅ | 约 11.6~14s 冷启动进入桌面，Mali-G610 GPU 硬件加速 |
| **自定义开机画面** | ✅ | 凯泉 \| OpenHarmony 联合 Logo（`brand.ppm` 单图居中，无 8 只小企鹅）+ 图片序列开机动画 |
| **显示零闪屏 & 鼠标指针** | ✅ | 同步 DRM Atomic Commit + 全图层 Mali-G610 合成 + `DRM_MODE_CONNECTED` 过滤修复 HDMI `screenId=0` |
| **USB 触控屏（ILITEK-TP）** | ✅ | 点击、滑动、多点交互正常 |
| **锁屏 & 秒醒** | ✅ | 拦截 BL31 S3 深度休眠 PLL 死锁，电源键 / 触控 / 鼠标均可稳定唤醒 |
| **AP6275P Wi-Fi 6** | ✅ | 完整打通 OH 7.0 HDI Chip 2.0 + nl80211 原生 `libwifi_hal_default.z.so`，扫描 & 联网正常 |
| **蓝牙 / BLE HID** | ✅ | `blue_host` + `bluetooth_service` + 设置页 BLE HID 键鼠扫描与冷启动回连支持 |
| **无线投屏（Miracast / WFD）** | ✅ | 控制中心「无线投屏」(`com.ohos.ohcast`) + `sharing_service` + 重编 `bcmdhd.ko` (`101.10.591.68.32`)，实测 1080p@60fps H.264 投屏小米电视与 Linux/GNOME 接收端（见 [docs/MIRACAST_WFD.md](docs/MIRACAST_WFD.md)） |
| **浏览器（ArkWebCore）** | ✅ | 修正预装配置为 `com.ohos.arkwebcore`，ArkWeb 渲染引擎正常加载，HTTPS 返回 200 |
| **联网校时 & 状态栏时间** | ✅ | `ntp.aliyun.com` / `ntp.tencent.com` / `1.cn.pool.ntp.org` 三源 NTP 校时 + 状态栏整分钟自动刷新 |
| **横屏下拉控制中心 & 导航栏** | ✅ | 1080p 横屏响应式布局（960vp 居中、双列无线卡片、4~6 列快捷键）+ 三键/手势导航切换 |
| **横屏虚拟键盘（KikaInput）** | ✅ | 参考平板横屏布局重做（百分比宽度、四排 60vp 键帽、324vp 面板、光标左右移动） |
| **有线网卡 (`eth0`) & 系统版本** | ✅ | `rk_gmac-dwmac` 正常 UP；设置 → 关于设备显示 `OpenHarmony 7.0.0.38` |
| **USB 管理器 & 默认全开调试** | ✅ | 补齐 OH 7.0 `usb_device`/`usb_port`/`usb_serial_ddk`/`scsi_peripheral_ddk` HDF 服务，默认开启 USB 调试、免鉴权及 Wi-Fi TCP `hdc`（5555） |
| **应用安装 & 原生 3D 渲染** | ✅ | 修复 `installd` `EXDEV (code: 9568389)` 跨 fscrypt 安装报错；验证原生 `ArkGraphics3D` + `FORWARD` HDR Bloom 流畅渲染 |
| **系统空间 / 模拟电量 / HDMI 音频** | ✅ | `system.img` 扩至 2.0 GB（余 538 MB）、无电池板卡恒报 `100% Full`、HDMI 声卡精确匹配 `rockchiphdmi0` |

---

## 2. 多仓库结构说明

由于 OpenHarmony 7.0 完整树约 100 GB，本适配工程采用标准多仓拆分架构（均在 `OpenHarmony-v7.0-Release` 分支维护）：

| 仓库 | 地址 | 说明 |
| :--- | :--- | :--- |
| **主入口 & 补丁仓（本仓）** | https://github.com/yangyachao/orangepi-5b-ohos7 | OH 7.0 上游仓补丁集（`patches/`）、SoC 显示/USB Overlay（`overlays/`）、重编签名 HAP 与开机动画（`prebuilt/`）、一键装配与打包脚本（`scripts/`）、完整排障文档（`docs/`） |
| **板级仓 (`device/board/orangepi`)** | https://github.com/yangyachao/device_board_orangepi | Orange Pi 5B 板级配置、内核构建脚本、`brand.ppm` / `logo.bmp`、NTP/存储配置、定制 `SystemUI-DropdownPanel.hap` & `SystemUI-NavigationBar.hap` |
| **产品仓 (`vendor/orangepi`)** | https://github.com/yangyachao/vendor_orangepi | `config.json`、Wi-Fi HDI Chip 2.0 `device_info.hcs`、`power_config`、`preinstall-config`（ArkWebCore/权限）、`security_config`、`bootanimation_custom_config.json` |
| **Linux 5.10 内核仓 (`kernel/linux/linux-5.10_rockchip`)** | https://github.com/yangyachao/linux_5.10_opi | 基于 `ohos-porting-communities/linux_5.10_opi`，适配 OH 7.0 `access_tokenid.c`、6 个 OH 7.0 公共内核模块、`drm_gem_fb_prepare_fb` 空指针守卫、eMMC 固定 `mmc0` 别名与 Clang 15+ 编译修复 |

---

## 3. 目录结构（本仓）

```text
orangepi-5b-ohos7/
├── README.md
├── docs/
│   ├── HANDOVER_AND_ISSUES.md        # 完整编译、真机点亮、串口排障与修复实录
│   ├── LCD2_BUILD.md                 # LCD2 SceneBoard 全量编译、打包与回读校验说明
│   ├── SCENEBOARD_MIGRATION.md       # LCD2 SceneBoard 迁移与组件说明
│   ├── MIRACAST_WFD.md               # 无线投屏（Miracast）修复细节与 Linux/GNOME 接收端测试方法
│   └── BLUETOOTH_MX_ANYWHERE_3S.md   # BLE HID 鼠标调试记录
├── apps/
│   ├── ohcast/                       # SceneBoard 控制中心「无线投屏」系统应用源码（com.ohos.ohcast）
│   └── applications_calculator/      # 本地外部计算器 18.0.0.116 工作区（已在 .gitignore 忽略）
├── patches/
│   ├── 01_build/                     # OH 7.0 构建白名单、deps_guard、taihe、hdc、toybox、libjpeg-turbo
│   ├── 02_system/                    # libselinux Double-Free、selinux_adapter、appspawn、time_service、storage_service、bundle_framework (EXDEV)、battery (100%)、teecd
│   ├── 03_drivers_hal/               # power_interface_impl、wifi scan、bluetooth BLE HID、媒体 RGBA
│   ├── 04_apps_ui/                   # SystemUI、Launcher、Settings、Photos、KikaInput、Calculator 补丁与 HAP 构建
│   ├── 05_lcd2/                      # Linux 5.10 LCD2（10.1" MIPI DSI 触摸屏）内核补丁
│   └── 06_sceneboard/                # SceneBoard 窗口、渲染、GL 截图、rawfile、Wi-Fi 漫游与 updater 补丁
├── overlays/
│   ├── device/soc/rockchip/          # rk3588s Display VDI (OH 7.0 同步+防闪屏+screenId=0) & USB HAL
│   ├── kernel/linux/patches/         # orangepi_5b_patch/hdf.patch
│   ├── lcd2/                         # LCD2 设备树、显示配置、音频与横屏开机资源
│   └── vendor/orangepi/orangepi_5b/  # 产品级预装权限与 HAL 配置覆盖
├── prebuilt/
│   ├── hap/                          # 经典模式签名预装 HAP
│   └── graphic/                      # 凯泉 | OpenHarmony 开机动画与 early_boot_ring
└── scripts/
    ├── setup.sh                      # 一键拉取子仓与上游 rk3588s SoC 并合入补丁/Overlay（支持 --display lcd2 --sceneboard）
    ├── pack_update_img.sh            # Rockchip 官方单文件 update.img 打包与反向解包 SHA256 校验脚本
    ├── early_boot_ring/              # 内核至开机动画衔接的加载圆环源码与 BUILD.gn
    ├── sceneboard/                   # SceneBoard 套件校验、合成（compose_lcd2.py）、回读校验与 calculator.xml / lcd2 预装包
    ├── tests/                        # 蓝牙回连与平板事件测试脚本
    └── hap-build/                    # macOS DevEco Studio / Hvigor 系统应用重编配置与脚本
```

---

## 4. 快速复现与编译指南

### 4.1 拉取 OpenHarmony 7.0 官方基线源码

```bash
mkdir -p ~/ohos7 && cd ~/ohos7
repo init -u https://gitcode.com/openharmony/manifest.git -b refs/tags/OpenHarmony-v7.0-Release --no-repo-verify
repo sync -c -j8
repo forall -c 'git lfs pull'
bash build/prebuilts_download.sh
```

### 4.2 一键装配 Orange Pi 5B 子仓与全部补丁

```bash
git clone https://github.com/yangyachao/orangepi-5b-ohos7.git ~/orangepi-5b-ohos7
bash ~/orangepi-5b-ohos7/scripts/setup.sh ~/ohos7
```

`setup.sh` 会自动完成：
1. 克隆 `device_board_orangepi`、`vendor_orangepi`、`linux_5.10_opi` 到 `~/ohos7` 对应位置；
2. 拉取上游 `OpenHarmony-DG/device_soc_rockchip` 中的 `rk3588s/`（含闭源 Mali-G610 驱动），并覆盖本仓 OH 7.0 显示与 USB HAL；
3. 按序应用 `patches/` 下的全部补丁，并放置定制 `SystemUI-StatusBar.hap`、`kikaInput.hap` 及开机动画资源。

### 4.3 构建镜像

推荐使用官方 OpenHarmony Docker/Podman 构建容器（Linux 宿主若开启 SELinux，请加 `--security-opt label=disable`）：

```bash
# 1. 前置构建 ohos-sdk（启用 WebView/ArkWeb 必需）
./build.sh --product-name ohos-sdk --ccache

# 2. 全量构建 Orange Pi 5B 镜像
./build.sh --product-name orangepi_5b --ccache
```

构建完成后，分区散包位于 `out/orangepi_5b/packages/phone/images/`。

### 4.4 封装 Rockchip 单文件 `update.img` 并烧录 eMMC

```bash
# 需要 https://gitcode.com/ohos-porting-communities/rktools.git
bash ~/orangepi-5b-ohos7/scripts/pack_update_img.sh \
  ~/ohos7/out/orangepi_5b/packages/phone/images \
  ~/ohos7/out/orangepi_5b/packages/phone/release \
  ~/rktools
```

开发板按住 `MaskROM` 键通过 Type-C 连接主机后烧录：

```bash
sudo ~/rktools/flashtool/flash.x86_64 LD
# 首次从 Armbian/Linux 切换过来建议先整盘擦除 eMMC：
# sudo ~/rktools/flashtool/flash.x86_64 DB ~/ohos7/out/orangepi_5b/packages/phone/images/MiniLoaderAll.bin
# sudo ~/rktools/flashtool/flash.x86_64 EF ~/ohos7/out/orangepi_5b/packages/phone/release/update.img
sudo ~/rktools/flashtool/flash.x86_64 UF ~/ohos7/out/orangepi_5b/packages/phone/release/update.img
```

---

## 5. 参考仓库与致谢（References & Acknowledgments）

本项目的完成离不开以下上游开源社区与参考仓库的底座工作，特此列出完整参考来源并致以诚挚感谢：

| 上游组织 / 社区 | 参考仓库 | 分支 / 基线 | 在本项目中的作用 |
| :--- | :--- | :--- | :--- |
| **OpenHarmony 官方** | [openharmony/manifest](https://gitcode.com/openharmony/manifest) | `OpenHarmony-v7.0-Release` (`2cf9dc1e`) | OpenHarmony 7.0 标准系统主干代码、构建框架、ArkWebCore、SystemUI 与 `dayu210`（RK3588）官方参考配置 |
| **OpenHarmony 官方** | [openharmony/device_soc_rockchip](https://gitcode.com/openharmony/device_soc_rockchip) | `master` (`0aa6ba1`) | 提供 OH 7.0 `rk3588` Display VDI (`display_device`) 协议接口实现参考，用于升级 `rk3588s` 显示合成层 |
| **OpenHarmony-DG 社区** | [OpenHarmony-DG/device_board_orangepi](https://gitee.com/OpenHarmony-DG/device_board_orangepi) | `OpenHarmony-6.0-Beta1` (`ea1d42e`) | Orange Pi 5B 板级工程底座（`device_board_orangepi` 仓上游基线） |
| **OpenHarmony-DG 社区** | [OpenHarmony-DG/vendor_orangepi](https://gitee.com/OpenHarmony-DG/vendor_orangepi) | `OpenHarmony-6.0-Beta1` (`f4f0aaa`) | Orange Pi 5B 产品配置、预装列表与 HDF 配置底座（`vendor_orangepi` 仓上游基线） |
| **OpenHarmony-DG 社区** | [OpenHarmony-DG/device_soc_rockchip](https://gitee.com/OpenHarmony-DG/device_soc_rockchip) | `OpenHarmony-6.0-Beta1` | 提供 `rk3588s` SoC 目录、闭源 Mali-G610 GPU 驱动（`libmali-g610-ohos.so`）、MPP/OMX 硬件编解码底座 |
| **ohos-porting-communities** | [ohos-porting-communities/linux_5.10_opi](https://gitcode.com/ohos-porting-communities/linux_5.10_opi) | `OpenHarmony-6.0-Beta1` (`1c5178c0a`) | 带 OpenHarmony 补丁（`CONFIG_ACCESS_TOKENID`、Binder 扩展、HMDFS）的香橙派 Linux 5.10 内核底座（`linux_5.10_opi` 仓上游基线） |
| **ohos-porting-communities** | [ohos-porting-communities/rktools](https://gitcode.com/ohos-porting-communities/rktools) | `OpenHarmony-6.1-RK-LTS` (`d79f606`) | 提供 Rockchip `afptool`、`rkImageMaker` 与跨平台 Maskrom 烧录工具 `flash.x86_64` |
| **Orange Pi 官方（迅龙）** | [orangepi-xunlong/linux-orangepi](https://github.com/orangepi-xunlong/linux-orangepi) | `orange-pi-5.10-rk3588` | Orange Pi 5B RK3588S 硬件 BSP、设备树与外设驱动参考 |

- 详细排障记录、增量编译方法（含 Mini-Ninja 44 秒速编技巧）、串口调优实录请阅读：[docs/HANDOVER_AND_ISSUES.md](docs/HANDOVER_AND_ISSUES.md)
- 项目图文介绍与持续更新见个人站点：https://yangyachao.com/orangepi-5b-ohos7

---

## 6. 开源协议（License）

本工程各仓库及补丁严格遵循 OpenHarmony 与上游开源社区的许可规范：

| 仓库 / 目录 | 开源协议 | 说明 |
| :--- | :--- | :--- |
| **本仓库 (`orangepi-5b-ohos7`) 原创脚本与文档** | **Apache License 2.0** | 见根目录 [LICENSE](LICENSE)；与 OpenHarmony 官方主干协议保持一致 |
| **`patches/` 与 `overlays/` 中针对上游仓的补丁** | **遵循对应上游仓协议** | OpenHarmony 主干模块为 `Apache-2.0`；内核补丁（如 `hdf.patch`）为 `GPL-2.0`；第三方库补丁遵循各自原协议（如 `third_party/selinux` 为 Public Domain、`third_party/toybox` 为 `0BSD`、`third_party/libjpeg-turbo` 为 IJG / `BSD-3-Clause` / zlib） |
| **`vendor_orangepi`** | **Apache License 2.0** | 沿用上游 `OpenHarmony-DG/vendor_orangepi` 原仓 `LICENSE` |
| **`device_board_orangepi`** | **Apache-2.0 / GPL-2.0 / BSD-3-Clause（混合）** | 沿用上游原仓 `LICENSE`：用户态板级模块为 `Apache-2.0`，内核驱动与 HDF 内核部分为 `GPL-2.0` 或 `GPL-2.0 / BSD-3-Clause` 双许可 |
| **`linux_5.10_opi`** | **GPL-2.0-only WITH Linux-syscall-note** | Linux 内核强 Copyleft 协议，严格保留原仓 `COPYING` 与 `LICENSES/`，独立分仓维护 |
