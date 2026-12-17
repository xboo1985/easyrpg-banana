## EasyRPG for BananaOS v0.6.2

Maintenance release. The app directory is reorganised into a tidier layout modelled on the other Store apps, and the shelf-icon cleanup on uninstall is confirmed. Nothing in the game/save path changes. Everything from v0.6.1 is included.

### What's changed since v0.6.1

- **Tidier app layout** — the app folder under `store/apps/easyrpg/` now keeps only the files the Store contract needs at its root (`launch.sh`, `install.sh`, `uninstall.sh`, the picker/menu/language scripts and `VERSION`). Helper scripts move to `bin/` (`auto-cover.py`, `merge-systems.py`, `shelf-icon.py`, `panel-switcher.sh`) and data files move to `assets/` (`icon.png`, `gbk_table.bin`, `LICENSE`, `THIRD_PARTY.md`). Covers stay in `covers/` and the core in `runtime/`. All internal path references were updated together, and the Store contract entries (`package.check`, `menu.launch`, `executable`, `version_file`) are unchanged.
- **Shelf icon cleanup confirmed** — uninstall removes the `icons.easyrpg` mapping from the active theme json while leaving other systems' icons and the user's theme intact. The icon itself lives inside the app folder (`assets/icon.png`), so a full uninstall takes it with it.
- **Documentation** — README (EN/中文) version references updated to v0.6.2.

### What did not change, and why

A unified save directory like GBA DS uses was **not** introduced. EasyRPG's core writes fixed filenames (`Save01.lsd`, ...) with no per-game subfolder: pointing every game at one directory would make all games share and overwrite the same saves. The current design — each game unpacked to its own writable cache with saves inside it — is the correct isolation for this core and is kept.

### Upgrading

This release changes the app folder layout. Extract v0.6.2 over the data partition (`/data`), merging `store/` and `roms/`, then run `sh /data/store/apps/easyrpg/install.sh` once. Saves in `roms/easyrpg/` are untouched by the layout change and carry over.

### Verified

- `packaging/check.sh`: all sections pass (file presence, VERSION, core pin, py_compile, shell syntax, ZIP contents, README badges).
- Isolated install test with the new layout: core copied, `[easyrpg]` registered, `bin/` and `assets/` in place; no stale paths remain in the package.
- Isolated theme test: uninstall removes only `icons.easyrpg`, keeps other icon mappings and the user's theme.
- ZIP verified: 8 contract files at app root, 4 scripts under `bin/`, 4 data files under `assets/`, 85 entries, no old paths left.
- Core unchanged from v0.6.1 (same pinned aarch64 build, MD5 `5b2fd2ea…`).

### Install

1. Download `EasyRPG-v0.6.2-BananaOS-aarch64.zip`.
2. Extract to the root of the data partition (`/data`), merging `store/` and `roms/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.squashfs` packs) in `roms/easyrpg/` on either card. Covers are generated automatically. No commercial games are included.

Source tarball: `EasyRPG-v0.6.2-source.tar.gz`.

---

## EasyRPG for BananaOS v0.6.2（简体中文）

维护版本。应用目录按商店里其他软件的规整布局重新整理，并确认了卸载时的货架图标清理。游戏与存档路径不变。包含 v0.6.1 的全部改动。

### 相对 v0.6.1 的改动

- **应用目录更规整** —— `store/apps/easyrpg/` 根目录现在只保留商店契约要求的文件（`launch.sh`、`install.sh`、`uninstall.sh`、选择器/设置/语言脚本和 `VERSION`）。辅助脚本移入 `bin/`（`auto-cover.py`、`merge-systems.py`、`shelf-icon.py`、`panel-switcher.sh`），数据文件移入 `assets/`（`icon.png`、`gbk_table.bin`、`LICENSE`、`THIRD_PARTY.md`）。封面仍在 `covers/`，核心仍在 `runtime/`。所有内部路径引用已同步更新，商店契约条目（`package.check`、`menu.launch`、`executable`、`version_file`）保持不变。
- **货架图标清理确认** —— 卸载时会从当前主题 json 里删除 `icons.easyrpg` 映射，保留其他系统的图标和用户的主题设置。图标本身放在应用目录内（`assets/icon.png`），完整卸载时随之移除。
- **文档更新** —— README（中/英）版本引用更新到 v0.6.2。

### 没有改动的项及原因

**没有引入** GBA DS 那种系统统一存档目录。EasyRPG 核心使用固定文件名（`Save01.lsd` 等），没有按游戏分的子目录：如果所有游戏都指向同一个目录，它们的存档会互相覆盖。当前「每个游戏解包到自己的可写缓存目录、存档写在其中」的设计，是这个核心下正确的隔离方式，予以保留。

### 升级说明

本版本改变了应用目录布局。把 v0.6.2 解压覆盖到数据分区（`/data`），合并 `store/` 与 `roms/`，然后运行一次 `sh /data/store/apps/easyrpg/install.sh`。`roms/easyrpg/` 里的存档不受布局变化影响，会原样保留。

### 已验证

- `packaging/check.sh`：全部检查通过（文件齐全、VERSION、核心锁定、py_compile、shell 语法、ZIP 内容、README 徽章）。
- 新布局隔离安装测试：核心复制、`[easyrpg]` 注册、`bin/` 与 `assets/` 就位；包内无旧路径残留。
- 主题隔离测试：卸载只删除 `icons.easyrpg`，保留其他图标映射和用户的主题。
- ZIP 验证：应用根目录 8 个契约文件、`bin/` 下 4 个脚本、`assets/` 下 4 个数据文件，共 85 条目，无旧路径残留。
- 核心与 v0.6.1 一致（同一固定 aarch64 构建，MD5 `5b2fd2ea…`）。

### 安装

1. 下载 `EasyRPG-v0.6.2-BananaOS-aarch64.zip`。
2. 解压到数据分区根目录（`/data`），合并 `store/` 与 `roms/`。
3. 运行 `sh /data/store/apps/easyrpg/install.sh`（或打开磁贴一次，首次启动会自动安装）。
4. 把你自己的游戏（含 `RPG_RT.ldb` 的文件夹、`.zip`/`.squashfs` 包）放到任意一张卡的 `roms/easyrpg/`。封面自动生成。ZIP 不含任何商业游戏。

源码包：`EasyRPG-v0.6.2-source.tar.gz`。
