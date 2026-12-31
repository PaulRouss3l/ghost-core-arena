# Bridge of the Aurora

Command bridge of a high-tech cruiser: round room in white ceramic, panoramic window, four curved stations with floating screens
(shields, engines, helm, weapons), captain on a round platform, hologram of the enemy (the Eradicator) in the centre.
Real 3D room built by code, cel look (EEVEE), same method as `../Bridge-workflow` (bridge of the Eradicator), whose scripts are shared.

```bash
BLENDER=/home/ubik/Downloads/blender-5.3.1-linux-x64/blender
PY=/home/ubik/localhost/perso/ComfyUI/venv/bin/python
W=../Bridge-workflow/scripts
```

## Step 1 — Concept images — `AUTO`, choice `MANUAL or AI`

```bash
$PY scripts/step1_concepts.py        # ComfyUI running, 6 images, about 2 min
```

Three ideas: `ring`, `holo`, `spine`. The 3D room takes the shape, platform and window of `ring`, and the table with hologram of `holo`.
The images are guides only, nothing of them is in the 3D scene.

## Step 2 — 3D bridge — `AUTO` (40 s in total)

```bash
$PY $W/step2a_screens.py --game ~/Downloads/starsector --side aurora                       # screens: own ship, enemy and weapons of the Aurora
$BLENDER --background --python-exit-code 1 --python $W/step2a_crew.py -- --set hightech       # white `pilot`, navy `commander` with a cape
$BLENDER --background --python-exit-code 1 --python scripts/step2a_hologram.py               # light copy of the Eradicator (45 000 faces)
$BLENDER --background --python-exit-code 1 --python scripts/step2b_bridge.py                 # the room; --no-crew = empty seats
$BLENDER --background output/step2/2b_bridge/aurora_bridge.blend --python $W/step2c_stills.py -- --scale 100
```

Output: `output/step2/2b_bridge/aurora_bridge.blend`, overwritten on each run: save GUI edits under another name.

- `PROFILE`: section of the room, turned around the centre. Wall coordinates are (u, v) in metres, see `wall()`.
- `STATIONS`: angle of each station from the bow. One colour per station: shields cyan, engines green (Plasma Jets), helm violet-blue, weapons red.
- `cel.TONES`, `cel.WOBBLE`: cold tones and clean shadow borders. The hand-drawn borders of the first bridge look like dirt on white walls.
- Hologram: added light + scan lines, top of the ship turned to the captain. Seen from the side it was a shapeless red block.
- Window: same nebula as the Eradicator scene.
- Cameras: `Cam_wide`, `Cam_captain`, `Cam_weapons`, `Cam_front`, `Cam_plan`.

## Status

| Step | Status |
|---|---|
| Room, stations, crew, hologram | Validated. Versioned: `output/step2/2b_bridge/aurora_bridge.blend` |
| Action, camera move, sound | To do |
