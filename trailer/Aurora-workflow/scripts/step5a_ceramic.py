#!/usr/bin/env python3
"""Step 5a - Bake the ceramic finish of step 3a (no brown tints, bluer armour) in the hull texture, before the cel flattening.
Also windows.png: mask of the lit windows (the only saturated blue of the original texture).

Run with the ComfyUI venv python (cv2).
"""
import argparse
import os

import cv2
import numpy as np

p = argparse.ArgumentParser()
p.add_argument("--color", default="output/step2_hd/2a_upscale/color_16x.png")
p.add_argument("--shell", default="output/step2_hd/2c_heightmap/shell.png")
p.add_argument("--output", default="output/step5/5a_textures/hull_ceramic.png")
a = p.parse_args()
c = cv2.imread(a.color)[..., ::-1].astype(np.float32) / 255
c = np.where(c < .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
win = cv2.GaussianBlur(((c[..., 2] - c[..., 0] > .28) & (c[..., 0] < .35 * c[..., 2])).astype(np.float32), (0, 0), 3) > .5
m = cv2.resize(cv2.imread(a.shell)[..., 2], (c.shape[1], c.shape[0]), interpolation=cv2.INTER_LINEAR).astype(np.float32)[..., None] / 255
warm = np.clip((c[..., :1] / np.maximum(c[..., 2:], 1e-4) - .95) / .13, 0, 1)
grey = (c @ np.float32([.2126, .7152, .0722]))[..., None] * np.float32([1, 1.05, 1.12])
c = c * (1 - warm) + grey * warm
c = np.clip(c * (np.float32([1.35, 1.38, 1.45]) * (1 - m) + np.float32([1.06, 1.16, 1.30]) * m), 0, 1)
c = np.where(c < .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
os.makedirs(os.path.dirname(a.output), exist_ok=True)
cv2.imwrite(a.output, (c[..., ::-1] * 255).round().astype(np.uint8))
cv2.imwrite(os.path.join(os.path.dirname(a.output), "windows.png"), win.astype(np.uint8) * 255)
print("QA", a.output, c.shape, "windows", round(float(win.mean()), 4))
