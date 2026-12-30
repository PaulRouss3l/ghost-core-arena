#!/usr/bin/env bash
# Rebuild both final scenes (realistic + cel) from the files kept in git. ComfyUI must be stopped.
#   scripts/rebuild.sh [COPY_DIR]
# Works in a copy of the scene folder, never on the kept files. See README.md, "Rebuild".
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
work=${1:-$here/output/rebuild}
BLENDER=${BLENDER:-/home/ubik/Downloads/blender-5.3.1-linux-x64/blender}
COMFY_DIR=${COMFY_DIR:-/home/ubik/localhost/perso/ComfyUI}
PY=$COMFY_DIR/venv/bin/python
[ ! -e "$work" ] || { echo "$work already exists" >&2; exit 1; }

mkdir -p "$work/output/step4/4a_skybox" "$work/output/step8" "$work/logs"
cp -r "$here/scripts" "$here/reference" "$work/"
cp -r "$here/output/step2_hd" "$work/output/"
cp -r "$here/output/step4/4a_skybox/candidates" "$work/output/step4/4a_skybox/"
cp -r "$here/output/step8/8a_redraw" "$work/output/step8/"
cd "$work"

run() { local n=$1; shift; echo "$(date +%T) $n"; "$@" >"logs/$n.log" 2>&1 || { tail -20 "logs/$n.log"; echo "FAILED: $n" >&2; exit 1; }; }
blend() { local n=$1 in=$2 py=$3; shift 3; run "$n" "$BLENDER" --background ${in:+"$in"} --python-exit-code 1 --python "scripts/$py" -- "$@"; }

# GPU steps, one after the other
run 2b $PY scripts/step2b_geometry.py --comfy "$COMFY_DIR" --tiles 3 --indir output/step2_hd/2a_upscale --outdir output/step2_hd/2b_geometry
run 8a $PY scripts/step8a_weapon_redraw.py --meta-only
run 8b $PY scripts/step8b_weapon_depth.py --comfy "$COMFY_DIR"

weapons() {
  run 8c $PY scripts/step8c_weapon_parts.py
  blend 8d "" step8d_weapon_mesh.py
  run 7a_weapons $PY scripts/step7a_toon_textures.py --weapons output/step8/8c_parts
}
sky() {
  run 4a $PY scripts/step4a_skybox.py --pick output/step4/4a_skybox/candidates/nebula_s1.png output/step4/4a_skybox/candidates/nebula_s4.png
  run 7a $PY scripts/step7a_toon_textures.py
}
hull() {
  run 3a $PY scripts/step3a_textures.py --color output/step2_hd/2a_upscale/color_16x.png --outdir output/step3_hd/3a_textures
  run 2c $PY scripts/step2c_heightmap.py --root output/step2_hd --structure 0.8 --flatten 0.5
  blend 2d "" step2d_mesh.py --root output/step2_hd --color color_16x --mirror --round 6 --cliff 14 --name eradicator_hd
  blend 3b output/step2_hd/2d_mesh/eradicator_hd.blend step3b_detail.py --soot 0.25 --detail-bump 0.7 \
    --textures output/step3_hd/3a_textures --output output/step3_hd/3b_detail/eradicator_hd_detailed.blend
}
weapons & w=$!
sky & s=$!
hull & h=$!
wait $w; wait $s; wait $h

blend 4b output/step3_hd/3b_detail/eradicator_hd_detailed.blend step4b_scene.py
blend 5a output/step4/4b_scene/eradicator_space.blend step5a_camera.py
blend 8e output/step5/5a_scene/eradicator_shot.blend step8e_mount.py
blend 8h output/step8/8e_scene/eradicator_armed.blend step8h_stern.py
blend 8i output/step8/8h_stern/eradicator_armed_stern.blend step8i_aim.py --check
blend 8j output/step8/8i_aim/eradicator_armed_aim.blend step8j_fire.py
blend 7b output/step8/8j_fire/eradicator_armed_fire.blend step7b_toon_scene.py --output output/step8/8g_toon_scene/eradicator_armed_toon.blend
echo "$(date +%T) done: $work/output/step8/{8j_fire,8g_toon_scene}"
