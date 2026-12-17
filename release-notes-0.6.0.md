## EasyRPG for BananaOS v0.6.0

Reliability and polish release. Faster first game launch, a clean exit with no screen flash, automatic covers for games you add yourself, and the correct shelf icon. Includes everything from v0.5.4/v0.5.5.

### What's changed since v0.5.5

- **Faster first launch of large games** — squashfs games were being copied twice into the writable cache. The second full copy is gone; the unpacked game is now moved into place atomically. For a 648 MB game this roughly halves first-open time. Cached games are unchanged and still open instantly.
- **No screen flash on exit** — the exit guard now detects the core's shutdown signal earlier and sends SIGKILL to RetroArch before it can rebuild its video layer for the dummy core. Choosing "Exit" in game returns straight to the game list with no menu flash and no lingering RetroArch settings menu. Long-press Select to restart still works.
- **Automatic covers for new games** — when you add a game yourself, its shelf cover is now generated automatically the next time EasyRPG starts (from both the store tile and the native system shelf). Games with a built-in title screen use that artwork; the rest get a text card. Generation is idempotent (existing covers are never overwritten), runs in the background, and is bounded by a timeout and a concurrency lock.
- **Correct system shelf icon** — the EasyRPG system tile now shows the provided white-on-black logo instead of the shared generic sword icon. The installer adds the icon to the active theme; for built-in dark/light themes it creates a minimal user theme with the same look and remembers the original theme so uninstall restores it exactly. Switching themes in Settings later requires re-running the installer to reapply the icon.
- **Cleaner uninstall** — removes the shelf-icon mapping (or restores the original theme), the covers it added, and the app files, while keeping your games and saves.

### Verified

- First-unpack path tested on device: ldb at cache root, no nested directory, stamp matches; existing 59 games / caches untouched.
- Exit guard: earlier `[Environ] SHUTDOWN` detection verified to fire only on exit, SIGKILL terminates only the target process; local and device MD5 match.
- Auto-cover: both title-image and text-fallback paths generated valid 320x448 PNGs; end-to-end test added a game, triggered generation, cover appeared; idempotent re-run made 0 new covers in 0.26 s.
- Shelf icon: install/uninstall tested in isolation for both built-in and custom themes; theme restored and no stale files left.

### Install

1. Download `EasyRPG-v0.6.0-BananaOS-aarch64.zip`.
2. Extract to the root of the data partition (`/data`), merging `store/` and `roms/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.squashfs` packs) in `roms/easyrpg/` on either card. Covers are generated automatically. No commercial games are included.

Source tarball: `EasyRPG-v0.6.0-source.tar.gz`.

---

## EasyRPG for BananaOS v0.6.0（简体中文）

可靠性与体验完善版本。大游戏首次打开更快、退出不闪屏、自己添加的游戏自动生成封面、系统货架图标正确。包含 v0.5.4 / v0.5.5 的全部改动。

### 相对 v0.5.5 的改动

- **大游戏首次打开更快** —— squashfs 游戏原本会被复制两次到可写缓存，现已去掉第二次全量复制，解包后直接原子改名到位。648 MB 的游戏首次打开时间大约减半；已缓存的游戏不受影响、依旧秒开。
- **退出不闪屏** —— 退出守护更早识别核心的关闭信号，在 RetroArch 为虚拟核心重建视频层之前发出 SIGKILL。游戏内选「退出」直接回到列表，不再闪现菜单、也不再残留 RetroArch 设置界面；长按 Select 重启照常。
- **新游戏自动生成封面** —— 自己添加游戏后，下次打开 EasyRPG（商店磁贴或系统货架入口均可）会自动生成货架封面。有自带标题图的用标题图，其余用文字封面。生成幂等（不覆盖已有封面）、后台运行、有超时与并发锁保护。
- **正确的系统货架图标** —— EasyRPG 系统格子现在显示你提供的黑底白旋涡图标，不再是与其它系统共用的通用剑图标。安装脚本会把图标写入当前主题；内置 dark/light 主题会创建一个外观相同的最小用户主题，并记住原主题以便卸载时精确还原。注意：之后在「设置 → 主题」里切换主题会让图标失效，需重新运行一次安装脚本。
- **更干净的卸载** —— 还原货架图标映射（或原主题）、删除本应用添加的封面和应用文件，保留你的游戏与存档。

### 已验证

- 首次解包在掌机实测：ldb 位于缓存根目录、无套层、stamp 匹配；现有 59 个游戏 / 缓存未受影响。
- 退出守护：`[Environ] SHUTDOWN` 确认仅在退出时出现、SIGKILL 只终止目标进程；本地与掌机 MD5 一致。
- 自动封面：标题图与文字兜底两条路径均生成有效 320×448 PNG；端到端加游戏→触发→封面出现；复跑 0.26 秒生成 0 张（幂等）。
- 货架图标：内置与自定义主题两种场景的装/卸均隔离测试通过，主题正确还原、无残留文件。

### 安装

1. 下载 `EasyRPG-v0.6.0-BananaOS-aarch64.zip`。
2. 解压到数据分区根目录（`/data`），合并 `store/` 与 `roms/`。
3. 运行 `sh /data/store/apps/easyrpg/install.sh`（或打开一次磁贴，首次启动即自动安装）。
4. 把你自己的游戏（含 `RPG_RT.ldb` 的文件夹、`.zip`/`.squashfs` 包）放进任一卡的 `roms/easyrpg/`。封面会自动生成。不含任何商业游戏。

源码包：`EasyRPG-v0.6.0-source.tar.gz`。
