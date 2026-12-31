# Logo of the mod

An empty helmet of steel plates around an AI core, with the title "GHOST CORE / ARENA". Modelled in Blender, cel shading in cold and
sober colours with thin ink lines. It is animated for the end of the trailer (138 frames, 5.75 s) and exported with a transparent background.

```bash
B=/home/ubik/Downloads/blender-5.3.1-linux-x64/blender
PY=/home/ubik/localhost/perso/ComfyUI/venv/bin/python
```

## Step 1 — Ideas — `AUTO`, choice `MANUAL`

`scripts/step1_concepts.py` draws the ideas with Flux 2 Klein (ComfyUI must run on port 8188), `scripts/step1b_lockups.py` puts four of them with the title
on one sheet.

- Chosen: `output/step1/helm_s2.png` (A on the sheet). The model follows it, the image itself is not used in the logo.
- Dropped: first round (mask, shards, duel, and flat vector logos), too cartoon. Second round: reactor, echo, eclipse.

## Step 2 — Model and still images — `AUTO`

```bash
$PY scripts/step2a_font.py
$B --background --python-exit-code 1 --python scripts/step2b_logo.py
$B --background output/step2/2b_logo/logo.blend --python-exit-code 1 --python scripts/step2c_export.py -- --outdir output/step2/2c_export
```

- 2a: fixed weights of the font for Blender. Font: Oxanium, SIL Open Font License (`fonts/Oxanium-OFL.txt`).
- 2b: 16 plates, the core, the title. The shapes are in `PLATES`.
- 2c: `logo.png`, `icon.png` (1024), `icon_256.png`, transparent. The title is almost white: use it on a dark or medium background.

## Step 3 — Animation — `AUTO`

```bash
$B --background output/step2/2b_logo/logo.blend --python-exit-code 1 --python scripts/step3a_anim.py
for i in 0 1; do $B --background output/step3/3a_anim/logo_anim.blend --python-exit-code 1 --python ../Bridge-workflow/scripts/step3b_render.py -- --outdir output/step3/3b_frames --part $i/2 & done; wait
../Eradicator-workflow/scripts/step6b_encode.sh output/step3/3b_frames output/step3/logo_1080p.mp4 0
$PY ../Bridge-workflow/scripts/step3c_sound_mix.py --game ~/Downloads/starsector --video output/step3/logo_1080p.mp4 --output output/step3/3c_sound/logo_1080p_sound.mp4
scripts/step3d_gif.sh output/step3/logo_1080p.mp4 output/step3/logo.gif
```

- The core lights up (8), the plates come in the dark (22), the helmet closes (50), title (60), last word (68), a light passes on the metal (78 to 108).
- Sound: `scripts/sound.json`. **License**: the sounds belong to Fractal Softworks, the video with sound is not versioned.
- 3d: looping GIF for the forum post (`docs/FORUM_POST.bbcode`), 500 px, 7.3 s, black background.

## Status

| Step | Status |
|---|---|
| Idea | Validated (A) |
| Model, still images | Validated |
| Animation, sound | Validated |
| GIF | Validated |
