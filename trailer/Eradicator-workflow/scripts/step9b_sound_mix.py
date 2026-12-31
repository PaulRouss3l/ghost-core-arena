"""Step 9b - Mix the sound of the armed shot from the game sounds, in sync with the shots and the signal loss.

  $PY scripts/step9b_sound_mix.py --game ~/Downloads/starsector [--video IN.mp4 --output OUT.mp4]

Needs output/step9/cues.json (step 9a). Settings: scripts/sound.json. Writes output/step9/mix.wav; with --video,
also a copy of the video with the sound (picture not re-encoded, existing file never overwritten). Same result on each run.
"""
import argparse
import json
import os
import re
import subprocess

import numpy as np
from scipy.ndimage import maximum_filter1d, uniform_filter1d
from scipy.signal import butter, sosfilt

p = argparse.ArgumentParser()
p.add_argument("--game", required=True, help="Starsector folder")
p.add_argument("--video")
p.add_argument("--output")
p.add_argument("--wav", default="output/step9/mix.wav")
a = p.parse_args()
SR = 48000
cfg, cues = json.load(open("scripts/sound.json")), json.load(open("output/step9/cues.json"))
turrets = json.load(open("scripts/aim.json"))["turrets"]
fps, sig = cues["fps"], cfg["signal"]
at = lambda frame: (frame - 1) / fps            # start of a frame, seconds
HIT = at(cues["last"] + 1)
N = round((cues["last"] / fps + sig["seconds"]) * SR)
rng = np.random.default_rng(9)
db = lambda v: 10 ** (v / 20)
time = np.arange(N) / SR


def load(file, speed=1.0):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(os.path.expanduser(a.game), "sounds", file), "-ac", "1", "-ar", str(SR),
                        "-f", "f32le", "-"], capture_output=True, check=True)
    x = np.frombuffer(r.stdout, np.float32).astype(np.float64)
    return np.interp(np.arange(0, len(x) - 1, speed), np.arange(len(x)), x)


def filt(x, kind, hz):
    return sosfilt(butter(2, hz, kind, fs=SR, output="sos"), x)


def loop(x, n, cross=.4):
    """x repeated with cross-fades, n samples"""
    c = int(cross * SR)
    ramp = np.sqrt(np.linspace(0, 1, c))
    seg = x.copy()
    seg[:c] *= ramp
    seg[-c:] *= ramp[::-1]
    out, i = np.zeros(n + len(x)), 0
    while i < n:
        out[i:i + len(seg)] += seg
        i += len(seg) - c
    return out[:n]


def fades(x, i=.005, o=.02):
    x, i, o = x.copy(), int(i * SR), int(o * SR)
    x[:i] *= np.linspace(0, 1, i)
    x[-o:] *= np.linspace(1, 0, o)
    return x


def pan(x, pos):
    """constant power, never fully on one side"""
    t = (np.clip(pos, -1, 1) * .7 + 1) * np.pi / 4
    return np.stack([x * np.cos(t), x * np.sin(t)]) * np.sqrt(2)


def add(bus, x, start, pos=0.0, level=0.0):
    i = round(start * SR)
    x = x[max(0, -i):]
    i = max(0, i)
    x = x[:N - i]
    bus[:, i:i + len(x)] += pan(x, pos) * db(level)


bed, fx, hit, noise = (np.zeros((2, N)) for _ in range(4))

# ship and space, all along
ft = np.array([at(f + 1) for f in range(len(cues["engine"]))])
dist, side = (np.interp(time, ft, [e[k] for e in cues["engine"]]) for k in (0, 1))
bed += pan(loop(load(cfg["ambience"]["file"]), N), 0) * db(cfg["ambience"]["db"])
eng, drive = loop(load(cfg["engine"]["file"]), N), cfg["engine"]["drive"]
eng = np.tanh(eng * drive) * np.sqrt((eng ** 2).mean()) / np.sqrt((np.tanh(eng * drive) ** 2).mean())
bed += pan(eng * (1.3 / dist) ** .9, side) * db(cfg["engine"]["db"])

# turrets
slot_x = {s["slot"]: s["x"] for s in cues["shots"]}
motor, lock = load(cfg["turret_motor"]["file"], cfg["turret_motor"]["speed"]), load(cfg["turret_lock"]["file"], cfg["turret_lock"]["speed"])
for n, (slot, t) in enumerate(turrets.items()):
    x = loop(np.roll(motor, n * 9000), round((t["end"] - t["start"]) / fps * SR), .2)
    add(bed, fades(x * np.sin(np.linspace(0, np.pi, len(x))) ** .5, .1, .15), at(t["start"]), slot_x[slot], cfg["turret_motor"]["db"])
    add(bed, fades(lock), at(t["end"]), slot_x[slot], cfg["turret_lock"]["db"])

# shots and projectiles passing by
rise = lambda c, sec: (lambda x: x[:int(c["rise"] * SR)])(load(c["file"])) if not sec else \
    np.interp(np.linspace(0, c["rise"] * SR, int(sec * SR)), np.arange(int(c["rise"] * SR) + 1), load(c["file"])[:int(c["rise"] * SR) + 1])
