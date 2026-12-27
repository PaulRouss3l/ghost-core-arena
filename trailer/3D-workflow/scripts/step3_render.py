#!/usr/bin/env python3
"""Step 3: Import character into faction hangar + render animation.

Opens a faction hangar .blend, imports the rigged character with walk cycle,
sets up camera, and renders. Depth/normal maps for ControlNet will be derived
from color frames in step 4 using preprocessors (MiDaS, BAE).

Usage:
    # Preview one frame (default — fast check)
    blender --background --python scripts/step3_render.py -- --faction hegemony

    # Full animation render
    blender --background --python scripts/step3_render.py -- --faction hegemony --render

    # All factions, preview only
    blender --background --python scripts/step3_render.py -- --faction all

    # Custom settings
    blender --background --python scripts/step3_render.py -- \\
      --faction hegemony --camera three_quarter --samples 128 --frames 1-240 --render

Output: output/step3/{faction}/  (scene.blend, preview.png, frames/)
"""

import bpy
import os
import sys
import math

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
                             "luddic_church", "luddic_path", "all"])
parser.add_argument("--frames", default="1-120",
                    help="Frame range (default: 1-120)")
parser.add_argument("--camera", default="front",
                    choices=["front", "three_quarter", "low"],
                    help="Camera preset (default: front)")
parser.add_argument("--samples", type=int, default=64,
                    help="Render samples (default: 64)")
parser.add_argument("--resolution", default="1920x1080")
parser.add_argument("--fps", type=int, default=24)
parser.add_argument("--render", action="store_true",
                    help="Render full animation (default: preview frame only)")
parser.add_argument("--vac", action="store_true",
                    help="Use VAC suit textures (_vac.png variants)")
args = parser.parse_args(argv)

# --- Paths ---
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WORKFLOW_DIR = os.path.dirname(SCRIPT_DIR)
OUTPUT_DIR = os.path.join(WORKFLOW_DIR, "output")
STEP1_DIR = os.path.join(OUTPUT_DIR, "step1")
STEP2_DIR = os.path.join(OUTPUT_DIR, "step2")

HERO_FBX = os.path.join(STEP1_DIR, "hero.fbx")
WALK_FBX = os.path.join(STEP1_DIR, "Standard Walk.fbx")

# Must match step2a
HANGAR_LENGTH = 30.0
HANGAR_WIDTH = 8.0
HANGAR_HEIGHT = 5.0
CHAR_HEIGHT = 1.8

frame_start, frame_end = (int(x) for x in args.frames.split("-"))
res_x, res_y = (int(x) for x in args.resolution.split("x"))

ALL_FACTIONS = ["hegemony", "tritachyon", "sindrian", "pirates",
                "luddic_church", "luddic_path"]


def get_fcurves(action):
    """Get fcurves from an action (Blender 5.x layered actions)."""
    if action.is_action_legacy and hasattr(action, 'fcurves'):
        return action.fcurves
    for layer in action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                return cb.fcurves
    return []


def retarget_walk(hero_rig, walk_rig):
    """Retarget walk animation via constraints + nla.bake (visual keying)."""
    walk_action = walk_rig.animation_data.action
    f_start = int(walk_action.frame_range[0])
    f_end = int(walk_action.frame_range[1])

    # Set quaternion mode on hero bones
    for pbone in hero_rig.pose.bones:
        pbone.rotation_mode = 'QUATERNION'

    # Copy Rotation constraints (WORLD space) for all matching bones
    for pbone in hero_rig.pose.bones:
        if pbone.name in walk_rig.pose.bones:
            c = pbone.constraints.new('COPY_ROTATION')
            c.target = walk_rig
            c.subtarget = pbone.name
            c.target_space = 'WORLD'
            c.owner_space = 'WORLD'

    # Root bone also needs location (hip bob/sway)
    root = hero_rig.pose.bones.get('pelvis')
    if root and 'pelvis' in walk_rig.pose.bones:
        c = root.constraints.new('COPY_LOCATION')
        c.target = walk_rig
        c.subtarget = 'pelvis'
        c.target_space = 'WORLD'
        c.owner_space = 'WORLD'

    # Bake with visual keying — captures constrained pose into keyframes
    bpy.context.view_layer.objects.active = hero_rig
    hero_rig.select_set(True)
    bpy.ops.nla.bake(
        frame_start=f_start,
        frame_end=f_end,
        only_selected=False,
        visual_keying=True,
        clear_constraints=True,
        bake_types={'POSE'},
    )

    action = hero_rig.animation_data.action
    action.name = "WalkCycle"

    # Strip forward drift from pelvis bone location so cycling doesn't teleport.
    # Keep only the oscillation (bob/sway), CharRoot handles forward motion.
    for fc in get_fcurves(action):
        if 'pose.bones' in fc.data_path and 'location' in fc.data_path:
            kps = fc.keyframe_points
            if len(kps) >= 2:
                drift = kps[-1].co[1] - kps[0].co[1]
                if abs(drift) > 0.001:
                    n = len(kps)
                    for i, kp in enumerate(kps):
                        kp.co[1] -= drift * (i / (n - 1))
                    fc.update()

    # Add cycle modifiers so the baked frames repeat forever
    for fc in get_fcurves(action):
        mod = fc.modifiers.new('CYCLES')
        mod.mode_before = 'REPEAT'
        mod.mode_after = 'REPEAT'

    print(f"  Retargeted: {f_end - f_start + 1} frames baked + drift stripped + cycling")


