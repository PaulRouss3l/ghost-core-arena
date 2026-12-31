# Eradicator Space Traveling Shot

Cinematic traveling camera along an Eradicator-class cruiser drifting in space.
Low-tech asymmetric hull, copper-brown plating, dual engine nacelles.

## Goal

A slow lateral dolly shot revealing the Eradicator from bow to stern, with engine
glow, surrounded by stars and nebula. Think Star Wars opening shot / BSG flyby.

## Source Material

All in Starsector game files (`$STARSECTOR_DIR`):

| File | Path | Use |
|------|------|-----|
| Base sprite | `graphics/ships/eradicator/eradicator_base.png` | Shape + color reference |
| Normal map | `GraphicsLib/.../normal/ships/eradicator/eradicator_base_normal.png` | Depth cues for 3D |
| Material map | `GraphicsLib/.../material/ships/eradicator/eradicator_base_material.png` | PBR reference |

## Tools

| Tool | Role |
|------|------|
| **Blender 5.3** | Modeling cleanup, scene, lighting, rendering |
| **ComfyUI** | Flux 2 Klein (texture redraw, nebulae) |
| **ffmpeg** | Frame sequence → video |

```bash
BLENDER=/home/ubik/Downloads/blender-5.3.1-linux-x64/blender
COMFY=http://127.0.0.1:8188
STARSECTOR_DIR=/home/ubik/Downloads/starsector
```

---

## Rebuild

Only the final files and the chosen AI images are kept. Everything between them comes back with one command
(about 2 min, ComfyUI stopped, about 700 MB):

```bash
scripts/rebuild.sh            # works in output/rebuild/, the kept files are not touched
```

It runs, with the final settings: 2b 8a(`--meta-only`) 8b, 8c 8d 7a, 4a, 3a 2c 2d 3b, 4b 5a 8e 8h 8i 8j 7b. Tested on 2026-12-30 against
the kept scene: same objects at the same place. The AI images themselves (steps 2a, 4a, 8a) are not reproducible to the
pixel, which is why the chosen ones are kept. To change one step, rerun it and the following ones inside `output/rebuild/`.

The files of the ship without weapons (`eradicator_shot.blend`, `eradicator_toon.blend`, step 2-4 maps) are also in git at commit `06a6e67`:
`git checkout 06a6e67 -- trailer/Eradicator-workflow/output/step5` (then `git restore --staged` them).

The sections below are the trace of every step, with paths of outputs that may no longer be there.

---

## Pipeline Overview

```
Step 2: 2.5D relief mesh from the sprite
  2a:  AUTO   — Real-ESRGAN → 8x sprite
  2b:  AUTO   — MoGe-2 → depth + normals
  2c:  AUTO + MANUAL — fuse height map (scripts/parts.json is hand-placed)
  2d:  AUTO   — Blender → closed, textured hull
  2e:  AUTO   — Blender → QA renders

Step 3: Ship detailing
  3a:  AUTO   — Blender → UV cleanup, apply base color + PBR materials
  3b:  AUTO   — Blender → engine glow emissive geometry

Step 4: Space environment
  4a:  AUTO   — ComfyUI Flux 2 → equirectangular space skybox (nebula + stars)
  4b:  AUTO   — Blender → environment sphere + ambient lighting

Step 5: Scene assembly + camera
  5:   AUTO   — Blender → place ship, traveling camera path, render

Step 6: Encode
  6:   AUTO   — ffmpeg → MP4

Step 7: Cel-shaded version
  7:   AUTO   — flat textures, toon scene, EEVEE render

Step 8: Weapons, stern, turret animation
  8a:  AUTO + MANUAL — Flux 2 redraw of the weapon sprites, choice of the best one
  8b-8d: AUTO — depth → pieces → meshes
  8e:  AUTO + MANUAL — mount on the ship (torpedoes and needler placed by hand, values in weapons.json)
  8h:  AUTO   — hard-surface engine bays
  8i:  AUTO   — turrets aim at the camera, camera follows the ship centre
  8j:  AUTO   — turrets fire at the camera, the last shell hits it
  8k:  AUTO   — signal loss after the hit: torn picture, static, fade to black (3 s)
```

