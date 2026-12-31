"""Step 1 - Concept images of the Eradicator bridge with Flux 2 Klein (text only). They guide the 3D model.

  $PY scripts/step1_concepts.py [--only NAME ...] [--seeds 1 2]        ComfyUI must be running
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../Eradicator-workflow/scripts"))
from step2a_enhance import api, graph, wait  # noqa: E402

STYLE = (
    "Science fiction concept art, wide shot of the command bridge of an old low-tech military cruiser of the Hegemony. "
    "Heavy riveted armour plates, worn copper-brown and rust-red painted metal, dark steel, thick cables and pipes on the "
    "ceiling, chunky analog consoles with small amber and orange screens, warm orange light strips, dark plum shadows. "
    "Cramped, solid, battle-worn, submarine-like. No people. Clear readable shapes, clean perspective. ")
LAYOUTS = {
    "pit": "Symmetrical view from the back: a raised captain's chair in the centre, seen from behind, a sunken crew pit with two rows of "
           "consoles in front of it, and a wide armoured window divided by thick frames showing deep space and a violet-blue nebula.",
    "warroom": "Three-quarter view: a big round holographic tactical table glowing amber in the centre with small ship silhouettes, "
               "consoles along the walls, large flat screens, and a narrow armoured window slit showing stars at the back.",
    "cockpit": "Low, narrow gun-ship bridge seen from the entrance door: two pilot seats at the front, one command seat behind them, "
               "consoles on both sides, sloped ceiling full of switches, big angled armoured windows showing a violet-blue nebula.",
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
