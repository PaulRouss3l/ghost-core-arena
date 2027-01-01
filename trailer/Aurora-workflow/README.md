# Aurora — High-Tech Cruiser

3D model of the Aurora, made like the Eradicator (2.5D relief from the game sprite). Pale blue ceramic hull, asymmetric, blue windows.
The scene itself is not decided yet: the model comes first.

The pipeline scripts are **shared**: they are in `../Eradicator-workflow/scripts/`, called from this folder with the Aurora files.

## Source material

| File in `reference/` | From the game folder |
|---|---|
| `aurora.png` (128x280) | `graphics/ships/aurora/` |
| `aurora.ship` (weapon and engine slots) | `data/hulls/` |
| `aurora_normal.png`, `aurora_material.png` | mod GraphicsLib, `graphics/shaders/{normal,material}/ships/aurora/` |

```bash
BLENDER=/home/ubik/Downloads/blender-5.3.1-linux-x64/blender
COMFY_DIR=/home/ubik/localhost/perso/ComfyUI
PY=$COMFY_DIR/venv/bin/python
E=../Eradicator-workflow/scripts
```

## Step 2 — Model

### 2a. Upscale, then redraw — `AUTO`, choice `MANUAL or AI`

```bash
$PY $E/step2a_upscale.py --sprite reference/aurora.png --model $COMFY_DIR/models/upscale_models/RealESRGAN_x4plus.pth
# ComfyUI running: 4 candidates (4 min)
$PY $E/step2a_enhance.py --width 1008 --seeds 1 2 --denoise 0.85 0.93 --prompt "$(cat scripts/prompt.txt)"
# finish the chosen one at 16x (6 tiles, about 7 min)
mkdir -p output/step2_hd/2a_upscale && cp output/step2/2a_upscale/{alpha_8x,color_blur_8x}.png output/step2_hd/2a_upscale/
$PY $E/step2a_enhance.py --finish output/step2_hd/2a_enhance/w1008_d0.85_s1.png --seeds 1 --keep-color 0.9 --prompt "$(cat scripts/prompt.txt)"
```

Chosen: `w1008_d0.85_s1.png`, alignment 0.82. Seed 2 and denoise 0.93 add blue lights in the turret sockets.
`--keep-color 0.9`: the redraw is paler than the sprite.

### 2b-2d. Depth, height map, mesh — `AUTO`, ComfyUI stopped (1 min)

```bash
$PY $E/step2b_geometry.py --comfy $COMFY_DIR --tiles 3 --indir output/step2_hd/2a_upscale --outdir output/step2_hd/2b_geometry
HM="$PY $E/step2c_heightmap.py --root output/step2_hd --normal reference/aurora_normal.png --parts scripts/parts.json --structure 0.8 --flatten 0.5 --edge 4 --chamfer 5 --chamfer-width 10 --crown 5 --flank 6"
$HM --seams 1e-6     # only for the armour mask 2c_heightmap/shell.png (used by step 3a)
$HM                  # the height map itself
$BLENDER --background --python-exit-code 1 --python $E/step2d_mesh.py -- --root output/step2_hd --color color_16x \
  --mirror --round 12 --smooth 120 --cliff 24 --flank 6 --relax 20 --name aurora_round
```

- `scripts/parts.json`: 8 turret rings (positions of `aurora.ship`), 2 domes, 6 bow guns. Hand-placed.
- `--round 12`, `--edge 4`: curved flanks. With the values of the Eradicator (6 and 6) the sides are flat walls.
- `--flank 6` (both scripts) and `--relax 20`: convex edge. Without them the hull ends in a thin fin, 2 px high and 3 to 4 px wide.
- Expected QA: `faces=770986 non_manifold_edges=0`. Bow = +Y, 1 unit = 160 sprite pixels, same scale as the Eradicator.

### 2e-2f. Renders — `AUTO`

```bash
$BLENDER --background output/step2_hd/2d_mesh/aurora_round.blend --python $E/step2e_qa_render.py -- --outdir output/step2_hd/2e_qa --res 1600 1200 --views front_34 rear_34
$BLENDER --background output/step2_hd/2d_mesh/aurora_round.blend --python scripts/step2f_turntable.py
$E/step6b_encode.sh output/step2_hd/2f_turntable/frames output/step2_hd/2f_turntable/aurora_turntable.mp4 0 1280
```

### Tried, not kept: cleaner redraw

A second redraw without rust (`scripts/prompt_clean.txt`, denoise 0.8, seed 2, `--tile-denoise 0.45 --keep-color 0.15`, then
`--shell 0.85 --seams 0.5` in step 2c). Compared side by side, the user preferred the first redraw with the rounded edge and the
ceramic material of step 3a (version D).

