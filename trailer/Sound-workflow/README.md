# Our own sounds for the trailer

Every sound of the trailer made from nothing (sine waves, noise, filters), to replace the sounds of the game, which belong to Fractal
Softworks. No recording and no game file is used. The timing, levels and positions validated with the game sounds do not change: they
stay in the `sound.json` of each scene.

```bash
export PY=/home/ubik/localhost/perso/ComfyUI/venv/bin/python
```

| Step | Command | Time |
|---|---|---|
| 1 — The 67 sounds — `AUTO` | `$PY scripts/step1_sounds.py --outdir output/step1` | 7 s |
| 2 — Mix of the six shots — `AUTO` | `scripts/step2_mix.sh output/step1 output/step2` | 10 s |
| 3 — Trailer — `AUTO` | `cd ../Montage-workflow && $PY scripts/step1_edit.py --outdir ../Sound-workflow/output/step3 --sounds ../Sound-workflow/output/step2` | 25 s |

- The files keep the names that the `sound.json` already use (those of the game), so that `output/step1` takes the place of the game folder
  in the mixing scripts. Only the names are the same.
- Our sounds were set to lengths and levels close to those of the game sounds, measured, so that the mixes stay balanced.
- The bridge of the Aurora has its own sounds (`aurora_bridge/`), low and dull. Dropped: first version, too high and crystalline.
- Steps 2 and 3 never overwrite a video: remove those to redo after a change, step 2 skips the others.
- Only the trailer is kept. Everything else here, the shots with sound included, comes back with the three commands.

## Status

| Step | Status |
|---|---|
| Hangar, Aurora, bridge of the Eradicator, Eradicator, logo | Validated |
| Bridge of the Aurora, trailer | Validated. Versioned: `output/step3/trailer_1080p_sound.mp4` |
