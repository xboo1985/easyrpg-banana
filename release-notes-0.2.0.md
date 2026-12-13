## EasyRPG for BananaOS v0.2.0

First-run language selection fix release. Everything from v0.1.0, plus a reliable first-launch flow.

### What's fixed / changed since v0.1.0

- **First-launch language page now really opens** — the picker inserts its own directory into `sys.path` before importing `langpick`, so the saved-language check no longer silently falls back to Chinese-only. Two cross-module `ctypes` struct conflicts (`Color` / `Rect`) are handled by temporarily rebinding `argtypes` inside the language page and restoring them on exit.
- **Button mapping corrected for this handheld** — physical **A** (SDL button 1) launches, physical **B** (SDL button 0) does not; exit is **Start+Select** or long-press Home (0.8 s), both documented in the footer.
- **In-game Chinese panel** — long-press **HOME** while playing suspends the game (progress kept) and opens the Chinese settings panel; **B** returns. The picker's own `Y` key opens the same panel before launch.
- Version bumped to 0.2.0 everywhere (README ×2, packaging script, `VERSION`, release badge).

### Install

1. Download `EasyRPG-v0.2.0-BananaOS-aarch64.zip`.
2. Extract to the root of the first card's data partition (`/data`), merging `store/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own RM2000/2003 game folders (containing `RPG_RT.ldb`) in `Roms/EASYRPG/` on either card. No commercial games are included.

Source tarball: `EasyRPG-v0.2.0-source.tar.gz`.

---

## EasyRPG for BananaOS v0.2.0（简体中文）

首次启动语言选择修复版。包含 v0.1.0 的全部内容，并修复首次打开的语言选择流程。

### 相对 v0.1.0 的修复/变更

- **首次语言页真正能打开**——选择器先把自身目录加入 `sys.path` 再导入 `langpick`，不再静默回退；`Color`/`Rect` 两个跨模块 ctypes 结构体冲突在语言页内临时换绑、退出还原。
- **按键映射按本机实测纠正**——物理 **A** 键（SDL 码 1）启动游戏，物理 B 键不启动；退出用 **Start+Select** 或长按返回键（0.8 秒），底栏有提示。
- **游戏内中文面板**——游戏中长按 **HOME** 挂起游戏（不丢进度）打开中文设置面板，**B 返回**继续；选择器里按 **Y** 也能提前打开同一面板。
- 全仓库版本号升至 0.2.0（双语 README、打包脚本、`VERSION`、徽章）。

### 安装

1. 下载 `EasyRPG-v0.2.0-BananaOS-aarch64.zip`；
2. 解压到第一张卡数据分区的根目录（`/data`），与已有 `store/` 合并；
3. 运行 `sh /data/store/apps/easyrpg/install.sh`（或直接打开磁贴一次，自动完成）；
4. 把你自己的 RM2000/2003 游戏文件夹（含 `RPG_RT.ldb`）放到任意一张卡的 `Roms/EASYRPG/`。安装包不含任何商业游戏。

源码包为 `EasyRPG-v0.2.0-source.tar.gz`。
