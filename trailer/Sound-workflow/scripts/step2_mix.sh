#!/usr/bin/env bash
# Step 2 - Mix each shot with the sounds of step 1: same settings and timing as before, other sound files. Run in Sound-workflow.
#   PY=... scripts/step2_mix.sh output/step1 output/step2       skips the videos that exist
set -euo pipefail
bank=$(realpath "$1") out=$(mkdir -p "$2" && realpath "$2")
bridge=../Bridge-workflow/scripts/step3c_sound_mix.py
mix() {  # scene folder, script, silent video, other options
  local dir=$1 script=$2 video=$3 name; shift 3; name=$(basename "$video" .mp4)
  [ ! -e "$out/${name}_sound.mp4" ] || return 0
  (cd "../$dir" && "$PY" "$script" --game "$bank" --video "$video" --output "$out/${name}_sound.mp4" --wav "$out/$name.wav" "$@")
}
pids=()
mix Hangar-workflow scripts/step7b_sound_mix.py output/step6/hegemony/hegemony_toon_front.mp4 --faction hegemony --camera front & pids+=($!)
mix Aurora-workflow $bridge output/step6/aurora_shot_1080p.mp4 & pids+=($!)
mix Aurora-bridge-workflow $bridge output/step3/aurora_bridge_shot_1080p.mp4 & pids+=($!)
mix Bridge-workflow $bridge output/step3/bridge_shot_1080p.mp4 & pids+=($!)
mix Eradicator-workflow scripts/step9b_sound_mix.py output/step8/8l_1080p/eradicator_armed_toon_1080p.mp4 & pids+=($!)
mix Logo-workflow $bridge output/step3/logo_1080p.mp4 & pids+=($!)
for p in "${pids[@]}"; do wait "$p"; done
