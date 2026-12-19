## EasyRPG for BananaOS v0.6.6

Reliability release: RetroArch startup and game-exit failures are now reported to the player instead of failing silently. Everything from v0.6.5 is included. No changes to the core, game/save paths, or Store package layout.

### What's changed since v0.6.5

- **Empty or damaged core no longer fails silently** — the launcher now requires the libretro core to be present, non-empty, and readable before using it. If a system update replaces `easyrpg_libretro.so` with an empty/corrupt file, the app shows a one-shot notice (*"Core unavailable, fell back to system launcher"*) and falls back to the system launcher, instead of leaving RetroArch failing with no explanation.
- **Game crashes are reported** — when a game exits with a non-zero status (a crash or a load failure), the picker footer shows a notice (*"Game exited unexpectedly, please select again"*) for a few seconds when the picker reopens. Normal exits and the in-game Select-to-restart path are unaffected and show no notice.
- Notices are shown once and auto-dismiss after ~6 seconds; they do not block input or change any game behaviour.

### What did not change, and why

The app directory, game/save paths, libretro core build, and the Store ZIP layout (`apps/` + `tiles/`, no `store/` wrapper, no Ports entries) are unchanged. Nothing here touches saves or the core ABI, so this is a safe drop-in update over v0.6.5.

### Upgrading

Extract v0.6.6 into `/data/store`, overwriting `apps/easyrpg/launch-game.sh` and `apps/easyrpg/easyrpg-picker.py` (or extract the whole ZIP, merging `apps/` and `tiles/`). Saves in `roms/easyrpg/` are untouched. No reinstall or core replacement is needed.

### Verified

- `packaging/check.sh`: all sections pass — file presence, VERSION, core pin, `py_compile`, shell syntax, GPL license, ZIP contract contents and README badges.
- `take_exit_notice()` unit checks: no-file, `core_unavailable`, `game_crash`, unknown kind, and empty file all handled correctly.
- `sh -n` / `py_compile`: clean.

### Store submission

PR #512 catalog entry needs no change: the version is discovered from `apps/easyrpg/VERSION` via `version_match`, and the asset template `EasyRPG-v{version}-BananaOS-aarch64.zip` follows this release automatically.

### Install

1. Download `EasyRPG-v0.6.6-BananaOS-aarch64.zip`.
2. Extract it into `/data/store` (merge `apps/` and `tiles/`).
3. Open the EasyRPG tile once, or run `sh /data/store/apps/easyrpg/install.sh`.
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.squashfs` packs) in `roms/easyrpg/` on either card. Covers are generated automatically. No commercial games are included.

Source tarball: `EasyRPG-v0.6.6-source.tar.gz`.

---

## EasyRPG for BananaOS v0.6.6（简体中文）

可靠性更新：RetroArch 启动与游戏退出失败现在会明确提示玩家，不再静默失败。包含 v0.6.5 的全部改动。核心、游戏与存档路径、商店包结构均未改动。

### 相对 v0.6.5 的改动

- **核心文件为空/损坏不再静默失败** —— 启动器现在要求 libretro 核心「存在、非空、可读」才使用。若系统更新把 `easyrpg_libretro.so` 覆盖成空文件/损坏文件，应用会显示一次性提示（「核心不可用，已回退系统启动」）并回退到系统启动器，而不是让 RetroArch 无声地失败。
- **游戏崩溃会提示** —— 游戏以非 0 状态退出（崩溃或加载失败）时，选择器重新打开后会在底栏显示提示（「游戏意外退出，请重新选择」）数秒。正常退出与游戏内长按 Select 重启不受影响、不弹提示。
- 提示只显示一次、约 6 秒后自动消失，不阻塞操作，也不改变任何游戏行为。

### 没有改动的项及原因

应用目录、游戏与存档路径、libretro 核心构建、商店 ZIP 结构（`apps/` + `tiles/`、无 `store/` 外层、无 Ports 入口）均不变。本次改动不涉及存档或核心 ABI，可安全覆盖升级。

### 升级说明

把 v0.6.6 解压到 `/data/store`，覆盖 `apps/easyrpg/launch-game.sh` 与 `apps/easyrpg/easyrpg-picker.py`（或直接解压整个 ZIP，合并 `apps/` 与 `tiles/`）。`roms/easyrpg/` 里的存档不受影响。无需重装或更换核心。

### 已验证

- `packaging/check.sh`：全部通过 —— 文件齐全、VERSION、核心校验、`py_compile`、shell 语法、GPL 许可证、ZIP 契约内容与 README 版本号。
- `take_exit_notice()` 单元测试：无文件、`core_unavailable`、`game_crash`、未知类型、空文件五种情况均正确处理。
- `sh -n` / `py_compile`：无错误。

### 商店提交

PR #512 的 catalog 条目无需改动：版本通过 `version_match` 从 `apps/easyrpg/VERSION` 读取，资源模板 `EasyRPG-v{version}-BananaOS-aarch64.zip` 自动跟随本版本。

### 安装

1. 下载 `EasyRPG-v0.6.6-BananaOS-aarch64.zip`。
2. 解压到 `/data/store`（合并 `apps/` 与 `tiles/`）。
3. 打开一次 EasyRPG 磁贴，或执行 `sh /data/store/apps/easyrpg/install.sh`。
4. 把你自己的游戏（含 `RPG_RT.ldb` 的文件夹、`.zip`/`.squashfs` 包）放到任意一张卡的 `roms/easyrpg/`。封面自动生成。ZIP 不含任何商业游戏。

源码包：`EasyRPG-v0.6.6-source.tar.gz`。
