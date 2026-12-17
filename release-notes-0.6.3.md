## EasyRPG for BananaOS v0.6.3

Store-submission release. The install ZIP now matches the BananaOS Store package contract: the archive root contains `apps/` and `tiles/` directly, with no `store/` wrapper and no `roms/ports/` shortcuts. Everything from v0.6.2 is included.

### What's changed since v0.6.2

- **Store-ready ZIP layout** — extract the ZIP into `/data/store` (or let the Store install it): `apps/easyrpg/` and `tiles/` sit at the archive root. The old `store/` wrapper and the `roms/ports/EasyRPG安装.sh` / `EasyRPG卸载.sh` entries are gone, so there are no Ports shortcuts to run. The app itself still ships `install.sh` and `uninstall.sh` inside its directory.
- **Tile icon inside the package** — added `apps/easyrpg/images/icon.png` to satisfy the catalog's `menu.media.image`. The Store's shelf entry and box art now resolve without depending on files added by the store repository.
- **Store catalog alignment** — the submission's `package.root` now points at `apps/easyrpg` (was `store/apps/easyrpg`), matching the ZIP. `check`, `executable`, `version_file`, `keep`, `menu.launch` and the release asset template are unchanged; the asset name follows `EasyRPG-v{version}-BananaOS-aarch64.zip`, so the Store picks up new releases automatically.
- **Manual installer clarified** — the top-level `install.sh` now documents extracting into `/data/store` and points at the app's installer; its stale `0.1.0` message is gone.
- **Documentation** — README (EN/中文) version references updated to v0.6.3, install steps describe the new archive root, and uninstall notes explain that legacy Ports shortcuts are only cleaned up if present.

### What did not change, and why

The app is still installed under `/data/store/apps/easyrpg` on the handheld (the store uses `/storage/.config/rocknixds/easyrpg` via its own `dest`), the game/save path is unchanged, and the libretro core is the same pinned aarch64 build. A unified save directory was not introduced: EasyRPG's core writes fixed `Save01.lsd`-style names with no per-game subfolder, so one shared directory would overwrite saves across games.

### Upgrading

Extract v0.6.3 into `/data/store`, merging `apps/` and `tiles/`, then open the tile once (or run `sh /data/store/apps/easyrpg/install.sh`). Saves in `roms/easyrpg/` are untouched. A full uninstall from an older version also removes any legacy Ports shortcuts it finds; this package ships none.

### Verified

- `packaging/check.sh`: all sections pass — file presence, VERSION, core pin, `py_compile`, shell syntax, GPL license, ZIP contract contents and README badges.
- ZIP verified: top level is `apps/`, `tiles/` and `install.sh`; no `store/` or `roms/ports/` entries; `apps/easyrpg/images/icon.png` present; all catalog contract paths (`check`, `executable`, `version_file`) resolve inside the ZIP.
- README badges and `assets/current-release.svg` reference v0.6.3.

### Install

1. Download `EasyRPG-v0.6.3-BananaOS-aarch64.zip`.
2. Extract it into `/data/store` (merge `apps/` and `tiles/`).
3. Open the EasyRPG tile once, or run `sh /data/store/apps/easyrpg/install.sh`.
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.squashfs` packs) in `roms/easyrpg/` on either card. Covers are generated automatically. No commercial games are included.

Source tarball: `EasyRPG-v0.6.3-source.tar.gz`.

---

## EasyRPG for BananaOS v0.6.3（简体中文）

商店提交通用版本。安装包 ZIP 现在符合 BananaOS 商店的包契约：压缩包根目录直接是 `apps/` 和 `tiles/`，没有 `store/` 外层，也没有 `roms/ports/` 快捷入口。包含 v0.6.2 的全部改动。

### 相对 v0.6.2 的改动

- **符合商店结构的 ZIP** —— 解压到 `/data/store`（或交给商店安装）后即为 `apps/easyrpg/` 与 `tiles/`。旧的 `store/` 外层和 `roms/ports/EasyRPG安装.sh` / `EasyRPG卸载.sh` 两个入口已移除，不再需要在 Ports 里执行安装/卸载；应用目录内仍保留自己的 `install.sh` / `uninstall.sh`。
- **包内自带货架图标** —— 新增 `apps/easyrpg/images/icon.png`，对应 catalog 的 `menu.media.image`。商店的货架条目与封面图不再依赖商店仓库额外添加的文件。
- **商店 catalog 对齐** —— 提交条目的 `package.root` 改为 `apps/easyrpg`（原为 `store/apps/easyrpg`），与 ZIP 一致；`check`、`executable`、`version_file`、`keep`、`menu.launch` 和 release 资源模板不变，资源名遵循 `EasyRPG-v{version}-BananaOS-aarch64.zip`，商店会自动跟随新版本。
- **手动安装脚本说明修正** —— 顶层 `install.sh` 现在说明解压到 `/data/store` 并指向应用内安装器，去掉了过时的 `0.1.0` 文案。
- **文档更新** —— README（中/英）版本引用更新到 v0.6.3，安装步骤说明新的压缩包根目录，卸载说明注明只会清理旧版本残留的 Ports 入口。

### 没有改动的项及原因

掌机上的应用目录仍是 `/data/store/apps/easyrpg`（商店通过其 `dest` 安装到 `/storage/.config/rocknixds/easyrpg`），游戏与存档路径不变，libretro 核心仍是同一个锁定的 aarch64 构建。没有引入统一存档目录：EasyRPG 核心使用固定的 `Save01.lsd` 文件名、没有按游戏分子目录，共用目录会导致不同游戏的存档互相覆盖。

### 升级说明

把 v0.6.3 解压到 `/data/store`，合并 `apps/` 与 `tiles/`，然后打开一次磁贴（或执行 `sh /data/store/apps/easyrpg/install.sh`）。`roms/easyrpg/` 里的存档不受影响。从旧版本完整卸载时会顺带清理可能存在的 Ports 旧入口；本包不再提供这些入口。

### 已验证

- `packaging/check.sh`：全部通过 —— 文件齐全、VERSION、核心校验、`py_compile`、shell 语法、GPL 许可证、ZIP 契约内容与 README 版本号。
- ZIP 验证：顶层为 `apps/`、`tiles/`、`install.sh`；无 `store/` 与 `roms/ports/` 条目；包含 `apps/easyrpg/images/icon.png`；catalog 契约路径（`check`、`executable`、`version_file`）在包内均可解析。
- README 徽章与 `assets/current-release.svg` 已指向 v0.6.3。

### 安装

1. 下载 `EasyRPG-v0.6.3-BananaOS-aarch64.zip`。
2. 解压到 `/data/store`（合并 `apps/` 与 `tiles/`）。
3. 打开一次 EasyRPG 磁贴，或执行 `sh /data/store/apps/easyrpg/install.sh`。
4. 把你自己的游戏（含 `RPG_RT.ldb` 的文件夹、`.zip`/`.squashfs` 包）放到任意一张卡的 `roms/easyrpg/`。封面自动生成。ZIP 不含任何商业游戏。

源码包：`EasyRPG-v0.6.3-source.tar.gz`。
