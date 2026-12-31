"""Step 1 - Ideas for the emblem of the mod with Flux 2 Klein (text only). They guide the vector logo of step 2.

  $PY scripts/step1_concepts.py [--only NAME ...] [--seeds 1 2]        ComfyUI must be running
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../Eradicator-workflow/scripts"))
from step2a_enhance import api, graph, wait  # noqa: E402

STYLE = ("Video game logo emblem, flat vector design, bold simple shapes, cel-shaded with three flat tones and thick dark ink outlines, "
         "perfectly symmetrical, centred on a plain near-black background, no text, no letters. Colours: spectral teal and mint green glow, "
         "deep plum shadows, a small touch of orange. ")
IDEAS = {
    "mask": "A faceted hexagonal crystal core of an artificial intelligence whose dark facets form the face of a ghost: two slanted glowing eyes, "
            "the bottom of the crystal breaks into ragged ghostly points.",
    "shards": "A glowing crystal core in the centre, broken in sharp fragments that float around it inside a circular arena ring with notches, "
              "a ghost skull hidden in the negative space between the fragments.",
    "duel": "A round arena ring seen from above with a glowing crystal core in the centre, two arrow-shaped warships face each other, "
            "the left one solid orange metal, the right one a translucent teal ghost.",
}
# second round: the user found the first one (above) too cartoon
SERIOUS = ("Serious emblem for a hard science fiction film, mature and restrained like a military space fleet insignia. Precise engineered geometry, "
           "machined dark gunmetal and pale bone-white metal with fine engraved lines, sharp bevels, thin and elegant, cold dim light, almost monochrome with "
           "one faint cold teal light. Perfectly symmetrical, centred, front view, on a plain black background. No text, no letters, no cartoon, no face, no thick outlines. ")
SERIOUS_IDEAS = {
    "reactor": "A narrow vertical octahedral core held by thin metal clamps in the centre of a fine circular ring engraved with graduation marks, like a precision instrument.",
    "echo": "A sharp vertical diamond core, with fainter and fainter translucent copies of its outline behind it to the left and to the right, like a ghost image, crossed by one thin horizontal ring.",
    "helm": "An abstract empty helmet of an armoured pilot reduced to a few angular metal plates, with only darkness inside and one small diamond light in the middle, inside a thin broken ring.",
    "eclipse": "A black sphere with a thin bright crescent of light, surrounded by two thin concentric broken metal rings with notches, a small diamond core shining in the middle.",
}
ALL = {**{k: STYLE + v for k, v in IDEAS.items()}, **{k: SERIOUS + v for k, v in SERIOUS_IDEAS.items()}}
p = argparse.ArgumentParser()
p.add_argument("--url", default="http://127.0.0.1:8188")
p.add_argument("--only", nargs="+", default=list(ALL), choices=list(ALL))
p.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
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
        g = graph("", 1024, 1024, s, a.steps, 1.0, ALL[name])
        for k in ("img", "enc", "ref"):                                  # no reference image
            del g[k]
        g["neg"]["inputs"]["conditioning"] = g["ks"]["inputs"]["positive"] = ["txt", 0]
        jobs.append((path, json.loads(api(a.url, "/prompt", dict(prompt=g)))["prompt_id"]))
for path, pid in jobs:
    wait(a.url, pid).save(path)
    print("saved", path, flush=True)