---

## Step 1 — Dropped

First plan: Flux 2 perspective views, then Trellis 2 (image to 3D). The views did not look like
the sprite and Trellis 2 gave no usable mesh. Files and scripts removed; the pipeline starts at step 2.

---

## Step 2 — 2.5D Relief Mesh

Trellis 2 gave no usable mesh from this sprite, so the hull is built from a height
map. Limits: no overhangs, and the underside is invented: a flatter copy of the top, or an exact mirror (see 2d).

**From scratch: run 2a, then go to "Step 2-3 HD", then step 4.** The final shot uses the HD variant.
2b-2e and step 3 build the first, lower-definition ship and explain the options; their outputs are not kept.

All commands run from `Eradicator-workflow/`. ComfyUI does not need to be running,
only its venv and models are used. Whole step: about 1 minute on an RTX 5060 8 GB.

```bash
COMFY_DIR=/home/ubik/localhost/perso/ComfyUI
PY=$COMFY_DIR/venv/bin/python
```

Models:

| Model | Location in `$COMFY_DIR/models/` | Source |
|---|---|---|
| Real-ESRGAN x4plus | `upscale_models/RealESRGAN_x4plus.pth` | https://github.com/xinntao/Real-ESRGAN/releases/download/v0.1.0/RealESRGAN_x4plus.pth |
| MoGe-2 ViT-L normal | `geometry_estimation/moge_2_vitl_normal_fp16.safetensors` | MoGe-2 weights in ComfyUI format |

### 2a. Upscale — `AUTO`

```bash
$PY scripts/step2a_upscale.py --model $COMFY_DIR/models/upscale_models/RealESRGAN_x4plus.pth
```

`--ai-mix` (0.6): 1 = pure ESRGAN (crisper, reinvents small details), 0 = plain resize.

### 2b. Depth + normals — `AUTO`

```bash
$PY scripts/step2b_geometry.py --comfy $COMFY_DIR
```

### 2c. Height map — `AUTO`, parts placed by hand or by an AI

```bash
$PY scripts/step2c_heightmap.py
```

Fuses silhouette volume + MoGe structure, then replaces barbettes, domes, guns and
tanks with clean shapes from `scripts/parts.json` (sprite pixel coordinates).
Check `layers_preview.png` (base, structure, detail, parts, total).

| Option | Default | Effect |
|---|---|---|
| `--edge` | 6 | half thickness of the hull at its outline |
| `--crown` | 4 | extra height at the centre |
| `--structure` | 1.15 | relief strength |
| `--flatten` | 0.35 | higher = flatter armour plates |
| `--belly` | 0.6 | underside height relative to the top |

### 2d. Mesh — `AUTO`

```bash
$BLENDER --background --python-exit-code 1 --python scripts/step2d_mesh.py
```

Overwrites `output/step2/2d_mesh/eradicator_relief.blend`: save GUI edits under another name.
About 686K faces; `-- --step 4` gives about a quarter of that. 1 unit = 160 sprite pixels,
bow = +Y. Expected QA line: `non_manifold_edges=0`.

**Symmetric version** (underside = mirror of the top, same relief and texture):

```bash
$BLENDER --background --python-exit-code 1 --python scripts/step2d_mesh.py -- \
  --mirror --name eradicator_symmetric
```

Writes `output/step2/2d_mesh/eradicator_symmetric.blend`. `--plane` (2) sets the mirror
plane height: higher = thinner hull. Bow guns stay single; `--mirror-guns` doubles them,
which gives thick slab-like barrels.

**Rounded version — the one to use** (symmetric, no vertical panelled wall):

```bash
$BLENDER --background --python-exit-code 1 --python scripts/step2d_mesh.py -- \
  --mirror --round 6 --name eradicator_rounded
```

Writes `output/step2/2d_mesh/eradicator_rounded.blend`. `--round` is the edge radius in
sprite pixels (4 = tighter, 8 = softer), `--smooth` (60) the number of edge
smoothing passes, `--relax` (40) evens out the stretched edge faces (without it: comb-like shadows).

