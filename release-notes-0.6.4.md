## EasyRPG for BananaOS v0.6.4

BananaOS 0.8.0 compatibility release. Games now launch directly into gameplay on 0.8.0 instead of dropping back to the RetroArch front-end menu. Everything from v0.6.3 is included.

### What's changed since v0.6.3

- **Fixed "opens the emulator instead of the game" on BananaOS 0.8.0** — 0.8.0 changed the RetroArch launch path: its main config resets `quit_on_close_content` to `0` and adds per-core config directories under `retroarch/config/<core>/`, so the old `--appendconfig` override no longer reliably took effect. The launcher now derives a full config from the system config with the quit/menu keys overridden and passes it with `--config` (highest priority), so closing a game returns straight to the picker instead of sitting in the Ozone menu. The picker's fallback launch path applies the same fix.
- **ZIP games unpack to a writable cache** — the libretro core on 0.8.0 could not reliably locate a nested `RPG_RT.ldb` inside a ZIP (`skip game load / implementation will load itself` in the log), then fell back to the front-end menu. `.zip` games are now extracted to `/data/roms/easyrpg/.easyrpg-zipcache/<hash>/`, the shallowest game subtree is flattened so `RPG_RT.ldb` sits at the cache root, and that directory is handed to the core. Caching is invalidated by source mtime+size, and saves land in the writable cache. `.squashfs` handling is unchanged; `.lzh` and plain game folders still pass through to the core.
- **Readable launch log** — the RetroArch verbose log now writes to `/data/roms/easyrpg/.easyrpg-retroarch.log` (SFTP-readable) instead of `/tmp`, so load/unload behaviour can be inspected on the device.
- **New helper** — `apps/easyrpg/bin/unpack-zip.py` performs the safe ZIP extraction (path-traversal guarded, shallowest `RPG_RT.ldb` selected).
- **Documentation** — README (EN/中文) now states compatibility with BananaOS 0.7.0 and 0.8.0.

### What did not change, and why

The app directory, game/save paths, libretro core build, and the Store ZIP layout (`apps/` + `tiles/`, no `store/` wrapper, no Ports entries) are unchanged. No unified save directory was introduced: EasyRPG's core writes fixed `Save01.lsd`-style names with no per-game subfolder, so one shared directory would overwrite saves across games.

### Upgrading

Extract v0.6.4 into `/data/store`, merging `apps/` and `tiles/`, then open the tile once (or run `sh /data/store/apps/easyrpg/install.sh`). Saves in `roms/easyrpg/` are untouched. The first launch of a ZIP game unpacks it once and may take a few seconds.

### Verified

- `packaging/check.sh`: all sections pass — file presence (including `bin/unpack-zip.py`), VERSION, core pin, `py_compile`, shell syntax, GPL license, ZIP contract contents and README badges.
- On-device (RG DS Plus, BananaOS 0.8.0): ZIP games unpack to the cache with `RPG_RT.ldb` at the root; the user confirmed games now play normally.

### Install

1. Download `EasyRPG-v0.6.4-BananaOS-aarch64.zip`.
2. Extract it into `/data/store` (merge `apps/` and `tiles/`).
3. Open the EasyRPG tile once, or run `sh /data/store/apps/easyrpg/install.sh`.
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.squashfs` packs) in `roms/easyrpg/` on either card. Covers are generated automatically. No commercial games are included.

Source tarball: `EasyRPG-v0.6.4-source.tar.gz`.

---

## EasyRPG for BananaOS v0.6.4（简体中文）

BananaOS 0.8.0 兼容版本。修好了 0.8.0 上点游戏后进模拟器前端菜单的问题，现在直接进游戏。包含 v0.6.3 的全部改动。

### 相对 v0.6.3 的改动

- **修复 0.8.0 上「打开游戏进了模拟器」** —— 0.8.0 改变了 RetroArch 启动链路：主配置把 `quit_on_close_content` 重置为 `0`，并新增 `retroarch/config/<core>/` 按核心配置目录，导致旧的 `--appendconfig` 临时覆盖不再可靠。启动器现在从主配置派生一份完整配置、覆盖退出/菜单相关键后通过 `--config` 传入（优先级最高），游戏关闭后直接回到选择器，不再停留在 Ozone 前端菜单。选择器的兜底启动路径也做了同样修复。
- **ZIP 游戏解包到可写缓存** —— 0.8.0 的 libretro core 无法可靠定位 ZIP 里嵌套的 `RPG_RT.ldb`（日志显示「跳过游戏加载 / 实现将自行加载」），随后退回前端菜单。现在 `.zip` 游戏会先解包到 `/data/roms/easyrpg/.easyrpg-zipcache/<hash>/`，取最浅的游戏子树平铺到缓存根，使 `RPG_RT.ldb` 恰好位于根目录，再交给 core。缓存按源文件 mtime+size 失效，存档写在可写缓存里。`.squashfs` 逻辑不变；`.lzh` 与普通游戏文件夹仍原样传给 core。
- **可读的启动日志** —— RetroArch 详细日志改写到 `/data/roms/easyrpg/.easyrpg-retroarch.log`（SFTP 可读），不再放 `/tmp`，便于在掌机上核对加载/卸载信号。
- **新增辅助脚本** —— `apps/easyrpg/bin/unpack-zip.py` 负责安全的 ZIP 解包（防目录穿越、选取最浅的 `RPG_RT.ldb`）。
- **文档更新** —— README（中/英）现注明兼容 BananaOS 0.7.0 与 0.8.0。

### 没有改动的项及原因

应用目录、游戏与存档路径、libretro 核心构建、商店 ZIP 结构（`apps/` + `tiles/`、无 `store/` 外层、无 Ports 入口）均不变。没有引入统一存档目录：EasyRPG 核心使用固定的 `Save01.lsd` 文件名、没有按游戏分子目录，共用目录会导致不同游戏的存档互相覆盖。

### 升级说明

把 v0.6.4 解压到 `/data/store`，合并 `apps/` 与 `tiles/`，然后打开一次磁贴（或执行 `sh /data/store/apps/easyrpg/install.sh`）。`roms/easyrpg/` 里的存档不受影响。首次启动某个 ZIP 游戏会先解包一次，可能需要几秒。

### 已验证

- `packaging/check.sh`：全部通过 —— 文件齐全（含 `bin/unpack-zip.py`）、VERSION、核心校验、`py_compile`、shell 语法、GPL 许可证、ZIP 契约内容与 README 版本号。
- 实机（RG DS Plus，BananaOS 0.8.0）：ZIP 游戏解包到缓存且 `RPG_RT.ldb` 位于根目录；用户确认游戏现已正常游玩。

### 安装

1. 下载 `EasyRPG-v0.6.4-BananaOS-aarch64.zip`。
2. 解压到 `/data/store`（合并 `apps/` 与 `tiles/`）。
3. 打开一次 EasyRPG 磁贴，或执行 `sh /data/store/apps/easyrpg/install.sh`。
4. 把你自己的游戏（含 `RPG_RT.ldb` 的文件夹、`.zip`/`.squashfs` 包）放到任意一张卡的 `roms/easyrpg/`。封面自动生成。ZIP 不含任何商业游戏。

源码包：`EasyRPG-v0.6.4-source.tar.gz`。
