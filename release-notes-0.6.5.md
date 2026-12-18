## EasyRPG for BananaOS v0.6.5

BananaOS 0.8.1 verified release. Games now launch directly into gameplay on the 0.8.x series (0.8.0 and 0.8.1), confirmed on real hardware. Everything from v0.6.4 is included.

### What's changed since v0.6.4

- **Fixed "opens the emulator instead of the game" on 0.8.x** — the newer RetroArch shipped with 0.8.x tells the EasyRPG core to load the game itself (`SET_SUPPORT_NO_GAME: no`, `skip game load — implementation will load itself`). The core locates the game through the `RPG_GAME_PATH` environment variable, not the ROM path argument. Without it the core reported `no game, starting dummy core`, shut down after ~2 s, and dropped back to the RetroArch front-end menu — what looked like "entering the emulator". The launcher now exports `RPG_GAME_PATH` pointing at the directory containing `RPG_RT.ldb` (accepting a bare `.ldb` path, a game folder, or the unpacked ZIP/squashfs cache). The picker's fallback launch path applies the same fix.
- **Verified on BananaOS 0.8.1 hardware** — after a clean 0.8.1 install, the game launches directly: the RetroArch log no longer shows `SHUTDOWN` / `no game, starting dummy core`, and the game framebuffer is rendered to both panels (`[KMS] New FB: 1024x768`). ZIP games unpack to a writable cache (from v0.6.4) and load correctly.
- **Documentation** — README (EN/中文) now states compatibility with BananaOS 0.7.0 and 0.8.x.

### What did not change, and why

The app directory, game/save paths, libretro core build, and the Store ZIP layout (`apps/` + `tiles/`, no `store/` wrapper, no Ports entries) are unchanged. No unified save directory was introduced: EasyRPG's core writes fixed `Save01.lsd`-style names with no per-game subfolder, so one shared directory would overwrite saves across games.

### Upgrading

Extract v0.6.5 into `/data/store`, merging `apps/` and `tiles/`, then open the tile once (or run `sh /data/store/apps/easyrpg/install.sh`). On a fresh 0.8.x system the installer bootstraps `systems.conf`, a minimal `retroarch.cfg`, copies the core and registers `[easyrpg]`. Saves in `roms/easyrpg/` are untouched. The first launch of a ZIP game unpacks it once and may take a few seconds.

### Verified

- `packaging/check.sh`: all sections pass — file presence (including `bin/unpack-zip.py`), VERSION, core pin, `py_compile`, shell syntax, GPL license, ZIP contract contents and README badges.
- On-device (RG DS Plus, BananaOS 0.8.1): game launches directly into gameplay; no `SHUTDOWN` / dummy-core fallback in the RetroArch log; game framebuffer rendered to both panels.

### Store submission

PR #512 catalog entry needs no change: `package.root` is `apps/easyrpg`, all contract paths resolve inside the ZIP, and the asset template `EasyRPG-v{version}-BananaOS-aarch64.zip` follows this release automatically. The PR is currently listed in the 0.8.1 integration backlog (#576) as needing a CI rerun (fork PR's workflow was never approved) — a maintainer has been asked to approve/re-run it.

### Install

1. Download `EasyRPG-v0.6.5-BananaOS-aarch64.zip`.
2. Extract it into `/data/store` (merge `apps/` and `tiles/`).
3. Open the EasyRPG tile once, or run `sh /data/store/apps/easyrpg/install.sh`.
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.squashfs` packs) in `roms/easyrpg/` on either card. Covers are generated automatically. No commercial games are included.

Source tarball: `EasyRPG-v0.6.5-source.tar.gz`.

---

## EasyRPG for BananaOS v0.6.5（简体中文）

BananaOS 0.8.1 实机验证版本。0.8.x 系列（0.8.0 与 0.8.1）现已直接进游戏，已在实机确认。包含 v0.6.4 的全部改动。

### 相对 v0.6.4 的改动

- **修复 0.8.x 上「打开游戏进了模拟器」** —— 0.8.x 新版 RetroArch 让 EasyRPG core 自行加载游戏（`SET_SUPPORT_NO_GAME: no`、`跳过游戏加载，实现将自行加载`）。core 通过环境变量 `RPG_GAME_PATH` 定位含 `RPG_RT.ldb` 的目录，而不是命令行传入的 ROM 路径。缺失时 core 报「没有游戏，启动虚拟核心」、约 2 秒后 SHUTDOWN 退回前端菜单——看起来就是"进了模拟器"。启动器现在导出 `RPG_GAME_PATH` 指向含 `RPG_RT.ldb` 的目录（支持裸 ldb 路径、游戏文件夹、解包后的 zip/squashfs 缓存）。选择器兜底路径同步修复。
- **BananaOS 0.8.1 实机验证** —— 全新安装 0.8.1 后游戏直接启动：RetroArch 日志不再出现 `SHUTDOWN` /「没有游戏，启动虚拟核心」，游戏画面渲染到双屏（`[KMS] New FB: 1024x768`）。ZIP 游戏解包到可写缓存（v0.6.4 引入）并正常加载。
- **文档更新** —— README（中/英）现注明兼容 BananaOS 0.7.0 与 0.8.x。

### 没有改动的项及原因

应用目录、游戏与存档路径、libretro 核心构建、商店 ZIP 结构（`apps/` + `tiles/`、无 `store/` 外层、无 Ports 入口）均不变。没有引入统一存档目录：EasyRPG 核心使用固定的 `Save01.lsd` 文件名、没有按游戏分子目录，共用目录会导致不同游戏的存档互相覆盖。

### 升级说明

把 v0.6.5 解压到 `/data/store`，合并 `apps/` 与 `tiles/`，然后打开一次磁贴（或执行 `sh /data/store/apps/easyrpg/install.sh`）。全新 0.8.x 系统上，安装器会自动补齐 `systems.conf`、最小 `retroarch.cfg`、复制核心并注册 `[easyrpg]`。`roms/easyrpg/` 里的存档不受影响。首次启动 ZIP 游戏会先解包一次，可能需要几秒。

### 已验证

- `packaging/check.sh`：全部通过 —— 文件齐全（含 `bin/unpack-zip.py`）、VERSION、核心校验、`py_compile`、shell 语法、GPL 许可证、ZIP 契约内容与 README 版本号。
- 实机（RG DS Plus，BananaOS 0.8.1）：游戏直接进游戏；RetroArch 日志无 `SHUTDOWN` / 虚拟核心回退；游戏画面渲染到双屏。

### 商店提交

PR #512 的 catalog 条目无需改动：`package.root` 为 `apps/easyrpg`，所有契约路径在 ZIP 内均可解析，资源模板 `EasyRPG-v{version}-BananaOS-aarch64.zip` 自动跟随本版本。该 PR 目前在 0.8.1 集成清单（#576）中标为需要重跑 CI（fork PR 的 workflow 从未获批准）——已请求 maintainer 批准/重跑。

### 安装

1. 下载 `EasyRPG-v0.6.5-BananaOS-aarch64.zip`。
2. 解压到 `/data/store`（合并 `apps/` 与 `tiles/`）。
3. 打开一次 EasyRPG 磁贴，或执行 `sh /data/store/apps/easyrpg/install.sh`。
4. 把你自己的游戏（含 `RPG_RT.ldb` 的文件夹、`.zip`/`.squashfs` 包）放到任意一张卡的 `roms/easyrpg/`。封面自动生成。ZIP 不含任何商业游戏。

源码包：`EasyRPG-v0.6.5-source.tar.gz`。