### 2e. QA renders — `AUTO`

```bash
QA="$BLENDER --background output/step2/2d_mesh/eradicator_relief.blend --python scripts/step2e_qa_render.py --"
$QA           # front_34, rear_34, flyby, edge, top, below
$QA --clay    # same, relief only
```

```bash
# mirrored versions, with a light from below
$BLENDER --background output/step2/2d_mesh/eradicator_rounded.blend \
  --python scripts/step2e_qa_render.py -- --outdir output/step2/2e_qa_rounded --belly-light
$BLENDER --background output/step2/2d_mesh/eradicator_symmetric.blend \
  --python scripts/step2e_qa_render.py -- --outdir output/step2/2e_qa_symmetric --belly-light
```

Existing renders are skipped unless `--force` is given.

---

## Step 3 — Ship Detailing

### 3a. Metallic + roughness maps — `AUTO`

```bash
$PY scripts/step3a_textures.py
```

Splits bare steel (bright grey), copper paint and grime using the sprite colour and the
GraphicsLib material map. Output: `output/step3/3a_textures/`.

### 3b. Materials, engines, exhaust, bloom — `AUTO`

```bash
$BLENDER --background output/step2/2d_mesh/eradicator_rounded.blend \
  --python-exit-code 1 --python scripts/step3b_detail.py
```

Output: `output/step3/3b_detail/eradicator_detailed.blend` (overwritten on each run: save
GUI edits under another name). The input `.blend` is not modified.

- Hull: PBR maps + paint wear on convex edges, soot in recesses, micro relief.
- Engines: positions from the game file `reference/eradicator.ship` (copied from
  `$STARSECTOR_DIR/data/hulls/`). The two overlapping slots of each nacelle are merged
  into one nozzle. Colour is close to the game's LOW_TECH orange, a bit deeper to
  survive the AgX tone mapping.
- Exhaust: Cycles volume, turbulence animated by a driver on the frame number.
  **Cycles only**, not tuned for Eevee.
- Bloom: Glare node in the compositor.
- Everything is parented to the `eradicator` object: move or roll that one.

| Option | Default | Effect |
|---|---|---|
| `--length` | 0.75 | exhaust length, in ship widths |
| `--power` | 1.0 | brightness of exhaust, core and engine lights |
| `--bloom` | 0.35 | bloom strength |

### 3c. QA renders — `AUTO`

```bash
$BLENDER --background output/step3/3b_detail/eradicator_detailed.blend \
  --python scripts/step2e_qa_render.py -- --outdir output/step3/3c_qa --space \
  --views rear_wide engines side_wide front_34 flyby
```

---

## Step 2-3 HD — Redrawn Texture + Fine Relief

**The version to use.** The sprite is only 160x220, so Flux 2 Klein redraws it in high
definition with the sprite as reference; depth and normals are then recomputed from the new
texture. Everything goes to `output/step2_hd/` and `output/step3_hd/`. Needs step 2a done.

1. **Candidates** — `AUTO`, ComfyUI must be running (about 45 s per image):

```bash
$PY scripts/step2a_enhance.py --seeds 1 2 --denoise 0.85 0.93
```

2. **Choice** — `MANUAL or AI`: pick in `output/step2_hd/2a_enhance/`. Look for correct
   colours (light bridge), clean background, high printed alignment. Chosen: `w1280_d0.85_s2.png`.
   Higher denoise is crisper but drifts from the sprite.

3. **16x refinement** — `AUTO`, ComfyUI running (about 3 min):

```bash
mkdir -p output/step2_hd/2a_upscale
cp output/step2/2a_upscale/{alpha_8x,color_blur_8x}.png output/step2_hd/2a_upscale/
$PY scripts/step2a_enhance.py --finish output/step2_hd/2a_enhance/w1280_d0.85_s2.png --seeds 2
```

4. **Geometry, mesh, materials** — `AUTO`, ComfyUI no longer needed (stop it to free the VRAM):

