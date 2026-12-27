#!/usr/bin/env python3
"""Step 3: Render orbiting camera animation from an assembled scene_armor.blend.

Opens the faction's scene_armor.blend (already assembled with character, hangar,
props, lighting), sets up an orbiting camera, and renders frames.

Usage:
    # Full quality, back camera (default)
    blender --background --python scripts/step3_render_armor.py -- --faction hegemony

    # Front camera
    blender --background --python scripts/step3_render_armor.py -- --faction hegemony --camera front

    # Low quality test (640x360, 24 samples)
    blender --background --python scripts/step3_render_armor.py -- --faction hegemony --quality low

    # Custom settings
    blender --background --python scripts/step3_render_armor.py -- \
      --faction hegemony --camera front --samples 128 --resolution 2560x1440

    # Preview 3 frames only (first, middle, last)
    blender --background --python scripts/step3_render_armor.py -- --faction hegemony --preview

Output: output/step3/{faction}/orbit_frames_{camera}/frame_NNNN.png
"""

import bpy
import math
import os
import sys

# --- Parse args after "--" ---
argv = sys.argv
if "--" in argv:
    argv = argv[argv.index("--") + 1:]
else:
    argv = []

import argparse
parser = argparse.ArgumentParser()
parser.add_argument("--faction", required=True,
                    choices=["hegemony", "tritachyon", "sindrian", "pirates",
                             "luddic_church", "luddic_path"])
parser.add_argument("--camera", default="back",
                    choices=["front", "back"],
                    help="Camera side: front (facing character) or back (following)")
parser.add_argument("--quality", default="high",
                    choices=["low", "high"],
                    help="Render quality preset")
parser.add_argument("--samples", type=int, default=None,
                    help="Override render samples")
parser.add_argument("--resolution", default=None,
                    help="Override resolution (e.g. 2560x1440)")
parser.add_argument("--frames", default="1-120",
                    help="Frame range (default: 1-120)")
parser.add_argument("--fps", type=int, default=24)
parser.add_argument("--orbit-radius", type=float, default=5.0,
                    help="Camera orbit radius in meters")
parser.add_argument("--orbit-arc", default="-45,45",
                    help="Orbit arc in degrees: start,end (default: -45,45)")
parser.add_argument("--cam-height", type=float, default=1.5,
                    help="Camera height above tracking target")
parser.add_argument("--lens", type=int, default=50,
                    help="Camera focal length in mm")
parser.add_argument("--preview", action="store_true",
                    help="Render only 3 frames (first, middle, last)")
parser.add_argument("--start-frame", type=int, default=None,
                    help="Resume from this frame (skip earlier frames)")
args = parser.parse_args(argv)

# --- Quality presets ---
QUALITY = {
    "low":  {"res": (640, 360),   "samples": 24},
    "high": {"res": (1920, 1080), "samples": 64},
}

preset = QUALITY[args.quality]
res_x, res_y = preset["res"]
samples = preset["samples"]

if args.resolution:
    res_x, res_y = (int(x) for x in args.resolution.split("x"))
if args.samples:
    samples = args.samples

frame_start, frame_end = (int(x) for x in args.frames.split("-"))
orbit_start_deg, orbit_end_deg = (float(x) for x in args.orbit_arc.split(","))

# --- Paths ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WORKFLOW_DIR = os.path.dirname(SCRIPT_DIR)
OUTPUT_DIR = os.path.join(WORKFLOW_DIR, "output")

blend_path = os.path.join(OUTPUT_DIR, "step3", args.faction, "scene_armor.blend")
if not os.path.exists(blend_path):
    print(f"ERROR: {blend_path} not found")
    sys.exit(1)

out_subdir = f"orbit_frames_{args.camera}"
out_dir = os.path.join(OUTPUT_DIR, "step3", args.faction, out_subdir)
os.makedirs(out_dir, exist_ok=True)