## Step 3 — Engines — `AUTO` (30 s)

```bash
$BLENDER --background output/step2_hd/2d_mesh/aurora_round.blend --python-exit-code 1 --python scripts/step3a_engines.py -- \
  --shell output/step2_hd/2c_heightmap/shell.png --output output/step3/3a_engines/aurora_round_ceramic.blend
# 3 Blender processes at most: 5 fill the 8 GB of the GPU
printf '%s\n' top back close | xargs -P3 -I{} $BLENDER --background output/step3/3a_engines/aurora_round_ceramic.blend --python-exit-code 1 --python scripts/step3b_stills.py -- {}
```

- `--shell`: glazed ceramic on the armour, satin metal on the machinery, brown tints turned to neutral grey. Without it: painted finish.
- `ENGINES` in `step3a_engines.py`: 13 nozzles (10 rounded boxes, 3 round), on the slots of `aurora.ship` moved to the cells of
  the sprite. `SIDE`: two small jets on the flanks, at the angle of their slots.
  They are placed from the measured edge of the hull (`--jet-out 2.0`: sprite px outside it), else the hull swallows the mouth.
- Exhaust: volume animated by the frame number. `--mode jets` (chosen by the user): green, as in the game while the ship system
  Plasma Jets is on. `--mode cruise`: blue, the normal colour of the HIGH_TECH style.
- The windows of the hull emit light.
- Each nozzle ends behind the last point of the hull, else the hull shows inside it.

## Step 4 — Weapons

### 4a. Choice — `MANUAL` (user)

```bash
$PY scripts/step4a_weapon_sheet.py --game ~/Downloads/starsector     # slots.png, small.png, medium.png (game sprites: never versioned)
```

### 4b-4g. Models — `AUTO` (11 min of image generation, the rest 1 min), choice of the redraw `MANUAL or AI`

Loadout chosen with the user, in `scripts/weapons.json`: Phase Lance (9), Ion Pulser (7, 8), Sabot SRM Pod (6), Sabot SRM (10-13),
IR Pulse Laser (3, 4, 5), Burst PD Laser (1, 2). Sprites in `reference/weapons/`. Same method as step 8 of the Eradicator:

```bash
$PY $E/step8a_weapon_redraw.py --outdir output/step4/4b_redraw --seeds 1 2 3 4     # ComfyUI running; then set "base" in weapons.json
$PY scripts/step4b_clean.py                                                        # ComfyUI running (5 min): same images without chipped paint; then set "pick"
$PY $E/step8b_weapon_depth.py --comfy $COMFY_DIR --indir output/step4/4b_redraw --outdir output/step4/4c_depth     # ComfyUI stopped
$PY $E/step8c_weapon_parts.py --parts scripts/weapon_parts.json --indir output/step4/4c_depth --redraw output/step4/4b_redraw --outdir output/step4/4d_parts
$BLENDER --background --python-exit-code 1 --python $E/step8d_weapon_mesh.py -- --clean --indir output/step4/4d_parts --output output/step4/4e_mesh/weapons.blend
$BLENDER --background output/step4/4e_mesh/weapons.blend --python-exit-code 1 --python scripts/step4f_hard_parts.py
$BLENDER --background output/step3/3a_engines/aurora_round_ceramic.blend --python-exit-code 1 --python $E/step8e_mount.py -- --hull aurora \
  --ship reference/aurora.ship --hardpoint 2.1 --weapons output/step4/4e_mesh/weapons.blend --output output/step4/4g_armed/aurora_round_ceramic.blend
printf '%s\n' front34,guns side34,above jet,jet_r,jet_top | xargs -P3 -I{} $BLENDER --background output/step4/4g_armed/aurora_round_ceramic.blend \
  --python-exit-code 1 --python scripts/step3b_stills.py -- {} output/step4/4h_stills
```

- Slots 9 to 13 are fixed mounts: they use the longer hardpoint sprites, moved forward by a quarter of their length.
  `--hardpoint 2.1`: their height in sprite px, set with the user (0.04 lower than the default 8.5).
- `step4b_clean.py` edits the chosen redraws, shape unchanged (alignment above 0.93). Chosen: `clean_d1_s1`, except Sabot SRM
  `clean_d1_s2` and Burst PD `clean_d0.8_s2`: with seed 1 these two keep their dirt. `--clean` (8d): glossy finish without dirt noise.
