## EasyRPG for BananaOS v0.6.1

Maintenance release. The uninstaller now performs a truly complete removal: it deletes both Ports entries and the whole app alongside the core and tile. Everything from v0.6.0 is included.

### What's changed since v0.6.0

- **Complete uninstall** — running **EasyRPG卸载** (or `uninstall.sh`) now also deletes the `EasyRPG安装.sh` and `EasyRPG卸载.sh` entries from `roms/ports/`, together with the app directory (`install.sh`, `uninstall.sh`, picker, launcher, covers and runtime core). Previously the Ports install entry was left behind as a dead shortcut: after an uninstall it pointed at a missing `install.sh` and silently did nothing, which is exactly what caused the "Ports install has no effect" reports. It now removes the whole installation cleanly. Your games and saves in `roms/easyrpg/` are still preserved. To reinstall, extract the ZIP and run `install.sh` again — the Ports entries come back with it.
- **Documentation** — README (EN/中文) updated to describe the complete-uninstall behavior and how to reinstall afterwards.

### Why this matters

On a freshly reinstalled system, tapping the Ports install entry repeatedly produced nothing but `missing /data/store/apps/easyrpg/install.sh` in the log: an earlier uninstall had removed the app body that the entry depends on. With v0.6.1 there is no half-installed state — uninstall takes the entry with it, so a visible entry always means the app is installed. Reinstall is a single ZIP extract + `install.sh`.

### Verified

- Isolated uninstall test: app directory, `install.sh`, Ports install/uninstall entries, installed core and tile all removed; `[easyrpg]` and `core.easyrpg` config entries removed; theme icon mapping restored; games/saves directory untouched.
- `packaging/check.sh`: all sections pass (file presence, VERSION, core pin, py_compile, shell syntax, ZIP contents, README badges).
- Core unchanged from v0.6.0 (same pinned aarch64 build, MD5 `5b2fd2ea…`).

### Install

1. Download `EasyRPG-v0.6.1-BananaOS-aarch64.zip`.
2. Extract to the root of the data partition (`/data`), merging `store/` and `roms/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.squashfs` packs) in `roms/easyrpg/` on either card. Covers are generated automatically. No commercial games are included.

If you are upgrading from a version where the Ports entries were left as dead shortcuts, run the new uninstall once (or just extract v0.6.1 over the top) to restore a consistent state.

Source tarball: `EasyRPG-v0.6.1-source.tar.gz`.

---

## EasyRPG for BananaOS v0.6.1（简体中文）

维护版本。卸载现在执行**真正完整的移除**：连同核心与磁贴一起，删除两个 Ports 入口和整个应用本体。包含 v0.6.0 的全部改动。

### 相对 v0.6.0 的改动

- **完整卸载** —— 执行「EasyRPG卸载」（或 `uninstall.sh`）时，现在会一并删除 `roms/ports/` 里的 `EasyRPG安装.sh` 和 `EasyRPG卸载.sh` 两个入口，以及应用目录（`install.sh`、`uninstall.sh`、选择器、启动器、封面与运行时核心）。此前卸载后 Ports 的安装入口会残留成一个空壳：它指向已不存在的 `install.sh`，点了只会写一行日志、什么也不做——这正是「Ports 安装没有作用」问题的根源。现在卸载会干净地移除整套安装。`/roms/easyrpg/` 里的游戏与存档仍然保留。重装时重新解压 ZIP 并运行 `install.sh`，两个入口也会随之恢复。
- **文档更新** —— README（中/英）已更新，说明完整卸载行为及后续重装方式。

### 为什么重要

在新装的系统上反复点 Ports 安装入口，日志里只有 `missing /data/store/apps/easyrpg/install.sh`：因为此前的卸载删掉了入口所依赖的应用本体。v0.6.1 不再留下半安装状态——卸载会把入口一起带走，所以只要入口还在，就说明应用确实已安装。重装只需解压 ZIP 再运行一次 `install.sh`。

### 已验证

- 隔离卸载测试：应用目录、`install.sh`、Ports 安装/卸载入口、已装核心与磁贴全部删除；`[easyrpg]` 与 `core.easyrpg` 配置移除；主题图标映射还原；游戏/存档目录未受影响。
- `packaging/check.sh`：全部检查通过（文件齐全、VERSION、核心锁定、py_compile、shell 语法、ZIP 内容、README 徽章）。
- 核心与 v0.6.0 一致（同一固定 aarch64 构建，MD5 `5b2fd2ea…`）。

### 安装

1. 下载 `EasyRPG-v0.6.1-BananaOS-aarch64.zip`。
2. 解压到数据分区根目录（`/data`），合并 `store/` 与 `roms/`。
3. 运行 `sh /data/store/apps/easyrpg/install.sh`（或打开磁贴一次，首次启动会自动安装）。
4. 把你自己的游戏（含 `RPG_RT.ldb` 的文件夹、`.zip`/`.squashfs` 包）放到任意一张卡的 `roms/easyrpg/`。封面自动生成。ZIP 不含任何商业游戏。

如果你是从「入口残留成空壳」的旧版本升级，运行一次新版卸载（或直接把 v0.6.1 解压覆盖上去）即可恢复到一致状态。

源码包：`EasyRPG-v0.6.1-source.tar.gz`。
