#!/usr/bin/env python3
"""Apply faction textures and lighting to the hangar scene.

Loads hangar.blend, assigns color + normal map textures per surface,
sets up faction-colored accent lights, and saves the result.

Usage:
    blender --background output/step2/hangar.blend --python scripts/step2c_apply_materials.py -- --faction hegemony
    blender --background output/step2/hangar.blend --python scripts/step2c_apply_materials.py -- --faction all

Output: output/step2/hangar_{faction}.blend + preview render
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
parser.add_argument("--preview", action="store_true", default=True,
                    help="Render a preview image (default: yes)")
parser.add_argument("--no-preview", dest="preview", action="store_false")
parser.add_argument("--samples", type=int, default=32,
                    help="Render samples for preview")
args = parser.parse_args(argv)

# --- Constants ---

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
WORKFLOW_DIR = os.path.join(SCRIPT_DIR, "..")
TEXTURE_DIR = os.path.join(WORKFLOW_DIR, "output", "step2", "textures")
OUTPUT_DIR = os.path.join(WORKFLOW_DIR, "output", "step2")

HANGAR_HEIGHT = 5.0
HANGAR_WIDTH = 8.0
HANGAR_LENGTH = 30.0

# Faction lighting and material config
# accent_color: RGB for accent lights (from ship sprite data)
# light_temp: color temperature feel for main overhead lights
# roughness: surface roughness
# metallic: metallic value
FACTION_CONFIG = {
    "hegemony": {
        "accent_color": (0.49, 0.32, 0.25),    # #7D5140 burnt orange
        "light_color": (1.0, 0.85, 0.65),       # warm amber
        "light_energy": 200,
        "accent_energy": 80,
        "roughness": 0.85,
        "metallic": 0.9,
    },
    "tritachyon": {
        "accent_color": (0.19, 0.47, 0.66),    # #3078A8 blue
        "light_color": (0.85, 0.92, 1.0),       # cool white
        "light_energy": 180,
        "accent_energy": 100,
        "roughness": 0.3,
        "metallic": 0.95,
    },
    "sindrian": {
        "accent_color": (0.70, 0.0, 0.47),     # #B40078 magenta
        "light_color": (0.95, 0.90, 0.85),      # neutral warm
        "light_energy": 160,
        "accent_energy": 70,
        "roughness": 0.6,
        "metallic": 0.9,
    },
    "pirates": {
        "accent_color": (0.75, 0.19, 0.19),    # #C03030 red
        "light_color": (1.0, 0.75, 0.55),       # dirty warm
        "light_energy": 120,
        "accent_energy": 60,
        "roughness": 0.95,
        "metallic": 0.7,
    },
    "luddic_church": {
        "accent_color": (0.19, 0.47, 0.09),    # #307818 forest green
        "light_color": (0.95, 0.98, 0.90),      # slightly green-white fluorescent
        "light_energy": 150,
        "accent_energy": 40,
        "roughness": 0.75,
        "metallic": 0.6,
    },
    "luddic_path": {
        "accent_color": (0.19, 0.28, 0.09),    # #304818 olive green
        "light_color": (0.85, 0.80, 0.50),      # sickly yellow-green
        "light_energy": 100,
        "accent_energy": 50,
        "roughness": 0.9,
        "metallic": 0.65,
    },
}

SURFACE_MAP = {
    "Floor": "floor",
    "Ceiling": "ceiling",
    "Wall_Left": "wall",
    "Wall_Right": "wall",
    "Wall_Back": "wall",
    "Wall_Front": "wall",
}

VARIANTS_COUNT = 4


def find_texture_variants(tex_dir, faction, surface):
    """Find all variant textures for a surface. Returns list of (color_path, normal_path)."""
    variants = []
    # v0 has no suffix for backward compat
    for v in range(20):
        suffix = f"_v{v}" if v > 0 else ""
        color = os.path.join(tex_dir, f"{faction}_{surface}{suffix}_color.png")
        normal = os.path.join(tex_dir, f"{faction}_{surface}{suffix}_normal.png")
        if os.path.exists(color):
            variants.append((color, normal if os.path.exists(normal) else None))
    if not variants:
        # Fallback: try old naming without variant suffix
        color = os.path.join(tex_dir, f"{faction}_{surface}_color.png")
        normal = os.path.join(tex_dir, f"{faction}_{surface}_normal.png")
        if os.path.exists(color):
            variants.append((color, normal if os.path.exists(normal) else None))
    return variants


def create_textured_material(name, color_path, normal_path, roughness, metallic):
    """Create a PBR material with color texture + normal map."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (600, 0)

    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (300, 0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])

    mapping = None
    if color_path and os.path.exists(color_path):
        tex_color = nodes.new("ShaderNodeTexImage")
        tex_color.location = (-300, 200)
        tex_color.image = bpy.data.images.load(color_path)
        tex_color.image.colorspace_settings.name = "sRGB"

        mapping = nodes.new("ShaderNodeMapping")
        mapping.location = (-600, 200)
        mapping.inputs["Scale"].default_value = (1.0, 1.0, 1.0)

        texcoord = nodes.new("ShaderNodeTexCoord")
        texcoord.location = (-800, 200)

        links.new(texcoord.outputs["UV"], mapping.inputs["Vector"])
        links.new(mapping.outputs["Vector"], tex_color.inputs["Vector"])
        links.new(tex_color.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (0.15, 0.13, 0.12, 1)

    if normal_path and os.path.exists(normal_path):
        tex_normal = nodes.new("ShaderNodeTexImage")
        tex_normal.location = (-300, -200)
        tex_normal.image = bpy.data.images.load(normal_path)
        tex_normal.image.colorspace_settings.name = "Non-Color"

        normal_map = nodes.new("ShaderNodeNormalMap")
        normal_map.location = (0, -200)
        normal_map.inputs["Strength"].default_value = 1.5

        if mapping:
            links.new(mapping.outputs["Vector"], tex_normal.inputs["Vector"])

        links.new(tex_normal.outputs["Color"], normal_map.inputs["Color"])
        links.new(normal_map.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def apply_faction_materials(faction):
    """Create materials for all texture variants and randomly assign to faces."""
    import random
    random.seed(42)

    config = FACTION_CONFIG[faction]
    tex_dir = os.path.join(TEXTURE_DIR, faction)

    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue

        surface = SURFACE_MAP.get(obj.name)
        if not surface:
            continue

        variants = find_texture_variants(tex_dir, faction, surface)
        if not variants:
            print(f"  WARNING: no textures found for {faction}/{surface}")
            continue

        # Clear existing materials
        obj.data.materials.clear()

        # Create a material for each variant
        mats = []
        for i, (color_path, normal_path) in enumerate(variants):
            mat_name = f"mat_{faction}_{obj.name}_v{i}"
            mat = create_textured_material(
                mat_name, color_path, normal_path,
                config["roughness"], config["metallic"]
            )
            obj.data.materials.append(mat)
            mats.append(mat)

        # Randomly assign variants to faces
        if len(mats) > 1:
            for poly in obj.data.polygons:
                poly.material_index = random.randint(0, len(mats) - 1)

        print(f"  {obj.name} -> {len(mats)} variants, {len(obj.data.polygons)} faces")


def setup_faction_lighting(faction):
    """Update lights to match faction colors."""
    config = FACTION_CONFIG[faction]

    # Remove existing lights
    for obj in list(bpy.data.objects):
        if obj.type == "LIGHT":
            bpy.data.objects.remove(obj, do_unlink=True)

    hangar_col = None
    for col in bpy.data.collections:
        if col.name == "Hangar":
            hangar_col = col
            break
    if not hangar_col:
        hangar_col = bpy.context.scene.collection

    # Overhead main lights (warm/cool per faction)
    num_main = 5
    for i in range(num_main):
        y = -HANGAR_LENGTH / 2 + (i + 0.5) * (HANGAR_LENGTH / num_main)
        light_data = bpy.data.lights.new(name=f"Main_{i}", type="AREA")
        light_data.energy = config["light_energy"]
        light_data.color = config["light_color"]
        light_data.size = 2.0
        light_data.shape = "RECTANGLE"
        light_data.size_y = 0.3
        light_obj = bpy.data.objects.new(f"Main_{i}", light_data)
        hangar_col.objects.link(light_obj)
        light_obj.location = (0, y, HANGAR_HEIGHT - 0.1)

    # Accent lights on walls (faction color)
    num_accent = 4
    hw = HANGAR_WIDTH / 2 - 0.1
    for i in range(num_accent):
        y = -HANGAR_LENGTH / 2 + (i + 0.5) * (HANGAR_LENGTH / num_accent)
        for side, x in [("L", -hw), ("R", hw)]:
            light_data = bpy.data.lights.new(name=f"Accent_{side}_{i}", type="POINT")
            light_data.energy = config["accent_energy"]
            light_data.color = config["accent_color"]
            light_data.shadow_soft_size = 0.5
            light_obj = bpy.data.objects.new(f"Accent_{side}_{i}", light_data)
            hangar_col.objects.link(light_obj)
            light_obj.location = (x, y, HANGAR_HEIGHT * 0.6)

    # Doorway backlight (dramatic rim)
    door_light = bpy.data.lights.new(name="Door_Backlight", type="AREA")
    door_light.energy = config["light_energy"] * 2
    door_light.color = config["light_color"]
    door_light.size = 3.0
    door_obj = bpy.data.objects.new("Door_Backlight", door_light)
    hangar_col.objects.link(door_obj)
    door_obj.location = (0, HANGAR_LENGTH / 2 + 2, HANGAR_HEIGHT * 0.6)
    door_obj.rotation_euler = (math.radians(90), 0, 0)

    print(f"  Placed {num_main} main + {num_accent * 2} accent + 1 door light")


def setup_render():
    """Configure render settings."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080


def render_preview(faction):
    """Quick preview render."""
    scene = bpy.context.scene
    scene.cycles.samples = args.samples
    preview_path = os.path.join(OUTPUT_DIR, f"hangar_{faction}_preview.png")
    scene.render.filepath = preview_path
    bpy.ops.render.render(write_still=True)
    print(f"  Preview: {preview_path}")


def process_faction(faction):
    """Full setup for one faction."""
    print(f"\n=== {faction} ===")

    # Reload base hangar
    blend_path = os.path.join(OUTPUT_DIR, "hangar.blend")
    bpy.ops.wm.open_mainfile(filepath=blend_path)

    apply_faction_materials(faction)
    setup_faction_lighting(faction)
    setup_render()

    # Save faction-specific blend
    faction_blend = os.path.join(OUTPUT_DIR, f"hangar_{faction}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=faction_blend)
    print(f"  Saved: {faction_blend}")

    if args.preview:
        render_preview(faction)


def main():
    if args.faction == "all":
        for faction in FACTION_CONFIG:
            process_faction(faction)
    else:
        process_faction(args.faction)


if __name__ == "__main__":
    main()
