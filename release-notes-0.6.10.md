## EasyRPG for BananaOS v0.6.10

Game-list fix release. v0.6.9's picker walked the whole `roms/easyrpg` tree and listed every `RPG_RT.ldb` it found, including the temporary `RPG_RT.ldb` files that EasyRPG writes inside hidden extraction cache directories (`.easyrpg-sqcache`, `.easyrpg-zipcache`, `.mnt`). Those cache fragments showed up as fake duplicate games with `.ldb` suffixes. v0.6.10 skips every hidden/cache directory and enumerates plain game folders at the top level of `ROMS`, while keeping archives and all v0.6.9 ownership-ledger uninstall protections. The libretro core, game/save paths, UI, controls and ZIP layout are unchanged.

### What's new since v0.6.9

- **Cache directories no longer appear as games (`src/easyrpg-picker.py: scan_games`)** — `os.walk` prunes every directory starting with `.` (`.easyrpg-sqcache`, `.easyrpg-zipcache`, `.mnt`, …), so cached `RPG_RT.ldb` unpack fragments are never listed.
- **Top-level game folders are preserved** — direct folders under `ROMS` that contain `RPG_RT.ldb` are still listed, using the `GameTitle` from `RPG_RT.ini` (GBK-aware) or the folder name, never a `.ldb` filename. Archive games (`.zip`, `.lzh`, `.easyrpg`, `.squashfs`, `.sqsh`) keep their recursive scan; `(st_dev, st_ino)` deduplication keeps exFAT case-insensitive aliases from appearing twice.
- **Direct launch unchanged** — passing a `.ldb` path explicitly on the command line still launches that game directly.
- **`uninstall.sh` settings cleanup edge case** — `grep -v ... && mv` skipped the cleanup when `core.easyrpg` was the only line in `settings.conf` (grep returns 1 when no lines are selected). The uninstaller now uses the same guarded `grep -v ... || true; [ -f tmp ] && mv` pattern as `store-remove.sh`.
- **GBK game titles work from a fresh Store install** — `_gbk_table()` loaded `gbk_table.bin` only from the app root, while the Store package ships it under `assets/gbk_table.bin`, so GBK `GameTitle` strings fell back to folder names. Both locations are now accepted.

### Included from v0.6.9

- Ownership ledger (`bin/owned-files.py`) with SHA-256 records in `/data/banana/.easyrpg-owned.json`; only installer-created, unmodified core/cover files are removed on uninstall. Pre-existing or user-replaced files and legacy installs without a ledger are always kept.
- Store `pre_remove` hook (`store-remove.sh`) and manual `uninstall.sh` share the same safe cleaner; `/data/banana/.cn-easyrpg` is cleared on install and removal.
- Store-native release ZIP `EasyRPG-0.6.10-aarch64.zip` (single root `EasyRPG/`, `post_install=install.sh`, `pre_remove=store-remove.sh`) for the `china-edition` catalog.

### Upgrading

Extract v0.6.10 over the existing install and run `sh /data/store/apps/easyrpg/install.sh` (or let the Store run `post_install`). Existing ownership records, saves, games and caches are preserved. No core replacement is needed.

### Install

1. Download `EasyRPG-v0.6.10-BananaOS-aarch64.zip` (manual install) or `EasyRPG-0.6.10-aarch64.zip` (Store package).
2. For manual install, extract into `/data/store` (merge `apps/` and `tiles/`).
3. Open the EasyRPG tile once, or run `sh /data/store/apps/easyrpg/install.sh`.
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.squashfs` packs) in `roms/easyrpg/` on either card. No commercial games are included.

Source tarball: `EasyRPG-v0.6.10-source.tar.gz`.

---

## EasyRPG for BananaOS v0.6.10（简体中文）

游戏列表修复版本。v0.6.9 的选择器会遍历整个 `roms/easyrpg` 并列出所有 `RPG_RT.ldb`，其中包含 EasyRPG 在隐藏解压缓存目录（`.easyrpg-sqcache`、`.easyrpg-zipcache`、`.mnt`）里生成的临时 `RPG_RT.ldb`，导致列表出现带 `.ldb` 后缀的假游戏条目。v0.6.10 跳过所有隐藏/缓存目录，仅从 `ROMS` 顶层枚举文件夹型游戏；同时保留 v0.6.9 的归属台账安全卸载保护。核心、游戏与存档路径、界面、操作和 ZIP 结构均未改动。

### 相对 v0.6.9 的新增

- **屏蔽缓存目录（`src/easyrpg-picker.py: scan_games`）** —— `os.walk` 跳过所有以 `.` 开头的目录（`.easyrpg-sqcache`、`.easyrpg-zipcache`、`.mnt` 等），缓存中的 `RPG_RT.ldb` 解压碎片不再进入列表。
- **保留顶层文件夹型游戏** —— `ROMS` 顶层含 `RPG_RT.ldb` 的游戏文件夹照常显示，优先取 `RPG_RT.ini` 里的 `GameTitle`（支持 GBK），否则取文件夹名，不再显示 `.ldb` 后缀；压缩包型（`.zip` / `.lzh` / `.easyrpg` / `.squashfs` / `.sqsh`）仍递归扫描，并按 `(st_dev, st_ino)` 去重避免 exFAT 大小写别名重复。
- **命令行直传不变** —— 直接以参数传入 `.ldb` 路径启动游戏的功能保留。
- **`uninstall.sh` 清理边界修复** —— 当 `settings.conf` 中只有 `core.easyrpg` 一行时，`grep -v ... && mv` 会因 grep 无匹配返回 1 而跳过 mv，导致该行残留。现改为与 `store-remove.sh` 一致的 `grep -v ... || true; [ -f tmp ] && mv` 写法。
- **全新商店安装也能正确显示 GBK 中文标题** —— `_gbk_table()` 原先只从应用根目录读 `gbk_table.bin`，而商店包将其放在 `assets/gbk_table.bin`，导致 GBK 的 `GameTitle` 回退为文件夹名。现同时兼容两个位置。

### 继承自 v0.6.9

- 归属台账 `bin/owned-files.py`：以 SHA-256 记录安装器实际创建的核心与封面到 `/data/banana/.easyrpg-owned.json`，卸载仅清理台账内且摘要未变的文件；已有文件、用户替换的文件以及没有台账的旧安装一律保留。
- 商店 `pre_remove` 钩子 `store-remove.sh` 与手动 `uninstall.sh` 共用安全清理；安装/卸载均清除 `/data/banana/.cn-easyrpg`。
- 国区商店包 `EasyRPG-0.6.10-aarch64.zip`（单根 `EasyRPG/`，`post_install=install.sh`，`pre_remove=store-remove.sh`）。

### 升级

将 v0.6.10 解压覆盖现有安装，执行 `sh /data/store/apps/easyrpg/install.sh`（或由商店运行 `post_install`）。已有归属台账、存档、游戏与缓存均保留，无需更换核心。

### 安装

1. 下载 `EasyRPG-v0.6.10-BananaOS-aarch64.zip`（手动安装）或 `EasyRPG-0.6.10-aarch64.zip`（商店包）。
2. 手动安装：解压到 `/data/store`（合并 `apps/` 与 `tiles/`）。
3. 打开一次 EasyRPG 磁贴，或执行 `sh /data/store/apps/easyrpg/install.sh`。
4. 把自己的游戏（含 `RPG_RT.ldb` 的文件夹，或 `.zip` / `.squashfs` 包）放进任一卡的 `roms/easyrpg/`。不包含商业游戏。

源码包：`EasyRPG-v0.6.10-source.tar.gz`。
