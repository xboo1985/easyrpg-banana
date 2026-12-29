<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong></p>

<h1 align="center">EasyRPG for BananaOS</h1>

<p align="center">
  <a href="assets/logo.png"><img src="assets/logo.png" width="120" height="120" alt="EasyRPG for BananaOS 图标"></a>
</p>

<p align="center">
  <a href="assets/current-release.svg"><img src="assets/current-release.svg" alt="当前版本"></a>
  <a href="assets/github-downloads.svg"><img src="assets/github-downloads.svg" alt="GitHub 发布包下载总量"></a>
</p>

<p align="center">面向 Anbernic RG DS / RG DS Plus + BananaOS 的 EasyRPG Player 启动器——在掌机上运行 RPG Maker 2000/2003 游戏，中文标题识别、游戏内中文设置面板。</p>

> **非官方声明。** EasyRPG for BananaOS 是一款面向 BananaOS 的非官方应用，并非由 BananaOS 开发者制作、认可或支持，也不与其存在任何关联。支持与问题反馈请提交到本项目自己的 [issue 追踪器](https://github.com/xboo1985/easyrpg-banana/issues)，而非 BananaOS 项目。

<p align="center"><a href="https://github.com/xboo1985/easyrpg-banana/releases/tag/v0.9.0"><strong>v0.9.0 · 正式版</strong></a> · BananaOS 0.7.1 / 0.8.x</p>

<p align="center">
  <a href="https://github.com/xboo1985/easyrpg-banana/releases/download/v0.9.0/EasyRPG-v0.9.0-BananaOS-aarch64.zip"><strong>下载 ZIP · AArch64 · 39.8 MiB</strong></a> · <a href="#在-bananaos-070-上安装">安装</a> · <a href="THIRD_PARTY.md">来源与致谢</a>
</p>

## 实机截图

v0.9.0 参考 PocketRM 的 APPDSUI 双屏选择器，RG DS Plus 真机 640×480 面板帧（已安装 112 款游戏）：

| 上屏 · 模糊铺底封面货架 | 下屏 · 游戏详情 |
|:---:|:---:|
| ![上屏 · 4×2 模糊铺底封面网格](assets/screenshots/01-picker-top-v090.png) | ![下屏 · 游戏信息与体检行](assets/screenshots/02-picker-bottom-v090.png) |

上屏是 4×2 PocketRM 风格封面货架（同图模糊压暗铺底 + 居中清晰标题图）、存档角标、筛选 chip、页码点与 `EASYRPG v0.9.0` 版本号；下屏显示当前游戏完整路径、引擎、大小、简介与来源、真实存档槽、核心版本与 5 键说明。离线资料库 `assets/gameinfo.json` 收录 114 款 RPG Maker 2000/2003 游戏，配 114 张统一图标、114 张模糊底图与 114 张系统货架封面；新拷入的游戏会自动为启动器和系统货架生成封面。

游戏内双屏实机画面（RG DS Plus，上下屏 1024×768）：

| 游戏内 · 对话 + X 菜单 | 游戏内 · 地图 + 状态菜单 |
|:---:|:---:|
| ![游戏内对话与原生菜单](assets/screenshots/03-gameplay-dialog-v080.png) | ![游戏内地图与状态菜单](assets/screenshots/04-gameplay-status-v080.png) |

游玩时按 **B / Y** 留在上屏；只有按 **X** 时上屏暂停并把 EasyRPG 原生 `Scene_Menu` 压入下屏，下屏按 **B** 逐级返回并恢复上屏操作。

## 这是什么

EasyRPG Player 是运行 RPG Maker 2000/2003 游戏的开源解释器（libretro 核心为 EasyRPG Player 0.8.2）。本仓库是为 RG DS / RG DS Plus + BananaOS 做的一个商店应用：

- **APPDSUI 双屏游戏选择器（v0.9.0）** —— 纯 app 桥接（`bin/easyrpg-app-bridge`）直接驱动两块屏：上屏为 PocketRM 风格 4×2 模糊铺底封面货架、存档角标、筛选 chip、页码点与版本号；下屏为完整路径、引擎/大小、中文简介与来源、真实 `.lsd` 存档槽、动态读取的核心版本与体检行。扫描两张卡的 `roms/easyrpg/` 目录（文件夹型游戏与 `.zip`/`.lzh`/`.squashfs` 包）；方向键或下屏触摸选择，**A 启动**、**Y 游戏内设置**、**X 筛选**、**L/R 翻页**、**Start 应用设置**，双按 **B** / 长按 Home 退出选择器；
- **新游戏自动出封面（v0.9.0）** —— `bin/auto-cover-app.py` 仅用标准库 + 系统 SDL2_image/SDL2_ttf，从解包缓存、`.zip`、`.squashfs` 只读挂载或游戏文件夹提取包内 `Title/` 标题图，同时生成启动器资产（`assets/generated/`、`assets/gameicons_blur/`）和 320×448 PocketRM 风格系统货架封面 `<游戏目录>/media/box/<游戏名>.png`，不写系统分区、不动 `banana-ui`。打开选择器时后台自动补缺，已有封面不覆盖；
- **真实存档 / 核心数据（v0.9.0）** —— 存档数直接读取 `launch-game.sh` 实际使用的 `.easyrpg-{sq,zip}cache/<md5(路径)[:12]>/SaveNN.lsd`，核心行读取 `easyrpg_libretro.so` 内嵌的 `library_version`（EasyRPG Player 0.8.2），不再硬编码；
- **首次语言选择** —— 第一次打开先选中文或 English，记住选择；选择器与设置面板都跟随；
- **GBK 标题识别** —— 掌机 Python 没有 CJK 编解码器，应用内置纯 Python GBK 映射表（`src/assets/gbk_table.bin`，打包时生成），《梦日记》这类中文标题正确显示；日文 Shift-JIS 标题优雅回退到目录名；
- **游戏内重启游戏** —— 在游戏中长按 select 键约 1 秒直接重启当前游戏（从标题画面重新开始）；1 秒内松手取消，游戏继续。
- **双屏原生游戏菜单（v0.8.0）** —— 纯 app 桥接（`bin/easyrpg-ds-bridge`）取得 DRM master 后直接驱动两块屏，无需系统补丁：上屏按 0.7.1 原生操作（地图/战斗中按 **B / Y** 留在上屏），只有按 **X** 时上屏暂停并把 EasyRPG 原生 `Scene_Menu` 压入下屏，**B** 逐级返回并恢复上屏；RetroArch 使用 `video_driver = "null"`，不访问 `/dev/dri/card0`。
- **核心与运行库** —— 基于 EasyRPG Player 0.8.2 本地编译并加入双屏补丁的 aarch64 `easyrpg_libretro.so`，由 `install.sh` 连同 24 个 SONAME 运行库（`/data/retroarch/lib/`）装入 `/data/retroarch/cores/`，并由 `launch-game.sh` 导出 `LD_LIBRARY_PATH` 与 `BANANA_DUALSCREEN`，通过临时 RetroArch 配置设置 `quit_on_close_content = "true"`（退出游戏直接回列表，不改系统主配置）；固定构建版本、运行库与核心校验值记录在 `packaging/core-info.txt`。
- **原生机种与干净卸载** —— `install.sh` 幂等注册 `[easyrpg]`，使用 `perf = powersave`（省电档）并写入 `core.easyrpg`，首次修改前备份原配置；`uninstall.sh` 还原配置/主题图标并执行**完整卸载**：删除核心、磁贴、应用本体，**保留游戏与存档**。安装包不含 `roms/ports`，Ports 里没有安装/卸载入口，无需在 Ports 执行任何操作。完整卸载后如需重装，重新解压 ZIP 即可。
- **游戏封面** —— 每个游戏一张封面，随包附带在 `packaging/covers/`，安装时复制到 `roms/easyrpg/media/box/<游戏名>.png`（原生货架 banana-ui 读取封面的位置）。有官方标题图的游戏用游戏自带美术，没有的用带游戏名的文字封面。安装只在对应游戏存在时添加封面，且不覆盖你已有的封面；卸载只删除本应用添加的封面。

界面全部用 Python 3 + 系统 SDL2/TTF（ctypes）实现，无需编译器。

### 设备支持

- **Anbernic RG DS Plus** —— 在 BananaOS 0.8.0 / 0.8.1 上完成真机验证（含 0.8.1 的 `RPG_GAME_PATH` 修复）。
- **Anbernic RG DS** —— 同一份 aarch64 商店包，共用相同的 `apps/` + `tiles/` 布局与安装流程；BananaOS 的 QEMU 启动测试对两块板型都运行。RG DS 未在真机逐一验证，欢迎在有设备的用户反馈结果。

两块机型共用同一个 ZIP，安装与卸载步骤完全相同。

## 在 BananaOS 0.7.1 上安装

在 **RG DS / RG DS Plus**（BananaOS 0.7.1 或 0.8.x）上：

1. 下载 [v0.9.0 ZIP](https://github.com/xboo1985/easyrpg-banana/releases/download/v0.9.0/EasyRPG-v0.9.0-BananaOS-aarch64.zip)；
2. 解压到第一张卡的 **`/data/store` 目录**。ZIP 顶层直接是 `apps/` 和 `tiles/`，没有 `store/` 外层、也没有 `roms/ports/`；
3. 打开 **EasyRPG** 磁贴一次，`launch.sh` 会自动完成注册；也可手动运行 `sh /data/store/apps/easyrpg/install.sh`；
4. 把你自己的 RM2000/2003 游戏**文件夹**（含 `RPG_RT.ldb`）放到任意一张卡的 `roms/easyrpg/`。ZIP 不含任何商业游戏。

选择器操作：方向键或下屏触摸选择、**A 启动**、**Y 游戏内设置**、**X 筛选**、**L/R 翻页**、**Start 应用设置**，双按 **B** / 长按 Home 退出选择器。

## 构建 / 打包

```sh
# 在本仓库目录执行（需要把 aarch64 核心放到 packaging/ 旁边）
sh packaging/build-package.sh /path/to/easyrpg_libretro.so
# -> dist/EasyRPG-v0.9.0-BananaOS-aarch64.zip
```

没有掌机？见[无设备验证指南](docs/NO-HARDWARE-TESTING.md)：静态校验、QEMU 整机启动，以及哪些项目确实需要真机。

## 说明

- 本机 RetroArch 编译时未包含中文语言包，内置菜单始终是英文；本应用的中文设置面板即为替代。
- GBK 映射表在打包时由 CP936 映射生成，重新生成：`packaging/gen-gbk-table.py`。
- 封面：`install.sh` 会把游戏封面放进 `roms/easyrpg/media/box/`（已存在的同名封面会跳过，重装不会覆盖你的封面）。想自定义，直接替换同名 `<游戏名>.png`；卸载只删除随包附带的那些文件名，你自己额外放的其它图片会保留。
- 卸载：执行 `sh /data/store/apps/easyrpg/uninstall.sh`。它会还原 `systems.conf`、`settings.conf` 与主题图标映射，然后删除核心、磁贴、应用本体和本应用添加的封面——即完整卸载（也会顺带清理旧版本遗留的 Ports 入口，但本安装包本身不含任何 Ports 入口）。`/data/roms/easyrpg` 里的游戏与存档会保留。重装时把 ZIP 重新解压到 `/data/store` 并打开磁贴即可；日志写入 `/data/roms/easyrpg-install.log`。
- CPU 档位为 `perf = powersave`（上限 1.416 GHz，GPU 按需）。实测解释器约 0.3 ms/帧，远低于 16.7 ms 帧预算，省电档足够；只有个别游戏明显卡顿时才建议改 `balanced` / `steady`。

## 来源与致谢

本应用自身代码为 GPL-3.0（见 [LICENSE](LICENSE)）。EasyRPG Player 与 liblcf 核心同为 GPL-3.0，固定构建版本与校验值见 [THIRD_PARTY.md](THIRD_PARTY.md) 及 `packaging/core-info.txt`。
