## Trailer / 3D pipeline

- Everything created should be **Reproducible** :
    - every step should be documented (with the precision if it can be done by IA or only manually) in README.md of each scene folder.
    - scripts should be versioned

- each folder is a scene. inside each scene is an `output` folder, a `scripts` folder, a `README.md`.
The README.md file contain instruction to redo everything from scratch.
in the output folder, each step is distinct, in it's folder.

### What to keep

The **trace** of every step is kept forever (README + scripts + settings), not its files.

| Keep | Delete once the user has validated the final render |
|---|---|
| last final video of each shot (`.mp4`), cel only; the one without sound is the source of the one with sound | rendered frames, previews, QA renders |
| final `.blend`, cel look only, textures packed inside (a realistic one stays only while the cel one is not made yet) | intermediate `.blend`, `.blend1`, meshes |
| what a script cannot redo identically: chosen AI images, manual work (Trellis, Mixamo), downloads | rejected AI candidates, `.npz`, depth and height maps, textures already packed |
| hand-made settings (`scripts/*.json`), `reference/` | |

- Dropped steps and rejected ideas stay in the README too, with the reason.
- Changes made by hand in the GUI: copy the values into `scripts/*.json` before deleting the `.blend`.
- Before deleting: check that the textures are packed in the final `.blend`, that the video has all its frames,
  and that the scene can be rebuilt from the kept files (`scripts/rebuild.sh` when the scene has one).
- Put intermediate outputs in the scene `.gitignore` **as soon as the step exists**: committed files stay in the git
  history even after deletion, and T3 Code checkpoints also store every file that is not ignored.
- Commit a `.blend` or a video only when it is validated, not at each iteration.

### Working rules

- **Always re-read `.blend` files from disk at the start of each prompt.** The user edits scenes
  in Blender's GUI between prompts; never cache or reuse a previously loaded blend across prompts.
- Never overwrite rendered frames without explicit user OK (same rule as `trailer/` generated files).
- QA after every step, both you first, if good ask user.

- Quality is very important, always try to get the best result possible. in doubt ask user.
- Ask user for operation lasting more than 10min.
