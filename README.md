<p align="center"><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a></p>

<h1 align="center">EasyRPG for BananaOS</h1>

<p align="center">
  <a href="assets/logo.png"><img src="assets/logo.png" width="120" height="120" alt="EasyRPG for BananaOS icon"></a>
</p>

<p align="center">
  <a href="https://github.com/xboo1985/easyrpg-banana/releases"><img src="assets/current-release.svg" alt="Current release"></a>
  <a href="https://github.com/xboo1985/easyrpg-banana/releases"><img src="assets/github-downloads.svg" alt="Total GitHub release asset downloads"></a>
</p>

<p align="center">An EasyRPG Player launcher for the Anbernic RG DS Plus on BananaOS — play RPG Maker 2000/2003 games with a Chinese-friendly picker and in-game Chinese settings panel.</p>

<p align="center"><a href="https://github.com/xboo1985/easyrpg-banana/releases/tag/v0.5.1"><strong>v0.5.1 · Pre-release</strong></a> · BananaOS 0.7.0</p>

<p align="center">
  <a href="https://github.com/xboo1985/easyrpg-banana/releases/download/v0.5.1/EasyRPG-v0.5.1-BananaOS-aarch64.zip"><strong>Download ZIP · AArch64 · 5.6 MiB</strong></a> · <a href="#install-on-bananaos-070">Install</a> · <a href="THIRD_PARTY.md">Credits and sources</a>
</p>

## What this is

EasyRPG Player is an open-source interpreter for RPG Maker 2000/2003 games (the libretro core is EasyRPG Player 0.8.1.1). This repository is a BananaOS store app built around it for the RG DS Plus:

- **Dual-screen picker** — game list on the top screen, scanning both SD cards (`roms/easyrpg/` folders, `.zip`/`.lzh`/`.squashfs` packs). D-pad select, **A** launches, **Start+Select** or long-press Home exits (0.8 s).
- **First-run language choice** — Chinese / English is asked once and remembered. The picker and the settings panel follow it.
- **Chinese game titles from GBK `RPG_RT.ini`** — the handheld's Python has no CJK codecs, so a pure-Python GBK table (`src/gbk_table.bin`, generated at build time) decodes titles like `梦日记` correctly; Shift-JIS titles fall back gracefully.
- **Return to Main Menu in Game** — Long press the select button in the game; after a 1.5-second countdown, you'll exit to the main menu. Releasing cancels the countdown, and the game continues.
- **Core from the libretro buildbot** — `easyrpg_libretro.so` for aarch64, installed to `/data/retroarch/cores/` by `install.sh`; directly launched by `launch-game.sh` (RetroArch with pinned gl/alsa/udev drivers), so the shelf does not depend on a `core.easyrpg` setting. The pinned build, its source and expected hash are recorded in `packaging/core-info.txt`.

This build has no compiler dependency: the UI is Python 3 + system SDL2/TTF via ctypes.

## Install on BananaOS 0.7.0

On **RG DS Plus** (BananaOS 0.7.0):

1. Download the [v0.5.1 ZIP](https://github.com/xboo1985/easyrpg-banana/releases/download/v0.5.1/EasyRPG-v0.5.1-BananaOS-aarch64.zip).
2. Extract it to the **root of the first card's data partition** (`/data`). Merge `store/` with the existing folder.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or just open the tile once — `launch.sh` installs on first start).
4. Put your own RM2000/2003 game **folders** (containing `RPG_RT.ldb`) in `roms/easyrpg/` on either card. The ZIP contains no commercial games.

Controls in the picker: D-pad select, **A** launch, **Y** settings, **Start+Select** / long-press Home to exit.

## Build / package

```sh
# from this repo: build the install ZIP (needs the aarch64 core next to packaging/)
sh packaging/build-package.sh /path/to/easyrpg_libretro.so
# -> dist/EasyRPG-v0.5.1-BananaOS-aarch64.zip
```

## Notes

- RetroArch on this image ships without a Chinese language pack, so its built-in menu stays English. The Chinese settings panel in this app replaces it for EasyRPG.
- The GBK table is generated from CP936 mappings at packaging time; regenerate with `packaging/gen-gbk-table.py`.
- Uninstall: remove `/data/store/apps/easyrpg`, the tiles, `/data/retroarch/cores/easyrpg_libretro.so`, and delete the `[easyrpg]` block from `/data/banana/systems.conf`.

## Credits and sources

This app's own code is GPL-3.0 (see [LICENSE](LICENSE)). See [THIRD_PARTY.md](THIRD_PARTY.md) for the bundled EasyRPG Player/liblcf core (GPL-3.0), its pinned build and checksums.
