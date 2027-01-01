# Bridge of the Eradicator

Command bridge of a Hegemony cruiser, crew at their stations: shields, weapons, engines, helm, and the captain's chair.
Real 3D room built by code, cel look (EEVEE), same outlines as the other scenes.

```bash
BLENDER=/home/ubik/Downloads/blender-5.3.1-linux-x64/blender
PY=/home/ubik/localhost/perso/ComfyUI/venv/bin/python
```

## Step 1 — Concept images — `AUTO`, choice `MANUAL`

```bash
$PY scripts/step1_concepts.py        # ComfyUI running, 6 images, about 3 min
```

Three ideas: `pit`, `warroom`, `cockpit`. The 3D bridge takes the window and the consoles of `pit` and the table of `warroom`,
with one station per function. The images are guides only, nothing of them is in the 3D scene. `cockpit` was dropped, its images are deleted.

## Step 2 — 3D bridge — `AUTO` (20 s in total)

```bash
$PY scripts/step2a_screens.py --game ~/Downloads/starsector          # screens, drawn by code from the ship sprites
$BLENDER --background --python-exit-code 1 --python scripts/step2a_crew.py       # six armours + line-up pictures
$BLENDER --background --python-exit-code 1 --python scripts/step2b_bridge.py     # crew in `engines`, captain in `original`
$BLENDER --background output/step2/2b_bridge/bridge.blend --python scripts/step2c_stills.py -- --scale 100
```

Output: `output/step2/2b_bridge/bridge.blend`, overwritten on each run: save GUI edits under another name.

- `STATIONS` at the top of `step2b_bridge.py`: place and direction of each console. One colour per station: shields cyan,
  weapons red, engines orange, helm green.
- Crew: the soldier of `../Hangar-workflow` (`scene_toon.blend`), seated by code (`aim()` turns each bone). `--no-crew` leaves the seats empty.
- Armours (`step2a_crew.py`): palette swap of the texture (`ROLES`) + 3D gear on the bones (`gear()`). Variants: `captain`,
  `shields`, `weapons`, `engines`, `helm`, and `original` (texture of the hangar soldier untouched, no gear).
- Who wears what: `--suit` (chosen: `engines`, the yellow/orange one, for the four stations) and `--captain-suit`
  (chosen: `original`; `captain` = navy armour with the red crest). `--suit own`: one armour per station.
- `scripts/cel.py`: cel materials, outlines, mesh and bone helpers shared by 2a and 2b.
- These scripts also serve `../Aurora-bridge-workflow` (`--side aurora` in the screens, `--set hightech` in the crew, `TONES` and `WOBBLE` in `cel.py`). The defaults are this bridge.
- Window: `nebula_s1.png` of the Eradicator scene. Ceiling in its own collection, hidden in the `plan` view.
- Cameras: `Cam_wide`, `Cam_captain`, `Cam_weapons`, `Cam_front`, `Cam_plan`.

## Step 3 — Shot — `AUTO`, camera, rhythm and sound validated by the user (`MANUAL`)

```bash
$BLENDER --background output/step2/2b_bridge/bridge.blend --python-exit-code 1 --python scripts/step3a_shot.py        # bridge_shot.blend, 5 s
for i in 0 1 2; do $BLENDER --background output/step3/3a_shot/bridge_shot.blend --python-exit-code 1 \
  --python scripts/step3b_render.py -- --outdir output/step3/3b_frames --part $i/3 & done; wait      # preview: --scale 50 and another OUTDIR
../Eradicator-workflow/scripts/step6b_encode.sh output/step3/3b_frames output/step3/bridge_shot_1080p.mp4 0
$PY scripts/step3c_sound_mix.py --game ~/Downloads/starsector --video output/step3/bridge_shot_1080p.mp4 --output output/step3/3c_sound/bridge_shot_1080p_sound.mp4
```

- 126 frames, 24 fps: alarm (`ALERT`, 20), the crew gets busy, the camera flies over the table, the captain raises the fist (`RAISE`, 72)
  and gives the order to fire (`FIRE`, 96). Cut to the armed shot of `../Eradicator-workflow`.
- `scripts/acting.py` (shared with the Aurora): key poses by bone direction (`Actor`), animated lights, screens, camera, target reticle.
- The rig has only thumb and index bones: the whole hand follows the index. `flat` = open hand, `fist` = closed.
- Blinking frames: `$PY scripts/step3d_check.py VIDEO.mp4`. A full GPU memory can drop objects from a frame without any error.
- Frames are never overwritten: empty `3b_frames` or use another folder after a change. 3 processes at most on 8 GB of GPU memory.
- Sound: levels and frames in `scripts/sound.json`. **License**: the sounds belong to Fractal Softworks. They are read from the game folder;
  `3c_sound/` is not versioned (public repository).

## Status

| Step | Status |
|---|---|
| Bridge, stations, seated crew | Room validated, yellow/orange armour chosen for the crew, original armour for the captain. Versioned: `output/step2/2b_bridge/bridge.blend` |
| Shot: red alert, order to fire | Validated in 1080p with sound. Versioned: `output/step3/3a_shot/bridge_shot.blend`, `output/step3/bridge_shot_1080p.mp4` (no sound). The version with sound is rebuilt by `../Sound-workflow` |
