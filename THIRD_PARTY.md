# Credits, sources and licenses

This project is a BananaOS store app (a launcher/picker plus installer scripts)
built around the EasyRPG Player engine. The app's own code is released under
GPL-3.0 (see [LICENSE](LICENSE)).

**Unofficial.** This is an unofficial app for BananaOS. It is not made, endorsed
or supported by the BananaOS developers, and is not affiliated with them. For
support and bug reports use this project's own
[issue tracker](https://github.com/xboo1985/easyrpg-banana/issues).

## Bundled / shipped components

- **[EasyRPG Player](https://github.com/EasyRPG/Player)** — RPG Maker
  2000/2003 interpreter, GPL-3.0. We ship the libretro core build
  `easyrpg_libretro.so` (aarch64). The exact build used by each release —
  download URL, embedded upstream version string, file size and MD5/SHA256 —
  is pinned in [`packaging/core-info.txt`](packaging/core-info.txt); the
  binary itself is distributed inside the Release install ZIP and is not
  committed to git. For v0.7.1 the core embeds
  `0.8.2-git+6@cb3716d-dirty` (EasyRPG Player 0.8.2 "Haste").
- **[liblcf](https://github.com/EasyRPG/liblcf)** — RPG Maker data library
  linked into the core above, GPL-3.0.
- **libretro wrapper** — <https://github.com/libretro/easyrpg-libretro>
  (builds the Player/liblcf sources into a libretro core; the buildbot
  nightly used for this pinned build).

## Runtime dependencies (on BananaOS, not bundled)

- **SDL2 / SDL2_ttf** — system libraries on BananaOS, loaded via ctypes at
  runtime.
- **Fusion Pixel font** (`fusion-pixel-12px-proportional-zh_hans.ttf`) —
  shipped with BananaOS, SIL Open Font License (OFL); used for Chinese UI
  text.

## Bundled fonts (in the install ZIP)

- **Pixelify Sans** (`PixelifySans-Regular.ttf`, `PixelifySans-Medium.ttf`) —
  SIL Open Font License 1.1 (see `assets/fonts/OFL.txt` in the installed app).
  Bundled so the Latin/digits UI face follows the BananaOS graphical profile
  regardless of what the device image provides. Used for Latin text and
  digits; Chinese keeps Fusion Pixel from the system.

## Generated data

- **GBK mapping table** (`src/gbk_table.bin`) — generated from CP936 mappings
  by [`packaging/gen-gbk-table.py`](packaging/gen-gbk-table.py) using the
  build host's Python `gbk` codec. The device Python has no CJK codecs, so
  the table is shipped as a compact binary and decoded in pure Python.

## Not included

- The test game used during development (`InterpreterTestGame`) is **not**
  included in releases; it is an upstream EasyRPG interpreter test fixture.
- No commercial games are bundled. Users supply their own RM2000/2003 games.
