## Trailer / 3D pipeline

- Everything created should be **Reproducible** :
    - every step should be documented (with the precision if it can be done by IA or only manually) in README.md of each scene folder.
    - scripts should be versioned

- each folder is a scene. inside each scene is an `output` folder, a `scripts` folder, a `README.md`.
The README.md file contain instruction to redo everything from scratch.
in the output folder, each step is distinct, in it's folder.


- **Always re-read `.blend` files from disk at the start of each prompt.** The user edits scenes
  in Blender's GUI between prompts; never cache or reuse a previously loaded blend across prompts.
- Never overwrite rendered frames without explicit user OK (same rule as `trailer/` generated files).
- QA after every step, both you first, if good ask user.

- Quality is very important, always try to get the best result possible. in doubt ask user.
- Ask user for operation lasting more than 10min.