# Orange Pi 5B · LCD2 SceneBoard 全量包

`.45` 使用 `yyc-pc:~/ohos7` 的平板编译树。实机基线是 `.44` 加上单独验证过的新版启动和资源分区。`~/opi-fix/v44-guide/update.img` 保留原样，包含旧内核。`OPI_RELEASE` 仅指向这个历史基线。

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

已完成编译时可直接执行打包步骤。打包不会触发源码重编。若修改了设备树或内核且 Ninja 未检测到变化，先移走生成目录 `~/ohos7/out/kernel/src_tmp/linux-5.10/boot_linux`，重新执行编译并核对日志中的内核目标。不要同时运行另一份构建。

- 从当前产品 `packages/phone/images` 取 11 个文件，包括 `boot_linux.img`、`resource.img`、`userdata.img`。引导加载器等沿用板厂预编译输入。缺少文件、文件为空或目标目录已存在时停止。
- 从本次产品原生 `system.img` 合成平板系统，校验 69 个模块和首次引导默认值。签名应用和预装策略位于 `scripts/sceneboard`。
- 从 `packages/phone/vendor` 的独立副本生成 `vendor.img`。加入 `third_party/alsa-lib/src/conf` 下的 79 个配置，使用产品原生镜像工具及权限配置，执行文件系统检查并逐文件回读。上游文件数量变化时需复核清单。
- 反向解包比对 13 个输入文件及外层引导文件。仅在脚本成功退出且 `SHA256SUMS` 含 14 条并全部通过后使用产物。全量包含 userdata，刷写会覆盖用户数据。

## 服务器部署和回归

部署时保持 `scripts/lcd2/`、`scripts/sceneboard/`、`scripts/pack_update_img.sh` 的相对位置。服务器根目录 `~/opi-fix` 中的三个快捷入口链接至 `scripts/lcd2/`。旧 `build-tools` 仅供旧版复核。执行 `bash scripts/tests/lcd2_pack.sh` 可用临时目录测试选取分区、拒绝覆盖及拒绝旧包回退，不访问开发板。

上板后先核对 `const.product.incremental.version` 和 `uname -a`，再运行 `aplay -L` 和 `arecord -L`，确认不设置环境变量也能列出 rockchipes8388。另需实际播放和录音、冷启动 Logo、触控、首次引导及重启回归。
