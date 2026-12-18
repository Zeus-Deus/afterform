"""Make the closed, ready-to-split Crew.blend teaching mesh from the TideCape source.

blender -b --factory-startup --disable-autoexec --python-exit-code 1 SourceArt/Shore/TideCape.blend -P Tools/Shore/closed_example.py -- Saved/Shore/Crew.blend
"""

from pathlib import Path
import sys
import bpy, bmesh
from mathutils import Quaternion, Vector


def make_closed(out):
    if not bpy.app.background or Path(bpy.data.filepath).name != "TideCape.blend":
        raise ValueError("Run in a new background Blender process with TideCape.blend")
    if out.exists() or out.suffix != ".blend":
        raise ValueError("Specify a fresh .blend destination")
    out.parent.mkdir(parents=True, exist_ok=True)
    obj = bpy.data.objects["TideCape"]
    ctx = bpy.context
    if ctx.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    ctx.view_layer.objects.active = obj
    for key in ("AF_SeamA", "AF_SeamB", "AF_Pin"):
        obj.vertex_groups.remove(obj.vertex_groups[key])
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    if len(bm.verts) != 931:
        raise ValueError("Use the unmodified example mesh")
    for row in range(19):
        bm.verts[row * 49].co.x = bm.verts[row * 49 + 48].co.x = 0
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.00001)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    obj.name = "Crew"
    obj.data.name = "Closed cape"
    assert len(obj.data.vertices) == 912 and len(obj.data.polygons) == 864
    anchor = obj.vertex_groups.new(name="AF_Pin")
    anchor.add([v.index for v in obj.data.vertices if v.co.z > 1.464 and abs(v.co.x) > 0.04], 1.0, "REPLACE")
    obj.vertex_groups.active_index = anchor.index
    obj.find_armature().hide_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="EDGE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(obj.data)
    path = [e for e in bm.edges if all(abs(v.co.x) < 0.00001 and v.co.y < -0.08 for v in e.verts)]
    if len(path) != 18:
        raise ValueError("Expected the original eighteen front edges")
    for e in path:
        e.select_set(True)
    bmesh.update_edit_mesh(obj.data)
    for screen in bpy.data.screens:
        for area in screen.areas:
            for space in area.spaces:
                params = getattr(space, "params", None)
                if space.type == "FILE_BROWSER" and params is not None:
                    params.directory = b"/" * 127
                    params.directory = b"//"
                if space.type == "VIEW_3D":
                    space.overlay.show_floor = False
                    space.overlay.show_axis_x = False
                    space.overlay.show_axis_y = False
                    space.overlay.show_cursor = False
                    space.overlay.show_relationship_lines = False
                    space.overlay.show_stats = True
                    space.overlay.show_text = True
                    space.shading.type = "SOLID"
                    space.shading.color_type = "MATERIAL"
                    space.shading.show_cavity = True
                    space.region_3d.view_rotation = Quaternion(Vector((0, 0, 1)), 0.23) @ Quaternion(
                        Vector((1, 0, 0)), 1.44
                    )
                    space.region_3d.view_location = Vector((0.12, 0, 1.235))
                    space.region_3d.view_perspective = "ORTHO"
                    space.region_3d.view_distance = 1.18
                    space.show_region_ui = True
                    space.show_region_toolbar = False
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True, check_existing=False, relative_remap=False)
    bpy.ops.object.mode_set(mode="OBJECT")  # Release edit buffers after saving the selected path.
    print("Saved a closed copy, ready for Make Opening on Copy")


if __name__ == "__main__":
    make_closed(Path(sys.argv[sys.argv.index("--") + 1]).resolve())
