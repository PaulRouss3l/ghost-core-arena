#!/usr/bin/env python3
"""Generate tileable surface textures (color + normal map) per faction via ComfyUI.

Generates VARIANTS_COUNT variants per surface, each with a different seed.
Prompts push detail toward center with clean edges for seamless tiling.
The Blender material script randomly assigns variants to panels to break repetition.

Usage:
    python scripts/step2b_textures.py --faction hegemony
    python scripts/step2b_textures.py --faction all
    python scripts/step2b_textures.py --faction all --surface wall
    python scripts/step2b_textures.py --faction hegemony --variants 5
"""

import argparse
import json
import os
import shutil
import time
import urllib.request
import urllib.error

COMFY_URL = "http://127.0.0.1:8188"

# Generate one large atlas per surface, then split into tiles.
# The atlas has natural variation: mostly clean with a few defects.
ATLAS_SIZE = 2048  # single image, split into 4 tiles of 1024x1024

TILE_SUFFIX = (
    ", large surface seen from above, mostly clean and well-maintained, "
    "one small area has minor scratches or scuffs, one small area has light rust spots, "
    "rest is pristine factory condition, "
    "uniform flat surface filling entire frame, "
    "orthographic top-down flat lighting, no perspective, no depth, texture sheet"
)

FACTIONS = {
    "hegemony": {
        "wall": (
            "seamless tileable metal wall panel texture, dark brown-grey color #655A56, "
            "heavy industrial flat steel surface, bolt rivets in rows, welded seams, "
            "military brutalist, muted desaturated"
        ),
        "floor": (
            "seamless tileable metal floor texture, dark brown-grey color #655A56, "
            "diamond plate steel surface, yellow hazard stripe, "
            "industrial spacedock floor"
        ),
        "ceiling": (
            "seamless tileable dark metal ceiling panel texture, "
            "brown-grey color #655A56, ventilation grille pattern, "
            "industrial"
        ),
    },
    "tritachyon": {
        "wall": (
            "seamless tileable wall panel texture, dark steel-grey color #6F767A, "
            "sleek angular geometric panel lines, smooth dark surface, "
            "thin blue accent line color #3078A8, minimalist high-tech, clean but dark"
        ),
        "floor": (
            "seamless tileable floor texture, dark polished steel-grey color #6F767A, "
            "smooth surface with subtle panel seams, "
            "thin blue guide line color #3078A8, corporate minimalist"
        ),
        "ceiling": (
            "seamless tileable ceiling panel texture, dark steel-grey color #6F767A, "
            "recessed geometric panel lines, "
            "blue accent trim color #3078A8, sleek and minimal"
        ),
    },
    "sindrian": {
        "wall": (
            "seamless tileable wall panel texture, dark brownish-grey metal, "
            "symmetric panel layout, muted magenta-purple accent trim color #B40078, "
            "rigid orderly military surface, dark muted"
        ),
        "floor": (
            "seamless tileable floor texture, dark brownish-grey polished metal, "
            "muted purple guide stripe color #B40078, rigid symmetric panel seams, "
            "military precision, clean but worn"
        ),
        "ceiling": (
            "seamless tileable ceiling panel texture, dark brownish-grey metal, "
            "pipe conduit marks, muted magenta accent line color #B40078, "
            "authoritarian orderly"
        ),
    },
    "pirates": {
        "wall": (
            "seamless tileable rusted metal wall texture, dirty beige-grey color #908A81, "
            "heavy rust and corrosion patches, welded scrap, dripping stains, "
            "dark red paint splash color #C03030, decrepit salvaged"
        ),
        "floor": (
            "seamless tileable rusted metal floor grating texture, "
            "dirty beige-grey color #908A81, broken corroded plates, "
            "oil and grime puddles, scattered debris marks"
        ),
        "ceiling": (
            "seamless tileable rusted corroded ceiling texture, "
            "dirty beige-grey metal, exposed pipe marks, torn insulation patches, "
            "drip stains, grime"
        ),
    },
    "luddic_church": {
        "wall": (
            "seamless tileable plain wall panel texture, grey-beige color #8F8980, "
            "austere utilitarian flat metal surface, "
            "muted forest green painted trim line color #307818, "
            "sparse and functional, slightly worn but maintained"
        ),
        "floor": (
            "seamless tileable concrete floor texture, grey-beige color #8F8980, "
            "simple utilitarian surface, worn but clean, "
            "muted green painted marking color #307818, spartan"
        ),
        "ceiling": (
            "seamless tileable plain ceiling panel texture, grey-beige color #8F8980, "
            "simple flat structure, bare surface, "
            "austere and functional, spartan"
        ),
    },
    "luddic_path": {
        "wall": (
            "seamless tileable rusted metal panel texture on rough rock, "
            "dark brown-grey color #6A6159, improvised construction, "
            "olive green paint splash color #304818, "
            "rivets and welds, guerrilla makeshift, damp and dirty"
        ),
        "floor": (
            "seamless tileable dark metal floor plate texture over rough stone, "
            "dark brown-grey color #6A6159, uneven seams, "
            "mud and moisture stains, improvised industrial, worn and damp"
        ),
        "ceiling": (
            "seamless tileable rough hewn rock ceiling texture, "
            "dark brown stone color #6A6159, metal support beam marks, "
            "damp and mossy patches, cave-like, improvised"
        ),
    },
}

