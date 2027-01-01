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
The images are guides only, nothing of them is in the 3D scene. `spine` was dropped, its images are deleted.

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

## Step 3 — Shot — `AUTO`, camera, rhythm and sound validated by the user (`MANUAL`)

Needs `weapons_lock_0.png` and `weapons_lock_1.png`, written by `step2a_screens.py` (step 2).

```bash
$BLENDER --background output/step2/2b_bridge/aurora_bridge.blend --python-exit-code 1 --python scripts/step3a_shot.py        # aurora_bridge_shot.blend, 5 s
for i in 0 1 2; do $BLENDER --background output/step3/3a_shot/aurora_bridge_shot.blend --python-exit-code 1 \
  --python $W/step3b_render.py -- --outdir output/step3/3b_frames --part $i/3 & done; wait      # preview: --scale 50 and another OUTDIR
../Eradicator-workflow/scripts/step6b_encode.sh output/step3/3b_frames output/step3/aurora_bridge_shot_1080p.mp4 0
$PY $W/step3c_sound_mix.py --game ../Sound-workflow/output/step1 --video output/step3/aurora_bridge_shot_1080p.mp4 --output output/step3/3c_sound/aurora_bridge_shot_1080p_sound.mp4
```

- 132 frames, 24 fps: the camera moves behind the captain, who sits up (`LEAN`, 40) and points (`POINT`, 62) at the hologram; the hologram stops,
  the reticle closes and the weapon screens switch to LOCK (`LOCK`, 76); red alert (`ALERT`, 80).
- `EYE`: place of the camera at the end. The reticle is turned to it.
- Frames are never overwritten: empty `3b_frames` or use another folder after a change. 3 processes at most on 8 GB of GPU memory.
- Sound: levels and frames in `scripts/sound.json`. The sounds are ours, made by `../Sound-workflow` (step 1 first).
  `3c_sound/` is not versioned: it can be rebuilt.

## Status

| Step | Status |
|---|---|
| Room, stations, crew, hologram | Validated. Versioned: `output/step2/2b_bridge/aurora_bridge.blend` |
| Shot: target locked, red alert | Validated in 1080p with sound. Versioned: `output/step3/3a_shot/aurora_bridge_shot.blend`, `output/step3/aurora_bridge_shot_1080p.mp4` (no sound). The version with sound is rebuilt by `../Sound-workflow` |
