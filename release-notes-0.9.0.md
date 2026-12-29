## EasyRPG for BananaOS v0.9.0

Launcher UI refresh for **RG DS** and **RG DS Plus**, inspired by PocketRM. Pure app update: the bundled core (`EasyRPG Player 0.8.2`, SHA256 `cd4e109f…`), gameplay bridges, `launch-game.sh`, save files and every system partition file remain untouched.

### What's new in v0.9.0

- **PocketRM-style shelf cover grid (upper screen).** 4×2 layout, 8 games per page, generous 16 px column / 20 px row spacing, amber-gold accents and corner marks, dimmed blurred cover backdrop with centered crisp title art (114 offline blurred backdrops baked in `assets/gameicons_blur/`), save-slot badges, adaptive filter chips, page dots and `L/R` page hint.
- **Structured game info (lower screen).** Large title, engine / slot / size, full path, synopsis and source, real save slots and last-played date, dynamic core version, a 4-row health check (icon / synopsis / files / core) and a 5-key legend.
- **Automatic cover art for new games.** `bin/auto-cover-app.py` uses only stdlib + system SDL2_image/SDL2_ttf to extract `Title/` artwork from the existing unpack cache, `.zip`, `.squashfs` mount or game folder. It generates both picker assets (`assets/generated/`, `assets/gameicons_blur/<md5(path)[:12]>.png`) and 320×448 PocketRM-style system shelf boxart in `<game-dir>/media/box/<stem>.png` on both SD cards. Runs in the background when the picker opens; a START settings entry can trigger it manually; existing art is never overwritten.
- **Real save and core data.** Save counts now read the actual `.easyrpg-{sq,zip}cache/<md5(launch path)[:12]>/SaveNN.lsd` directories written by `launch-game.sh` (with path-case alias handling and slot deduplication) instead of non-existent `<stem>.save` folders. The core line reads `library_version` directly from `easyrpg_libretro.so` (`EasyRPG Player 0.8.2`) instead of a hardcoded `0.8.1.1`.
- **Controls.** **A** launch, **Y** in-game settings, **X** filter, **L/R** page, **Start** app settings (language, rescan, in-game settings, database stats, clear icon cache, generate missing covers, diagnostics), double **B** or long Home exits the picker. First-run language cards switch Chinese / English immediately.
- **Performance.** Offline pre-baked blurred backdrops keep blur cost at zero on the handheld; page-lazy card caching keeps 224 games at ~0.067 s scan + ~0.54 s render.

### Verification

- `packaging/check.sh`: **ALL OK** — 463-entry install ZIP with 24 runtime libs, 114 icons + 114 blurred backdrops + 114 shelf boxart, READMEs/badge in sync.
- RG DS Plus device tests: 224 games scanned from both cards (112 + 112, 0 empty/missing), 13 games with 24 deduplicated save slots, core detected as `EasyRPG Player 0.8.2`, gap/blur/save/core renders verified from the SHM frames.
- Simulated new-game auto-cover (zip + squashfs, both cards): picker covers and 320×448 shelf boxart generated correctly; original scraped boxart restored afterwards, `--dry-run` reports 0 pending, no leftover bridge processes.

### Upgrade

Extract over the existing install and run `sh /data/store/apps/easyrpg/install.sh` (or let the Store run `post_install`). Games, saves, caches, UI language and settings are preserved.

Manual install `EasyRPG-v0.9.0-BananaOS-aarch64.zip`, Store package `EasyRPG-0.9.0-aarch64.zip`, source tarball `EasyRPG-v0.9.0-source.tar.gz`, checksums `SHA256SUMS-v090`.

---

## EasyRPG for BananaOS v0.9.0（简体中文）

面向 **RG DS** 与 **RG DS Plus** 的启动器界面升级，参考 PocketRM 设计。纯 app 更新：内置核心（EasyRPG Player 0.8.2，SHA256 `cd4e109f…`）、游戏桥接、`launch-game.sh`、存档与系统分区文件均未改动。

### v0.9.0 新增

- **PocketRM 风格模糊铺底封面货架（上屏）**：4×2 网格、每页 8 款、列间距 16 px / 行间距 20 px，琥珀金配色与四角亮金角标；同图模糊压暗铺底 + 居中清晰标题图（随包内置 114 张离线模糊底图），存档角标、自适应筛选 chip、页码点与 `L/R` 翻页提示。
- **结构化游戏详情（下屏）**：大标题、引擎/卡位/大小、完整路径、简介与来源、真实存档槽与最近游玩时间、动态核心版本、图标/简介/文件/核心 4 项体检行与 5 键说明。
- **新游戏自动出封面**：`bin/auto-cover-app.py` 仅用标准库 + 系统 SDL2_image/SDL2_ttf，从解包缓存、`.zip`、`.squashfs` 只读挂载或游戏文件夹提取包内 `Title/` 标题图，同时生成启动器资产（`assets/generated/`、`assets/gameicons_blur/<md5(路径)[:12]>.png`）与双卡 320×448 PocketRM 风格系统货架封面 `<游戏目录>/media/box/<游戏名>.png`。打开选择器时后台自动补缺，START 设置页也可手动生成；已有封面不覆盖。
- **真实存档与核心数据**：存档数读取 `launch-game.sh` 实际使用的 `.easyrpg-{sq,zip}cache/<md5(启动路径)[:12]>/SaveNN.lsd`（含路径大小写别名与槽名去重），核心行实时读取 `easyrpg_libretro.so` 的 `library_version`（EasyRPG Player 0.8.2），不再硬编码 `0.8.1.1`。
- **按键**：**A 启动**、**Y 游戏内设置**、**X 筛选**、**L/R 翻页**、**Start 应用设置**（语言、重扫目录、游戏内设置、资料库统计、清理图标缓存、生成缺失封面、诊断包），双按 **B** / 长按 Home 退出；首次语言卡片中英文即时切换。
- **性能**：模糊底图离线预烘焙，掌机零模糊计算；按页懒加载，224 款游戏扫描约 0.067 s、渲染约 0.54 s。

### 验证

- `packaging/check.sh`：**ALL OK**（463 项安装包、24 个运行库、114 张图标 + 114 张模糊底图 + 114 张货架封面、README 与徽章同步）。
- RG DS Plus 掌机实测：两张卡共 224 款游戏（112 + 112，无空文件/失效路径），13 款有 24 个去重存档槽，核心识别为 `EasyRPG Player 0.8.2`，间距/模糊/存档/核心画面均从 SHM 抓帧核对。
- 模拟新游戏自动出封面（zip + squashfs，双卡）：启动器封面与 320×448 货架封面均正确生成；测试后恢复原搜刮封面，`--dry-run` 0 待办，无残留桥接进程。

### 升级方式

覆盖安装后执行 `sh /data/store/apps/easyrpg/install.sh`（或由商店执行 `post_install`）。游戏、存档、缓存、界面语言与设置均保留。

手动安装包 `EasyRPG-v0.9.0-BananaOS-aarch64.zip`，商店包 `EasyRPG-0.9.0-aarch64.zip`，源码包 `EasyRPG-v0.9.0-source.tar.gz`，校验和 `SHA256SUMS-v090`。
