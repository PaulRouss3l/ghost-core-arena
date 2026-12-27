import bpy

for obj in bpy.data.objects:
    if obj.type == 'ARMATURE':
        print(f"\n=== {obj.name} ({len(obj.data.bones)} bones) ===")
        for bone in obj.data.bones:
            parent = bone.parent.name if bone.parent else "ROOT"
            print(f"  {bone.name}  <-  {parent}")
