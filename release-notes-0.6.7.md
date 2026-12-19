## EasyRPG for BananaOS v0.6.7

Bug-fix release. A full source review found five issues; all are fixed here. Includes everything from v0.6.6. No changes to the libretro core, game/save paths, or the Store package layout.

### What's fixed since v0.6.6

- **Normal game exit no longer shows a false "exited unexpectedly" notice** — v0.6.6 treated any non-zero exit status as a crash, but the launcher's normal exit path ends with SIGKILL (status 137). That was reported as a crash on *every* normal exit. The status-137 case is now recognised as a normal exit; genuine crashes (139, 1, etc.) are still reported.
- **Unpacked caches no longer appear as fake games** — the picker scanned `.easyrpg-zipcache/` and `.easyrpg-sqcache/` recursively and listed their `RPG_RT.ldb` copies as games with placeholder names. Hidden directories are now skipped, so playing an archive game no longer adds bogus entries.
- **Settings panel no longer crashes on a fresh system** — saving settings on a new install raised `FileNotFoundError` when the core-options directory (`retroarch/config/EasyRPG Player/`) did not exist. The launcher now creates parent directories before writing and handles write failures gracefully; saved values are no longer lost.
- **GBK table regeneration now writes to the right place** — `packaging/gen-gbk-table.py` wrote `src/gbk_table.bin`, while the picker, package builder and checker all use `src/assets/gbk_table.bin`. The documented regeneration command now updates the file that is actually shipped.
- **Removed the non-functional Shader setting** — the panel offered `off`/`subpixels-light`/`grid`, but these are not valid BananaOS shader values and no write code existed; EasyRPG also starts RetroArch with its own config, bypassing the system shader mechanism. The dead option was removed to avoid misleading users. For picture look, use BananaOS's own Shader setting under Settings.

### What did not change, and why

The app directory, game/save paths, libretro core build, and the Store ZIP layout (`apps/` + `tiles/`, no `store/` wrapper, no Ports entries) are unchanged. Nothing here touches saves or the core ABI, so this is a safe drop-in update over v0.6.6.

### Upgrading

Extract v0.6.7 into `/data/store`, overwriting the files under `apps/easyrpg/` (or extract the whole ZIP, merging `apps/` and `tiles/`). Saves in `roms/easyrpg/` are untouched. No reinstall or core replacement is needed.

### Verified

- `packaging/check.sh`: all sections pass — file presence, VERSION, core pin, `py_compile`, shell syntax, GPL license, ZIP contract contents and README badges.
- Regression reproductions: hidden-cache scan, fresh-system settings write, GBK table path (byte-for-byte match) and the exit-status matrix (137/0 suppressed, 139/1 reported) all pass.
- `sh -n` / `py_compile`: clean.

### Store submission

PR #512 catalog entry needs no change: the version is discovered from `apps/easyrpg/VERSION` via `version_match`, and the asset template `EasyRPG-v{version}-BananaOS-aarch64.zip` follows this release automatically.

### Install

1. Download `EasyRPG-v0.6.7-BananaOS-aarch64.zip`.
2. Extract it into `/data/store` (merge `apps/` and `tiles/`).
3. Open the EasyRPG tile once, or run `sh /data/store/apps/easyrpg/install.sh`.
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.squashfs` packs) in `roms/easyrpg/` on either card. Covers are generated automatically. No commercial games are included.

Source tarball: `EasyRPG-v0.6.7-source.tar.gz`.

---

## EasyRPG for BananaOS v0.6.7（简体中文）

Bug 修复版本。全面审查源码后发现 5 个问题，本次全部修复。包含 v0.6.6 的全部改动。核心、游戏与存档路径、商店包结构均未改动。

### 相对 v0.6.6 的修复

- **正常退出游戏不再误报「意外退出」** —— v0.6.6 把所有非 0 退出码都当作崩溃，但正常退出路径实际以 SIGKILL（状态 137）结束，导致每次正常退出都误报。现在 137 被识别为正常退出；真正的崩溃（139、1 等）仍会提示。
- **解包缓存不再显示成假游戏** —— 选择器递归扫描了 `.easyrpg-zipcache/` 与 `.easyrpg-sqcache/`，把其中的 `RPG_RT.ldb` 副本当成游戏列出（显示占位名）。现在跳过隐藏目录，玩过压缩包游戏也不会多出虚假条目。
- **全新系统上设置面板不再崩溃** —— 新装系统保存设置时，若核心选项目录（`retroarch/config/EasyRPG Player/`）不存在会抛 `FileNotFoundError`。现在写入前会创建父目录并妥善处理写入失败，设置值不再丢失。
- **GBK 表重新生成写入正确位置** —— `packaging/gen-gbk-table.py` 原先写到 `src/gbk_table.bin`，而选择器、打包脚本与校验用的都是 `src/assets/gbk_table.bin`。现在文档给出的重新生成命令会更新实际发布的文件。
- **移除无效的着色器设置项** —— 面板提供的 `off`/`subpixels-light`/`grid` 不是 BananaOS 认可的着色器值，且没有实际写入代码；EasyRPG 又用独立配置启动 RetroArch、绕过系统着色器机制。这个无效选项已移除以免误导用户。画面观感请使用 BananaOS 系统设置里的 Shader。

### 没有改动的项及原因

应用目录、游戏与存档路径、libretro 核心构建、商店 ZIP 结构（`apps/` + `tiles/`、无 `store/` 外层、无 Ports 入口）均不变。本次改动不涉及存档或核心 ABI，可安全覆盖升级。

### 升级说明

把 v0.6.7 解压到 `/data/store`，覆盖 `apps/easyrpg/` 下的文件（或直接解压整个 ZIP，合并 `apps/` 与 `tiles/`）。`roms/easyrpg/` 里的存档不受影响。无需重装或更换核心。

### 已验证

- `packaging/check.sh`：全部通过 —— 文件齐全、VERSION、核心校验、`py_compile`、shell 语法、GPL 许可证、ZIP 契约内容与 README 版本号。
- 复现验证：缓存目录扫描、全新系统设置写入、GBK 表路径（逐字节一致）、退出码矩阵（137/0 不提示、139/1 提示）全部通过。
- `sh -n` / `py_compile`：无错误。

### 商店提交

PR #512 的 catalog 条目无需改动：版本通过 `version_match` 从 `apps/easyrpg/VERSION` 读取，资源模板 `EasyRPG-v{version}-BananaOS-aarch64.zip` 自动跟随本版本。

### 安装

1. 下载 `EasyRPG-v0.6.7-BananaOS-aarch64.zip`。
2. 解压到 `/data/store`（合并 `apps/` 与 `tiles/`）。
3. 打开一次 EasyRPG 磁贴，或执行 `sh /data/store/apps/easyrpg/install.sh`。
4. 把你自己的游戏（含 `RPG_RT.ldb` 的文件夹、`.zip`/`.squashfs` 包）放到任意一张卡的 `roms/easyrpg/`。封面自动生成。ZIP 不含任何商业游戏。

源码包：`EasyRPG-v0.6.7-source.tar.gz`。
