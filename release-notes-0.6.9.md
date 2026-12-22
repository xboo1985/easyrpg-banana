## EasyRPG for BananaOS v0.6.9

Safe-uninstall fix release. v0.6.8's install and pre-remove hooks could delete a shared libretro core or a user-supplied cover that happened to share a filename with the shipped cover manifest. v0.6.9 introduces an ownership ledger: only files this installer actually created, and whose SHA-256 is still unchanged, are removed on uninstall. Includes everything from v0.6.8. The libretro core, game/save paths, UI, controls and ZIP layout are unchanged.

### What's new since v0.6.8

- **Ownership ledger (`bin/owned-files.py`)** — on install, the core (`retroarch/cores/easyrpg_libretro.so`) and each generated cover (`roms/easyrpg/media/box/*.png`) are created only if absent, and their SHA-256 digests are recorded in `/data/banana/.easyrpg-owned.json` (paths relative to `DATA`). The ledger is merged, never reset, on upgrades/reinstalls, so existing records survive a Store update.
- **Safe removal** — `uninstall.sh` and the Store `pre_remove` hook (`store-remove.sh`) now call the same ledger cleaner. A recorded file is deleted **only** if it still exists and its current digest still matches the record. Pre-existing files, files replaced by the user, and legacy installations without a ledger are always kept. Saves (`SaveNN.lsd`), games and caches in `roms/easyrpg` were and remain untouched.
- **CN wizard handover** — install and removal clear `/data/banana/.cn-easyrpg`, so the china-edition wizard (`cn-app`) sees the Store installation as `external` and will not try to reclaim or leave it marked as wizard-managed.
- **Store-native package in the release** — alongside the manual ZIP (`EasyRPG-v0.6.9-BananaOS-aarch64.zip`) and source tarball, `EasyRPG-0.6.9-aarch64.zip` is published for the `china-edition` Store catalog (single root `EasyRPG/`, `post_install=install.sh`, `pre_remove=store-remove.sh`). The hook is also kept in `packaging/store-remove.sh` and covered by `packaging/check.sh`.

### Verified (fake-root, `DATA=<tmp>`)

1. **Fresh install → Store remove**: created core/covers recorded and removed; `.cn-easyrpg` cleared; `Save01.lsd` preserved.
2. **Upgrade from CN 0.6.4 with a user-owned core and a same-named custom cover**: both untouched by install and preserved by remove; not added to the ledger.
3. **Reinstall with user-replaced owned core and cover**: ledger preserved on upgrade; replaced files kept, unchanged owned covers removed.
4. **Legacy installation without a ledger**: core and covers all preserved.
5. **Manual `uninstall.sh`**: user-owned core/cover and saves preserved; `.cn-easyrpg` cleared.

`packaging/check.sh` passes all sections (90 ZIP entries including `bin/owned-files.py`, core pin, `py_compile`, dash syntax, badges).

### Upgrading

Extract v0.6.9 over the existing install and run `sh /data/store/apps/easyrpg/install.sh` (or let the Store run `post_install`). Existing ownership records are preserved. No reinstall or core replacement is needed.

### Install

1. Download `EasyRPG-v0.6.9-BananaOS-aarch64.zip` (manual install) or `EasyRPG-0.6.9-aarch64.zip` (Store package).
2. For manual install, extract into `/data/store` (merge `apps/` and `tiles/`).
3. Open the EasyRPG tile once, or run `sh /data/store/apps/easyrpg/install.sh`.
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.squashfs` packs) in `roms/easyrpg/` on either card. No commercial games are included.

Source tarball: `EasyRPG-v0.6.9-source.tar.gz`.

---

## EasyRPG for BananaOS v0.6.9（简体中文）

安全卸载修复版本。v0.6.8 的安装与卸载钩子在未核对归属的情况下，可能删掉共享的 libretro 核心或与随包封面清单同名的用户自定义封面。v0.6.9 引入归属台账：只有本安装器实际创建、且 SHA-256 未发生变化的文件才会在卸载时清理。包含 v0.6.8 的全部改动；核心、游戏与存档路径、界面、操作及 ZIP 结构均未改动。

### 相对 v0.6.8 的新增

- **归属台账（`bin/owned-files.py`）** —— 安装时仅在文件不存在时创建核心（`retroarch/cores/easyrpg_libretro.so`）与生成的封面（`roms/easyrpg/media/box/*.png`），并把它们的 SHA-256 记录到 `/data/banana/.easyrpg-owned.json`（路径相对 `DATA`）。升级或重复安装时合并保留旧记录，不重置。
- **安全清理** —— `uninstall.sh` 与商店 `pre_remove` 钩子（`store-remove.sh`）统一走同一份台账清理：仅当记录存在、文件仍在且当前摘要与记录一致时才删除。已有文件、用户后来替换的文件、以及没有台账的旧安装一律保留。`roms/easyrpg` 下的存档、游戏与缓存始终不动。
- **国区向导交接** —— 安装与卸载时清除 `/data/banana/.cn-easyrpg`，使国区向导 `cn-app` 将商店安装识别为 `external`，不会继续把它当作“已管理”。
- **Release 提供商店契约包** —— 除手工包 `EasyRPG-v0.6.9-BananaOS-aarch64.zip` 与源码包外，另发布供 `china-edition` catalog 使用的 `EasyRPG-0.6.9-aarch64.zip`（单根 `EasyRPG/`，`post_install=install.sh`，`pre_remove=store-remove.sh`）。钩子同时保存在 `packaging/store-remove.sh` 并纳入 `packaging/check.sh` 校验。

### 已验证（临时 DATA 目录复现）

1. **全新安装 → 商店卸载**：新建的核心与封面均登记并清除；`.cn-easyrpg` 清除；`Save01.lsd` 保留。
2. **从国区 0.6.4 升级（用户自有核心 + 同名自定义封面）**：安装时两份文件不动、不入台账；卸载时两份文件均保留。
3. **重复安装且用户替换过已登记的核心与封面**：升级保留旧记录；被替换文件保留，未变动的已登记封面正常清除。
4. **无台账的旧安装**：核心与封面全部保留。
5. **手工 `uninstall.sh`**：用户自有核心/封面与存档保留，`.cn-easyrpg` 清除。

`packaging/check.sh` 全项通过（90 项 ZIP 含 `bin/owned-files.py`、核心校验、`py_compile`、shell 语法、README 徽章）。

### 升级说明

直接覆盖安装 v0.6.9 并执行 `sh /data/store/apps/easyrpg/install.sh`（或由商店执行 `post_install`）。已有归属记录会被保留。无需重装或更换核心。

### 安装

1. 下载 `EasyRPG-v0.6.9-BananaOS-aarch64.zip`（手工安装）或 `EasyRPG-0.6.9-aarch64.zip`（商店包）。
2. 手工安装解压到 `/data/store`（合并 `apps/` 与 `tiles/`）。
3. 打开一次 EasyRPG 磁贴，或执行 `sh /data/store/apps/easyrpg/install.sh`。
4. 把你自己的游戏（含 `RPG_RT.ldb` 的文件夹、`.zip`/`.squashfs` 包）放到任意一张卡的 `roms/easyrpg/`。ZIP 不含任何商业游戏。

源码包：`EasyRPG-v0.6.9-source.tar.gz`。
