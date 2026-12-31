"""Step 3d - Look for blinking frames in videos: parts that differ from both neighbours more than the neighbours differ from each other.

  $PY scripts/step3d_check.py VIDEO.mp4 ...

When the GPU memory is full, Blender can drop an object from a frame without any error. A missing ship scores 60 to 70, a still or slow
shot below 20. Flashes and shots also score high: look at the frames that are listed.
"""
import subprocess
import sys

import numpy as np

for path in sys.argv[1:]:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", "scale=480:270", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
    x = np.frombuffer(r.stdout, np.uint8).reshape(-1, 270, 480, 3).astype(np.int16)
    diff = lambda i, j: np.abs(x[i] - x[j]).mean(-1).reshape(9, 30, 16, 30).mean((1, 3))      # blocks of 30 px: also finds small parts
    score = sorted(((float((np.minimum(diff(i, i - 1), diff(i, i + 1)) - diff(i - 1, i + 1)).max()), i + 1) for i in range(1, len(x) - 1)), reverse=True)
    print(f"QA {path}: {len(x)} frames, highest:", ", ".join(f"frame {i} = {v:.0f}" for v, i in score[:5]))
