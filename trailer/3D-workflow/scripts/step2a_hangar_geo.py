#!/usr/bin/env python3
"""Create a parametric hangar corridor in Blender.

Run headless:
    blender --background --python scripts/step2a_hangar_geo.py

Or paste in Blender's Scripting tab and hit Run.

Output: output/step2/hangar.blend
"""

import bpy
import bmesh
import os
from mathutils import Vector

# --- Parameters (tweak these) ---

HANGAR_LENGTH = 30.0   # meters, depth into screen
HANGAR_WIDTH = 8.0     # meters, side to side
HANGAR_HEIGHT = 5.0    # meters, floor to ceiling
WALL_THICKNESS = 0.3   # meters

# Panel detail: subdivide walls into panels for UV tiling
PANELS_X = 6           # panels along width (floor/ceiling)
PANELS_Y = 10          # panels along length (floor/ceiling/walls)
PANELS_Z = 3           # panels along height (walls)

# Door opening at far end
DOOR_WIDTH = 4.0
DOOR_HEIGHT = 4.0

# Output
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in dir() else "."
OUTPUT_DIR = os.path.join(SCRIPT_DIR, "..", "output", "step2")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for col in bpy.data.collections:
        bpy.data.collections.remove(col)


def create_collection(name):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def make_plane(name, size_x, size_y, subdivs_x, subdivs_y, location, rotation, collection):
    """Create a subdivided plane with proper UVs."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)

    bm = bmesh.new()

    # Create subdivided grid
    bmesh.ops.create_grid(
        bm,
        x_segments=subdivs_x,
        y_segments=subdivs_y,
        size=1.0
    )

    # Scale to desired dimensions
    for v in bm.verts:
        v.co.x *= size_x / 2
        v.co.y *= size_y / 2

    # UV unwrap: simple planar projection with tiling
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for face in bm.faces:
        for loop in face.loops:
            uv = loop[uv_layer]
            # Map vertex position to UV, 1 UV unit = 1 meter (tileable)
            uv.uv.x = loop.vert.co.x / 2.0 + 0.5 * (size_x / 2.0)
            uv.uv.y = loop.vert.co.y / 2.0 + 0.5 * (size_y / 2.0)

    bm.to_mesh(mesh)
    bm.free()

    obj.location = location
    obj.rotation_euler = rotation

    return obj


def create_hangar(collection):
    """Build the hangar corridor from planes."""
    hw = HANGAR_WIDTH / 2
    hl = HANGAR_LENGTH / 2

    # Floor
    floor = make_plane(
        "Floor", HANGAR_WIDTH, HANGAR_LENGTH,
        PANELS_X, PANELS_Y,
        location=(0, 0, 0),
        rotation=(0, 0, 0),
        collection=collection
    )

    # Ceiling
    ceiling = make_plane(
        "Ceiling", HANGAR_WIDTH, HANGAR_LENGTH,
        PANELS_X, PANELS_Y,
        location=(0, 0, HANGAR_HEIGHT),
        rotation=(0, 0, 0),
        collection=collection
    )

    # Left wall
    left_wall = make_plane(
        "Wall_Left", HANGAR_HEIGHT, HANGAR_LENGTH,
        PANELS_Z, PANELS_Y,
        location=(-hw, 0, HANGAR_HEIGHT / 2),
        rotation=(0, 1.5708, 0),  # 90 degrees around Y
        collection=collection
    )

    # Right wall
    right_wall = make_plane(
        "Wall_Right", HANGAR_HEIGHT, HANGAR_LENGTH,
        PANELS_Z, PANELS_Y,
        location=(hw, 0, HANGAR_HEIGHT / 2),
        rotation=(0, -1.5708, 0),
        collection=collection
    )

    # Back wall (near camera, behind the character)
    back_wall = make_plane(
        "Wall_Back", HANGAR_WIDTH, HANGAR_HEIGHT,
        PANELS_X, PANELS_Z,
        location=(0, -hl, HANGAR_HEIGHT / 2),
        rotation=(1.5708, 0, 0),  # 90 degrees around X
        collection=collection
    )

    # Front wall with door opening
    # Create as a full wall, then cut the door hole
    front_mesh = bpy.data.meshes.new("Wall_Front")
    front_obj = bpy.data.objects.new("Wall_Front", front_mesh)
    collection.objects.link(front_obj)

    bm = bmesh.new()

    dw = DOOR_WIDTH / 2
    dh = DOOR_HEIGHT
    w = HANGAR_WIDTH / 2
    h = HANGAR_HEIGHT

    # Front wall as an L-shape around the door (4 quads)
    # Left of door
    verts_left = [
        bm.verts.new((-w, 0, 0)),
        bm.verts.new((-dw, 0, 0)),
        bm.verts.new((-dw, 0, h)),
        bm.verts.new((-w, 0, h)),
    ]
    bm.faces.new(verts_left)

    # Right of door
    verts_right = [
        bm.verts.new((dw, 0, 0)),
        bm.verts.new((w, 0, 0)),
        bm.verts.new((w, 0, h)),
        bm.verts.new((dw, 0, h)),
    ]
    bm.faces.new(verts_right)

    # Above door
    verts_top = [
        bm.verts.new((-dw, 0, dh)),
        bm.verts.new((dw, 0, dh)),
        bm.verts.new((dw, 0, h)),
        bm.verts.new((-dw, 0, h)),
    ]
    bm.faces.new(verts_top)

    # UV layer
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for face in bm.faces:
        for loop in face.loops:
            uv = loop[uv_layer]
            uv.uv.x = (loop.vert.co.x + w) / HANGAR_WIDTH
            uv.uv.y = loop.vert.co.z / h

    bm.to_mesh(front_mesh)
    bm.free()

    front_obj.location = (0, hl, 0)

    return [floor, ceiling, left_wall, right_wall, back_wall, front_obj]


def create_placeholder_materials(objects):
    """Assign placeholder materials so each surface is identifiable."""
    colors = {
        "Floor": (0.15, 0.13, 0.12, 1),      # dark metal
        "Ceiling": (0.12, 0.11, 0.10, 1),     # slightly darker
        "Wall_Left": (0.18, 0.16, 0.15, 1),   # medium dark
        "Wall_Right": (0.18, 0.16, 0.15, 1),
        "Wall_Back": (0.18, 0.16, 0.15, 1),
        "Wall_Front": (0.18, 0.16, 0.15, 1),
    }
    for obj in objects:
        mat = bpy.data.materials.new(name=f"mat_{obj.name}")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes["Principled BSDF"]
        base_color = colors.get(obj.name, (0.15, 0.14, 0.13, 1))
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Roughness"].default_value = 0.8
        bsdf.inputs["Metallic"].default_value = 0.9
        obj.data.materials.append(mat)


def setup_camera():
    """Place camera at the near end of the corridor, eye-level."""
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 35  # mm
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)

    # Position: near the back wall, eye level (~1.6m), looking down corridor
    cam_obj.location = (0, -HANGAR_LENGTH / 2 + 2, 1.6)
    cam_obj.rotation_euler = (1.5708, 0, 0)  # look forward (+Y)

    bpy.context.scene.camera = cam_obj
    return cam_obj


def setup_lights(collection):
    """Add basic overhead lighting."""
    lights = []
    # Overhead strip lights along the corridor
    num_lights = 5
    for i in range(num_lights):
        y = -HANGAR_LENGTH / 2 + (i + 0.5) * (HANGAR_LENGTH / num_lights)
        light_data = bpy.data.lights.new(name=f"Light_{i}", type='AREA')
        light_data.energy = 200
        light_data.color = (1.0, 0.9, 0.8)  # warm white
        light_data.size = 2.0
        light_obj = bpy.data.objects.new(f"Light_{i}", light_data)
        collection.objects.link(light_obj)
        light_obj.location = (0, y, HANGAR_HEIGHT - 0.1)
        light_obj.rotation_euler = (0, 0, 0)
        lights.append(light_obj)

    return lights


def setup_render():
    """Configure render settings."""
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'GPU'
    scene.cycles.samples = 64
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.film_transparent = False


def main():
    print("=== Creating hangar geometry ===")

    clear_scene()

    hangar_col = create_collection("Hangar")

    objects = create_hangar(hangar_col)
    print(f"Created {len(objects)} objects")

    create_placeholder_materials(objects)
    print("Assigned placeholder materials")

    cam = setup_camera()
    print(f"Camera at {cam.location}")

    lights = setup_lights(hangar_col)
    print(f"Placed {len(lights)} lights")

    setup_render()

    # Save blend file
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    blend_path = os.path.join(OUTPUT_DIR, "hangar.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print(f"Saved: {blend_path}")

    # Quick test render
    preview_path = os.path.join(OUTPUT_DIR, "hangar_preview.png")
    scene = bpy.context.scene
    scene.render.filepath = preview_path
    scene.cycles.samples = 16  # fast preview
    bpy.ops.render.render(write_still=True)
    print(f"Preview render: {preview_path}")


if __name__ == "__main__":
    main()