# Workflow for generating a tileable texture
WORKFLOW_COLOR = {
    "1": {
        "class_type": "UNETLoader",
        "inputs": {
            "unet_name": "flux-2-klein-4b-fp8.safetensors",
            "weight_dtype": "default"
        }
    },
    "2": {
        "class_type": "CLIPLoader",
        "inputs": {
            "clip_name": "qwen_3_4b_fp8_mixed.safetensors",
            "type": "flux2"
        }
    },
    "3": {
        "class_type": "VAELoader",
        "inputs": {"vae_name": "flux2-vae.safetensors"}
    },
    "4": {
        "class_type": "CLIPTextEncode",
        "inputs": {"text": "", "clip": ["2", 0]}
    },
    "5": {
        "class_type": "EmptyLatentImage",
        "inputs": {"width": 1024, "height": 1024, "batch_size": 1}
    },
    "6": {
        "class_type": "KSampler",
        "inputs": {
            "model": ["1", 0],
            "positive": ["4", 0],
            "negative": ["7", 0],
            "latent_image": ["5", 0],
            "seed": 42,
            "steps": 20,
            "cfg": 3.5,
            "sampler_name": "euler",
            "scheduler": "normal",
            "denoise": 1.0
        }
    },
    "7": {
        "class_type": "CLIPTextEncode",
        "inputs": {
            "text": "text, watermark, logo, blurry, perspective, vanishing point, 3d render, room, corridor",
            "clip": ["2", 0]
        }
    },
    "8": {
        "class_type": "VAEDecode",
        "inputs": {"samples": ["6", 0], "vae": ["3", 0]}
    },
    "9": {
        "class_type": "SaveImage",
        "inputs": {"images": ["8", 0], "filename_prefix": "texture"}
    }
}

# Workflow for generating normal map from a color texture
WORKFLOW_NORMAL = {
    "10": {
        "class_type": "LoadImage",
        "inputs": {"image": ""}
    },
    "11": {
        "class_type": "BAE-NormalMapPreprocessor",
        "inputs": {
            "image": ["10", 0],
            "resolution": 1024
        }
    },
    "12": {
        "class_type": "SaveImage",
        "inputs": {
            "images": ["11", 0],
            "filename_prefix": "normal"
        }
    }
}


def queue_prompt(workflow):
    data = json.dumps({"prompt": workflow}).encode("utf-8")
    req = urllib.request.Request(
        f"{COMFY_URL}/prompt",
        data=data,
        headers={"Content-Type": "application/json"}
    )
    resp = urllib.request.urlopen(req)
    return json.loads(resp.read())


def wait_for_completion(prompt_id, timeout=600):
    start = time.time()
    while time.time() - start < timeout:
        try:
            resp = urllib.request.urlopen(f"{COMFY_URL}/history/{prompt_id}")
            history = json.loads(resp.read())
            if prompt_id in history:
                return history[prompt_id]
        except urllib.error.URLError:
            pass
        time.sleep(2)
    raise TimeoutError(f"Generation timed out after {timeout}s")


def get_output_images(history, node_id):
    return history.get("outputs", {}).get(node_id, {}).get("images", [])