```bash
$PY scripts/step2b_geometry.py --comfy $COMFY_DIR --tiles 3 \
  --indir output/step2_hd/2a_upscale --outdir output/step2_hd/2b_geometry
$PY scripts/step2c_heightmap.py --root output/step2_hd --structure 0.8 --flatten 0.5
$BLENDER --background --python-exit-code 1 --python scripts/step2d_mesh.py -- \
  --root output/step2_hd --color color_16x --mirror --round 6 --cliff 14 --name eradicator_hd
$PY scripts/step3a_textures.py --color output/step2_hd/2a_upscale/color_16x.png \
  --outdir output/step3_hd/3a_textures
$BLENDER --background output/step2_hd/2d_mesh/eradicator_hd.blend \
  --python-exit-code 1 --python scripts/step3b_detail.py -- --soot 0.25 --detail-bump 0.7 \
  --textures output/step3_hd/3a_textures \
  --output output/step3_hd/3b_detail/eradicator_hd_detailed.blend
$BLENDER --background output/step3_hd/3b_detail/eradicator_hd_detailed.blend \
  --python scripts/step2e_qa_render.py -- --outdir output/step3_hd/3c_qa --space \
  --res 1920 1080 --views deck front_34 flyby rear_wide
```

`--cliff` removes the saw-tooth edges on steep faces (barbettes, gun wells).

Relief settings: `--fine` (0.6) fine relief gain, `--structure` large relief gain. Above
about 1, the hull starts to look like bones.

---

## Step 4 — Space Environment

### 4a. Skybox — `AUTO`, choice `MANUAL or AI`

```bash
# 1. candidates, ComfyUI running (about 30 s each)
$PY scripts/step4a_skybox.py --seeds 1 2 3 4
# 2. final maps, ComfyUI not needed
K=output/step4/4a_skybox/candidates
$PY scripts/step4a_skybox.py --pick $K/nebula_s1.png $K/nebula_s4.png
```

The picked images are placed side by side around the horizon, cross-faded, and fade to dark
at the poles. Output: `nebula_4k.png` and `stars_8k.png`. Stars are drawn by code, because
generated ones are blurry and get stretched. Expected QA: seam step close to 1.

### 4b. Sky, lights, debris — `AUTO`

```bash
$BLENDER --background output/step3_hd/3b_detail/eradicator_hd_detailed.blend \
  --python-exit-code 1 --python scripts/step4b_scene.py
```

Output: `output/step4/4b_scene/eradicator_space.blend` (overwritten on each run).

- Sun from the bow, cold rim light from the nebula side, faint violet fill.
- 26 debris made from 9 pieces cut out of the hull, bent and twisted, drifting over 180 frames.
- Camera side is **+X**: the line of sight to the ship and the exhaust stay free of debris.

| Option | Default | Effect |
|---|---|---|
| `--nebula` / `--stars` | 0.6 / 3.5 | brightness |
| `--sky-rotation` | 270 | turns the sky, degrees (90 = the darker nebula) |
| `--debris` / `--seed` | 26 / 5 | number and layout |

### 4c. QA renders — `AUTO`

```bash
$BLENDER --background output/step4/4b_scene/eradicator_space.blend \
  --python scripts/step2e_qa_render.py -- --outdir output/step4/4c_qa --keep-scene \
  --res 1920 1080 --views shot_bow shot_mid shot_stern wide
```

---

## Step 5 — Scene Assembly + Render

Camera: close lateral traveling shot, slow dolly from bow to stern.
- Duration: 150-180 frames (6-7.5 sec at 24fps)
- Camera distance: ~1.5x ship length (close flyby, hull fills frame)
- Downward angle 27-31° (first preview was 15-18°, raised to show the deck)
- Ship stationary, camera moves
- Optional: very slow ship roll (1-2° over full shot)

Post-processing: film grain at encoding (step 6). No Flux stylization: it would flicker and alter the ship.

### 5a. Camera — `AUTO`, adjustable by hand

```bash
$BLENDER --background output/step4/4b_scene/eradicator_space.blend \
  --python-exit-code 1 --python scripts/step5a_camera.py
```

