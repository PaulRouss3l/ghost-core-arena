#!/usr/bin/env python3
"""Generate equirectangular skybox panoramas via ComfyUI API.

Uses Flux 2 Klein 4B to generate 360° environment images for Blender.

Usage:
    python scripts/step2_skybox.py --preset hangar
    python scripts/step2_skybox.py --preset arena
    python scripts/step2_skybox.py --preset all
    python scripts/step2_skybox.py --prompt "custom prompt" --name custom
"""

import argparse
import json
import os
import shutil
import time
import urllib.request
import urllib.error

COMFY_URL = "http://127.0.0.1:8188"

PRESETS = {
    "arena": (
        "360 equirectangular panorama, seamless, outer space battle arena, "
        "debris field, distant nebula with dark purple and deep blue hues, "
        "wrecked starship hulls floating, faint orange engine glows in the distance, "
        "asteroid fragments, starfield background, dark and ominous, no text"
    ),
    "hangar_hegemony": (
        "360 equirectangular panorama, seamless, interior of a massive dark military "
        "spacedock hangar, brutalist architecture, heavy riveted dark brown-grey metal walls "
        "color #655A56, burnt orange accent lights color #7D5140, yellow hazard stripes, "
        "gantry cranes, ammunition crates, dim warm orange overhead lighting, "
        "volumetric fog, oil stains on floor, pipes and ducts, oppressive low ceiling, "
        "dark muted desaturated palette, gritty industrial, no people, no text"
    ),
    "hangar_tritachyon": (
        "360 equirectangular panorama, seamless, interior of a sleek dark corporate "
        "spacedock hangar, angular dark steel-grey walls color #6F767A, "
        "blue LED accent strips color #3078A8, holographic displays on walls, "
        "smooth polished dark floor with blue guide lines, recessed ceiling lights, "
        "minimalist but not clean, still dark and industrial, cold blue atmosphere, "
        "dark muted desaturated palette, corporate dystopia, no people, no text"
    ),
    "hangar_sindrian": (
        "360 equirectangular panorama, seamless, interior of an authoritarian dark "
        "spacedock hangar, dark brownish-grey metal walls, muted magenta-purple accent "
        "trim color #B40078, propaganda emblems on walls, rigid symmetric layout, "
        "dim overhead lights, polished dark floor with purple guide stripes, "
        "military order meets dark atmosphere, crates stacked neatly, "
        "dark muted desaturated palette, no people, no text"
    ),
    "hangar_pirates": (
        "360 equirectangular panorama, seamless, interior of a decrepit salvaged "
        "spacedock hangar, rusted dirty beige-grey walls color #908A81, "
        "red warning lights color #C03030, exposed wiring, dripping pipes, "
        "skull graffiti spray-painted on walls, mismatched metal panels, "
        "cluttered with scrap and stolen cargo crates, flickering fluorescent tubes, "
        "grime and oil everywhere, dark chaotic atmosphere, no people, no text"
    ),
    "hangar_luddic_church": (
        "360 equirectangular panorama, seamless, interior of an austere utilitarian "
        "spacedock hangar, plain grey-beige walls color #8F8980, "
        "muted forest green accent lights and trim color #307818, "
        "religious relief carvings on walls, simple spartan layout, "
        "bare fluorescent lighting, wooden crates and canvas tarps, "
        "clean but worn and old, modest atmosphere, dark muted palette, "
        "no people, no text"
    ),
    "hangar_luddic_path": (
        "360 equirectangular panorama, seamless, interior of a cave-like improvised "
        "spacedock hangar carved into rock, dark brown-grey metal walls color #6A6159, "
        "sickly olive green lights color #304818, rough hewn rock ceiling, "
        "guerrilla markings painted in green on rusted walls, bare hanging light bulbs, "
        "ammo crates and makeshift workbenches, ropes and chains, "
        "dark damp oppressive atmosphere, no people, no text"
    ),
}