def import_character():
    """Import hero.fbx + walk animation with retargeting.

    Returns (hero_rig, char_root) — rig parented to a root empty for motion.
    """
    before = set(bpy.data.objects.keys())
    bpy.ops.import_scene.fbx(filepath=HERO_FBX)
    hero_names = list(set(bpy.data.objects.keys()) - before)

    hero_rig = None
    for name in hero_names:
        obj = bpy.data.objects[name]
        if obj.type == 'ARMATURE':
            hero_rig = obj
            break

    if not hero_rig:
        print("  ERROR: no armature in hero.fbx")
        return None, None

    meshes = [bpy.data.objects[n] for n in hero_names
              if bpy.data.objects[n].type == 'MESH']
    print(f"  Hero: {hero_rig.name}, {len(meshes)} mesh(es)")

    # Import walk animation
    before2 = set(bpy.data.objects.keys())
    bpy.ops.import_scene.fbx(filepath=WALK_FBX)
    walk_names = list(set(bpy.data.objects.keys()) - before2)

    walk_rig = None
    for name in walk_names:
        obj = bpy.data.objects[name]
        if obj.type == 'ARMATURE':
            walk_rig = obj
            break

    if walk_rig and walk_rig.animation_data and walk_rig.animation_data.action:
        retarget_walk(hero_rig, walk_rig)
    else:
        print("  WARNING: no walk animation found")

    # Clean up walk objects
    for name in walk_names:
        if name in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)

    # Remap character textures (FBX stores Windows absolute paths)
    for img in bpy.data.images:
        if img.filepath and not os.path.exists(bpy.path.abspath(img.filepath)):
            basename = os.path.splitext(os.path.basename(img.filepath))[0]
            # With --vac, prefer _vac.png variants (VAC suit retextured)
            if args.vac:
                vac_name = basename + "_vac.png"
                vac_candidates = [f for f in os.listdir(STEP1_DIR)
                                  if f.lower() == vac_name.lower()
                                  or (basename.lower() in f.lower() and '_vac' in f.lower())]
                if vac_candidates:
                    new_path = os.path.join(STEP1_DIR, vac_candidates[0])
                    img.filepath = new_path
                    img.reload()
                    print(f"  VAC texture remap: {basename} -> {vac_candidates[0]}")
                    continue
            for candidate in os.listdir(STEP1_DIR):
                if candidate.lower().startswith(basename.lower()) and candidate.endswith('.png'):
                    new_path = os.path.join(STEP1_DIR, candidate)
                    img.filepath = new_path
                    img.reload()
                    print(f"  Texture remap: {basename} -> {candidate}")
                    break

    # Create root empty for translation (separates root motion from walk cycle)
    char_root = bpy.data.objects.new("CharRoot", None)
    bpy.context.scene.collection.objects.link(char_root)
    char_root.empty_display_type = 'PLAIN_AXES'
    char_root.empty_display_size = 0.3
    hero_rig.parent = char_root

    return hero_rig, char_root


def setup_character(char_root):
    """Position root empty and animate linear motion. Returns (start_y, end_y)."""
    walk_speed = 1.4  # m/s
    duration = (frame_end - frame_start) / args.fps
    distance = walk_speed * duration

    start_y = -HANGAR_LENGTH / 2 + 6
    end_y = min(start_y + distance, HANGAR_LENGTH / 2 - 3)

    # Face +Y (toward door) — FBX default faces -Y
    char_root.rotation_euler = (0, 0, math.pi)

    # Root motion keyframes on the empty
    char_root.location = (0, start_y, 0)
    char_root.keyframe_insert(data_path="location", frame=frame_start)
    char_root.location = (0, end_y, 0)
    char_root.keyframe_insert(data_path="location", frame=frame_end)

    # Linear interpolation for constant walk speed
    if char_root.animation_data and char_root.animation_data.action:
        for fc in get_fcurves(char_root.animation_data.action):
            if fc.data_path == "location":
                for kp in fc.keyframe_points:
                    kp.interpolation = 'LINEAR'

    print(f"  Motion: y={start_y:.1f} -> {end_y:.1f} ({distance:.1f}m, {duration:.1f}s)")
    return start_y, end_y


