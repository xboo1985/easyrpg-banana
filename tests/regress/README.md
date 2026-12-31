# Golden-frame regression (device-in-the-loop)

Catches unintended picker UI changes before they reach your handheld. The
real picker is rendered on the device (headless ONESHOT mode: one frame, no
input loop), both panels are pulled back over ssh and compared against
committed golden images in `golden/`.

## Scenarios (`scenarios.json`)

| name | screen | content |
|---|---|---|
| grid-all | main | full library grid, first game selected |
| detail-saves | main | game info page with real save slots (`=name` exact pick) |
| page-settings | settings | START app settings page |
| page-lang | lang | first-run language page |

Add a scenario by appending to `scenarios.json` and running `--update`.

## Usage

```sh
python tests/regress/regress.py               # compare against golden
python tests/regress/regress.py --update      # re-baseline after a legit UI change
python tests/regress/regress.py --only grid-all
python tests/regress/regress.py --device root@192.168.x.x
```

Device defaults to `root@192.168.1.58` (or `$EASYRPG_DEVICE`). Requires ssh
key access to the handheld, Python 3 with Pillow on the host; the device side
is stdlib-only.

## Golden stability

Frames are bit-exact reproducible for a given app version + asset pack +
game library (verified mean diff 0.00 across two runs). Re-baseline whenever
you intentionally change the UI, bump the version, or add games/icons to the
device library — otherwise the compare run flags the diff, which is exactly
the point: no visual change should ever ship silently.

The runner prints the deployed picker md5 per scenario, so a compare run also
documents which build the goldens belong to.
