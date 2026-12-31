#!/usr/bin/env bash
# Step 3d - Looping GIF of the logo for the forum post. Never overwrites.
#   scripts/step3d_gif.sh output/step3/logo_1080p.mp4 output/step3/logo.gif [SIZE]
# Square crop around the logo, 25 fps (GIF delays are in 1/100 s), 2 s hold on the finished logo, short fade to black before the loop.
set -euo pipefail
in=$1 out=$2 size=${3:-500}
[ ! -e "$out" ] || { echo "exists, not overwritten: $out" >&2; exit 1; }
ffmpeg -v error -n -i "$in" -filter_complex "trim=start_frame=6,setpts=N/25/TB,fps=25,crop=1080:1080,scale=$size:$size:flags=lanczos,\
tpad=stop_mode=clone:stop_duration=2,fade=out:st=6.88:d=0.4,split[a][b];[a]palettegen=max_colors=128:stats_mode=full[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle" -loop 0 "$out"
echo "QA $out: $(ffprobe -v error -count_frames -show_entries stream=width,height,nb_read_frames,duration -of csv=p=0 "$out"), $(du -h --apparent-size "$out" | cut -f1)"
