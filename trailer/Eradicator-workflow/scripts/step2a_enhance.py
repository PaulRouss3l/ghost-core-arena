#!/usr/bin/env python3
"""Step 2a (bis) - Redraw the 8x sprite in high definition with Flux 2 Klein.

The upscaled sprite is given as reference image, so layout and colours are kept while
panels, bolts and pipes are redrawn sharp. Prints how well each candidate still lines up
with the sprite (1 = identical structure). Needs a running ComfyUI.
Run with the ComfyUI venv python (cv2).
"""
import argparse
import io
import json
import os
import time
import urllib.parse
import urllib.request

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage

PROMPT = (
    "Restore this low resolution image into an ultra sharp high resolution photograph of the same object. "
    "Keep exactly the same composition, silhouette, position, size and colors of every part. "
    "Orthographic top-down view of a worn copper-brown sci-fi warship hull: crisp hard-surface armor plates, "
    "thin panel seams, small bolts and rivets, vents, steel pipes and cables, round gun turret sockets with "
    "machined steel mechanisms, scratched paint, bare metal edges, grime in the recesses. "
    "Even flat studio lighting, plain grey background.")


def api(url, path, data=None):
    req = urllib.request.Request(url + path, data=data and json.dumps(data).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as r:
        return r.read()


def upload(url, img, name):
    buf = io.BytesIO()
    img.save(buf, "PNG")
    b = "----eradicator"
    body = (f'--{b}\r\nContent-Disposition: form-data; name="overwrite"\r\n\r\ntrue\r\n--{b}\r\n'
            f'Content-Disposition: form-data; name="image"; filename="{name}"\r\nContent-Type: image/png\r\n\r\n'
            ).encode() + buf.getvalue() + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(url + "/upload/image", data=body,
                                 headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    urllib.request.urlopen(req).read()


def graph(name, w, h, seed, steps, denoise, prompt):
    g = {
        "unet": ("UNETLoader", dict(unet_name="flux-2-klein-4b-fp8.safetensors", weight_dtype="default")),
        "clip": ("CLIPLoader", dict(clip_name="qwen_3_4b_fp8_mixed.safetensors", type="flux2")),
        "vae": ("VAELoader", dict(vae_name="flux2-vae.safetensors")),
        "img": ("LoadImage", dict(image=name)),
        "enc": ("VAEEncode", dict(pixels=["img", 0], vae=["vae", 0])),
        "txt": ("CLIPTextEncode", dict(text=prompt, clip=["clip", 0])),
        "ref": ("ReferenceLatent", dict(conditioning=["txt", 0], latent=["enc", 0])),
        "neg": ("ConditioningZeroOut", dict(conditioning=["ref", 0])),
        "empty": ("EmptyFlux2LatentImage", dict(width=w, height=h, batch_size=1)),
        "ks": ("KSampler", dict(model=["unet", 0], positive=["ref", 0], negative=["neg", 0],
                                latent_image=["empty" if denoise >= 1 else "enc", 0], seed=seed, steps=steps,
                                cfg=1.0, sampler_name="euler", scheduler="simple", denoise=denoise)),
        "dec": ("VAEDecode", dict(samples=["ks", 0], vae=["vae", 0])),
        "out": ("PreviewImage", dict(images=["dec", 0])),
    }
    return {k: dict(class_type=c, inputs=i) for k, (c, i) in g.items()}


def alignment(a, b, mask):
    """Correlation of blurred edge maps inside the silhouette."""
    def edges(x):
        x = cv2.GaussianBlur(cv2.cvtColor(x, cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 5)
        return cv2.GaussianBlur(np.hypot(cv2.Sobel(x, 5, 1, 0), cv2.Sobel(x, 5, 0, 1)), (0, 0), 3)
    return float(np.corrcoef(edges(a)[mask], edges(b)[mask])[0, 1])


def wait(url, pid):
    while pid not in (hist := json.loads(api(url, f"/history/{pid}"))):
        time.sleep(1)
    if hist[pid]["status"]["status_str"] != "success":
        raise SystemExit(f"ComfyUI error: {hist[pid]['status']['messages'][-1]}")
    im = hist[pid]["outputs"]["out"]["images"][0]
    return Image.open(io.BytesIO(api(url, "/view?" + urllib.parse.urlencode(im)))).convert("RGB")


def finish(a, img, comp, al):
    """Second pass by tiles at 16x, colour correction, then bleed over the background."""
    H, W = al.shape[:2]
    big = img.resize((2 * W, 2 * H), Image.LANCZOS)
    tw, th = min(1408, 2 * W), min(1888, 2 * H)          # overlapping tiles: 2 x 2 for the Eradicator
    def cuts(full, tile):
        n = int(np.ceil((full - 128) / (tile - 128)))
        return [round(i * (full - tile) / max(n - 1, 1)) for i in range(n)]
    xs, ys = cuts(2 * W, tw), cuts(2 * H, th)
    boxes = [(x, y) for y in ys for x in xs]
    ids = []
    for i, (x, y) in enumerate(boxes):
        name = f"eradicator_tile{i}.png"
        upload(a.url, big.crop((x, y, x + tw, y + th)), name)
        g = graph(name, tw, th, a.seeds[0], a.steps, a.tile_denoise, a.prompt.replace("this low", "this cropped low"))
        ids.append(json.loads(api(a.url, "/prompt", dict(prompt=g)))["prompt_id"])
    acc, ws = np.zeros((2 * H, 2 * W, 3), np.float32), np.zeros((2 * H, 2 * W, 1), np.float32)
    ref = np.asarray(big).astype(np.float32)
    for (x, y), pid in zip(boxes, ids):
        t = np.asarray(wait(a.url, pid).resize((tw, th))).astype(np.float32)
        r = ref[y:y + th, x:x + tw]
        t += cv2.GaussianBlur(r, (0, 0), 40) - cv2.GaussianBlur(t, (0, 0), 40)   # no tone step between tiles
        # weight ramps to 0 only on the sides that overlap another tile
        def ramp(at, size, others):
            w = np.ones(size, np.float32)
            for o in others:
                if at - size < o < at:
                    n = o + size - at
                    w[:n] = np.minimum(w[:n], np.linspace(0.001, 1, n))
                elif at < o < at + size:
                    n = at + size - o
                    w[-n:] = np.minimum(w[-n:], np.linspace(1, 0.001, n))
            return w
        wx, wy = ramp(x, tw, xs), ramp(y, th, ys)
        k = (wy[:, None] * wx)[..., None]
        acc[y:y + th, x:x + tw] += t * k
        ws[y:y + th, x:x + tw] += k
    q = acc / ws
    # pull large-scale colours back towards the game sprite
    m = cv2.resize(al, (2 * W, 2 * H))
    src = cv2.resize(comp, (2 * W, 2 * H), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    def low(z):
        return cv2.GaussianBlur(z * m[..., None], (0, 0), 60) / np.maximum(cv2.GaussianBlur(m, (0, 0), 60), 1e-3)[..., None]
    q = q + a.keep_color * (low(src) - low(q))
    # background seen through the outline is replaced by the nearest hull colour
    inside = cv2.distanceTransform((m > 0.5).astype(np.uint8), cv2.DIST_L2, 5) / 16
    grey = np.abs(acc / ws - 128).max(2) < 22
    fg = (inside > 0.4) & ~(grey & (inside < 3))
    fg = cv2.erode(fg.astype(np.uint8), np.ones((7, 7))) > 0
    idx = ndimage.distance_transform_edt(~fg, return_distances=False, return_indices=True)
    q = q[idx[0], idx[1]].clip(0, 255).astype(np.uint8)
    d = f"{a.root}/2a_upscale"
    Image.fromarray(q).save(f"{d}/color_16x.png")
    Image.fromarray(q).resize((W, H), Image.LANCZOS).save(f"{d}/color_8x.png")
    print("saved", d, "alignment", round(alignment(comp, np.asarray(Image.open(f"{d}/color_8x.png")), al > .5), 3))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://127.0.0.1:8188")
    p.add_argument("--indir", default="output/step2/2a_upscale")
    p.add_argument("--root", default="output/step2_hd")
    p.add_argument("--outdir", help="candidates folder, default ROOT/2a_enhance")
    p.add_argument("--finish", help="candidate image to refine to 16x; skips the candidate pass")
    p.add_argument("--tile-denoise", type=float, default=0.55)
    p.add_argument("--keep-color", type=float, default=0.5)
    p.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    p.add_argument("--denoise", type=float, nargs="+", default=[1.0])
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--steps", type=int, default=6)
    p.add_argument("--prompt", default=PROMPT)
    a = p.parse_args()
    a.outdir = a.outdir or f"{a.root}/2a_enhance"
    os.makedirs(a.outdir, exist_ok=True)
    os.makedirs(f"{a.root}/2a_upscale", exist_ok=True)
    rgb = np.asarray(Image.open(f"{a.indir}/color_8x.png")).astype(np.float32)
    al = np.asarray(Image.open(f"{a.indir}/alpha_8x.png")).astype(np.float32)[..., None] / 255
    H, W = al.shape[:2]
    comp = (rgb * al + 128 * (1 - al)).astype(np.uint8)
    if a.finish:
        return finish(a, Image.open(a.finish).convert("RGB"), comp, al[..., 0])
    w, h = a.width, round(a.width * H / W / 16) * 16
    src = Image.fromarray(comp).resize((w, h), Image.LANCZOS)
    upload(a.url, src, "eradicator_enhance_in.png")
    jobs = []
    for d in a.denoise:
        for s in a.seeds:
            r = api(a.url, "/prompt", dict(prompt=graph("eradicator_enhance_in.png", w, h, s, a.steps, d, a.prompt)))
            jobs.append((d, s, json.loads(r)["prompt_id"]))
    t0 = time.time()
    for d, s, pid in jobs:
        q = wait(a.url, pid)
        path = f"{a.outdir}/w{a.width}_d{d:g}_s{s}.png"
        q.save(path)
        q8 = np.asarray(q.resize((W, H), Image.LANCZOS))
        print(f"{path}  alignment={alignment(comp, q8, al[..., 0] > .5):.3f}  t={time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
