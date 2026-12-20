## EasyRPG for BananaOS v0.6.8

UI alignment release. The launcher's picker, settings panel and language chooser now follow the BananaOS graphical profile (fonts, accent/theme colour tokens, 3D panel styling) while keeping the same layout, hit targets and navigation. Includes everything from v0.6.7. No changes to the libretro core, game/save paths, controls, or the Store ZIP layout.

### What's new since v0.6.7

- **Graphical-profile typography** — the UI now uses bundled **Pixelify Sans** for Latin text and digits, with **Fusion Pixel CJK** as a font fallback for Chinese text. When `TTF_AddFallbackFont` is unavailable on the device's SDL_ttf, the launcher selects the appropriate font per string instead; if neither font is present it falls back to the system font. No text is lost and no glyphs are dropped on older images.
- **Theme/accent colour tokens** — a new shared `banana_ui.py` reads `theme` and `accent` from `/data/banana/settings.conf` and derives five-step palettes (base/light/dark/band/low) for seven accent colours. Text colours are chosen by WCAG contrast ratio rather than simple brightness, so all seven accents keep at least 4.5:1 contrast. With no settings.conf, the original purple accent is used.
- **3D panel styling without moving anything** — panels and profile boxes now use a 3px border, a bright top highlight band, a dark bottom edge and a hard drop shadow, matching the graphical profile's depth treatment. All coordinates, font sizes and button rectangles are unchanged: this is a visual pass only, not a layout change.
- **One shared style module** — `easyrpg-picker.py`, `easyrpg-menu.py` and `langpick.py` now import `banana_ui.py` for fonts, palette and panel drawing. Hard-coded yellow in the normal path is gone; it remains only in emergency fallback paths if the module cannot be loaded.
- **Bundled fonts and licence** — `PixelifySans-Regular.ttf`, `PixelifySans-Medium.ttf` and `OFL.txt` ship inside the app package and are covered by the build and static checks. See [THIRD_PARTY.md](THIRD_PARTY.md).

### Documentation and store graphics

- Both READMEs now include three real-device screenshots (store tile, picker with a game, picker with details) plus two 320×240 per-screen store captures, and carry the required **unofficial app** notice.
- Store icon and screenshots were corrected to the profile sizes (32×32 icon, 320×240 screenshots). The PR #512 catalog entry itself needs no change: the version is discovered from `apps/easyrpg/VERSION` and the asset name follows `EasyRPG-v{version}-BananaOS-aarch64.zip`.

### What did not change, and why

The app directory, game/save paths, libretro core build, picker controls and the Store ZIP layout (`apps/` + `tiles/`, no `store/` wrapper, no Ports entries) are unchanged. Every new visual feature has a fallback for older BananaOS images, so this is a safe drop-in update over v0.6.7.

### Upgrading

Extract v0.6.8 into `/data/store`, overwriting the files under `apps/easyrpg/` (or extract the whole ZIP, merging `apps/` and `tiles/`). Saves in `roms/easyrpg/` are untouched. No reinstall or core replacement is needed.

### Verified

- `packaging/check.sh`: all sections pass — file presence, VERSION, core pin, `py_compile`, shell syntax, GPL license, ZIP contract contents (including the bundled fonts) and README badges.
- `py_compile` and AST name checks: clean. Headless `--check` / `--show` paths work.
- Contrast check: computed WCAG ratios for all seven accents are ≥ 4.5:1 for the chosen text colour.
- Visual comparison on a host renderer: mixed Latin/CJK text, 3D panels and accent-following colours confirmed.
- Real-device confirmation of SDL_ttf fallback is still welcome on older BananaOS images.

### Install

1. Download `EasyRPG-v0.6.8-BananaOS-aarch64.zip`.
2. Extract it into `/data/store` (merge `apps/` and `tiles/`).
3. Open the EasyRPG tile once, or run `sh /data/store/apps/easyrpg/install.sh`.
4. Put your own games (folders containing `RPG_RT.ldb`, `.zip`/`.squashfs` packs) in `roms/easyrpg/` on either card. Covers are generated automatically. No commercial games are included.

Source tarball: `EasyRPG-v0.6.8-source.tar.gz`.

---

## EasyRPG for BananaOS v0.6.8（简体中文）