WORKFLOW = {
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
        "inputs": {
            "vae_name": "flux2-vae.safetensors"
        }
    },
    "4": {
        "class_type": "CLIPTextEncode",
        "inputs": {
            "text": "",  # filled per run
            "clip": ["2", 0]
        }
    },
    "5": {
        "class_type": "EmptyLatentImage",
        "inputs": {
            "width": 2048,
            "height": 1024,
            "batch_size": 1
        }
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
            "text": "text, watermark, logo, blurry, low quality, deformed, ugly",
            "clip": ["2", 0]
        }
    },
    "8": {
        "class_type": "VAEDecode",
        "inputs": {
            "samples": ["6", 0],
            "vae": ["3", 0]
        }
    },
    "9": {
        "class_type": "SaveImage",
        "inputs": {
            "images": ["8", 0],
            "filename_prefix": "skybox"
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


def get_latest_image(comfy_dir, prefix="skybox"):
    output_dir = os.path.join(comfy_dir, "output")
    candidates = sorted(
        [f for f in os.listdir(output_dir) if f.startswith(prefix)],
        reverse=True
    )
    if candidates:
        return os.path.join(output_dir, candidates[0])
    return None


def generate_skybox(name, prompt, seed, comfy_dir, output_dir):
    print(f"\n--- Generating skybox: {name} ---")
    print(f"Prompt: {prompt[:80]}...")
    print(f"Seed: {seed}")

    wf = json.loads(json.dumps(WORKFLOW))
    wf["4"]["inputs"]["text"] = prompt
    wf["6"]["inputs"]["seed"] = seed
    wf["9"]["inputs"]["filename_prefix"] = f"skybox_{name}"

    result = queue_prompt(wf)
    prompt_id = result["prompt_id"]
    print(f"Queued: {prompt_id}")

    history = wait_for_completion(prompt_id)
    print("Generation complete.")

    images = history.get("outputs", {}).get("9", {}).get("images", [])
    if images:
        src = os.path.join(comfy_dir, "output", images[0]["filename"])
        dst = os.path.join(output_dir, f"skybox_{name}.png")
        shutil.copy2(src, dst)
        print(f"Saved: {dst}")
        return dst
    else:
        img = get_latest_image(comfy_dir, f"skybox_{name}")
        if img:
            dst = os.path.join(output_dir, f"skybox_{name}.png")
            shutil.copy2(img, dst)
            print(f"Saved (fallback): {dst}")
            return dst
    print("WARNING: No output image found")
    return None


def main():
    parser = argparse.ArgumentParser(description="Generate equirectangular skybox panoramas")
    parser.add_argument("--preset", choices=list(PRESETS.keys()) + ["all", "hangars"],
                        help="Use a preset prompt (hangars = all faction hangars)")
    parser.add_argument("--prompt", help="Custom prompt (use with --name)")
    parser.add_argument("--name", default="custom", help="Output filename stem")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--width", type=int, default=2048)
    parser.add_argument("--height", type=int, default=1024)
    parser.add_argument("--steps", type=int, default=20)
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    workflow_dir = os.path.join(script_dir, "..")
    env_path = os.path.join(workflow_dir, ".env")

    comfy_dir = "/home/ubik/localhost/perso/ComfyUI"
    output_dir = os.path.join(workflow_dir, "output", "step2")

    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    if k.strip() == "COMFY_DIR":
                        comfy_dir = v.strip()
                    elif k.strip() == "OUTPUT_DIR":
                        output_dir = os.path.join(v.strip(), "step2")

    os.makedirs(output_dir, exist_ok=True)

    WORKFLOW["5"]["inputs"]["width"] = args.width
    WORKFLOW["5"]["inputs"]["height"] = args.height
    WORKFLOW["6"]["inputs"]["steps"] = args.steps

    if args.preset == "all":
        for name, prompt in PRESETS.items():
            generate_skybox(name, prompt, args.seed, comfy_dir, output_dir)
    elif args.preset == "hangars":
        for name, prompt in PRESETS.items():
            if name.startswith("hangar_"):
                generate_skybox(name, prompt, args.seed, comfy_dir, output_dir)
    elif args.preset:
        prompt = PRESETS[args.preset]
        generate_skybox(args.preset, prompt, args.seed, comfy_dir, output_dir)
    elif args.prompt:
        generate_skybox(args.name, args.prompt, args.seed, comfy_dir, output_dir)
    else:
        parser.error("Provide --preset or --prompt")


if __name__ == "__main__":
    main()
