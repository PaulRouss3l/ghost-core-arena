#!/usr/bin/env bash
# Step 6b - Encode a frame sequence to MP4 with film grain. Never overwrites a video.
# Usage: scripts/step6b_encode.sh FRAMES_DIR OUTPUT.mp4 [GRAIN] [WIDTH]
#   GRAIN: 0 = none, 10 = default.  WIDTH: output width in pixels, default 1920
set -euo pipefail
frames=$1; out=$2; grain=${3:-10}; width=${4:-1920}
[ -e "$out" ] && { echo "exists, not overwritten: $out" >&2; exit 1; }
mkdir -p "$(dirname "$out")"
vf="null"
if [ "$grain" != 0 ]; then
  # grain is made at 2/3 size then enlarged: soft film-like grains instead of pixel noise
  vf="split[a][b];[b]lutrgb=r=128:g=128:b=128,scale=1280:-2,format=gray,noise=alls=${grain}:allf=t+u,scale=1920:-2:flags=bicubic+accurate_rnd+full_chroma_int,format=gbrp[n];[a]scale=flags=accurate_rnd+full_chroma_int,format=gbrp[c];[c][n]blend=all_mode=grainmerge"
fi
# explicit BT.709 conversion: ffmpeg defaults to BT.601 for RGB input, which shifts the colours
vf="$vf,scale=$width:-2:out_color_matrix=bt709:out_range=tv:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p"
ffmpeg -n -loglevel error -framerate 24 -i "$frames/frame_%04d.png" -filter_complex "$vf" \
  -c:v libx264 -preset slow -tune grain -crf 17 -pix_fmt yuv420p \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -movflags +faststart "$out"
