## EasyRPG for BananaOS v0.3.0

Bugfix release: on first launch, confirming a language no longer starts a game by accident.

### What's fixed / changed since v0.2.0

- **First-run language page no longer launches a game** — the A press used to confirm the language was being read again by the picker's main loop as a launch (rising edge), jumping straight into the first game. The language page now waits for all buttons to be released before returning to the list.
- Version bumped to 0.3.0 everywhere (README ×2, packaging script, `VERSION`, release badge).

### Install

1. Download `EasyRPG-v0.3.0-BananaOS-aarch64.zip`.
2. Extract to the root of the first card's data partition (`/data`), merging `store/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own RM2000/2003 game folders (containing `RPG_RT.ldb`) in `Roms/EASYRPG/` on either card. No commercial games are included.

Source tarball: `EasyRPG-v0.3.0-source.tar.gz`.

---

## EasyRPG for BananaOS v0.3.0（简体中文）

缺陷修复版：首次启动选完语言后不再误进游戏。

### 相对 v0.2.0 的修复/变更

- **首次语言页确认后不再误启动游戏**——之前在语言页按 A 确认的那同一次按压，会被紧接着的主循环又读作一次上升沿，直接启动列表第一项。现在语言页确认后先等所有手柄键松开，再返回列表。
- 全仓库版本号升至 0.3.0（双语 README、打包脚本、`VERSION`、徽章）。

### 安装

1. 下载 `EasyRPG-v0.3.0-BananaOS-aarch64.zip`；
2. 解压到第一张卡数据分区的根目录（`/data`），与已有 `store/` 合并；
3. 运行 `sh /data/store/apps/easyrpg/install.sh`（或直接打开磁贴一次，自动完成）；
4. 把你自己的 RM2000/2003 游戏文件夹（含 `RPG_RT.ldb`）放到任意一张卡的 `Roms/EASYRPG/`。安装包不含任何商业游戏。

源码包为 `EasyRPG-v0.3.0-source.tar.gz`。
