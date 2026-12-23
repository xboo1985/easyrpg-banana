## EasyRPG for BananaOS v0.7.0

Dual-model release for **RG DS (640x480)** and **RG DS Plus (1024x768)**. All three SDL front ends (game picker, settings menu, first-run language picker) create their window at the active panel's native resolution and call `SDL_RenderSetLogicalSize(renderer, 1024, 768)`, so the whole UI keeps its existing 1024x768 logical coordinates while SDL scales it to the real panel. On RG DS Plus the window and scaling are effectively 1:1, so v0.6.x visuals and coordinates are unchanged; on RG DS the same package now fits the 640x480 panel without cropping. The libretro core, game/save paths, controls, ownership-ledger uninstall protection and ZIP layout are unchanged.

### What's new in v0.7.0

- **Panel-adaptive SDL windows (`src/easyrpg-picker.py`, `src/easyrpg-menu.py`, `src/langpick.py`)** — query `SDL_GetCurrentDisplayMode(0)` and create a normal (non-fullscreen, KMSDRM-safe) window at the panel size, falling back to 1024x768 if the query fails. No `FULLSCREEN` flag is introduced.
- **Fixed logical coordinate space** — `SDL_RenderSetLogicalSize(ren, 1024, 768)` keeps every existing draw call, font size and hit area in one coordinate system; both devices share a single package and a single set of UI assets.
- **Store catalog support** — the `china-edition` EasyRPG entry declares `devices: ["rgds", "rgds-plus"]` and describes both models. Release resolution stays dynamic (`tag_prefix: "v"`, `EasyRPG-{version}-aarch64.zip`), so v0.7.0 is picked up without a hard-coded version in the catalog.

### Known trade-off

On RG DS, the 1024x768 logical layout is scaled by 0.625x: 28 px / 20 px logical fonts render at roughly 17.5 px / 12.5 px physical pixels. Readable for the picker and settings menu, but smaller than on RG DS Plus; a native 640x480 layout would be a separate, larger UI change.

### Included from v0.6.10 / v0.6.11

- Hidden/cache directory pruning in `scan_games()` (`.easyrpg-sqcache`, `.easyrpg-zipcache`, `.mnt`), top-level game folders preserved, GBK `GameTitle` loaded from `assets/gbk_table.bin` as well as the app root, and the `settings.conf` `grep -v` uninstall fix.
- SHA-256 ownership ledger (`/data/banana/.easyrpg-owned.json`) shared by `uninstall.sh` and `store-remove.sh`; only installer-created, unmodified core/cover files are removed.

### Install / upgrade

Extract over the existing install and run `sh /data/store/apps/easyrpg/install.sh` (or let the Store run `post_install`). Games, saves, caches and ownership records are preserved. No core replacement is needed.

Download `EasyRPG-v0.7.0-BananaOS-aarch64.zip` (manual install) or `EasyRPG-0.7.0-aarch64.zip` (Store package). Source tarball: `EasyRPG-v0.7.0-source.tar.gz`.

---

## EasyRPG for BananaOS v0.7.0（简体中文）

RG DS（640×480）与 RG DS Plus（1024×768）双机型适配版本。三个 SDL 界面（游戏选择器、设置菜单、首次启动语言选择页）改为按当前面板原生分辨率创建普通窗口，并调用 `SDL_RenderSetLogicalSize(renderer, 1024, 768)`：所有 UI 继续沿用原有 1024×768 逻辑坐标，由 SDL 自动缩放到真实面板。RG DS Plus 下窗口与缩放基本为 1:1，与 v0.6.x 视觉和坐标完全一致；RG DS 下同一份安装包不再被裁切。核心、游戏与存档路径、按键、安全卸载保护及 ZIP 结构均未改动。

### v0.7.0 新增

- **面板自适应窗口（`src/easyrpg-picker.py`、`src/easyrpg-menu.py`、`src/langpick.py`）** —— 通过 `SDL_GetCurrentDisplayMode(0)` 获取面板尺寸，创建普通窗口（不使用 FULLSCREEN，沿用 KMSDRM 真机验证结论），查询失败时回退 1024×768。
- **统一逻辑坐标** —— `SDL_RenderSetLogicalSize(ren, 1024, 768)` 让所有绘制、字号和点击区域保持同一坐标系，两台掌机共用一份安装包和一套 UI 资源。
- **商店目录双机型声明** —— `china-edition` 的 EasyRPG 条目改为 `devices: ["rgds", "rgds-plus"]`，简介同步覆盖双机型；版本仍由 Release 动态解析，无需在 catalog 中写死版本号。

### 已知取舍

RG DS 上 1024×768 逻辑布局按 0.625× 缩放：28 px / 20 px 逻辑字号实际约 17.5 px / 12.5 px 物理像素，菜单可读但比 RG DS Plus 偏小；若要做 640×480 原生排版，属于另一档较大的 UI 改造。

### 沿用 v0.6.10

- `scan_games()` 跳过隐藏/缓存目录、保留顶层文件夹游戏；GBK 标题同时支持 `assets/gbk_table.bin`；修复 `settings.conf` 仅含 `core.easyrpg` 时的卸载残留。
- SHA-256 归属台账（`/data/banana/.easyrpg-owned.json`）由 `uninstall.sh` 与 `store-remove.sh` 共用，仅删除安装时创建且未变更的核心与封面文件。

### 安装 / 升级

覆盖安装后执行 `sh /data/store/apps/easyrpg/install.sh`（或由商店执行 `post_install`）。游戏、存档、缓存和归属记录均保留，无需更换核心。

手动安装包 `EasyRPG-v0.7.0-BananaOS-aarch64.zip`，商店包 `EasyRPG-0.7.0-aarch64.zip`，源码包 `EasyRPG-v0.7.0-source.tar.gz`。
