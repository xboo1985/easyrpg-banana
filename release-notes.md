## EasyRPG for BananaOS v0.1.0

First public release — a BananaOS store app to play RPG Maker 2000/2003 games (EasyRPG Player 0.8.1.1 libretro core) on the Anbernic RG DS Plus.

### Highlights

- **Game picker** — dual-screen UI, scans both cards (`Roms/EASYRPG/`), folder games and ZIP/LZH packs. D-pad select, **A** launch, **Y** settings, **Start+Select** / long-press Home to exit.
- **First-run language choice** — Chinese / English asked once and remembered.
- **Chinese titles from GBK `RPG_RT.ini`** — a pure-Python GBK table ships with the app (the handheld Python has no CJK codecs), so titles like 梦日记 display correctly; Shift-JIS titles fall back gracefully.
- **In-game Chinese settings panel** — long-press **HOME** during play suspends the game (progress kept) and opens a Chinese panel (screen scale, shader, volume, debug). **B** returns to the game.
- Prevents the RetroArch `null`-driver config pollution that causes a black screen with high CPU use; drivers are pinned at launch.

### Install

1. Download `EasyRPG-v0.1.0-BananaOS-aarch64.zip`.
2. Extract to the root of the first card's data partition (`/data`), merging `store/`.
3. Run `sh /data/store/apps/easyrpg/install.sh` (or open the tile once — it installs on first start).
4. Put your own RM2000/2003 game folders (containing `RPG_RT.ldb`) in `Roms/EASYRPG/` on either card. No commercial games are included.

MD5 (install ZIP): see the asset below. Source tarball: `EasyRPG-v0.1.0-source.tar.gz`.
