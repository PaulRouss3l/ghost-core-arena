# Trailer 3D Pipeline

Reproducible pipeline to generate animated faction character trailers for Ghost Core Arena.
Each faction gets an armored character walking through a faction-themed hangar, with an orbiting camera.

## Tools

| Tool | Role |
|------|------|
| **Blender 5.3** | Geometry, materials, lighting, rendering (`bpy` headless) |
| **ComfyUI** | AI generation (Flux 2 Klein for textures/skyboxes, Trellis 2 for 3D model) |
| **Mixamo** | Auto-rigging + walk animation (web UI, free) |
| **ffmpeg** | Frame sequence to video |

```bash
BLENDER=/home/ubik/Downloads/blender-5.3.1-linux-x64/blender
COMFY=http://127.0.0.1:8188
```

---

## Pipeline Overview

Each step is marked: **AUTO** (scriptable, no human needed) or **MANUAL** (requires human interaction).

```
Step 1: character model
  1a:  AUTO   — Flux 2 Klein → T-pose image (ComfyUI API)
  1b:  MANUAL — Trellis 2 → 3D mesh (ComfyUI web UI, workflow too complex for API)
  1c:  AUTO   — Blender → decimate + clean topology
  1d:  MANUAL — Mixamo → rig + walk animation (web UI, marker placement)
  1e:  AUTO   — Blender → extract texture from GLB, apply to rigged FBX

Step 2: environement / scene
  2a:  AUTO   — Blender script → corridor geometry
  2b:  AUTO   — ComfyUI Flux 2 → surface textures
  2c:  AUTO   — Blender script → apply materials + lighting
  sky: AUTO   — ComfyUI Flux 2 → equirectangular skybox

Step 3: Scene assembly + render
  3:   AUTO   — Blender → import armor into hangar, camera orbit, render frames

Step 4: Stylized render (optional)
  4:   AUTO   — ComfyUI Flux 2 img2img → cinematic post-processing

Step 5: Encode
  5:   AUTO   — ffmpeg → MP4 from frame sequence
```

### Per-faction checklist

To add a new faction, only steps 1a–1e need to be repeated (the character model).
Steps 2+ are already done for all 6 factions.

| Step | Action | Human needed? | Time |
|------|--------|--------------|------|
| 1a | Generate T-pose image | No (script) | ~30 sec |
| 1b | Run Trellis 2 in ComfyUI UI | **Yes** — load workflow, set input image, click Queue | ~2 min |
| 1c | Decimate + clean mesh | No (script) | ~10 sec |
| 1d | Rig in Mixamo | **Yes** — upload FBX, place markers, download | ~5 min |
| 1e | Extract textures, apply to FBX | No (script) | ~10 sec |
| 3 | Build scene + render 120 frames | No (script) | ~8 min |
| 5 | Encode MP4 | No (script) | ~5 sec |

**Total per faction: ~15 min, of which ~7 min manual.**

---

## Step 1 — Armored Character Model (per faction)

### 1a. Generate T-pose reference image — `AUTO`

ComfyUI API with Flux 2 Klein. Prompt must specify exact T-pose for Mixamo.
Adapt colors/style per faction (see prompt templates below).

```bash
# Can be run via ComfyUI REST API or web UI
# Input:  faction-specific prompt
# Output: ComfyUI/input/{faction}_tpose.png
```

#### Faction prompt templates

Base structure (replace `{FACTION_STYLE}` block):

```
full body armored sci-fi soldier, exact T-pose, both arms perfectly straight
out horizontal at 90 degrees, front view, {FACTION_STYLE}, white background
```

