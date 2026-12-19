# 没有 RG DS 掌机也能做的验证

这份文档面向没有 Anbernic RG DS / RG DS Plus 实机的贡献者。适配工作的绝大部分可以在 PC 上完成——本项目和 BananaOS 都提供了无硬件的验证手段。只有少数涉及真实屏幕与手感的项目需要实机。

> 本项目：[xboo1985/easyrpg-banana](https://github.com/xboo1985/easyrpg-banana)　·　上游系统：[Bananalinux/BananaLinux](https://github.com/Bananalinux/BananaLinux)

## 五层验证路线

| 层级 | 验证内容 | 需要掌机 |
|---|---|---|
| 1 静态校验 | catalog / ZIP 布局 / 脚本语法 / 版本 / core 校验和 | 否 |
| 2 交叉编译 | aarch64 目标架构构建 | 否 |
| 3 QEMU 整机启动 | 从内核引导到菜单，启动 / 退出游戏，读日志 | 否 |
| 4 QEMU 交互模式 | 选择器、设置面板、双屏布局、按键 | 否 |
| 5 真机验证 | KMS 渲染、触摸、性能、按键手感 | 是 |

## 第 1 层 · 静态校验

每次改动后先跑本仓库的自检，秒级完成：

```sh
sh packaging/check.sh
```

它覆盖：必需文件齐全、封面清单与 PNG 对应、`VERSION` 单一来源、core 的 MD5/SHA256 与 `packaging/core-info.txt` 一致、Python 源可编译、shell 脚本通过 `dash` 语法检查、LICENSE 为 GPL-3.0、构建 ZIP 并断言内容（顶层 `apps/` + `tiles/`，**不含** `store/` 或 `roms/ports/`，`VERSION` 内容匹配，封面齐全）、README 徽章版本同步。任何一项失败都会非零退出。

商店条目所在的 catalog 校验（在 BananaLinux 仓库侧执行，等价于 CI 的 JSON 检查）：

```sh
python3 -c 'import json; json.load(open("store/catalog.json", encoding="utf-8"))'
```

## 第 2 层 · 交叉编译

核心是 aarch64 的 libretro `.so`，不提交进 git，只随 Release ZIP 分发；来源、固定版本与校验值记在 `packaging/core-info.txt`。重新构建：

```sh
# 从 libretro buildbot 取同一份 aarch64 nightly，解出 easyrpg_libretro.so
# https://buildbot.libretro.com/nightly/linux/aarch64/latest/easyrpg_libretro.so.zip
sh packaging/build-package.sh /path/to/easyrpg_libretro.so
# -> dist/EasyRPG-v<VERSION>-BananaOS-aarch64.zip
```

`build-package.sh` 会先比对 core 的 MD5，与钉定值不符就拒绝构建（可用 `CORE_SKIP_CHECK=1` 跳过）。BananaOS 一侧用 `aarch64-linux-gnu-gcc` 交叉编译其原生组件，方式见其 CI 的 `bananad (native and aarch64)` 步骤。

## 第 3 层 · QEMU 整机启动

BananaOS 自带 `tools/qemu-boot.sh`（位于 Bananalinux/BananaLinux 仓库，不在本仓库）。它的注释明确写着：把一张 Banana 卡镜像在 QEMU 里从内核启动到菜单，**不需要掌机**。它用 `virt` 机器、PCI SD 卡（识别为 `mmcblk0`）、两块 640×480 面板和虚拟输入设备，自动完成：

1. 首次启动 —— 建数据分区、首次设置、截图、从设置关机；
2. 拷入测试游戏后二次启动 —— 启动游戏、结束、回到菜单、关机；
3. 模拟系统更新与槽位切换；
4. 导出卡上 `banana/logs/boot.txt` 等日志和串口记录。

依赖（`tools/qemu-boot.sh` 顶部注释所列）：

```sh
sudo apt install qemu-system-arm qemu-utils mtools exfatprogs exfat-fuse python3
# 还需要 sfdisk，以及 root / sudo 用于挂载卡的 exFAT 分区
```

用法：

```sh
# 用官方发布镜像（从 BananaLinux Releases 下载 banana-rgds-plus-*.img.gz）
tools/qemu-boot.sh banana-rgds-plus-<version>.img.gz qemu-out

# 或在 BananaLinux 仓库里自己构建镜像（首次约 1 小时以上）
make rgds-plus    # -> output/rgds-plus/images/banana-rgds-plus.img.gz
```

**对本项目的意义**：0.8.x 上修过的问题——`RPG_GAME_PATH` 未导出导致核心回退到虚拟菜单、`--config` 被覆盖、ZIP 解包到不可写路径——都是用户态 / 启动逻辑问题，可以在 QEMU 里复现和验证，无需真机。

## 第 4 层 · QEMU 交互模式

```sh
tools/qemu-boot.sh banana-rgds-plus-<version>.img.gz --interactive
```

打开一个窗口，两块屏都显示。按键映射（脚本注释原文）：方向键移动、**Enter = A**、**Backspace = B**、**X / Y**、**PgUp / PgDn = L / R**、**S = Start**、**Tab = Select**。可以亲手走一遍中文选择器、GBK 标题显示、设置面板、双屏布局。

## 第 5 层 · 只有真机能覆盖

诚实说明 QEMU 的局限（`tools/qemu-boot.sh` 注释也点明了）：virtio GPU 的平面不能缩放，帧由 CPU 缩放，所以真实 KMS framebuffer 的行为（例如真机日志里的 `[KMS] New FB: 1024x768`）在虚拟环境里并不完全等价。以下项目只能靠实机、借机或社区众测：

- 真实 KMS 双屏渲染；
- 触摸面板；
- 实际帧率与性能，尤其打开大游戏的耗时；
- Home / Select 长按等按键手感与长时间稳定性。

**v0.6.5 修复的问题都不在第 5 层**，所以即使完全没有设备，也能把适配推进到接近完成。

## 用 CI 代替本地 QEMU

BananaOS 的 CI 有两个按需 job：`image`（构建 RG DS / RG DS Plus 镜像）和 `boot`（在 QEMU 里启动镜像并跑完整测试）。它们**只在 Actions 页面手动触发** `workflow_dispatch` 并勾选 "Also build the SD card images" 时运行；产物包含 `qemu-out/*.png` 截图和 `serial.log` 串口日志，可下载回来检查。

来自 fork 的 PR（如本项目的商店条目 PR #512）默认不自动运行 Actions，需要维护者批准 workflow run。这也是 PR #512 反复出现 `action_required` / 审批过期的原因——并非代码检查失败。

---

## 小结

- 改代码 → `sh packaging/check.sh`；
- 改包结构 / 版本 → 同上，它会构建并断言 ZIP；
- 改启动逻辑 → QEMU 整机启动 + 交互模式；
- 涉及商店上架 → catalog JSON 校验 + 请维护者触发带镜像的 CI；
- 只剩渲染 / 触摸 / 性能 → 借机或社区众测。