def get_fcurves(action):
    """Get fcurves from an action (Blender 5.x layered actions)."""
    if action.is_action_legacy and hasattr(action, 'fcurves'):
        return action.fcurves
    for layer in action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                return cb.fcurves
    return []


def setup_gpu():
    """Enable OptiX GPU rendering."""
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type in ('OPTIX', 'CUDA')


def setup_render(scene):
    """Configure render settings."""
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'GPU'
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPTIX'
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.fps = args.fps
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.compression = 15


def setup_camera(scene, cam_target):
    """Set up orbiting camera with keyframes."""
    cam_obj = bpy.data.objects.get("RenderCam")
    if not cam_obj:
        cam_data = bpy.data.cameras.new("RenderCam")
        cam_obj = bpy.data.objects.new("RenderCam", cam_data)
        scene.collection.objects.link(cam_obj)

    cam_obj.data.lens = args.lens

    if cam_obj.animation_data:
        cam_obj.animation_data_clear()
    while cam_obj.constraints:
        cam_obj.constraints.remove(cam_obj.constraints[0])

    track = cam_obj.constraints.new('TRACK_TO')
    track.target = cam_target
    track.track_axis = 'TRACK_NEGATIVE_Z'
    track.up_axis = 'UP_Y'
    scene.camera = cam_obj

    # front: camera in front of character (+Y), back: behind (-Y)
    y_sign = 1.0 if args.camera == "front" else -1.0

    for frame in range(frame_start, frame_end + 1):
        t = (frame - frame_start) / max(frame_end - frame_start, 1)
        angle_deg = orbit_start_deg + t * (orbit_end_deg - orbit_start_deg)
        angle_rad = math.radians(angle_deg)

        scene.frame_set(frame)
        tgt = cam_target.matrix_world.translation.copy()

        cx = tgt.x + args.orbit_radius * math.sin(angle_rad)
        cy = tgt.y + y_sign * args.orbit_radius * math.cos(angle_rad)
        cz = tgt.z + args.cam_height

        cam_obj.location = (cx, cy, cz)
        cam_obj.keyframe_insert(data_path="location", frame=frame)

    # Smooth interpolation
    if cam_obj.animation_data and cam_obj.animation_data.action:
        for fc in get_fcurves(cam_obj.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = 'AUTO'
                kp.handle_right_type = 'AUTO'

    return cam_obj


def render_animation(scene):
    """Render full animation or preview frames."""
    if args.preview:
        mid = (frame_start + frame_end) // 2
        for f in [frame_start, mid, frame_end]:
            scene.frame_set(f)
            scene.render.filepath = os.path.join(out_dir, f"frame_{f:04d}")
            bpy.ops.render.render(write_still=True)
            print(f"  Preview: frame {f}")
    else:
        render_start = args.start_frame if args.start_frame else frame_start
        scene.frame_start = render_start
        scene.frame_end = frame_end
        scene.render.filepath = os.path.join(out_dir, "frame_")
        print(f"  Rendering frames {render_start}-{frame_end}...")
        bpy.ops.render.render(animation=True)
        print("  Render complete")


def main():
    print(f"\n{'='*50}")
    print(f"  RENDER: {args.faction} / {args.camera} camera")
    print(f"  {res_x}x{res_y}, {samples}spp, {frame_start}-{frame_end}")
    print(f"  Orbit: {orbit_start_deg}° to {orbit_end_deg}°, r={args.orbit_radius}m")
    print(f"  Output: {out_dir}")
    print(f"{'='*50}\n")

    bpy.ops.wm.open_mainfile(filepath=blend_path)
    scene = bpy.context.scene

    cam_target = bpy.data.objects.get("CamTarget")
    if not cam_target:
        print("ERROR: CamTarget empty not found in scene")
        sys.exit(1)

    setup_gpu()
    setup_render(scene)
    setup_camera(scene, cam_target)
    render_animation(scene)


if __name__ == "__main__":
    main()
