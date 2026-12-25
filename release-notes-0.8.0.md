## EasyRPG for BananaOS v0.8.0

Dual-screen release for **RG DS** and **RG DS Plus**. The bundled aarch64 libretro core is built from [EasyRPG Player 0.8.2 "Haste"](https://github.com/EasyRPG/Player/releases/tag/0.8.2) (commit `4982236`) with a BananaOS dual-screen patch, and the app now ships its own redesigned dual-screen picker (**APPDSUI**) plus an offline database of 114 RPG Maker 2000/2003 game icons and Chinese synopses. The installer never touches `/usr/bin/banana-ui` or any system partition file.

### What's new in v0.8.0

- **Pure-app dual-screen bridges.** Two small app-owned DRM bridges replace any system dependency:
  - `bin/easyrpg-ds-bridge` (SHA256 `8e90872cff72395edfbd6234cf1750aa60b30829297dae5c086b266a35c3b292`) takes DRM master after the frontend releases it and drives both panels directly (dumb framebuffers + `SetCrtc`, scaled to 640x480 on RG DS and 1024x768 on RG DS Plus). The upper screen shows `/dev/shm/easyrpg-top` (gameplay, frozen on the last gameplay frame while a sub-menu is open), the lower screen shows `/dev/shm/easyrpg-menu`. RetroArch runs with `video_driver = "null"` and never opens `/dev/dri/card0`, eliminating the concurrent DRM/GBM swap crash. On shutdown the bridge restores the panel framebuffers and drops DRM master so `banana-ui` takes over again.
  - `bin/easyrpg-app-bridge` drives the same two panels for the app's own interface using `/dev/shm/easyrpg-app-top` and `/dev/shm/easyrpg-app-bottom` (640x480 RGBA8888 double-buffered, READY=1, touch write-back through the SHM header).
- **Verified native gameplay input model.** The upper screen follows stock v0.7.1 behaviour: **B / Y** in maps and battles stay on the upper screen. Only **X** pauses the upper screen and pushes EasyRPG's native `Scene_Menu` onto the lower screen; **B** steps back through sub-menus and returns to the upper screen on returning to the map. Shop, battle and quit-confirmation dialogs keep native A/B behaviour.
- **APPDSUI: redesigned dual-screen app interface** (`banana_appds.py` + updated `easyrpg-picker.py`):
  - Upper screen: PocketMZ-inspired 3-column game icon grid, filter chips, page dots and an `EASYRPG v0.8.0` badge read from `VERSION`; no key bar on this screen.
  - Lower screen: selected game's title/author/source metadata, Chinese synopsis panel and a compact A/Y/X/B key bar; touch input is handled on this screen only.
- **Offline game database** (`assets/gameinfo.json` + 114 unified 640x288 `assets/gameicons/*.png`): 114 RPG Maker 2000/2003 titles with 25game official synopses/covers, Moegirlpedia API, Bangumi, Baidu Baike, packaged Title graphics and README-derived local notes. Games are matched by normalized name so newly copied titles from the same collection pick up their icon and synopsis automatically.
- **System shelf boxart** (`assets/shelfboxes/*.png`, 114 images in the system 320x448 auto-cover layout): 52 from 25game originals, 62 composed from scraped icons. Existing `media/box` art is backed up before replacement and recorded in the ownership ledger. The EasyRPG system tile keeps the stock BananaOS icon — `install.sh` no longer installs a custom shelf-icon theme mapping.
- **Fast startup and crash guard:** the picker renders only the visible page of 6 games and caches card/icon/synopsis textures on demand; synopsis line wrapping uses binary search; `launch.sh` only runs `install.sh` when the core, RetroArch user config or `[easyrpg]` system entry is missing. With 112 games installed, startup dropped from ~5.9 s to ~0.25 s and bridge shutdown takes ~2 ms. All exit paths (including the Y settings route) release the app bridge through `try/finally`, preventing a stale DRM master from freezing the screen.
- **Bundled aarch64 runtime libraries and full audio decoding.** The dual-screen core is dynamically linked; 24 SONAME-named libraries ship in `apps/easyrpg/runtime/lib/` and install to `/data/retroarch/lib/` (including `libmpg123`, `libvorbis`/`libvorbisfile`, `libopusfile`, `libsndfile`, `libFLAC`), enabling MP3/Ogg Vorbis/Opus/WAV/FLAC BGM playback. `launch-game.sh` exports `LD_LIBRARY_PATH=/data/retroarch/lib`, exports `BANANA_DUALSCREEN=1`, and uses a temporary RetroArch config with `quit_on_close_content = "true"` so exiting a game returns straight to the picker without modifying the system main config (`quit_on_close_content = "0"`).
- **Ownership-ledger uninstall protection.** The core, runtime libraries and generated covers are tracked in `/data/banana/.easyrpg-owned.json` with SHA-256 digests; uninstall removes only files still owned and unmodified by the app. `LEGACY_CORE_SHA256` includes all prior v0.8.0 core hashes so upgrades replace only our own binaries.

### Compatibility / prerequisite

No BananaOS system patch is required: both bridges ship with the app and work on stock `banana-ui` (RG DS 640x480 and RG DS Plus 1024x768). Launch from the **Games** shelf. If `/data/retroarch/retroarch.cfg` is missing on a freshly flashed system, `install.sh` and `launch-game.sh` copy it idempotently from `/etc/banana/retroarch.cfg`.

### Pinned core build

| Field | Value |
|---|---|
| Embedded version | `0.8.2` (EasyRPG Player 0.8.2, commit `4982236`) |
| Size | 12904056 bytes |
| MD5 | `7dfa2025328512e9f16de370d208787f` |
| SHA256 | `cd4e109f4aa61655d0a57d132e1e14d543bd03df4ba3e00d8adca4a3b6626d8a` |
| Runtime libs | 24 SONAME `.so` files, SHA256 list in `packaging/core-info.txt` |
| Gameplay bridge | `bin/easyrpg-ds-bridge`, SHA256 `8e90872cff72395edfbd6234cf1750aa60b30829297dae5c086b266a35c3b292` |
| Dual-screen channel | `/dev/shm/easyrpg-menu` (`MAGIC = 0x45524453`, version 1, 64-byte header + 2x320x240 frames) |

### Verification

- `packaging/check.sh`: **ALL OK** — required files, core pin, Python compile, dash syntax, 348-entry install ZIP with 24 runtime libs, 114 game icons + 114 shelf boxart, version badges in sync.
- Rebuilt release ZIP matches the device-verified package file-for-file (apart from the extra core-pin metadata lines in `runtime/core-info.txt`).
- RG DS Plus device check with 112 games installed: picker `scan 36 ms + run_ui 252 ms` (first frame 153 ms), `stop_bridge 1.8 ms`, bridge/SHM cleanly released, `banana-ui` PID stable, `quit_on_close_content = "0"`, all game files untouched. Dual-screen frames exported from the SHM for visual inspection.
- Gameplay input model and BGM playback confirmed on device (native menu on X, B back to upper screen, MP3/Ogg BGM working).

### Upgrade

Extract over the existing install and run `sh /data/store/apps/easyrpg/install.sh` (or let the Store run `post_install`). The owned core and runtime libraries are refreshed through the ledger; games, saves, caches, UI language and settings are preserved.

Manual install: `EasyRPG-v0.8.0-BananaOS-aarch64.zip`. Store package: `EasyRPG-0.8.0-aarch64.zip`. Source tarball: `EasyRPG-v0.8.0-source.tar.gz`. Checksums: `SHA256SUMS-v080`.

---

## EasyRPG for BananaOS v0.8.0（简体中文）

双屏版本，面向 **RG DS** 与 **RG DS Plus**。内置 aarch64 libretro 核心基于 [EasyRPG Player 0.8.2 "Haste"](https://github.com/EasyRPG/Player/releases/tag/0.8.2)（提交 `4982236`）编译并加入 BananaOS 双屏补丁；应用选择器也重新设计为双屏 APPDSUI，并内置 114 款 RPG Maker 2000/2003 游戏的离线图标与中文简介资料库。安装器不修改 `/usr/bin/banana-ui` 或任何系统分区文件。

### v0.8.0 新增

- **纯 app 双屏桥接。** 应用自带两个轻量桥接：
  - `bin/easyrpg-ds-bridge`（SHA256 `8e90872c…`）在前端让屏后取得 DRM master，通过 dumb framebuffer + `SetCrtc` 直接驱动上下屏（RG DS 640×480 / RG DS Plus 1024×768）；上屏显示 `/dev/shm/easyrpg-top`（游戏画面，打开下屏菜单时冻结在最后一帧），下屏显示 `/dev/shm/easyrpg-menu`。RetroArch 使用 `video_driver = "null"`，完全不访问 `/dev/dri/card0`，消除两进程并发 DRM/GBM 交换导致的崩溃；退出时还原 framebuffer 并释放 DRM master。
  - `bin/easyrpg-app-bridge` 以同样方式驱动应用自身界面，使用 `/dev/shm/easyrpg-app-top` 与 `/dev/shm/easyrpg-app-bottom`（640×480 RGBA8888 双缓冲，READY=1，触摸经 SHM 头写回）。
- **已验证的原生游戏按键模型。** 上屏完全按 0.7.1 原生逻辑操作：地图/战斗中按 **B / Y** 留在上屏；只有按 **X** 时上屏暂停，把 EasyRPG 原生 `Scene_Menu` 压入下屏；**B** 逐级返回，回到 Map 时恢复上屏。商店、战斗与退出确认框的 A/B 均保持原生行为。
- **APPDSUI 应用双屏界面**（`banana_appds.py` 与新版 `easyrpg-picker.py`）：
  - 上屏：参考 PocketMZ 的 3 列游戏图标网格、筛选 chip、页码点，以及从 `VERSION` 实时读取的 `EASYRPG v0.8.0` 版本号；上屏不显示按键条。
  - 下屏：当前游戏标题/作者/来源标签、中文简介面板与紧凑 A/Y/X/B 按键条；触摸仅在下屏生效。
- **离线游戏资料库**（`assets/gameinfo.json` + 114 张 640×288 `assets/gameicons/*.png`）：收录 114 款 RPG Maker 2000/2003 游戏，资料来自 25game 官方简介与封面、萌娘百科 API、Bangumi、百度百科、包内 Title 图与说明书；按规范化游戏名匹配，后续拷入同库游戏会自动带上图标与简介。
- **系统货架封面**（`assets/shelfboxes/*.png`，114 张 320×448 系统 auto-cover 版式）：52 张取 25game 原图，62 张由搜刮图标合成；替换前备份原 `media/box` 并登记归属台账。EasyRPG 系统货架图标保持系统自带样式：`install.sh` 不再安装自定义 shelf-icon 主题映射。
- **快速启动与防卡死：** 选择器仅渲染当前页 6 款游戏并按需缓存卡片/图标/简介纹理，简介折行改为二分测量；`launch.sh` 仅在核心、RetroArch 用户配置或 `[easyrpg]` 系统注册缺失时才执行 `install.sh`。112 款游戏下启动耗时由约 5.9 秒降至约 0.25 秒，桥接关闭约 2 毫秒。所有退出路径（包括按 Y 进设置）通过 `try/finally` 释放应用桥接，避免残留 DRM master 导致屏幕卡死。
- **内置 aarch64 运行库与完整音频解码。** 24 个以 SONAME 命名的 `.so` 库随包放在 `apps/easyrpg/runtime/lib/` 并安装到 `/data/retroarch/lib/`（含 `libmpg123`、`libvorbis`/`libvorbisfile`、`libopusfile`、`libsndfile`、`libFLAC`），MP3/Ogg Vorbis/Opus/WAV/FLAC 背景音乐正常。`launch-game.sh` 导出 `LD_LIBRARY_PATH=/data/retroarch/lib` 与 `BANANA_DUALSCREEN=1`，并在临时 RetroArch 配置中设置 `quit_on_close_content = "true"` 让退出游戏后直接回到列表，**不修改系统主配置**（保持 `quit_on_close_content = "0"`）。
- **归属台账保护卸载。** 核心、运行库与生成的封面均以 SHA-256 登记在 `/data/banana/.easyrpg-owned.json`，卸载只删除仍归属本应用且未被改动的文件；`LEGACY_CORE_SHA256` 收录历次 v0.8.0 核心哈希，升级仅替换自有旧核心。

### 前置条件与兼容

无需系统补丁：两个桥接均随应用附带，可在原版 `banana-ui`（RG DS 640×480 / RG DS Plus 1024×768）上运行，请从「**游戏**」货架启动。若新刷系统缺少 `/data/retroarch/retroarch.cfg`，`install.sh` 与 `launch-game.sh` 会幂等地从 `/etc/banana/retroarch.cfg` 补齐。

### 固定核心构建

| 项目 | 值 |
|---|---|
| 内嵌版本 | `0.8.2`（EasyRPG Player 0.8.2，提交 `4982236`） |
| 大小 | 12904056 字节 |
| MD5 | `7dfa2025328512e9f16de370d208787f` |
| SHA256 | `cd4e109f4aa61655d0a57d132e1e14d543bd03df4ba3e00d8adca4a3b6626d8a` |
| 运行库 | 24 个 SONAME `.so`，SHA256 清单见 `packaging/core-info.txt` |
| 游戏桥接 | `bin/easyrpg-ds-bridge`，SHA256 `8e90872cff72395edfbd6234cf1750aa60b30829297dae5c086b266a35c3b292` |
| 双屏通道 | `/dev/shm/easyrpg-menu`（`MAGIC = 0x45524453`，版本 1，64 字节头 + 2×320×240 帧） |

### 验证

- `packaging/check.sh`：**ALL OK**（文件、核心钉扎、Python 编译、dash 语法、348 项安装包与 24 个运行库、114 张图标与 114 张货架封面、版本徽章同步）。
- 重建的发布包与掌机验证包逐文件一致（仅 `runtime/core-info.txt` 多了仓库核心钉扎元数据行）。
- RG DS Plus 掌机 112 款游戏下实测：选择器 `scan 36 ms + run_ui 252 ms`（首帧 153 ms）、`stop_bridge 1.8 ms`，桥接与 SHM 清理干净，`banana-ui` 正常，`quit_on_close_content = "0"`，游戏文件未动；已从 SHM 导出双屏帧做视觉核对。
- 游戏按键模型与 BGM 播放已在掌机验证（X 呼出下屏原生菜单、B 返回上屏、MP3/Ogg 背景音乐正常）。

### 升级方式

覆盖安装后执行 `sh /data/store/apps/easyrpg/install.sh`（或由商店执行 `post_install`）。自有核心与运行库经归属台账刷新，游戏、存档、缓存、界面语言与设置均保留。

手动安装包 `EasyRPG-v0.8.0-BananaOS-aarch64.zip`，商店包 `EasyRPG-0.8.0-aarch64.zip`，源码包 `EasyRPG-v0.8.0-source.tar.gz`，校验和 `SHA256SUMS-v080`。