Output: `output/step5/5a_scene/eradicator_shot.blend` (overwritten on each run). Three keys on
`shot_cam` and `shot_target`; the first and last sit outside the shot so the camera never
starts or stops on screen. Options: `--elevation` (31) camera height angle at constant distance,
`--sky-tilt` (14) brings the nebula back behind the ship when looking down, `--shutter` (0.25) motion blur, ship roll: `--roll` (1.5 degrees over the shot, 0 = none).

### 5b. Render — `AUTO`

```bash
RENDER="$BLENDER --background output/step5/5a_scene/eradicator_shot.blend \
  --python-exit-code 1 --python scripts/step5b_render.py --"
$RENDER --quality low      # 640x360, 24 samples  -> output/step5/5b_preview/frames/
$RENDER --quality high     # 1920x1080, 128 samples -> output/step5/frames/
ffmpeg -framerate 24 -i output/step5/5b_preview/frames/frame_%04d.png \
  -c:v libx264 -preset slow -crf 16 -pix_fmt yuv420p -movflags +faststart \
  output/step5/5b_preview/preview.mp4
```

Existing frames are never overwritten: an interrupted render resumes, but after a scene
change use another `--outdir`. Two halves can run in parallel with `--start` / `--end`
(on an RTX 5060 8 GB: preview 3 min, final about 30 min).

---

## Step 6 — Encode

### Encode with film grain — `AUTO`

```bash
scripts/step6b_encode.sh output/step5/frames output/step6/eradicator_space.mp4 10
```

Third argument = grain strength (`0` none, `10` default, `20` heavy). The grain is added here and not
in the render, so it can be changed in seconds: encode again to another file name (the script never
overwrites a video). 24 fps, H.264, BT.709.

---

## Step 7 — Cel-Shaded Version

Same ship, camera and debris as the final shot, drawn like a comic. EEVEE only (the light steps use
Shader to RGB, which Cycles does not have). Nothing here changes steps 1 to 6.

### 7a. Flat textures — `AUTO`

```bash
$PY scripts/step7a_toon_textures.py      # about 20 s
```

Reduces the hull texture and the nebula to a few solid colours: `--colours` (13), `--sky-colours` (14).

### 7b. Scene — `AUTO`

```bash
$BLENDER --background output/step5/5a_scene/eradicator_shot.blend \
  --python-exit-code 1 --python scripts/step7b_toon_scene.py
```

Output: `output/step7/7b_scene/eradicator_toon.blend` (overwritten on each run).

- Light: 3 hard steps (cold shadow, mid, light) plus a hard highlight.
- Outlines: compositor, from distance (silhouettes) and normals (creases).
- Flames: 3 nested solid shapes, redrawn every 2 frames like hand-drawn animation.
- No motion blur, `Standard` view transform (AgX would wash out the flat colours).

| Option | Default | Effect |
|---|---|---|
| `--ink` | 1.0 | outline strength, 0 = none |
| `--crease` | 0.75 | higher = fewer inner lines |
| `--nebula` / `--stars` | 1.0 / 2.5 | brightness |

### 7c. Render + encode — `AUTO`

```bash
$BLENDER --background output/step7/7b_scene/eradicator_toon.blend \
  --python-exit-code 1 --python scripts/step7c_toon_render.py    # --start / --end to split
scripts/step6b_encode.sh output/step7/7c_preview/frames output/step7/7c_preview/toon_preview.mp4 0 960
```

Full size version (`7d_1080p`): same render with `-- --outdir output/step7/7d_1080p/frames`, then

```bash
scripts/step6b_encode.sh output/step7/7d_1080p/frames output/step7/7d_1080p/eradicator_toon_1080p.mp4 0
```

Frames are 1920x1080 at 16 samples (about 1 min 15 in two parallel halves on an RTX 5060). The preview is
encoded without grain at 960x540, which also smooths the outlines. Existing frames are never overwritten:
after a scene change use another `--outdir`.

---

## Step 8: Weapons (AI + scripts)

Loadout read from in-game screenshots: 5 Reaper torpedoes, 2 Heavy Maulers, 1 Hypervelocity Driver, 2 Railguns,
1 Light Needler, 4 Vulcans. Same method as the ship: HD redraw, depth, then solid objects.

