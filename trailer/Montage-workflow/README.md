# Edit of the trailer

The five final shots and the logo cut together, with their sound: hangar, Aurora in space, bridge of the Aurora (target locked), bridge of the
Eradicator (order to fire), the Eradicator fires at the camera and the signal is lost, then the logo of the mod.

## Step 1 — Edit — `AUTO` (25 s), order and rhythm `MANUAL`

```bash
PY=/home/ubik/localhost/perso/ComfyUI/venv/bin/python
$PY scripts/step1_edit.py --outdir output/step1
$PY ../Bridge-workflow/scripts/step3d_check.py output/step1/trailer_1080p.mp4        # blinking frames; the shots of the guns score high, it is normal
```

- `scripts/edit.json`: order, first and last frame of each shot, level of its sound.
- Straight cuts. The sound of the frames cut at both ends (8 at most) overlaps the next shot.
- The Eradicator shot starts at frame 62: from its first frame, 6 s passed between the order and the first shot, and its sound
  starts from silence.
- Needs the videos with sound of each scene. They are not kept: `../Sound-workflow` rebuilds them all in 20 s, with our sounds.
- This version uses the sounds of the game, which belong to Fractal Softworks: local only, not to be published.
  **The trailer to publish has our own sounds**: `../Sound-workflow/output/step3/trailer_1080p_sound.mp4` (option `--sounds`, see its README).

## Status

| Step | Status |
|---|---|
| Edit of the five shots | Validated |
| Logo at the end | Validated |
| Music | None |