def generate_atlas(faction, surface, prompt, seed, comfy_dir, output_dir):
    """Generate one large texture atlas, then split into 4 tiles."""
    from PIL import Image

    full_prompt = prompt + TILE_SUFFIX
    print(f"\n--- {faction}/{surface} atlas {ATLAS_SIZE}x{ATLAS_SIZE} (seed {seed}) ---")

    wf = json.loads(json.dumps(WORKFLOW_COLOR))
    wf["4"]["inputs"]["text"] = full_prompt
    wf["5"]["inputs"]["width"] = ATLAS_SIZE
    wf["5"]["inputs"]["height"] = ATLAS_SIZE
    wf["6"]["inputs"]["seed"] = seed
    prefix = f"atlas_{faction}_{surface}"
    wf["9"]["inputs"]["filename_prefix"] = prefix

    result = queue_prompt(wf)
    prompt_id = result["prompt_id"]
    print(f"Queued: {prompt_id}")

    history = wait_for_completion(prompt_id)
    images = get_output_images(history, "9")
    if not images:
        print("WARNING: No atlas output")
        return []

    # Save full atlas
    atlas_src = os.path.join(comfy_dir, "output", images[0]["filename"])
    atlas_dst = os.path.join(output_dir, f"{faction}_{surface}_atlas.png")
    shutil.copy2(atlas_src, atlas_dst)
    print(f"Atlas: {atlas_dst}")

    # Split into 4 tiles (2x2 grid)
    atlas = Image.open(atlas_dst)
    w, h = atlas.size
    tw, th = w // 2, h // 2
    tile_files = []

    for i, (x, y) in enumerate([(0, 0), (tw, 0), (0, th), (tw, th)]):
        tile = atlas.crop((x, y, x + tw, y + th))
        suffix = f"_v{i}" if i > 0 else ""
        tile_path = os.path.join(output_dir, f"{faction}_{surface}{suffix}_color.png")
        tile.save(tile_path)
        tile_files.append(tile_path)
        print(f"  Tile {i}: {tile_path}")

    return tile_files


def generate_normal_map(tile_path, faction, surface, comfy_dir, output_dir, variant=0):
    """Generate normal map for a single tile."""
    suffix = f"_v{variant}" if variant > 0 else ""
    print(f"--- {faction}/{surface}{suffix} normal map ---")

    # Copy tile to ComfyUI input
    tile_name = os.path.basename(tile_path)
    dst_input = os.path.join(comfy_dir, "input", tile_name)
    shutil.copy2(tile_path, dst_input)

    wf = json.loads(json.dumps(WORKFLOW_NORMAL))
    wf["10"]["inputs"]["image"] = tile_name
    prefix = f"nrm_{faction}_{surface}{suffix}"
    wf["12"]["inputs"]["filename_prefix"] = prefix

    result = queue_prompt(wf)
    prompt_id = result["prompt_id"]

    history = wait_for_completion(prompt_id)
    images = get_output_images(history, "12")
    if images:
        src = os.path.join(comfy_dir, "output", images[0]["filename"])
        dst = os.path.join(output_dir, f"{faction}_{surface}{suffix}_normal.png")
        shutil.copy2(src, dst)
        print(f"Saved: {dst}")
        return dst
    print("WARNING: No normal map output")
    return None


def main():
    parser = argparse.ArgumentParser(description="Generate tileable textures per faction")
    parser.add_argument("--faction", required=True,
                        choices=list(FACTIONS.keys()) + ["all"])
    parser.add_argument("--surface", choices=["wall", "floor", "ceiling", "all"],
                        default="all")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--skip-normal", action="store_true",
                        help="Skip normal map generation")
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    workflow_dir = os.path.join(script_dir, "..")

    comfy_dir = "/home/ubik/localhost/perso/ComfyUI"
    output_base = os.path.join(workflow_dir, "output", "step2", "textures")

    env_path = os.path.join(workflow_dir, ".env")
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    if k.strip() == "COMFY_DIR":
                        comfy_dir = v.strip()

    factions = FACTIONS if args.faction == "all" else {args.faction: FACTIONS[args.faction]}
    surfaces = ["wall", "floor", "ceiling"] if args.surface == "all" else [args.surface]

    for faction, prompts in factions.items():
        output_dir = os.path.join(output_base, faction)
        os.makedirs(output_dir, exist_ok=True)

        for surface in surfaces:
            prompt = prompts[surface]
            tile_files = generate_atlas(
                faction, surface, prompt, args.seed, comfy_dir, output_dir
            )
            if tile_files and not args.skip_normal:
                for i, tile_path in enumerate(tile_files):
                    generate_normal_map(
                        tile_path, faction, surface, comfy_dir, output_dir, variant=i
                    )


if __name__ == "__main__":
    main()
