<p align="center"><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a></p>

<h1 align="center">EasyRPG for BananaOS</h1>

<p align="center">
  <a href="assets/logo.png"><img src="assets/logo.png" width="120" height="120" alt="EasyRPG for BananaOS icon"></a>
</p>

<p align="center">
  <a href="https://github.com/xboo1985/easyrpg-banana/releases"><img src="assets/current-release.svg" alt="Current release"></a>
  <a href="https://github.com/xboo1985/easyrpg-banana/releases"><img src="assets/github-downloads.svg" alt="Total GitHub release asset downloads"></a>
</p>

<p align="center">An EasyRPG Player launcher for the Anbernic RG DS / RG DS Plus on BananaOS — play RPG Maker 2000/2003 games with a Chinese-friendly picker and in-game Chinese settings panel.</p>

> **Unofficial.** EasyRPG for BananaOS is an unofficial app for BananaOS. It is not made, endorsed or supported by the BananaOS developers, and is not affiliated with them. Support and bug reports go to this project's own [issue tracker](https://github.com/xboo1985/easyrpg-banana/issues), not to the BananaOS project.

<p align="center"><a href="https://github.com/xboo1985/easyrpg-banana/releases/tag/v0.9.0"><strong>v0.9.0 · Stable</strong></a> · BananaOS 0.7.1 / 0.8.x</p>

<p align="center">
  <a href="https://github.com/xboo1985/easyrpg-banana/releases/download/v0.9.0/EasyRPG-v0.9.0-BananaOS-aarch64.zip"><strong>Download ZIP · AArch64 · 39.8 MiB</strong></a> · <a href="#install-on-bananaos-070">Install</a> · <a href="THIRD_PARTY.md">Credits and sources</a>
</p>

## Screenshots

v0.9.0 PocketRM-inspired APPDSUI dual-screen picker — real 640×480 panel frames rendered on RG DS Plus with 112 games installed:

| Top screen · shelf cover grid | Bottom screen · game details |
|:---:|:---:|
| ![Top screen · 4x2 blurred cover grid](assets/screenshots/01-picker-top-v090.png) | ![Bottom screen · game info and health](assets/screenshots/02-picker-bottom-v090.png) |

The top screen shows a 4×2 grid of PocketRM-style covers (blurred dimmed backdrop + centered crisp title art), save-slot badges, filter chips, page dots and the `EASYRPG v0.9.0` badge; the bottom screen shows the selected game's full path, engine, file size, synopsis and source, real save slots, bundled core version and a 5-key legend. The offline database (`assets/gameinfo.json`) covers 114 RPG Maker 2000/2003 titles with 114 unified icons, 114 blurred backdrops and 114 system shelf boxart images. Newly added games get covers generated automatically for both the picker and the system shelf.

In-game dual screen on RG DS Plus (upper panel 1024×768 gameplay, lower panel native RPG Maker menu):

| In-game · dialogue + X menu | In-game · map + status menu |
|:---:|:---:|
| ![In-game dialogue and native menu](assets/screenshots/03-gameplay-dialog-v080.png) | ![In-game map and status menu](assets/screenshots/04-gameplay-status-v080.png) |

During gameplay **B / Y** stay on the upper screen; pressing **X** freezes the upper screen and pushes EasyRPG's native `Scene_Menu` onto the lower screen, where **B** steps back through submenus and resumes the upper screen.

## What this is

EasyRPG Player is an open-source interpreter for RPG Maker 2000/2003 games (the libretro core is EasyRPG Player 0.8.2). This repository is a BananaOS store app built around it for the RG DS / RG DS Plus:

- **Dual-screen game picker (APPDSUI, v0.9.0)** — a pure-app DRM bridge (`bin/easyrpg-app-bridge`) drives both panels directly: a PocketRM-style 4×2 shelf cover grid (blurred dimmed backdrop + centered crisp title art), save badges, filter chips, page dots and version badge on the top screen; full path, engine, size, Chinese synopsis and source, real `.lsd` save slots, dynamically detected core version and health rows on the bottom screen. Scans both SD cards (`roms/easyrpg/` folders, `.zip`/`.lzh`/`.squashfs` packs). D-pad or touch select, **A** launches, **Y** in-game settings, **X** filter, **L/R** page, **Start** app settings, double **B** / long Home exits the picker.
- **Automatic cover art for new games (v0.9.0)** — `bin/auto-cover-app.py` extracts the game's own `Title/` artwork from the unpack cache, `.zip`, `.squashfs` mount or game folder using only stdlib + system SDL2_image/SDL2_ttf. It generates both picker assets (`assets/generated/`, `assets/gameicons_blur/`) and 320×448 PocketRM-style system shelf boxart in `<game-dir>/media/box/<stem>.png`, without touching the system partition or `banana-ui`. Runs in the background on picker launch; existing boxart is never overwritten.
- **Real save / core data (v0.9.0)** — save counts are read from the actual `.easyrpg-{sq,zip}cache/<md5(path)[:12]>/SaveNN.lsd` directories used by `launch-game.sh`, and the core line reads the `library_version` string embedded in `easyrpg_libretro.so` (EasyRPG Player 0.8.2) instead of a hardcoded value.
- **First-run language choice** — Chinese / English is asked once and remembered. The picker and the settings panel follow it.
- **Chinese game titles from GBK `RPG_RT.ini`** — the handheld's Python has no CJK codecs, so a pure-Python GBK table (`src/assets/gbk_table.bin`, generated at build time) decodes titles like `梦日记` correctly; Shift-JIS titles fall back gracefully.
- **Restart Game in Game** — Hold the select button in the game for about 1 second to restart the current game from its title screen. Releasing before 1 second cancels, and the game continues.
- **Dual-screen in-game menu (v0.8.0)** — a pure-app bridge (`bin/easyrpg-ds-bridge`) takes DRM master and drives both panels directly, with no system patch: the upper screen follows stock v0.7.1 input (**B / Y** stay on the upper screen in maps and battles), and only **X** pauses the upper screen and pushes EasyRPG's native `Scene_Menu` onto the lower screen; **B** steps back and resumes the upper screen. RetroArch runs with `video_driver = "null"` and never opens `/dev/dri/card0`.
- **Core + bundled runtime libraries** — locally built `easyrpg_libretro.so` for aarch64 from EasyRPG Player 0.8.2 with the dual-screen patch, installed to `/data/retroarch/cores/` together with 24 SONAME libraries in `/data/retroarch/lib/` by `install.sh`; launched by `launch-game.sh` with `LD_LIBRARY_PATH`, `BANANA_DUALSCREEN` and a temporary RetroArch config (`quit_on_close_content = "true"` so exiting a game returns straight to the picker without changing the system main config). The pinned build, runtime library hashes and expected core hash are recorded in `packaging/core-info.txt`.
- **Native shelf + clean uninstall** — `install.sh` idempotently registers `[easyrpg]` with `perf = powersave` (battery-first) and `core.easyrpg`, backing up the original config once. `uninstall.sh` restores the config/theme and performs a complete removal of the core, tile and app files, while your games and saves are kept. The ZIP contains no `roms/ports` shortcuts — there are no Ports install/uninstall entries to run. To reinstall after a full uninstall, extract the ZIP again.
- **Game cover art** — one cover per game is shipped in `packaging/covers/` and installed to `roms/easyrpg/media/box/<game name>.png`, which is where the native shelf (banana-ui) reads box art. Covers use each game's own title screen when it has one, otherwise a text card with the game's name. Install only adds a cover when its game is present and never overwrites one you already have; uninstall removes only the covers it added.

This build has no compiler dependency: the UI is Python 3 + system SDL2/TTF via ctypes.

### Supported devices

- **Anbernic RG DS Plus** — verified on real hardware with BananaOS 0.8.0 / 0.8.1 (including the 0.8.1 `RPG_GAME_PATH` fix).
- **Anbernic RG DS** — the same aarch64 store package, with the identical `apps/` + `tiles/` layout and install flow; BananaOS's QEMU boot test runs for both board variants. The RG DS has not been individually verified on real hardware — reports from owners are welcome.

Both devices use the same ZIP, with identical install and uninstall steps.

## Install on BananaOS 0.7.1

On **RG DS / RG DS Plus** (BananaOS 0.7.1 or 0.8.x):

1. Download the [v0.9.0 ZIP](https://github.com/xboo1985/easyrpg-banana/releases/download/v0.9.0/EasyRPG-v0.9.0-BananaOS-aarch64.zip).
2. Extract it into the **`/data/store` folder** of the first card. The ZIP root holds `apps/` and `tiles/` directly — no `store/` wrapper and no `roms/ports/` entries.
3. Open the **EasyRPG** tile once — `launch.sh` registers the app on first start. You can also run `sh /data/store/apps/easyrpg/install.sh` manually.
4. Put your own RM2000/2003 game **folders** (containing `RPG_RT.ldb`) in `roms/easyrpg/` on either card. The ZIP contains no commercial games.

Controls in the picker: D-pad or lower-screen touch select, **A** launch, **Y** in-game settings, **X** filter, **L/R** page, **Start** app settings, double **B** or long Home to exit the picker.

## Build / package

```sh
# from this repo: build the install ZIP (needs the aarch64 core next to packaging/)
sh packaging/build-package.sh /path/to/easyrpg_libretro.so
# -> dist/EasyRPG-v0.9.0-BananaOS-aarch64.zip
```

No handheld? See [Testing without a device](docs/NO-HARDWARE-TESTING.md) for the static checks, QEMU boot test and what genuinely needs real hardware.

## Notes

- RetroArch on this image ships without a Chinese language pack, so its built-in menu stays English. The Chinese settings panel in this app replaces it for EasyRPG.
- The GBK table is generated from CP936 mappings at packaging time; regenerate with `packaging/gen-gbk-table.py`.
- Covers: `install.sh` copies game covers into `roms/easyrpg/media/box/` (skipping any that already exist, so reinstall keeps yours). To use custom art, replace the `<game name>.png`; uninstall removes exactly those shipped names, leaving any other images you added alone.
- Uninstall: run `sh /data/store/apps/easyrpg/uninstall.sh`. It restores `systems.conf`, `settings.conf` and the theme icon mapping, then removes the core, tile, app files and the covers it added — a complete removal. (It also clears any legacy Ports shortcuts left by older installs, but this package ships none.) Your games and saves in `/data/roms/easyrpg` are kept. To reinstall, extract the ZIP into `/data/store` again and open the tile. Logs go to `/data/roms/easyrpg-install.log`.
- CPU profile is `perf = powersave` (cap 1.416 GHz, GPU on-demand). Measured interpreter cost is ~0.3 ms/frame, far below the 16.7 ms frame budget, so the lower clock is sufficient; switch to `balanced`/`steady` only for a game that visibly stutters.

## Credits and sources

This app's own code is GPL-3.0 (see [LICENSE](LICENSE)). See [THIRD_PARTY.md](THIRD_PARTY.md) for the bundled EasyRPG Player/liblcf core (GPL-3.0), its pinned build and checksums.