- `weapon_parts.json`: `"metal": 0` = white ceramic, not steel (Burst PD); `"axis"` = the underside is the mirror of the top (Phase Lance).
- Slot 9: the Phase Lance is 10 px (0.06) further forward than the other rule gives, else its rear half is inside the mount.
- Slot 9 and slot 12 are moved 1.5 px apart, else the lance and the missile rack cross each other.
- Slot 6 cannot face forward in the game (arc 160 to 320 degrees): it points to the stern.
- The IR Pulse Laser is modelled by code (4f): the image model always draws it standing up.
- Burst PD Laser: 4f also adds the emitter (barrel + blue lens) where the beam starts.
- One empty per slot (`WS 007`...): rotate it around Z to aim a turret.

## Step 5 — Cel-shaded version — `AUTO` (1 min)

```bash
$PY scripts/step5a_ceramic.py                                                    # ceramic finish baked in the texture + mask of the windows
$PY $E/step7a_toon_textures.py --hull output/step5/5a_textures/hull_ceramic.png --no-sky --outdir output/step5/5a_textures       # 13 flat colours
$PY $E/step7a_toon_textures.py --weapons output/step4/4d_parts --outdir output/step5/5a_textures
$BLENDER --background output/step4/4g_armed/aurora_round_ceramic.blend --python-exit-code 1 --python scripts/step5b_toon.py
$BLENDER --background output/step5/5b_toon/aurora_toon.blend --python-exit-code 1 --python scripts/step3b_stills.py -- front34,side34,ship,close,guns output/step5/5c_stills
for i in 0 1 2; do $BLENDER --background output/step5/5b_toon/aurora_toon.blend --python-exit-code 1 --python scripts/step5c_orbit.py -- output/step5/5c_orbit/frames $i 3 & done; wait
```

- Only the cel look is kept. To redo 5b without steps 2 to 4: `git checkout 5de7433 -- output/step4/4g_armed/aurora_round_ceramic.blend`.
- Same light steps and outlines as the Eradicator (`step7b_toon_scene.py`); sky and lights are taken from its cel scene, so both ships match.
- Flames: 3 nested layers per nozzle, a new drawing every 2 frames. `--mode jets` green (chosen), `cruise` blue; `--length`.
- Windows: blue pixels with red / blue below 0.35 (windows 0.0 to 0.2, armour above 0.5). A mask on the blue alone also took the lit armour.

## Step 6 — Space shot — `AUTO`, camera and rhythm validated by the user (`MANUAL`)

```bash
W=../Bridge-workflow/scripts
$BLENDER --background output/step5/5b_toon/aurora_toon.blend --python-exit-code 1 --python scripts/step6a_shot.py                  # aurora_shot.blend, 5 s
$BLENDER --background output/step6/6a_shot/aurora_shot.blend --python-exit-code 1 --python $W/step3b_render.py -- --outdir output/step6/6b_frames
$E/step6b_encode.sh output/step6/6b_frames output/step6/aurora_shot_1080p.mp4 0
$PY $W/step3c_sound_mix.py --game ~/Downloads/starsector --video output/step6/aurora_shot_1080p.mp4 \
  --output output/step6/6c_sound/aurora_shot_1080p_sound.mp4 --wav output/step6/6c_sound/mix.wav
```

- 120 frames, 24 fps: blue cruise, camera along the flank; the exhaust dies (`CUT`, 66), Plasma Jets in green (`JETS`, 73), the ship leaps away (`LEAP`, 80).
- **One Blender process in 1080p** (3 GB each, 80 s in total). With three, the 8 GB of the GPU were full and the ship was missing from 4 frames, without any error.
  Check with `$PY $W/step3d_check.py output/step6/aurora_shot_1080p.mp4`. Three processes are fine for a preview (`--scale 50`, another OUTDIR).
- The flank jets only fire with the Plasma Jets, as in the game.
- `exhaust_light`: lights the stern, the sun comes from the bow.
- Dust and speed lines have no depth and no normal pass, else the outlines draw black dots around the smallest ones.
- Sound: `scripts/sound.json`. Plasma Jets: file and pitch of the game. **License**: the sounds belong to Fractal Softworks, `6c_sound/` is not versioned.

## Status

| Step | Status |
|---|---|
| Model | Validated (version D: first redraw, rounded edge, ceramic). Versioned: the chosen images of steps 2a and 4b, the rest is rebuilt from them |
| Engines | Validated; flank jets included |
| Weapons | Validated. The realistic `output/step4/4g_armed/aurora_round_ceramic.blend`, input of step 5b, is in git at commit `5de7433` |
| Cel version | Validated. Final model, versioned: `output/step5/5b_toon/aurora_toon.blend` |
| Space shot | Validated in 1080p with sound. Versioned: `output/step6/6a_shot/aurora_shot.blend`, `output/step6/aurora_shot_1080p.mp4` (no sound). The version with sound is rebuilt by `../Sound-workflow` |