`reference/weapons/` holds copies of the game sprites. They are the native resolution (14 to 42 px): the game has nothing larger.
Weapon, slot and turret angle were identified by matching the sprites on the screenshot, result in `scripts/weapons.json`.

```bash
PY=../../../../ComfyUI/venv/bin/python
$PY scripts/step8a_weapon_redraw.py --seeds 1 2 3 4 5     # ComfyUI running; then choose: "pick" in weapons.json (manual)
$PY scripts/step8b_weapon_depth.py --comfy ../../../../ComfyUI   # ComfyUI stopped (GPU memory)
$PY scripts/step8c_weapon_parts.py
blender --background --python-exit-code 1 --python scripts/step8d_weapon_mesh.py
blender --background output/step5/5a_scene/eradicator_shot.blend --python-exit-code 1 --python scripts/step8e_mount.py
blender --background output/step8/8e_scene/eradicator_armed.blend --python-exit-code 1 \
  --python scripts/step5b_render.py -- --quality low --outdir output/step8/8f_preview/frames
scripts/step6b_encode.sh output/step8/8f_preview/frames output/step8/8f_preview/eradicator_armed_preview.mp4 0 640
```

- **8a**: Flux 2 Klein redraw of each sprite. Exact pixels depend on the prompt: the kept images are in `output/step8/8a_redraw/`.
- **8b**: MoGe-2 sees the floor of the redraw, so heights are absolute. GrabCut gives the silhouette.
- **8c**: barrels, coil and torpedo are cut out of the relief and become true round pieces; the body is filled in below them.
  Hand-set values in `scripts/weapon_parts.json`.
- **8d**: closed meshes (QA prints `non_manifold=0`), origin on the turret pivot. Steep faces use a blurred colour, not a stretched picture.
- **8e**: positions from `eradicator.ship`. One empty per slot (`WS 005`...): rotate it around Z to aim a turret in the GUI.
- Torpedoes and needler were placed by hand in the GUI. Their offsets are copied in `weapons.json` (third value of the slot),
  so 8e rebuilds the same scene. 8e overwrites `eradicator_armed.blend`: copy any new GUI edit there first.
- The preview has no grain: `step6b_encode.sh` grain needs 1920 px frames.

### 8h. Hard-surface stern

```bash
blender --background output/step8/8e_scene/eradicator_armed.blend --python-exit-code 1 --python scripts/step8h_stern.py
```

The AI relief melted the engine bays. The hull is flattened there, and real parts (pipes, girders, clamps, bolts, steel radiators at the end of the arms)
are built on top. They were traced by hand on the HD texture: `scripts/stern.json`, left side, mirrored by the script.
`soft` rounds the edges of the large parts to sit closer to the hull relief; keep `wave` low, 0.55 looked twisted.
Output: `output/step8/8h_stern/eradicator_armed_stern.blend`.

### 8i. Turrets aim at the camera

```bash
blender --background output/step8/8h_stern/eradicator_armed_stern.blend --python-exit-code 1 --python scripts/step8i_aim.py -- --check
```

Maulers, driver and railguns turn between frames 64 and 154, then follow the camera until the end. Yaw is keyed on the slot
empty, elevation on `WS 00x elevation`. Timing in `scripts/aim.json`. `--check` tests every frame for turrets touching each
other, and lifted barrels touching the hull (expected: `none`). Output: `output/step8/8i_aim/eradicator_armed_aim.blend`;
the hand-edited scene of 8e is only read.

The camera now stays on the ship centre (`camera` in `scripts/aim.json`): fixed target, and a path that ends nearer to
the turrets than step 5a (version B; version A kept the path of step 5a and was less striking).

### 8j. Turrets fire at the camera

```bash
blender --background output/step8/8i_aim/eradicator_armed_aim.blend --python-exit-code 1 --python scripts/step8j_fire.py
```