| Faction | `{FACTION_STYLE}` |
|---------|-------------------|
| Hegemony | `dark sealed military vacuum suit, armored plates, sealed helmet with dark tinted visor, dark charcoal blue-grey fabric #2B3540, matte military material, brutalist utilitarian` |
| Tri-Tachyon | `sleek high-tech angular armor, steel-grey plates #6F767A, blue accent lights and trim #3078A8, sealed helmet with blue visor, smooth futuristic surfaces, clean geometric lines` |
| Sindrian | `authoritarian military armor, dark brownish-grey plates, magenta accent trim #B40078, sealed helmet with tinted visor, midline tech, rigid disciplined design` |
| Pirates | `scrappy salvaged armor, dirty beige plates #908A81, red markings and patches #C03030, dented helmet, mismatched parts, improvised low-tech` |
| Luddic Church | `austere religious military armor, grey-beige plates #8F8980, forest green cloth and trim #307818, sealed simple helmet, unadorned low-tech, monastic` |
| Luddic Path | `improvised militant armor, dark brown-grey plates #6A6159, olive green cloth wraps #304818, crude helmet, low-tech zealot, rough handmade` |

### 1b. Generate 3D mesh with Trellis 2 — `MANUAL`

> **Why manual:** Trellis 2 workflow has 66 nodes with complex routing. API conversion
> causes parameter misalignment. Must be run in ComfyUI web UI.

1. Open ComfyUI at `http://127.0.0.1:8188`
2. Load saved Trellis 2 workflow
3. Set input image to `{faction}_tpose.png`
4. Click **Queue Prompt**
5. Wait ~2 min, output: `ComfyUI/output/3d/ComfyUI_NNNNN.glb` (~55 MB, 700K faces)
6. Copy GLB to `output/step1/{faction}_trellis2.glb`

### 1c. Decimate + clean topology — `AUTO`

```bash
$BLENDER --background --python-expr "
import bpy

bpy.ops.import_scene.gltf(filepath='output/step1/{faction}_trellis2.glb')
mesh = [o for o in bpy.data.objects if o.type=='MESH'][0]
bpy.context.view_layer.objects.active = mesh

bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.remove_doubles(threshold=0.0001)
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.mesh.delete_loose()
bpy.ops.mesh.select_non_manifold()
bpy.ops.mesh.fill()
bpy.ops.mesh.select_interior_faces()
bpy.ops.mesh.delete(type='FACE')
bpy.ops.object.mode_set(mode='OBJECT')

mod = mesh.modifiers.new('Decimate', 'DECIMATE')
mod.ratio = 25000 / len(mesh.data.polygons)
bpy.ops.object.modifier_apply(modifier='Decimate')

bpy.ops.export_scene.fbx(filepath='output/step1/{faction}_tpose_clean.fbx')
"
```

Target: ~25K faces (Mixamo limit ~30K).

### 1d. Rig with Mixamo — `MANUAL`

> **Why manual:** Mixamo is a web-only service with no API. Marker placement
> requires visual inspection of the mesh.

