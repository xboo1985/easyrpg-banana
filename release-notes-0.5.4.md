## EasyRPG for BananaOS v0.5.4

Save-fix release. Squashfs game images are now unpacked into a writable cache so in-game saves persist across restarts. Includes all v0.5.3 changes (picker redesign, exit/restart fixes, shelf icon).

### What's changed since v0.5.3

- **Saves work in `.squashfs` games** — the read-only squashfs mount was the reason the in-game Save command was greyed out and saves could not be written. `launch-game.sh` now mounts the image, finds the shallowest `RPG_RT.ldb`, and copies that game directory into a writable cache under `/data/roms/easyrpg/.easyrpg-sqcache/<hash>/` (pure-ASCII path, `ldb` at the root), then launches the core against that writable directory. EasyRPG writes `SaveNN.lsd` beside the game data, so saves survive a reboot. The cache is rebuilt automatically when the source image changes; saves live in the cache and are kept across launches.
- **Fixed cache layout bug** — unpacking used `mv` into an existing cache directory, which nested the game one level deeper and left `RPG_RT.ldb` buried (game would not open). Now expands with `cp -a` and verifies `RPG_RT.ldb` is at the cache root.
- **First-run `retroarch.cfg` on fresh installs** — both `install.sh` and `launch-game.sh` now idempotently copy the system template (`/etc/banana/retroarch.cfg`) to `/data/retroarch/retroarch.cfg` when it is missing, so launching the core directly never falls back to the unusable system-launcher path (`no core easyrpg`) on a freshly installed BananaOS 0.7.0.

### Verified

- Saves confirmed written and persistent for multiple games (7DAY, 怪异症候群, Mogeko Castle) — `Save01.lsd` created in the writable cache and readable after relaunch.
- A valid save placed in a game's cache made its Load entry light up, confirming the save directory is recognized correctly.
- Shell syntax and LF line endings validated; unpack → writable cache → core load path validated end-to-end.

### Note on some games

A few titles (e.g. 废都物语 / Ruina) grey out their own in-game Save command by game design; their Load command works normally when a save file exists. This is a property of the game, not the launcher.

### Install

1. Download `EasyRPG-v0.5.4-BananaOS-aarch64.zip`.
2. Extract to the root of the first card's data partition (`/data`), merging `store/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.lzh`/`.squashfs` packs) in `roms/easyrpg/` on either card. No commercial games are included.

Source tarball: `EasyRPG-v0.5.4-source.tar.gz`.

---

## EasyRPG for BananaOS v0.5.4（简体中文）

存档修复版本。`.squashfs` 游戏镜像现在会解包到可写缓存目录，游戏内存档可在重启后保留。包含 v0.5.3 的全部改动（选择器重设计、退出/重启修复、货架图标）。

### 相对 v0.5.3 的改动

- **`.squashfs` 游戏可以存档了** —— 只读 squashfs 挂载是游戏内"存档"项变灰、无法写入存档的根因。`launch-game.sh` 现在会挂载镜像、找到最浅的 `RPG_RT.ldb`，把该游戏目录整体复制到 `/data/roms/easyrpg/.easyrpg-sqcache/<hash>/` 这个可写缓存目录（纯 ASCII 路径、`ldb` 在根目录），再让核心从这个可写目录启动。EasyRPG 会把 `SaveNN.lsd` 写在游戏数据旁，存档重启后不丢。源镜像变化时缓存自动重建；存档就在缓存里，跨启动保留。
- **修复缓存目录结构 bug** —— 解包时用 `mv` 写入已存在的缓存目录会把游戏多套一层、`RPG_RT.ldb` 被深埋（游戏打不开）。现改为 `cp -a` 展开内容并校验 `RPG_RT.ldb` 在缓存根目录。
- **全新安装时补齐 `retroarch.cfg`** —— `install.sh` 与 `launch-game.sh` 都会在系统缺失时，幂等地把模板 `/etc/banana/retroarch.cfg` 复制到 `/data/retroarch/retroarch.cfg`，避免全新 BananaOS 0.7.0 上直启核心时回退到不可用的系统启动路径（`no core easyrpg`）。

### 已验证

- 多个游戏确认存档写入并持久（7DAY、怪异症候群、Mogeko Castle）——缓存目录生成 `Save01.lsd`，重开游戏可读。
- 放入有效存档后某游戏的"读档"项变亮，确认存档目录被正确识别。
- Shell 语法与 LF 行尾校验通过；解包 → 可写缓存 → 核心加载链路端到端验证。

### 关于个别游戏

少数游戏（如废都物语 / Ruina）由游戏自身设计将游戏内"存档"项置灰；当存在存档文件时其"读档"项正常工作。这是游戏本身的特性，非启动器问题。

### 安装

1. 下载 `EasyRPG-v0.5.4-BananaOS-aarch64.zip`。
2. 解压到第一张卡数据分区根目录（`/data`），与已有 `store/` 合并。
3. 运行 `sh /data/store/apps/easyrpg/install.sh`（或直接打开磁贴一次，首次启动自动安装）。
4. 把游戏（含 `RPG_RT.ldb` 的文件夹，或 `.zip`/`.lzh`/`.squashfs` 包）放到任意一张卡的 `roms/easyrpg/`。ZIP 不含任何商业游戏。

源码包：`EasyRPG-v0.5.4-source.tar.gz`。
