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
with one station per function. The images are guides only, nothing of them is in the 3D scene.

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

## Status

| Step | Status |
|---|---|
| Bridge, stations, seated crew | Room validated, yellow/orange armour chosen for the crew, original armour for the captain. Versioned: `output/step2/2b_bridge/bridge.blend` |
| Action, camera move, sound | To do |