1. Go to [mixamo.com](https://www.mixamo.com/)
2. Upload `output/step1/{faction}_tpose_clean.fbx`
3. Place skeleton markers (chin, wrists, elbows, knees, groin)
4. Select **Standard Walk** animation
5. Download: format **FBX**, skin **With Skin**
6. Save as `output/step1/{faction}_rigged.fbx`

### 1e. Extract textures from GLB — `AUTO`

```bash
$BLENDER --background --python-expr "
import bpy

bpy.ops.import_scene.gltf(filepath='output/step1/{faction}_trellis2.glb')
for img in bpy.data.images:
    if img.name != 'Render Result':
        img.filepath_raw = f'output/step1/{faction}_tex_{img.name}.png'
        img.save()
"
```

### Output files per faction

| File | Description |
|------|-------------|
| `{faction}_rigged.fbx` | Rigged mesh with walk animation (41 bones, ~25K faces, 36 frames) |
| `{faction}_tex_Image_0.png` | Base color texture (4096x4096) |
| `{faction}_tex_Image_1.png` | Metallic/roughness map (4096x4096) |
| `{faction}_tex_Image_2.png` | Normal map (2048x2048) |
| `{faction}_trellis2.glb` | Original Trellis 2 output (backup) |
| `{faction}_tpose_clean.fbx` | Decimated mesh before Mixamo (backup) |

---

## Step 2 — Hangar Environments

### 2a. Corridor geometry — `AUTO`

```bash
$BLENDER --background --python scripts/step2a_hangar_geo.py
# Output: output/step2/hangar.blend
```

Parametric corridor: floor, 2 walls, ceiling, back wall, front wall with door.
Width 16m, length 30m, height 5m.

### 2b. Surface textures — `AUTO`

```bash
python scripts/step2b_textures.py --faction hegemony    # one faction
python scripts/step2b_textures.py --faction all          # all 6 factions (~2h)
```

Generates 2048x2048 atlas per surface per faction via Flux 2 Klein, splits into 4 tiles.
Output: `output/step2/textures/{faction}/`

### 2c. Apply materials + lighting — `AUTO`

```bash
$BLENDER --background output/step2/hangar.blend \
  --python scripts/step2c_apply_materials.py -- --faction hegemony
```

Output: `output/step2/hangar_{faction}.blend`

### 2sky. Skybox panoramas — `AUTO`

```bash
python scripts/step2_skybox.py --preset all
```

Output: `output/step2/skybox_hangar_{faction}.png`

### Faction palettes

| Faction | Hull | Accent | Style |
|---------|------|--------|-------|
| Hegemony | `#655A56` dark brown-grey | `#7D5140` burnt orange | Brutalist |
| Tri-Tachyon | `#6F767A` steel-grey | `#3078A8` blue | High-tech |
| Sindrian | dark brownish-grey | `#B40078` magenta | Authoritarian |
| Pirates | `#908A81` dirty beige | `#C03030` red | Salvaged |
| Luddic Church | `#8F8980` grey-beige | `#307818` forest green | Austere |
| Luddic Path | `#6A6159` dark brown-grey | `#304818` olive green | Improvised |

---

## Step 3 — Scene Assembly + Render — `AUTO`

Imports the armored character into a hangar scene, sets up camera, renders.
Fully scriptable, no human interaction needed.

Key operations:
1. Open `hangar_{faction}.blend`
2. Import `armor_rigged.fbx` (armature + mesh)
3. Apply `armor_tex_Image_0.png` with Principled BSDF (Roughness 0.35, Metallic 0.7)
4. Strip root motion from Hips Z bone (walk in place)
5. Set up orbiting camera: -45° to +45° over 120 frames, radius 5m, tracking chest
6. Add `TRACK_TO` constraint on camera → CamTarget empty
7. Render 120 frames

```bash
# Full quality render (1920x1080, 64 samples)
$BLENDER --background --python scripts/step3_render_armor.py -- --faction hegemony

# Low quality test (640x360, 24 samples)
$BLENDER --background --python scripts/step3_render_armor.py -- --faction hegemony --quality low
```

Output:
```
output/step3/{faction}/
├── scene_armor.blend         ← full scene, openable in Blender
└── orbit_frames/frame_NNNN.png  ← rendered frames
```

Only the cel look is kept (user decision). The realistic scene and its videos were deleted, get the scene back from git when step 6 must be redone:
```bash
git checkout ca019b1 -- output/step3/hegemony/scene_armor.blend
$BLENDER --background output/step3/hegemony/scene_armor.blend \
  -s 1 -e 120 -a
```

---

## Step 4 — Stylized Render (optional) — `AUTO`

AI img2img pass on rendered frames for cinematic flair. Uses Flux 2 Klein in ComfyUI
with low denoise to preserve geometry while adding detail (gritty metal, dramatic lighting).

The script `step4_stylize.py` is no longer in the repository; the commands below document how it was used.

```bash
# Preview one frame
python scripts/step4_stylize.py --faction hegemony --denoise 0.35

# All rendered frames
python scripts/step4_stylize.py --faction hegemony --denoise 0.35 --input frames

# Stronger effect
python scripts/step4_stylize.py --faction hegemony --denoise 0.55 --input frames
```

| Flag | Effect |
|------|--------|
| `--denoise` | 0.2 = subtle, 0.35 = balanced, 0.55 = strong |
| `--style` | Override style prompt |
| `--seed` | Fixed seed for temporal consistency (default: 42) |
| `--input` | `preview` (single frame) or `frames` (all rendered frames) |

Output: `output/step4/{faction}/*.png`

> **Not currently used** — Trellis 2 armor renders look good without it.
> Enable if renders need more cinematic polish. When used, step 5 should
> encode from `output/step4/` frames instead of `output/step3/`.

---

## Step 5 — Encode Video — `AUTO`

```bash
ffmpeg -y -framerate 24 \
  -i output/step3/{faction}/orbit_frames/frame_%04d.png \
  -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p \
  -movflags +faststart \
  output/step5/{faction}.mp4
```

---

## Step 6 — Cel-Shaded Version — `AUTO`

Same scene, character and camera orbit as step 3, drawn like a comic. EEVEE only (Shader to RGB does not
exist in Cycles). `scene_armor.blend` is not modified. Hegemony is the only faction with an assembled scene;
for another one, change `--faction` and check the texture list at the top of `step6a_toon_textures.py`.

```bash
PY=/home/ubik/localhost/perso/ComfyUI/venv/bin/python     # needs opencv, ComfyUI itself stays off
F=hegemony

# 6a. Textures reduced to a few solid colours (6 s)
$PY scripts/step6a_toon_textures.py --faction $F

# 6b. Scene: output/step6/$F/6b_scene/scene_toon.blend, overwritten on each run
$BLENDER --background output/step3/$F/scene_armor.blend --python-exit-code 1 \
  --python scripts/step6b_toon_scene.py -- --faction $F

# 6c. Render 120 frames 1080p per camera (about 1 min) + encode
for cam in front back; do
  $BLENDER --background output/step6/$F/6b_scene/scene_toon.blend --python-exit-code 1 \
    --python scripts/step6c_toon_render.py -- --faction $F --camera $cam
  ffmpeg -n -framerate 24 -i output/step6/$F/6c_$cam/frames/frame_%04d.png \
    -vf "scale=out_color_matrix=bt709:out_range=tv:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p" \
    -c:v libx264 -preset slow -crf 16 -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
    -movflags +faststart output/step6/$F/${F}_toon_$cam.mp4
done
```

- Light: one hard key light replaces the 14 soft ones, 3 steps (plum shadow, mid, warm light). Walls,
  ceiling and pillars cast no shadow, otherwise the character walks through dark bands.
- Outlines: compositor, from depth (silhouettes) and normals (creases).
- Floor: flat slabs with inked joints instead of the photo texture, which shimmers once flattened.
- Cameras: `Cam_front` and `Cam_back` are both stored in the file (radius 5 m, -45 to +45 degrees, 35 mm).
- Existing frames are never overwritten: after a scene change use another `--outdir`.

| Option (6b) | Default | Effect |
|---|---|---|
| `--ink` | 1.0 | outline strength, 0 = none |
| `--crease` | 0.9 | higher = fewer inner lines |
| `--rim` | 1.0 | orange edge light on the character |

---

## Step 7 — Sound: Footsteps + Hangar — `AUTO`

```bash
# 7a. Frames where the feet land: output/step7/$F/steps.json (7 steps for Hegemony)
$BLENDER --background output/step6/$F/6b_scene/scene_toon.blend --python-exit-code 1 \
  --python scripts/step7a_footsteps.py -- --faction $F

# 7b. Mix + copy of the video with sound (a few seconds, picture not re-encoded)
for cam in front back; do
  $PY scripts/step7b_sound_mix.py --game ~/Downloads/starsector --faction $F --camera $cam \
    --video output/step6/$F/${F}_toon_$cam.mp4 --output output/step7/$F/${F}_toon_${cam}_sound.mp4
done
```

- One footstep = 4 game sounds: sole (Eventide duel), weight and gear (marines, small arms), cloth. Hangar echo is generated.
- Background: hydraulics, clamps, loader and metal plates placed between the steps, and a ship that takes off behind the walls (peak at 3 s).
- Levels, files and `delay_frames` are in `scripts/sound.json`. Expected QA: 5.00 s, -23.5 LUFS (quieter than the Eradicator shot, on purpose).
- **License**: the sounds belong to Fractal Softworks. Only `steps.json` is versioned in `output/step7/` (public repository).
  The trailer uses our own sounds instead: `../Sound-workflow`.

---

## Directory Structure

```
trailer/Hangar-workflow/
├── README.md
├── scripts/
│   ├── step2a_hangar_geo.py        ← hangar corridor geometry
│   ├── step2b_textures.py          ← ComfyUI texture generation
│   ├── step2c_apply_materials.py   ← materials + lighting
│   ├── step2_skybox.py             ← skybox panoramas
│   ├── step3_render.py             ← original render script (reference)
│   ├── step6a_toon_textures.py     ← flat colours for the cel look
│   ├── step6b_toon_scene.py        ← cel materials, light, outlines, cameras
│   ├── step6c_toon_render.py       ← cel render
│   ├── step7a_footsteps.py         ← frames where the feet land
│   ├── step7b_sound_mix.py         ← sound from the game files, settings in sound.json
│   └── dump_bones.py               ← utility
└── output/
    ├── step1/                      ← armored character model + textures
    ├── step2/                      ← hangar scenes + textures + skyboxes
    ├── step6/{faction}/            ← cel-shaded version: 6b_scene/scene_toon.blend + 2 videos
    └── step7/{faction}/            ← steps.json, frames of the footsteps
```

Frames and `6a_textures` are deleted once encoded (see `.gitignore`): rerun step 3 (about 8 min) or 6a + 6c (about 1 min).
The step 3 frames of Hegemony are also in git at commit `06a6e67`. `scene_armor.blend` and the realistic videos are in git at commit `ca019b1`. Textures are packed in `scene_toon.blend`.
Kept on purpose: `step1/` (Trellis, Mixamo and downloads are manual) and `step2/` (hangars of the 5 factions still to do, about 2 h of AI).

Texture paths inside the `.blend` files are relative, so the folder can be renamed. `*_atlas.png` files
from step 2b are only cut into tiles and can be deleted afterwards.

---

## Prerequisites

### ComfyUI Models

**Flux 2 (textures, skyboxes):**
- `diffusion_models/flux-2-klein-4b-fp8.safetensors` (~4 GB)
- `text_encoders/qwen_3_4b_fp8_mixed.safetensors` (~4 GB)
- `vae/flux2-vae.safetensors` (~320 MB)

**Trellis 2 (image → 3D mesh):**
- `diffusion_models/trellis_2_int8_convrot.safetensors` (4.9 GB)
- `vae/trellis_2_shape_vae_bf16.safetensors` (1.1 GB)
- `vae/trellis_2_texture_vae_bf16.safetensors` (905 MB)
- `clip_vision/dino_v3_L_naf_fp32.safetensors` (1.2 GB)
- `background_removal/birefnet.safetensors` (424 MB)
- `geometry_estimation/moge_2_vitl_normal_fp16.safetensors` (632 MB)

### Software

| Tool | Version | Install |
|------|---------|---------|
| Blender | 5.3+ | [blender.org](https://www.blender.org/) |
| ComfyUI | 0.49+ | `/home/ubik/localhost/perso/ComfyUI` |
| ffmpeg | 6+ | `sudo apt install ffmpeg` |
| Python | 3.10+ | System |
| Pillow | latest | `pip install Pillow` |

---

## Status

| Faction | Model | Hangar | Render | Video |
|---------|-------|--------|--------|-------|
| Hegemony | done | done | done | done |
| Tri-Tachyon | — | done | — | — |
| Sindrian | — | done | — | — |
| Pirates | — | done | — | — |
| Luddic Church | — | done | — | — |
| Luddic Path | — | done | — | — |

Next: generate faction-specific armor models for remaining 5 factions.