The shot is now 212 frames. Nine shots from frame 164 (2 railguns, 1 driver, 2 maulers x 3); eight pass beside the lens, the last shell
of `WS 007` hits it. All settings are in `fire` in `scripts/aim.json`: frame, flight time and passing point of each shot. **Run 8i again after
a change**: the turrets aim at the passing points, so that each projectile leaves along its barrel.

- Projectiles: solid models after the game sprites `shell_large_yellow` (maulers) and `shell_gauss_cannon` (driver, railguns), as wide as
  the bore. Trail length, colours, burst of 3 and railgun charge time come from the game `.wpn` / `.proj` files.
- Effects: meshes with a new drawing per frame (flash, sparks, shock ring, smoke, arcs), recoil, flash lights.
- Last shell: slowed down near the lens (`slow`), otherwise it is visible for 3 frames only. The camera target slides to it from frame 186.
- Expected QA: bore to path 0.00, `path blocked by: nothing`, closest projectiles well above their diameter.

Output: `output/step8/8j_fire/eradicator_armed_fire.blend`. The cel version is made from this file, with the commands below.

### 8k. Signal loss

```bash
$PY scripts/step8k_signal_loss.py --frames output/step8/8l_1080p/frames --last 212
```

Run after the render (7c or 5b), before the encoding. Adds 72 frames made from the last rendered one, at any resolution, in the same folder.
`--tear` (0.42 s) time until the picture is gone, `--hold` (1.1 s) start of the fade to black, `--seconds` (3) total. No sound.

Full size: 7c with `-- --outdir output/step8/8l_1080p/frames`, then 8k, then
`scripts/step6b_encode.sh output/step8/8l_1080p/frames output/step8/8l_1080p/eradicator_armed_toon_1080p.mp4 0`.

### 9. Sound, from the game files

```bash
blender --background output/step8/8g_toon_scene/eradicator_armed_toon.blend --python-exit-code 1 --python scripts/step9a_sound_cues.py
$PY scripts/step9b_sound_mix.py --game ~/Downloads/starsector \
  --video output/step8/8l_1080p/eradicator_armed_toon_1080p.mp4 --output output/step9/eradicator_armed_toon_1080p_sound.mp4
```

9a exports the distance and left / right position of the engines and of each shot. 9b mixes (5 s): engine, turrets, shots, projectiles
passing by, hit, static that follows the fade of step 8k. Files, levels and speeds are in `scripts/sound.json`. The picture is not re-encoded.

- Shots use the sound of each weapon in the game (`sounds.json`). The game has no turret sound: a fast engine loop replaces it.
- `delay`: shots sound 2-3 frames after the first flash drawing, when the shell comes out. On the first drawing it feels too early.
- **License**: the sounds belong to Fractal Softworks. The game files are read from the game folder, never copied here. The license forbids
  commercial use, and only authorizes mods explicitly: ask Fractal Softworks before publishing a video with them.
- Expected QA: 11.833 s, -16 LUFS, true peak below -1 dB, last 5 frames 0.

### Cel-shaded armed ship

```bash
$PY scripts/step7a_toon_textures.py                                     # hull + nebula
$PY scripts/step7a_toon_textures.py --weapons output/step8/8c_parts     # weapon_*.png in output/step7/7a_textures
blender --background output/step8/8j_fire/eradicator_armed_fire.blend --python-exit-code 1 \
  --python scripts/step7b_toon_scene.py -- --output output/step8/8g_toon_scene/eradicator_armed_toon.blend
blender --background output/step8/8g_toon_scene/eradicator_armed_toon.blend --python-exit-code 1 \
  --python scripts/step7c_toon_render.py -- --scale 50 --outdir output/step8/8n_toon_preview/frames
scripts/step6b_encode.sh output/step8/8n_toon_preview/frames output/step8/8n_toon_preview/eradicator_toon_preview.mp4 0 960
```

---

## Directory Structure

