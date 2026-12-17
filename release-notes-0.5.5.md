## EasyRPG for BananaOS v0.5.5

Cover-art and polish release. Every game now gets a cover on the native shelf. Includes all v0.5.4 changes (writable-cache saves) and the post-0.5.4 fixes (battery-first profile, Chinese menu font, instant exit back to the list).

### What's changed since v0.5.4

- **Game cover art on the shelf** — 59 covers are shipped in the app and installed to `roms/easyrpg/media/box/<game name>.png`, the path banana-ui reads for box art. A game with its own title screen uses that artwork; the rest get a text card with the game's name. Covers are added only for games that are present and never overwrite art you already placed there; uninstall removes only the covers it added.
- **Battery-first CPU profile** — `[easyrpg]` now uses `perf = powersave` (cap 1.416 GHz, GPU on-demand) and `core.easyrpg = easyrpg`. Measured interpreter cost is ~0.3 ms/frame, far below the 16.7 ms frame budget, so the lower clock is enough.
- **Chinese text in the RetroArch menu** — `launch-game.sh` injects the system's Fusion Pixel CJK font via `ozone_font` / `video_font_path` in a temporary append-config, so menu labels and on-screen prompts render in Chinese instead of `?`. The global `retroarch.cfg` is untouched.
- **Instant exit back to the game list** — the game-exit guard now sends SIGTERM to RetroArch as soon as the core unloads the content, instead of writing a QUIT command that RetroArch no longer reads after switching to the dummy core. No menu flash on exit; long-press Select to restart the current game still works.
- **Safe config merge / uninstall** — `merge-systems.py` replaces only the `[easyrpg]` block and keeps other systems; `install.sh` backs up the original config once; `uninstall.sh` restores config/theme, removes the core/tile/app and the covers it added, and keeps games and saves. Chinese **EasyRPG安装 / EasyRPG卸载** entries ship for the Ports shelf.

### Verified

- 2 sample covers confirmed showing on the device shelf, then all 59 covers generated and deployed: 59 games / 59 covers, every game name matched a valid PNG (1.6 MB total).
- A/B measurement against the latest libretro nightly core showed no speed gain (~0.3 ms/frame either way, nightly used ~16% more RAM), so the pinned core is kept.
- Exit guard validated with a controlled test: injecting `Unloading game` into the log terminated the target process within 2 s and wrote no restart marker.
- Shell syntax and embedded Python checked; saves unchanged through the install/uninstall and cover work.

### Install

1. Download `EasyRPG-v0.5.5-BananaOS-aarch64.zip`.
2. Extract to the root of the first card's data partition (`/data`), merging `store/` and `roms/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.lzh`/`.squashfs` packs) in `roms/easyrpg/` on either card. Covers appear automatically for games you have. No commercial games are included.

Source tarball: `EasyRPG-v0.5.5-source.tar.gz`.

---

## EasyRPG for BananaOS v0.5.5（简体中文）

封面与体验完善版本。原生货架里每个游戏都有封面。包含 v0.5.4 的全部改动（可写缓存存档）以及 0.5.4 之后的修复（省电档、中文菜单字体、退出直回列表）。

### 相对 v0.5.4 的改动

- **货架游戏封面** —— 应用随包附带 59 张封面，安装到 `roms/easyrpg/media/box/<游戏名>.png`（banana-ui 读取封面的位置）。有官方标题图的游戏用游戏自带美术，其余用带游戏名的文字封面。只在对应游戏存在时添加，且不覆盖你已有的封面；卸载只删除本应用添加的封面。
- **省电 CPU 档位** —— `[easyrpg]` 改用 `perf = powersave`（上限 1.416 GHz，GPU 按需）并写入 `core.easyrpg = easyrpg`。实测解释器约 0.3 ms/帧，远低于 16.7 ms 帧预算，省电档足够。
- **RetroArch 菜单中文** —— `launch-game.sh` 通过临时 append-config 注入系统自带的 Fusion Pixel CJK 字体（`ozone_font` / `video_font_path`），菜单与屏幕提示显示中文而非问号，不改全局 `retroarch.cfg`。
- **退出直回游戏列表** —— 游戏退出守护改为在核心卸载内容时直接给 RetroArch 发 SIGTERM，替代切到虚拟核心后已失效的 QUIT 命令；退出不再闪现菜单，长按 Select 重启当前游戏照常。
- **安全配置合并 / 卸载** —— `merge-systems.py` 只替换 `[easyrpg]` 段、保留其它系统；`install.sh` 首次修改前备份原配置；`uninstall.sh` 还原配置/主题、删除核心/磁贴/应用及本应用添加的封面，保留游戏与存档。Ports 里另有中文「EasyRPG安装 / EasyRPG卸载」入口。

### 已验证

- 2 张小样封面在掌机货架确认显示，随后生成并部署全部 59 张：59 个游戏 / 59 张封面，每个游戏名都匹配到有效 PNG（共 1.6 MB）。
- 与最新 libretro nightly 核心 A/B 对比无速度优势（均约 0.3 ms/帧，nightly 多占约 16% 内存），故保留固定核心。
- 退出守护可控测试：向日志注入 `Unloading game` 后 2 秒内结束目标进程，且未写重启标记。
- Shell 语法与内嵌 Python 校验通过；安装/卸载与封面工作过程中存档未变。

### 安装

1. 下载 `EasyRPG-v0.5.5-BananaOS-aarch64.zip`。
2. 解压到第一张卡数据分区根目录（`/data`），与已有 `store/`、`roms/` 合并。
3. 运行 `sh /data/store/apps/easyrpg/install.sh`（或直接打开磁贴一次，首次启动自动安装）。
4. 把游戏（含 `RPG_RT.ldb` 的文件夹，或 `.zip`/`.lzh`/`.squashfs` 包）放到任意一张卡的 `roms/easyrpg/`，封面会自动出现。ZIP 不含任何商业游戏。

源码包：`EasyRPG-v0.5.5-source.tar.gz`。
