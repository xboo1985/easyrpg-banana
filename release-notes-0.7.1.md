## EasyRPG for BananaOS v0.7.1

Core update release. The bundled aarch64 libretro core is upgraded from `0.8.1.1-git+21@a3fbb7c-dirty` to **`0.8.2-git+6@cb3716d-dirty`**, built from [EasyRPG Player 0.8.2 "Haste"](https://github.com/EasyRPG/Player/releases/tag/0.8.2) by the libretro buildbot (nightly build timestamp 2026-12-23 10:03:34 GMT). The app UI, RG DS / RG DS Plus dual-model SDL scaling, game/save paths, controls, ownership-ledger uninstall protection and ZIP layout are unchanged from v0.7.0.

### Upstream core changes (Player 0.8.2 "Haste")

- Many new Maniac Patch commands (e.g. Save Image, Set Picture Pixel) and broader community-patch support, including Power Mode 2003 and more DynRPG plugins such as Particle Effects.
- Audio panning support; reworked web player with a save manager; Linux AppImage.
- liblcf 0.8.2 required; expanded DynRPG engine API; updated vendored `dr_wav` 0.14.5; lhasa detection fix; new `PreferEasyRpgMapFiles` config option; fmtlib license label corrected.
- Full upstream notes: <https://blog.easyrpg.org/2026/12/easyrpg-player-0-8-2-haste/>

### Pinned core build

| Field | Value |
|---|---|
| Embedded version | `0.8.2-git+6@cb3716d-dirty` |
| Size | 15784104 bytes |
| MD5 | `3f65ac0bef3b432e4ac21ea63b331ba8` |
| SHA256 | `d80987d204a67eb7a6893663451412e57168eeb430a8b54cb85afc5f081b6215` |
| Source | `https://buildbot.libretro.com/nightly/linux/aarch64/latest/easyrpg_libretro.so.zip` |

Verified before shipping: ELF AArch64; `DT_NEEDED` unchanged from the previous core (`libm`, `libstdc++`, `libgcc_s`, `libc`, `ld-linux-aarch64`; no new runtime library such as harfbuzz is required); highest GLIBC symbol version `GLIBC_2.38`, which is satisfied by BananaOS 0.8.1 (Buildroot glibc 2.41), and `ldd` on the handheld resolves every dependency.

### Installer fix (`src/bin/owned-files.py`)

The ownership ledger previously copied the core only when `retroarch/cores/easyrpg_libretro.so` was absent, so upgrades with an unchanged core hash worked, but a core version bump would leave the old binary installed. v0.7.1 upgrades the core only when it is recorded in `/data/banana/.easyrpg-owned.json` and its digest still matches the record (installer-owned and unmodified), or when a legacy install has no ledger but the core's SHA-256 matches the exact core binary shipped by earlier releases. In both cases the ledger is updated to the new digest. User-replaced cores and other pre-existing cores are never overwritten; cover protection is unchanged.

### Verification

Ubuntu/BananaOS VM regression before release: `packaging/check.sh` 8/8, full install/uninstall/upgrade-ledger suite 88/88, dual-panel SDL scaling (640x480 + 1024x768) 25/25, and BananaOS QEMU guest checks 16/16 on both 640x480 (RG DS) and 1024x768 (RG DS Plus), including real squashfs game load and clean quit with the 0.8.2 core.

### Upgrade

Extract over the existing install and run `sh /data/store/apps/easyrpg/install.sh` (or let the Store run `post_install`). The new core replaces `easyrpg_libretro.so` and the ownership ledger is refreshed; games, saves, caches, UI language and settings are preserved.

Download `EasyRPG-v0.7.1-BananaOS-aarch64.zip` (manual install) or `EasyRPG-0.7.1-aarch64.zip` (Store package). Source tarball: `EasyRPG-v0.7.1-source.tar.gz`.

---

## EasyRPG for BananaOS v0.7.1（简体中文）

核心更新版本。内置 aarch64 libretro 核心从 `0.8.1.1-git+21@a3fbb7c-dirty` 升级为 **`0.8.2-git+6@cb3716d-dirty`**，来自 [EasyRPG Player 0.8.2 "Haste"](https://github.com/EasyRPG/Player/releases/tag/0.8.2) 的 libretro buildbot 构建（2026-12-23 10:03:34 GMT）。界面、RG DS / RG DS Plus 双机型自适应、游戏与存档路径、按键、安全卸载保护及 ZIP 结构与 v0.7.0 一致。

### 上游 0.8.2 核心变化

- 大量新增 Maniac Patch 指令（如 Save Image、Set Picture Pixel），扩展社区补丁兼容（Power Mode 2003、更多 DynRPG 插件如 Particle Effects）。
- 支持音频声像（audio panning）；改进 Web 播放器与存档管理；Linux AppImage。
- 要求 liblcf 0.8.2；扩展 DynRPG 引擎 API；更新 `dr_wav` 0.14.5；修复 lhasa 检测；新增 `PreferEasyRpgMapFiles` 选项；修正 fmtlib 许可证标注。
- 完整上游说明：<https://blog.easyrpg.org/2026/12/easyrpg-player-0-8-2-haste/>

### 固定核心构建

| 项目 | 值 |
|---|---|
| 内嵌版本 | `0.8.2-git+6@cb3716d-dirty` |
| 大小 | 15784104 字节 |
| MD5 | `3f65ac0bef3b432e4ac21ea63b331ba8` |
| SHA256 | `d80987d204a67eb7a6893663451412e57168eeb430a8b54cb85afc5f081b6215` |
| 来源 | `https://buildbot.libretro.com/nightly/linux/aarch64/latest/easyrpg_libretro.so.zip` |

发布前已核验：ELF 为 AArch64；动态依赖与旧核心完全一致（`libm` / `libstdc++` / `libgcc_s` / `libc` / `ld-linux-aarch64`，不需要 harfbuzz 等新运行库）；最高 GLIBC 符号版本 `GLIBC_2.38`，低于 BananaOS 0.8.1 的 Buildroot glibc 2.41，掌机 `ldd` 全部解析成功。

### 安装器修复（`src/bin/owned-files.py`）

归属台账此前只在 `retroarch/cores/easyrpg_libretro.so` 不存在时复制核心：核心哈希不变时的升级没问题，但核心版本升级会留下旧二进制。v0.7.1 仅当核心已在 `/data/banana/.easyrpg-owned.json` 登记且哈希与记录一致（本安装器创建且未被改动），或无台账但核心 SHA-256 精确匹配历次发布过的旧核心时，才升级替换并写入新哈希；用户自行替换或其他来源的核心绝不覆盖，封面保护规则不变。

### 发布前验证

Ubuntu / BananaOS 虚拟机完整回归：`packaging/check.sh` 8/8、安装/卸载/核心升级台账 88/88、双面板 SDL 缩放（640×480 与 1024×768）25/25，以及 QEMU 客体在 640×480（RG DS）和 1024×768（RG DS Plus）下各 16/16，包含真实 squashfs 游戏加载与 0.8.2 核心正常退出。

### 升级方式

覆盖安装后执行 `sh /data/store/apps/easyrpg/install.sh`（或由商店执行 `post_install`）。新核心会替换 `easyrpg_libretro.so` 并刷新归属台账；游戏、存档、缓存、界面语言与设置均保留。

手动安装包 `EasyRPG-v0.7.1-BananaOS-aarch64.zip`，商店包 `EasyRPG-0.7.1-aarch64.zip`，源码包 `EasyRPG-v0.7.1-source.tar.gz`。
