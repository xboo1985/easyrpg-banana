## EasyRPG for BananaOS v0.4.2

Packaging/compliance release: no behavior change from v0.4.1 — same picker, same core, same controls. The install ZIP now ships its license and source record, and the build is reproducible.

### What's changed since v0.4.1

- **LICENSE included** — the app is GPL-3.0; the install ZIP now contains `LICENSE`, `THIRD_PARTY.md` and `runtime/core-info.txt` next to the app, so the core's license terms travel with the binary.
- **Pinned core build** — the bundled aarch64 core (`0.8.1.1-git+21@a3fbb7c-dirty`) is now recorded with its source URL and MD5/SHA256 in `packaging/core-info.txt`. `packaging/build-package.sh` verifies the core against the pin and refuses to build with an unexpected binary (bypass: `CORE_SKIP_CHECK=1`).
- **Single version source** — the app version lives in one place (`VERSION` at the repo root); the removed stale `src/VERSION` placeholder can no longer disagree with the release.
- **Self-check script** — `sh packaging/check.sh` validates files, the core pin, Python/shell syntax and the built ZIP contents on any PC.
- Store catalog entry updated to match (same version; the store follows this repo's releases automatically).

### Install

1. Download `EasyRPG-v0.4.2-BananaOS-aarch64.zip`.
2. Extract to the root of the first card's data partition (`/data`), merging `store/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.lzh` packs or `.squashfs` images) in `roms/easyrpg/` on either card. No commercial games are included.

Source tarball: `EasyRPG-v0.4.2-source.tar.gz`.

---

## EasyRPG for BananaOS v0.4.2（简体中文）

打包与合规更新版：相对 v0.4.1 行为不变——选择器、核心、按键都一样。安装包现在随包附带许可证与核心来源记录，构建可复现校验。

### 相对 v0.4.1 的变更

- **随包附带 LICENSE**——应用为 GPL-3.0；安装 ZIP 现在包含 `LICENSE`、`THIRD_PARTY.md` 与 `runtime/core-info.txt`，核心的许可证条款随二进制一起分发。
- **核心版本固定**——随包 aarch64 核心（`0.8.1.1-git+21@a3fbb7c-dirty`）已在 `packaging/core-info.txt` 中记录来源地址与 MD5/SHA256；`packaging/build-package.sh` 构建前校验，不一致直接拒绝（绕过：`CORE_SKIP_CHECK=1`）。
- **单一版本号来源**——应用版本只写在一处（仓库根目录 `VERSION`），已删除那份会跟发布对不上的过期占位文件。
- **自检脚本**——`sh packaging/check.sh` 在任意电脑上校验文件完整性、核心固定值、Python/shell 语法与生成的 ZIP 内容。
- BananaLinux 商店条目已同步（商店自动跟随本仓库 Release）。

### 安装

1. 下载 `EasyRPG-v0.4.2-BananaOS-aarch64.zip`；
2. 解压到第一张卡数据分区的根目录（`/data`），与已有 `store/` 合并；
3. 运行 `sh /data/store/apps/easyrpg/install.sh`（或直接打开磁贴一次，自动完成）；
4. 把你自己的游戏（文件夹含 `RPG_RT.ldb`、`.zip`/`.lzh` 包或 `.squashfs` 镜像）放到任意一张卡的 `roms/easyrpg/`。安装包不含任何商业游戏。

源码包为 `EasyRPG-v0.4.2-source.tar.gz`。