for s in cues["shots"]:
    c, near = cfg["fire"][s["weapon"]], 20 * np.log10(1.5 / s["dist"])
    add(fx, fades(load(c["file"], rng.uniform(.96, 1.04))), at(s["frame"] + c["delay"]), s["x"], c["db"] + near)
    if s["weapon"] != "heavymauler":
        add(fx, fades(load(cfg["crackle"]["file"], cfg["crackle"]["speed"])), at(s["frame"] + c["delay"]), s["x"], cfg["crackle"]["db"] + near)
    c = cfg["pass" if s["pass"] else "incoming"]
    if s["pass"]:
        up = filt(rise(c, .32), "highpass", 140) * np.linspace(0, 1, int(.32 * SR)) ** 2
        down = filt(rise(c, .45)[::-1], "highpass", 110) * np.linspace(1, 0, int(.45 * SR)) ** 2
        t, pos = at(s["pass"]), np.sign(s["side"]) * min(1, .4 + 4 * abs(s["side"]))
        add(fx, fades(up, .01, .004), t - .32, pos * .6, c["db"])
        add(fx, fades(down, .004, .05), t, pos, c["db"])
    else:
        sec = HIT - at(s["frame"])
        add(fx, rise(c, sec) * np.linspace(0, 1, int(sec * SR)) ** 1.5, at(s["frame"]), 0, c["db"])

# the hit, then the microphone dies with the picture
for c in cfg["hit"]:
    x = load(c["file"])
    add(hit, x[np.argmax(np.abs(x) > .1 * np.abs(x).max()):], HIT, 0, c["db"])
after = np.clip((time - HIT) / sig["tear"], 0, 1)
world = np.where(time < HIT, 1, (1 - after) ** 1.5)
drop = np.repeat(np.random.default_rng(3).random(N // 1200 + 1), 1200)[:N]        # 25 ms drop-outs while the picture tears
gate = uniform_filter1d(np.where((time > HIT + .10) & (drop < after * .8), .08, 1.0), 96)

# static: short pieces of the three game files, one after the other
src = [load(f)[:int(u * SR)] for f, u in zip(cfg["static"]["files"], cfg["static"]["use"])]
src = [x / np.sqrt((x ** 2).mean()) * .1 for x in src]
for ch in range(2):
    i = round(HIT * SR)
    while i < N:
        x = src[rng.integers(3)]
        x = np.interp(np.arange(0, len(x) - 1, rng.uniform(.85, 1.2)), np.arange(len(x)), x)
        x = x * np.sqrt(np.sin(np.linspace(0, np.pi, len(x)))) * rng.uniform(.8, 1.15)
        m = min(len(x), N - i)
        noise[ch, i:i + m] += x[:m]
        i += len(x) // 2
k = np.clip((time - HIT - sig["hold"]) / (sig["seconds"] - 5 / fps - sig["hold"]), 0, 1)
fade = 1 - k * k * (3 - 2 * k)                                                   # same curve as the picture
flick = np.ones(N)
for t in sig["flicker"]:                                                        # the picture tries to come back
    flick[(time >= HIT + t) & (time < HIT + t + 1 / fps)] = .15
noise *= db(cfg["static"]["db"]) * np.clip(after * 1.6, .25, 1) * (time >= HIT) * fade * uniform_filter1d(flick, 96)

# the engine steps back under the guns
env = uniform_filter1d(maximum_filter1d(np.abs(fx).max(0), 2400), 4800)
mix = (bed / (1 + 1.2 * env) + fx + hit) * world * gate + noise
mix *= np.clip(time / .8, 0, 1) ** 1.5 * np.where(time >= N / SR - 5 / fps, 0, 1)
mix = np.stack([filt(c, "highpass", 28) for c in mix])


def loudness(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-map", "0:a", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    r = r[r.rindex("Summary"):]
    return float(re.search(r"I:\s+(-?[\d.]+)", r)[1]), float(re.search(r"Peak:\s+(-?[\d.]+)", r)[1])


def write(x):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s24le", a.wav],
                   input=x.T.astype(np.float32).tobytes(), check=True)


def limit(x, top):
    """look-ahead limiter, 4 ms"""
    n = int(.004 * SR)
    g = np.minimum(1, top / np.maximum(np.abs(x).max(0), 1e-9))
    return x * uniform_filter1d(-maximum_filter1d(-g, 2 * n + 1), n)


os.makedirs(os.path.dirname(a.wav), exist_ok=True)
gain = db(-6) / np.abs(mix).max()
for _ in range(5):
    out = limit(mix * gain, db(cfg["peak_db"]))
    write(out)
    lufs, peak = loudness(a.wav)
    gain *= db(cfg["loudness"] - lufs)
print(f"QA {N / SR:.3f} s, {lufs:.1f} LUFS, true peak {peak:.1f} dB, limiter max {20 * np.log10(np.abs(mix * gain).max() / db(cfg['peak_db'])):.1f} dB, last 5 frames max {np.abs(out[:, -int(5 / fps * SR):]).max():.5f}")
if a.video:
    out = a.output or a.video.replace(".mp4", "_sound.mp4")
    assert not os.path.exists(out), f"exists, not overwritten: {out}"
    subprocess.run(["ffmpeg", "-n", "-v", "error", "-i", a.video, "-i", a.wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
                    "-movflags", "+faststart", out], check=True)
    print("QA", out, "%.1f LUFS, true peak %.1f dB" % loudness(out))
