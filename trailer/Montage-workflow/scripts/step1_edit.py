"""Step 1 - Cut the final shots together, picture and sound. Settings: scripts/edit.json.

  $PY scripts/step1_edit.py --outdir output/step1 [--height 540]

Writes trailer_1080p.mp4 (no sound) and trailer_1080p_sound.mp4. Never overwrites. The shots are only read.
"""
import argparse
import json
import os
import re
import subprocess

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d

p = argparse.ArgumentParser()
p.add_argument("--outdir", required=True)
p.add_argument("--height", type=int, default=1080)
p.add_argument("--sounds", help="folder with the videos with sound to use in place of those of edit.json, same file names")
a = p.parse_args()
cfg, SR, FPS = json.load(open("scripts/edit.json")), 48000, 24
S, H = SR // FPS, cfg["handle"]
silent, full, wav = (f"{a.outdir}/{n}" for n in (f"trailer_{a.height}p.mp4", f"trailer_{a.height}p_sound.mp4", "mix.wav"))
for f in (silent, full):
    assert not os.path.exists(f), f"exists, not overwritten: {f}"
os.makedirs(a.outdir, exist_ok=True)
db = lambda v: 10 ** (v / 20)
run = lambda *c, **k: subprocess.run(["ffmpeg", "-v", "error", *c], check=True, capture_output=True, **k).stdout

# picture
shots, inputs, graph, at = cfg["shots"], [], "", 0
if a.sounds:
    for s in shots:
        s["sound"] = os.path.join(a.sounds, os.path.basename(s["sound"]))
for i, s in enumerate(shots):
    n = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=nb_frames", "-of", "csv=p=0", s["video"]],
                           capture_output=True, text=True, check=True).stdout)
    assert 1 <= s["first"] <= s["last"] <= n, (s["name"], n)
    s["frames"], s["at"], at = n, at, at + s["last"] - s["first"] + 1
    inputs += ["-i", s["video"]]
    graph += f"[{i}:v]trim=start_frame={s['first'] - 1}:end_frame={s['last']},setpts=PTS-STARTPTS,setsar=1[v{i}];"
    print(f"QA {s['name']}: frames {s['at'] + 1} to {at}, starts at {s['at'] / FPS:.2f} s")
graph += "".join(f"[v{i}]" for i in range(len(shots))) + f"concat=n={len(shots)},fade=in:0:{cfg['fade_in']},fade=out:{at - cfg['fade_out']}:{cfg['fade_out']},scale=-2:{a.height}:flags=lanczos,format=yuv420p"
run("-n", *inputs, "-filter_complex", graph, "-r", str(FPS), "-c:v", "libx264", "-preset", "slow", "-tune", "animation", "-crf", "16", "-colorspace", "bt709",
    "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", silent)

# sound: each shot at its place, with its handles, equal power fades over the cuts
mix = np.zeros((at * S, 2))
for i, s in enumerate(shots):
    x = np.frombuffer(run("-i", s["sound"], "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"), np.float32).reshape(-1, 2).astype(np.float64)
    x = np.pad(x, ((0, max(0, s["frames"] * S - len(x))), (0, 0)))
    before, after = min(H, s["first"] - 1) if i else 0, min(H, s["frames"] - s["last"]) if i < len(shots) - 1 else 0
    x = x[(s["first"] - 1 - before) * S:(s["last"] + after) * S] * db(s["db"])
    for n, edge in ((before, 1), (after, -1)):
        k = max(n * S, S // 4)                           # at least a quarter of a frame: no click
        x[::edge][:k] *= np.sin(np.linspace(0, np.pi / 2, k))[:, None]
    o = (s["at"] - before) * S
    mix[o:o + len(x)] += x
mix[:cfg["fade_in"] * S] *= np.linspace(0, 1, cfg["fade_in"] * S)[:, None]
mix[-cfg["fade_out"] * S:] *= np.linspace(1, 0, cfg["fade_out"] * S)[:, None]


def loudness(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-map", "0:a", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    r = r[r.rindex("Summary"):]
    return float(re.search(r"I:\s+(-?[\d.]+)", r)[1]), float(re.search(r"Peak:\s+(-?[\d.]+)", r)[1])


top, gain, w = db(cfg["peak_db"]), 1.0, int(.004 * SR)
for _ in range(4):
    x = mix * gain
    over = 20 * np.log10(np.abs(x).max() / top)
    x = x * uniform_filter1d(-maximum_filter1d(-np.minimum(1, top / np.maximum(np.abs(x).max(1), 1e-9)), 2 * w + 1), w)[:, None]
    run("-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s24le", wav, input=x.astype(np.float32).tobytes())
    lufs, peak = loudness(wav)
    gain *= db(cfg["loudness"] - lufs)
run("-n", "-i", silent, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", full)
print(f"QA {full}: {at} frames, {at / FPS:.2f} s, {lufs:.1f} LUFS, true peak {peak:.1f} dB, limiter max {max(over, 0):.1f} dB")