界面对齐版本。选择器、设置面板与语言选择页现在遵循 BananaOS 图形规范（字体、accent/theme 配色 token、立体面板样式），同时保持原有布局、点击区域与操作方式不变。包含 v0.6.7 的全部改动。核心、游戏与存档路径、操作方式、商店 ZIP 结构均未改动。

### 相对 v0.6.7 的新增

- **符合图形规范的字体** —— 界面使用随包附带的 **Pixelify Sans** 显示拉丁文字与数字，中文由 **Fusion Pixel CJK** 回退显示。若掌机 SDL_ttf 不支持 `TTF_AddFallbackFont`，则按字符串是否含中文逐条选字体；若两种字体都缺失则回退系统字体。旧镜像上也不会丢字或缺字。
- **主题 / accent 配色 token** —— 新增共享模块 `banana_ui.py`，从 `/data/banana/settings.conf` 读取 `theme` 与 `accent`，为七种 accent 色生成五阶色板（base/light/dark/band/low）。文字颜色按 WCAG 对比度比选择，而非简单亮度差，七种 accent 均保证至少 4.5:1 对比度；没有 settings.conf 时使用原来的紫色。
- **立体样式，坐标不动** —— 面板与详情框改为 3px 边框、顶部亮带、底部暗边和硬阴影，符合图形规范的层次表达。所有坐标、字号、按钮矩形完全不变：纯视觉调整，不改布局。
- **统一样式模块** —— `easyrpg-picker.py`、`easyrpg-menu.py` 与 `langpick.py` 统一从 `banana_ui.py` 获取字体、配色与面板绘制。正常路径不再硬编码黄色；仅在模块加载失败的紧急降级路径中保留。
- **字体与许可随包发布** —— `PixelifySans-Regular.ttf`、`PixelifySans-Medium.ttf` 与 `OFL.txt` 进入应用包，并纳入打包与静态校验。见 [THIRD_PARTY.md](THIRD_PARTY.md)。

### 文档与商店图形

- 中英文 README 加入三张真机截图（商店磁贴、选择器游戏列表、选择器详情），另附两张每屏 320×240 的商店抓图，并按规范加入**非官方应用**声明。
- 商店图标与截图已修正为规范尺寸（32×32 图标、320×240 截图）。PR #512 的 catalog 条目本身无需改动：版本从 `apps/easyrpg/VERSION` 读取，资源名遵循 `EasyRPG-v{version}-BananaOS-aarch64.zip`。

### 没有改动的项及原因

应用目录、游戏与存档路径、libretro 核心构建、选择器操作方式、商店 ZIP 结构（`apps/` + `tiles/`、无 `store/` 外层、无 Ports 入口）均不变。每项新增视觉功能都对旧 BananaOS 镜像带降级处理，可安全覆盖升级。

### 升级说明

把 v0.6.8 解压到 `/data/store`，覆盖 `apps/easyrpg/` 下的文件（或直接解压整个 ZIP，合并 `apps/` 与 `tiles/`）。`roms/easyrpg/` 里的存档不受影响。无需重装或更换核心。

### 已验证

- `packaging/check.sh`：全部通过 —— 文件齐全、VERSION、核心校验、`py_compile`、shell 语法、GPL 许可证、ZIP 契约内容（含随包字体）与 README 版本号。
- `py_compile` 与 AST 名称检查：无错误；无头 `--check` / `--show` 正常。
- 对比度检查：七种 accent 所配文字颜色的 WCAG 对比度均 ≥ 4.5:1。
- 主机渲染对比图：确认中西文混排、立体面板与跟随 accent 的配色。
- 旧镜像上的 SDL_ttf 回退效果仍欢迎真机反馈。

### 安装

1. 下载 `EasyRPG-v0.6.8-BananaOS-aarch64.zip`。
2. 解压到 `/data/store`（合并 `apps/` 与 `tiles/`）。
3. 打开一次 EasyRPG 磁贴，或执行 `sh /data/store/apps/easyrpg/install.sh`。
4. 把你自己的游戏（含 `RPG_RT.ldb` 的文件夹、`.zip`/`.squashfs` 包）放到任意一张卡的 `roms/easyrpg/`。封面自动生成。ZIP 不含任何商业游戏。

源码包：`EasyRPG-v0.6.8-source.tar.gz`。
