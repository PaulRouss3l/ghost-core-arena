"""Step 1 - Concept images of the Aurora bridge with Flux 2 Klein (text only). They guide the 3D model.

  $PY scripts/step1_concepts.py [--only NAME ...] [--seeds 1 2]        ComfyUI must be running
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../Eradicator-workflow/scripts"))
from step2a_enhance import api, graph, wait  # noqa: E402

STYLE = (
    "Science fiction concept art, wide shot of the command bridge of an advanced high-tech cruiser. Smooth curved white and pale blue ceramic "
    "wall shells with thin precise panel lines, polished dark graphite floor, slim satin titanium parts, cyan light lines set in the walls, "
    "translucent floating holographic screens, no cables, no rivets, no dirt. Elegant, spacious, calm, cold blue light. No people. "
    "Clear readable shapes, clean perspective. ")
LAYOUTS = {
    "ring": "Symmetrical view from the back: a round room, a slim white captain's chair on a raised round platform in the centre, seen from behind, "
            "four curved consoles in an arc in front of it, and a huge seamless panoramic window curving around the bow showing deep space.",
    "holo": "Three-quarter view: a large blue hologram of a warship floats above a round table in the centre of an oval room, curved white consoles "
            "around it, a glowing ring on the ceiling, tall curved windows showing stars.",
    "spine": "Long narrow bridge like the inside of a shell: white ribs that flow from floor to ceiling, a captain's chair at the back, two consoles on "
             "each side, everything points to a tall teardrop-shaped window showing a blue nebula.",
}
p = argparse.ArgumentParser()
p.add_argument("--url", default="http://127.0.0.1:8188")
p.add_argument("--only", nargs="+", default=list(LAYOUTS), choices=list(LAYOUTS))
p.add_argument("--seeds", type=int, nargs="+", default=[1, 2])
p.add_argument("--steps", type=int, default=6)
p.add_argument("--outdir", default="output/step1")
a = p.parse_args()
os.makedirs(a.outdir, exist_ok=True)
jobs = []
for name in a.only:
    for s in a.seeds:
        path = f"{a.outdir}/{name}_s{s}.png"
        if os.path.exists(path):
            continue
        g = graph("", 1280, 720, s, a.steps, 1.0, STYLE + LAYOUTS[name])
        for k in ("img", "enc", "ref"):                                  # no reference image
            del g[k]
        g["neg"]["inputs"]["conditioning"] = g["ks"]["inputs"]["positive"] = ["txt", 0]
        jobs.append((path, json.loads(api(a.url, "/prompt", dict(prompt=g)))["prompt_id"]))
for path, pid in jobs:
    wait(a.url, pid).save(path)
    print("saved", path, flush=True)
