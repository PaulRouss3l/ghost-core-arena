"""Step 7b - Footsteps in sync with the walk + machines, a ship taking off, hangar ambience. From the game sounds.

  $PY scripts/step7b_sound_mix.py --game ~/Downloads/starsector --faction hegemony --camera front \
    --video IN.mp4 --output OUT.mp4

Needs step 7a. Settings: scripts/sound.json. Picture not re-encoded, existing video never overwritten. Same result on each run.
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
p.add_argument("--faction", default="hegemony")
p.add_argument("--camera", default="front", choices=["front", "back"])
p.add_argument("--video", required=True)
p.add_argument("--output", required=True)
p.add_argument("--wav")
a = p.parse_args()
assert not os.path.exists(a.output), f"exists, not overwritten: {a.output}"
SR = 48000
cfg, cues = json.load(open("scripts/sound.json")), json.load(open(f"output/step7/{a.faction}/steps.json"))
fps, N = cues["fps"], round(cues["frames"] / cues["fps"] * SR)
rng = np.random.default_rng(7)
db = lambda v: 10 ** (v / 20)


def filt(x, kind, hz):
    return sosfilt(butter(2, hz, kind, fs=SR, output="sos"), x)


def load(file, speed=1.0):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(os.path.expanduser(a.game), "sounds", file), "-ac", "1", "-ar", str(SR),
                        "-f", "f32le", "-"], capture_output=True, check=True)
    x = np.frombuffer(r.stdout, np.float32).astype(np.float64)
    return np.interp(np.arange(0, len(x) - 1, speed), np.arange(len(x)), x)


def pan(x, pos):
    """-1 left .. 1 right, one value or one per sample"""
    t = (np.clip(pos, -1, 1) * .7 + 1) * np.pi / 4
    return np.stack([x * np.cos(t), x * np.sin(t)]) * np.sqrt(2)


# footsteps
dry, last = np.zeros((2, N + SR)), {}
for s in cues["steps"]:
    see = s[a.camera]
    pos = see["x"] + (.12 if (s["foot"] == "right") == (a.camera == "back") else -.12)      # seen from the front, the right foot is on the left
    for name, c in cfg["steps"].items():
        if name == "_doc":
            continue
        pick = rng.choice([f for f in c["files"] if f != last.get(name) or len(c["files"]) == 1])
        last[name] = pick
        x = load(pick, c["speed"] * rng.uniform(.95, 1.05))
        for kind in ("lowpass", "highpass"):
            if kind in c:
                x = filt(x, kind, c[kind])
        x = x / np.abs(x).max() * db(c["db"] + rng.uniform(-1.5, 1.5)) * 5 / see["dist"]
        x[-960:] *= np.linspace(1, 0, 960)
        i = max(0, round(((s["frame"] - 1 + cfg["delay_frames"]) / fps + c.get("delay", 0)) * SR))
        x = x[:N + SR - i]
        dry[:, i:i + len(x)] += pan(x, pos)

# machines and the ship that takes off: "far" goes to the echo only
back, far, T = np.zeros((2, N + SR)), np.zeros(N + SR), np.arange(N + SR) / SR
unit = lambda x: x / np.sqrt((x ** 2).mean())


def loop(x, n, cross=9600):
    """x repeated with cross-fades"""
    seg, out, i = x.copy(), np.zeros(n + len(x)), 0
    seg[:cross] *= np.sqrt(np.linspace(0, 1, cross))
    seg[-cross:] *= np.sqrt(np.linspace(1, 0, cross))
    while i < n:
        out[i:i + len(seg)] += seg
        i += len(seg) - cross
    return out[:n]


for c in cfg["machines"]["loops"]:
    x = unit(loop(load(c["file"], c["speed"]), N + SR)) * db(c["db"]) * (.35 + .65 * np.sin(np.pi * T / c["period"]) ** 2)
    back += pan(x, c["x"])
    far += x
for c in cfg["machines"]["hits"]:
    x = load(c["file"])
    x = x[:N + SR - int(c["at"] * SR)] / np.abs(x).max()
    i = int(c["at"] * SR)
    back[:, i:i + len(x)] += pan(filt(x, "lowpass", 3500), c["x"]) * db(c["db"])
    far[i:i + len(x)] += x * db(c["echo"])

c = cfg["takeoff"]
up = np.clip((T - c["start"]) / (c["peak"] - c["start"]), 0, 1)
away = np.clip((T - c["peak"]) / (c["end"] - c["peak"]), 0, 1)
env = up ** 1.6 * (1 - away) ** 1.3
low, high, gone = c["pitch"]
pitch = low + (high - low) * up ** 1.3 + (gone - high) * away ** .7
x = 0
for k in ("engine", "roar"):
    src = unit(load(c[k]["file"]))
    src = loop(src, int(len(T) * max(c["pitch"])) + SR)
    x = x + np.interp(np.cumsum(pitch), np.arange(len(src)), src) * db(c[k]["db"])
dark, clear = (filt(x, "lowpass", hz) for hz in c["muffle"])
x = (dark * (1 - env) + clear * env) * env
i = int(c["start"] * SR)
spark = load(c["ignition"]["file"])
x[i:i + len(spark)] += filt(spark / np.abs(spark).max(), "lowpass", 900) * db(c["ignition"]["db"])
back += pan(x, c["x"][0] + (c["x"][1] - c["x"][0]) * (up * .5 + away * .5))
far += x * db(c["echo"])

# hangar echo: a few early reflections, then a dark tail, different on each side
room, n = cfg["room"], round(cfg["room"]["seconds"] * SR)
wet = []
for ch in range(2):
    ir = rng.normal(0, 1, n) * db(-60 * np.arange(n) / n) * np.clip(np.arange(n) / (.03 * SR), 0, 1)
    ir = filt(filt(ir, "lowpass", 2600), "highpass", 120)
    ir /= np.sqrt((ir ** 2).sum())
    for ms in (17, 29, 41, 58):
        ir[int((ms + ch * 3) * SR / 1000)] += rng.uniform(.25, .45)
    wet.append(fftconvolve(dry.mean(0) * db(room["db"] + 6) + far, ir)[:N])
mix = dry[:, :N] + back[:, :N] + np.stack(wet)

# ambience, from the first frame to the last: the shot can be cut anywhere
for c in cfg["ambience"]:
    x = load(c["file"])
    if "drive" in c:
        x = np.tanh(x / np.sqrt((x ** 2).mean()) * .25 * c["drive"])
    x = x / np.sqrt((x ** 2).mean()) * db(c["db"])
    assert len(x) > N + SR
    mix += np.stack([x[:N], x[SR // 50:SR // 50 + N]])                   # 20 ms apart: wide
mix = np.stack([filt(c, "highpass", 30) for c in mix])
edge = int(.03 * SR)
mix[:, :edge] *= np.linspace(0, 1, edge)
mix[:, -edge:] *= np.linspace(1, 0, edge)


def loudness(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-map", "0:a", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    r = r[r.rindex("Summary"):]
    return float(re.search(r"I:\s+(-?[\d.]+)", r)[1]), float(re.search(r"Peak:\s+(-?[\d.]+)", r)[1])


wav = a.wav or f"output/step7/{a.faction}/mix_{a.camera}.wav"
top, gain, w = db(cfg["peak_db"]), db(-6) / np.abs(mix).max(), int(.004 * SR)
for _ in range(5):
    x = mix * gain
    x = x * uniform_filter1d(-maximum_filter1d(-np.minimum(1, top / np.maximum(np.abs(x).max(0), 1e-9)), 2 * w + 1), w)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s24le", wav],
                   input=x.T.astype(np.float32).tobytes(), check=True)
    lufs, peak = loudness(wav)
    over = 20 * np.log10(np.abs(mix * gain).max() / top)
    gain *= db(cfg["loudness"] - lufs)
subprocess.run(["ffmpeg", "-n", "-v", "error", "-i", a.video, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
                "-movflags", "+faststart", a.output], check=True)
print(f"QA {a.output}: {N / SR:.2f} s, {lufs:.1f} LUFS, true peak {peak:.1f} dB, limiter max {max(over, 0):.1f} dB")
