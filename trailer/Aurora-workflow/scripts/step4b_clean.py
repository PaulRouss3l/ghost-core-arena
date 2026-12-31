#!/usr/bin/env python3
"""Step 4b (bis) - Remove the chipped paint of the chosen weapon redraws, shape unchanged.

Reads {name}_{base}.png ("base" of weapons.json), writes {name}_clean_d{denoise}_s{seed}.png next to it, then set
"pick" to the chosen one. Prints the alignment with the input (1 = identical structure).
Needs a running ComfyUI. Run with the ComfyUI venv python.
"""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../Eradicator-workflow/scripts"))
from step2a_enhance import alignment, api, graph, upload, wait  # noqa: E402

PROMPT = ("Make this object brand new, straight out of a high-tech factory: immaculate smooth glossy ceramic and satin metal surfaces, "
          "crisp thin panel lines, precise edges. Remove every paint chip, scratch, rust spot, stain and speck of dirt. "
          "Keep exactly the same object, shape, silhouette, position, size, parts and colors. {look}. "
          "Orthographic top-down view, even flat studio lighting, plain flat grey background.")
p = argparse.ArgumentParser()
p.add_argument("--url", default="http://127.0.0.1:8188")
p.add_argument("--spec", default="scripts/weapons.json")
p.add_argument("--dir", default="output/step4/4b_redraw")
p.add_argument("--only", nargs="+")
p.add_argument("--seeds", type=int, nargs="+", default=[1, 2])
p.add_argument("--denoise", type=float, nargs="+", default=[1.0, 0.8])
a = p.parse_args()
jobs = []
for name, spec in json.load(open(a.spec))["weapons"].items():
    if a.only and name not in a.only:
        continue
    src = Image.open(f"{a.dir}/{name}_{spec['base']}.png").convert("RGB")
    upload(a.url, src, f"weapon_{name}_base.png")
    for d in a.denoise:
        for s in a.seeds:
            g = graph(f"weapon_{name}_base.png", *src.size, s, 6, d, PROMPT.format(look=spec["look"]))
            jobs.append((name, d, s, np.asarray(src), json.loads(api(a.url, "/prompt", dict(prompt=g)))["prompt_id"]))
for name, d, s, src, pid in jobs:
    im = wait(a.url, pid)
    im.save(f"{a.dir}/{name}_clean_d{d:g}_s{s}.png")
    print(f"QA {name} d{d:g} s{s} alignment={alignment(src, np.asarray(im), np.ones(src.shape[:2], bool)):.3f}", flush=True)
