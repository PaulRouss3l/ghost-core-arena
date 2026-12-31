"""Step 3c - Sound of a bridge shot (both bridges), from the game sounds. Run in the folder of the scene.

  $PY ../Bridge-workflow/scripts/step3c_sound_mix.py --game ~/Downloads/starsector --video IN.mp4 --output OUT.mp4

Settings: scripts/sound.json of the scene. Picture not re-encoded, existing video never overwritten. Same result on each run.
"""
import argparse
import json
import os
import re
import subprocess

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import butter, fftconvolve, sosfilt

p = argparse.ArgumentParser()
p.add_argument("--game", required=True, help="Starsector folder")
p.add_argument("--video", required=True)
p.add_argument("--output", required=True)
p.add_argument("--wav", default="output/step3/3c_sound/mix.wav")
a = p.parse_args()
assert not os.path.exists(a.output), f"exists, not overwritten: {a.output}"
SR, FPS = 48000, 24
cfg = json.load(open("scripts/sound.json"))
frames = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=nb_frames", "-of", "csv=p=0", a.video],
                            capture_output=True, text=True, check=True).stdout)
assert frames == cfg["frames"], f"video has {frames} frames, sound.json is made for {cfg['frames']}"
N = round(frames / FPS * SR)
FR = np.arange(N) / SR * FPS + 1                         # frame number of each sample
rng = np.random.default_rng(4)
db = lambda v: 10 ** (v / 20)


def filt(x, kind, hz):
    return sosfilt(butter(2, hz, kind, fs=SR, output="sos"), x)


def load(c, file=None, speed=1.0):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(os.path.expanduser(a.game), "sounds", file or c["file"]), "-ac", "1", "-ar", str(SR),
                        "-f", "f32le", "-"], capture_output=True, check=True)
    x = np.frombuffer(r.stdout, np.float32).astype(np.float64)
    x = np.interp(np.arange(0, len(x) - 1, c.get("speed", 1) * speed), np.arange(len(x)), x)
    for kind in ("lowpass", "highpass"):
        if kind in c:
            x = filt(x, kind, c[kind])
    return x


def pan(x, pos):
    t = (np.clip(pos, -1, 1) * .7 + 1) * np.pi / 4
    return np.stack([x * np.cos(t), x * np.sin(t)]) * np.sqrt(2)


def loop(x, n, cross=9600):
    seg, out, i = x.copy(), np.zeros(n + len(x)), 0
    seg[:cross] *= np.sqrt(np.linspace(0, 1, cross))
    seg[-cross:] *= np.sqrt(np.linspace(1, 0, cross))
    while i < n:
        out[i:i + len(seg)] += seg
        i += len(seg) - cross
    return out[:n]


bed, fx, far = np.zeros((2, N)), np.zeros((2, N)), np.zeros(N)


def hit(x, frame, pos, level, echo):
    i = round((frame - 1) / FPS * SR)
    x = x[:N - i].copy()
    x[:96] *= np.linspace(0, 1, 96)
    x[-480:] *= np.linspace(1, 0, 480)
    fx[:, i:i + len(x)] += pan(x, pos) * db(level)
    far[i:i + len(x)] += x * db(level + echo)


for c in cfg["loops"]:                                   # keys: (frame, db)
    x = loop(load(c), N + SR)[SR // 2:]                  # not from the fade-in of the first piece
    if "drive" in c:                                     # harmonics that small speakers can play
        x = np.tanh(x / np.sqrt((x ** 2).mean()) * .25 * c["drive"])
    x /= np.sqrt((x ** 2).mean())
    k = db(np.interp(FR, *zip(*c["keys"])))
    bed += np.stack([x[:N], x[SR // 50:SR // 50 + N]]) * k             # 20 ms apart: wide
for c in cfg["cues"]:
    x = load(c)
    x /= np.abs(x).max()
    for n, f in enumerate(c["at"]):
        hit(x, f, c.get("x", 0), c["db"] + n * c.get("step", 0), c.get("echo", 0))
for c in cfg["scatter"]:                                 # keys pressed by the crew, per_second: (frame, count)
    f, last = 1.0, None
    while True:
        f += rng.exponential(FPS / np.interp(f, *zip(*c["per_second"])))
        if f > frames - 2:
            break
        last = rng.choice([q for q in c["files"] if q != last or len(c["files"]) == 1])
        x = load(c, last, rng.uniform(.88, 1.14))
        hit(x / np.abs(x).max(), f, rng.uniform(-.9, .9), c["db"] + rng.uniform(-5, 0), c.get("echo", 0))

room, n = cfg["room"], round(cfg["room"]["seconds"] * SR)
wet = []
for ch in range(2):
    ir = rng.normal(0, 1, n) * db(-60 * np.arange(n) / n) * np.clip(np.arange(n) / (.015 * SR), 0, 1)
    ir = filt(filt(ir, "lowpass", room["lowpass"]), "highpass", 150)
    wet.append(fftconvolve(far, ir / np.sqrt((ir ** 2).sum()))[:N] * db(room["db"]))
env = uniform_filter1d(maximum_filter1d(np.abs(fx).max(0), 2400), 4800)
mix = bed / (1 + 1.5 * env) + fx + np.stack(wet)
mix = np.stack([filt(c, "highpass", 30) for c in mix])
edge = int(.03 * SR)
mix[:, :edge] *= np.linspace(0, 1, edge)
mix[:, -edge:] *= np.linspace(1, 0, edge)


def loudness(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-map", "0:a", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    r = r[r.rindex("Summary"):]
    return float(re.search(r"I:\s+(-?[\d.]+)", r)[1]), float(re.search(r"Peak:\s+(-?[\d.]+)", r)[1])


os.makedirs(os.path.dirname(a.wav), exist_ok=True)
top, gain, w = db(cfg["peak_db"]), db(-6) / np.abs(mix).max(), int(.004 * SR)
for _ in range(5):
    x = mix * gain
    over = 20 * np.log10(np.abs(x).max() / top)
    x = x * uniform_filter1d(-maximum_filter1d(-np.minimum(1, top / np.maximum(np.abs(x).max(0), 1e-9)), 2 * w + 1), w)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s24le", a.wav],
                   input=x.T.astype(np.float32).tobytes(), check=True)
    lufs, peak = loudness(a.wav)
    gain *= db(cfg["loudness"] - lufs)
subprocess.run(["ffmpeg", "-n", "-v", "error", "-i", a.video, "-i", a.wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
                "-movflags", "+faststart", a.output], check=True)
rms = lambda x: " ".join(f"{20 * np.log10(np.sqrt((x[:, i:i + SR // 2] ** 2).mean()) + 1e-9):.0f}" for i in range(0, N - SR // 4, SR // 2))
print(f"QA {a.output}: {N / SR:.2f} s, {lufs:.1f} LUFS, true peak {peak:.1f} dB, limiter max {max(over, 0):.1f} dB\n  every half second: all {rms(x)} | bed {rms(bed * gain)} | cues {rms(fx * gain)}")