def setup_camera(char_root, start_y, end_y):
    """Create camera with preset positioning + Track To constraint."""
    for obj in [o for o in bpy.data.objects if o.type == 'CAMERA']:
        bpy.data.objects.remove(obj, do_unlink=True)

    cam_data = bpy.data.cameras.new("RenderCam")
    cam = bpy.data.objects.new("RenderCam", cam_data)
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam

    # Track target at chest height, parented to root (smooth tracking)
    target = bpy.data.objects.new("CamTarget", None)
    bpy.context.scene.collection.objects.link(target)
    target.empty_display_type = 'PLAIN_AXES'
    target.empty_display_size = 0.1
    target.parent = char_root
    target.location = (0, 0, CHAR_HEIGHT * 0.55)

    mid_y = (start_y + end_y) / 2

    if args.camera == "front":
        cam_data.lens = 35  # wider to frame full body
        behind = -5.0
        h = CHAR_HEIGHT * 0.65
        wall_min_y = -HANGAR_LENGTH / 2 + 0.5

        cam_start_y = max(start_y + behind, wall_min_y)
        cam_end_y = max(end_y + behind, wall_min_y)

        cam.location = (0.3, cam_start_y, h)
        cam.keyframe_insert("location", frame=frame_start)
        cam.location = (0.3, cam_end_y, h)
        cam.keyframe_insert("location", frame=frame_end)

        for fc in get_fcurves(cam.animation_data.action):
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'

    elif args.camera == "three_quarter":
        cam_data.lens = 50
        ang = math.radians(35)
        d = 5.0
        cam.location = (
            d * math.sin(ang),
            mid_y + d * math.cos(ang),
            CHAR_HEIGHT * 0.6
        )

    elif args.camera == "low":
        cam_data.lens = 24
        cam.location = (1.5, mid_y + 3, 0.4)

    constraint = cam.constraints.new('TRACK_TO')
    constraint.target = target
    constraint.track_axis = 'TRACK_NEGATIVE_Z'
    constraint.up_axis = 'UP_Y'

    print(f"  Camera: {args.camera}, {cam_data.lens}mm")


def setup_environment(faction):
    """Load faction skybox as world environment."""
    skybox = os.path.join(STEP2_DIR, f"skybox_hangar_{faction}.png")
    if not os.path.exists(skybox):
        print(f"  No skybox for {faction}, skipping")
        return

    world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.use_nodes = True
    nodes = world.node_tree.nodes
    links = world.node_tree.links
    nodes.clear()

    out = nodes.new("ShaderNodeOutputWorld")
    out.location = (400, 0)
    bg = nodes.new("ShaderNodeBackground")
    bg.location = (200, 0)
    bg.inputs["Strength"].default_value = 0.3
    links.new(bg.outputs[0], out.inputs[0])

    env = nodes.new("ShaderNodeTexEnvironment")
    env.location = (0, 0)
    env.image = bpy.data.images.load(skybox)
    links.new(env.outputs[0], bg.inputs[0])

    print(f"  Skybox: {os.path.basename(skybox)}")


def setup_render():
    """Configure Cycles GPU rendering."""
    scene = bpy.context.scene

    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'GPU'
    scene.cycles.samples = args.samples
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.fps = args.fps
    scene.frame_start = frame_start
    scene.frame_end = frame_end

    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.compression = 15

    print(f"  Cycles GPU, {res_x}x{res_y}, {args.samples} spp, {frame_start}-{frame_end}")


def process_faction(faction):
    """Full setup + render for one faction."""
    print(f"\n{'='*50}")
    print(f"  STEP 3: {faction.upper()}")
    print(f"{'='*50}")

    out_dir = os.path.join(OUTPUT_DIR, "step3", faction)
    os.makedirs(out_dir, exist_ok=True)

    # Open faction hangar scene
    blend = os.path.join(STEP2_DIR, f"hangar_{faction}.blend")
    if not os.path.exists(blend):
        print(f"  ERROR: {blend} not found")
        return
    bpy.ops.wm.open_mainfile(filepath=blend)

    # Character
    hero, char_root = import_character()
    if not hero:
        return
    start_y, end_y = setup_character(char_root)

    # Camera
    setup_camera(char_root, start_y, end_y)

    # Environment
    setup_environment(faction)

    # Render config
    setup_render()

    # Pack textures so they persist when file is opened elsewhere
    bpy.ops.file.pack_all()

    # Save inspectable scene
    scene_path = os.path.join(out_dir, "scene.blend")
    bpy.ops.wm.save_as_mainfile(filepath=scene_path)
    print(f"  Saved: {scene_path}")

    # Preview: render middle frame
    mid = (frame_start + frame_end) // 2
    bpy.context.scene.frame_set(mid)
    bpy.context.scene.render.filepath = os.path.join(out_dir, "preview")
    bpy.ops.render.render(write_still=True)
    print(f"  Preview: frame {mid}")

    # Full animation
    if args.render:
        os.makedirs(os.path.join(out_dir, "frames"), exist_ok=True)
        bpy.context.scene.render.filepath = os.path.join(out_dir, "frames", "frame_")
        print(f"\n  Rendering {frame_end - frame_start + 1} frames...")
        bpy.ops.render.render(animation=True)
        print("  Animation render complete")


def main():
    factions = ALL_FACTIONS if args.faction == "all" else [args.faction]
    for f in factions:
        process_faction(f)


if __name__ == "__main__":
    main()