```
trailer/Eradicator-workflow/
├── README.md
├── scripts/
│   ├── step2a_upscale.py           ← 8x sprite
│   ├── step2b_geometry.py          ← MoGe-2 depth + normals
│   ├── step2c_heightmap.py         ← height map fusion
│   ├── parts.json                  ← hand-placed parts
│   ├── step2d_mesh.py              ← hull mesh + materials
│   ├── step2e_qa_render.py         ← QA renders
│   ├── step2a_enhance.py           ← HD redraw of the texture (Flux 2 Klein)
│   ├── step3a_textures.py          ← metallic + roughness maps
│   ├── step3b_detail.py            ← PBR hull, engines, exhaust, bloom
│   ├── step4a_skybox.py            ← nebula + stars maps
│   ├── step4b_scene.py             ← sky, lights, debris
│   ├── step5a_camera.py            ← traveling camera
│   ├── step5b_render.py            ← preview / final render
│   ├── step6b_encode.sh            ← MP4 with film grain
│   ├── step7a_toon_textures.py     ← flat colours for the cel look
│   ├── step7b_toon_scene.py        ← cel materials, outlines, flames
│   ├── step7c_toon_render.py       ← cel render
│   ├── weapons.json, weapon_parts.json  ← loadout, hand-set weapon values
│   ├── step8a_weapon_redraw.py     ← HD redraw of the weapon sprites
│   ├── step8b_weapon_depth.py      ← masks + depth
│   ├── step8c_weapon_parts.py      ← pieces + textures
│   ├── step8d_weapon_mesh.py       ← weapon meshes
│   ├── step8e_mount.py             ← weapons on the ship
│   ├── stern.json, step8h_stern.py ← hard-surface engine bays
│   ├── aim.json, step8i_aim.py     ← turrets aim at the camera
│   ├── step8j_fire.py              ← projectiles, flashes, smoke, recoil
│   ├── step8k_signal_loss.py       ← static + fade to black, after the render
│   ├── step9a_sound_cues.py        ← distances and positions for the mix
│   ├── step9b_sound_mix.py         ← sound from the game files, settings in sound.json
│   └── rebuild.sh                  ← all of the above, from the kept files
├── output/                         ← kept files only
│   ├── step2_hd/2a_enhance, 2a_upscale       ← chosen redraw, 16x texture
│   ├── step4/4a_skybox/candidates            ← the 2 chosen nebulae
│   ├── step6/eradicator_space.mp4            ← final video, realistic, no weapons
│   ├── step7/7d_1080p/eradicator_toon_1080p.mp4  ← final video, cel, no weapons
│   └── step8/
│       ├── 8a_redraw/                        ← chosen weapon redraws
│       ├── 8j_fire/eradicator_armed_fire.blend ← FINAL SCENE, realistic (Cycles)
│       ├── 8g_toon_scene/eradicator_armed_toon.blend  ← FINAL SCENE, cel (EEVEE)
│       └── 8l_1080p/eradicator_armed_toon_1080p.mp4 ← FINAL VIDEO, cel, weapons + signal loss
└── reference/                      ← game sprite copies
```

Textures are packed in both `.blend` files. `.gitignore` lists what is versioned.

---

## Decisions

- **Camera**: Close flyby (~1.5x ship length). Hull detail fills frame. Needs high-poly mesh.
- **Scene extras**: Ship only + floating debris field. Post-battle atmosphere, no other ships.
- **Engine FX**: Glow + short geometry cone / volumetric exhaust (~1 ship-width long).
- **Post-processing**: film grain only, strength 10.

## Status

| Step | Status |
|------|--------|
| Ship without weapons, realistic | Done: `output/step6/eradicator_space.mp4` (1080p, grain 10) |
| Ship without weapons, cel | Done: `output/step7/7d_1080p/eradicator_toon_1080p.mp4` (1080p) |
| Armed ship, stern, turrets, camera B | Validated: `8j_fire` (realistic), `8g_toon_scene` (cel) |
| Turrets fire at the camera | Cel: validated. Realistic: muzzle flashes still too cartoonish |
| Signal loss | Validated |
| Armed ship, cel, 1080p | Done: `output/step8/8l_1080p/eradicator_armed_toon_1080p.mp4` (284 frames) |
| Sound | Validated: `output/step9/`, kept locally only (license of the sounds, public repository) |
| Armed ship, realistic, 1080p | To do, on request |
