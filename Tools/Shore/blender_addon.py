"""Afterform Garment Tools for an artist's existing fitted mesh."""

bl_info = {
    "name": "Afterform Garment Tools",
    "author": "Afterform",
    "version": (0, 7, 0),
    "blender": (5, 0, 0),
    "location": "3D Viewport > Sidebar > Afterform",
    "description": "Paint anchors, make a seam on a copy, and export a rigged garment to Unreal",
    "category": "Import-Export",
}

from pathlib import Path
import bpy
import bmesh
from bpy_extras.io_utils import ExportHelper
from .export_garment import export_object


def trace(edges, reverse):
    """One directed chain of consistently wound manifold edges. Never guess a branch."""
    if not edges:
        raise ValueError("Select a continuous row of edges from one boundary to another")
    links = {}
    for edge in edges:
        if not edge.is_manifold or not edge.is_contiguous:
            raise ValueError("Select interior edges with two faces and consistent outside normals")
        for v in edge.verts:
            links.setdefault(v, []).append(edge)
    ends = [v for v, a in links.items() if len(a) == 1]
    if len(ends) != 2 or any(len(a) > 2 for a in links.values()):
        raise ValueError("Select one open chain without loops or branches")
    if any(v.is_boundary != (v in ends) for v in links):
        raise ValueError("Start and end on a garment boundary, e.g. the collar and hem")
    if any(not v.is_manifold for v in links):
        raise ValueError("Repair non-manifold vertices along the opening")
    current = max(ends, key=lambda v: (v.co.z, -v.index))
    if reverse:
        current = ends[0] if current == ends[1] else ends[1]
    order = [current]
    previous = None
    chain = []
    while True:
        choices = [edge for edge in links[current] if edge != previous]
        if not choices:
            break
        previous = choices[0]
        chain.append(previous)
        current = previous.other_vert(current)
        order.append(current)
    if len(chain) != len(edges):
        raise ValueError("Disconnected selection: use one open chain")
    return chain, order


def split_copy(obj, reverse=False):
    """Edit detached data only. Face winding gives a stable side even for a curved zip."""
    if obj.data.shape_keys:
        raise ValueError("Apply shape keys to a working copy before cutting its topology")
    if any(k in obj.vertex_groups for k in ("AF_SeamA", "AF_SeamB")) or obj.data.attributes.get("AF_Order"):
        raise ValueError("Use the original closed mesh. This object already has a closure")
    if obj.data.attributes.get("_AF_SOURCE"):
        raise ValueError("Remove the conflicting _AF_SOURCE attribute")
    editable = bmesh.from_edit_mesh(obj.data)
    editable.verts.index_update()
    editable.edges.index_update()
    ids = {e.index for e in editable.edges if e.select}
    bm = editable.copy()
    try:
        # Creating a custom layer re-allocates BMVerts. Acquire all handles afterwards.
        tag = bm.verts.layers.int.new("_AF_SOURCE")
        bm.verts.index_update()
        bm.edges.index_update()
        chain, order = trace([e for e in bm.edges if e.index in ids], reverse)
        n = len(bm.verts)
        if n + len(order) > 65535:
            raise ValueError("Use a smaller simulation mesh (65,535 vertices maximum)")
        # Store a per-corner side ID before splitting. Both loops of a physical opening
        # must retain adjacent faces; cloning only the vertices would create loose points.

        for i, v in enumerate(bm.verts):
            v[tag] = i
        refs = []
        for i, edge in enumerate(chain):
            a, b = order[i : i + 2]
            side = next(loop for loop in edge.link_loops if loop.vert == a)
            other = next(loop for loop in edge.link_loops if loop.vert == b)
            refs.append((side.face, other.face, a[tag], b[tag]))
        bmesh.ops.split_edges(bm, edges=chain)
        bm.verts.index_update()
        if len(bm.verts) != n + len(order):
            raise ValueError("Unexpected cut topology; use a single layer of faces")
        ab = [[], []]
        for start, (face_a, face_b, old_a, old_b) in enumerate(refs):
            for k, face in enumerate((face_a, face_b)):
                current = {v[tag]: v.index for v in face.verts}
                if start and ab[k][-1] != current[old_a]:
                    raise ValueError("Normals switch sides along the closure")
                if not start:
                    ab[k].append(current[old_a])
                ab[k].append(current[old_b])
        if len(set(ab[0] + ab[1])) != len(order) * 2:
            raise ValueError("The selected edges did not open cleanly")
        bm.verts.layers.int.remove(tag)
        bm.normal_update()
        obj.update_from_editmode()
        result = obj.copy()
        result.data = obj.data.copy()
        try:
            bm.to_mesh(result.data)
            result.data.update()
            result.name = obj.name + "_AF"
            result.data.name = result.name
            rank = result.data.attributes.new("AF_Order", "FLOAT", "POINT")
            for side, nodes in zip(("AF_SeamA", "AF_SeamB"), ab):
                result.vertex_groups.new(name=side).add(nodes, 1.0, "REPLACE")
                for i, vid in enumerate(nodes):
                    rank.data[vid].value = i
            pins = result.vertex_groups.get("AF_Pin")
            if pins:
                pins.remove(ab[0] + ab[1])
            result.hide_render = True
            return result, len(ab[0])
        except Exception:
            mesh = result.data
            bpy.data.objects.remove(result, do_unlink=True)
            if not mesh.users:
                bpy.data.meshes.remove(mesh)
            raise
    finally:
        bm.free()


class AFTERFORM_OT_mark_pins(bpy.types.Operator):
    bl_idname = "afterform.mark_pins"
    bl_label = "Pin Selected"
    bl_options = {"REGISTER", "UNDO"}
    bl_description = (
        "Set the simulation attachment strength on selected vertices; the opening should stay free"
    )
    weight: bpy.props.FloatProperty(name="Pin weight", default=1.0, min=0.0, max=1.0)

    @classmethod
    def poll(cls, c):
        return c.mode == "EDIT_MESH" and c.edit_object is not None and len(c.objects_in_mode) == 1

    def execute(self, c):
        obj = c.edit_object
        bm = bmesh.from_edit_mesh(obj.data)
        if not any(v.select for v in bm.verts):
            self.report({"WARNING"}, "Select some attachment vertices")
            return {"CANCELLED"}
        group = obj.vertex_groups.get("AF_Pin") or obj.vertex_groups.new(name="AF_Pin")
        layer = bm.verts.layers.deform.verify()
        for v in bm.verts:
            if v.select:
                v[layer][group.index] = self.weight
        bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)
        return {"FINISHED"}


class AFTERFORM_OT_make_opening(bpy.types.Operator):
    bl_idname = "afterform.make_opening"
    bl_label = "Make Opening on Copy"
    bl_options = {"REGISTER", "UNDO"}
    bl_description = (
        "Split the selected edge chain on a new mesh, mark both sides, and leave the source intact"
    )
    reverse: bpy.props.BoolProperty(
        name="Reverse order",
        default=False,
        description="Start at the other end instead of the higher endpoint",
    )

    @classmethod
    def poll(cls, c):
        return c.mode == "EDIT_MESH" and c.edit_object is not None and len(c.objects_in_mode) == 1

    def execute(self, c):
        obj = c.edit_object
        try:
            duplicate, count = split_copy(obj, self.reverse)
        except (ValueError, RuntimeError) as err:
            self.report({"ERROR"}, str(err))
            return {"CANCELLED"}
        bpy.ops.object.mode_set(mode="OBJECT")
        c.collection.objects.link(duplicate)
        obj.select_set(False)
        obj.hide_set(True)
        c.view_layer.objects.active = duplicate
        duplicate.hide_set(False)
        duplicate.select_set(True)
        self.report({"INFO"}, f"{count} stitch pairs on {duplicate.name}; source hidden in this view layer")
        return {"FINISHED"}


class AFTERFORM_OT_export_garment(bpy.types.Operator, ExportHelper):
    bl_idname = "afterform.export_garment"
    bl_label = "Export Garment"
    filename_ext = ".afw"
    bl_description = (
        "Write a pattern, plus a corner UV file when needed, to your project Content/Motion directory"
    )
    filter_glob: bpy.props.StringProperty(default="*.afw", options={"HIDDEN"})

    @classmethod
    def poll(cls, c):
        return c.mode == "OBJECT" and c.object and c.object.type == "MESH"

    def execute(self, c):
        path = Path(bpy.path.abspath(self.filepath))
        if (
            not 0 < len(path.stem) <= 64
            or not path.stem.isascii()
            or not all(ch.isalnum() or ch in "_-" for ch in path.stem)
        ):
            self.report({"ERROR"}, "Use a name with 1–64 letters, digits, underscores or hyphens")
            return {"CANCELLED"}
        try:
            export_object(c.object, path)
        except (ValueError, OSError, RuntimeError, OverflowError) as err:
            self.report({"ERROR"}, str(err))
            return {"CANCELLED"}
        self.report(
            {"INFO"},
            "Exported " + path.name + (" and corner UVs" if path.with_suffix(".afu").exists() else ""),
        )
        return {"FINISHED"}


class AFTERFORM_PT_garment(bpy.types.Panel):
    bl_label = "Garment"
    bl_idname = "AFTERFORM_PT_garment"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Afterform"

    def draw(self, c):
        ui = self.layout
        obj = c.object
        if not obj or obj.type != "MESH":
            ui.label(text="Select a fitted garment mesh.")
            return
        ui.label(text=obj.name, icon="MESH_DATA")
        ui.label(text="1   Attach to the wearer")
        ui.label(text="Select anchors in Edit Mode.")
        row = ui.row(align=True)
        row.operator("afterform.mark_pins", text="Pin")
        row.operator("afterform.mark_pins", text="Free").weight = 0.0
        ui.separator()
        ui.label(text="2   Optional front opening")
        ui.label(text="Select edges: collar to hem.")
        ui.operator("afterform.make_opening", icon="MOD_EDGESPLIT")
        ui.separator()
        ui.label(text="3   Export in Object Mode")
        for ready, label in ((obj.find_armature(), "Armature"), ("AF_Pin" in obj.vertex_groups, "Pin group")):
            ui.label(text=label, icon="CHECKMARK" if ready else "ERROR")
        if "AF_SeamA" in obj.vertex_groups:
            ui.label(text="Paired closure", icon="MOD_CLOTH")
        op = ui.operator("afterform.export_garment", text="Export .afw", icon="EXPORT")
        op.filepath = "".join(ch if ch.isascii() and ch.isalnum() else "_" for ch in obj.name)[:64] + ".afw"


_CLASSES = (
    AFTERFORM_OT_mark_pins,
    AFTERFORM_OT_make_opening,
    AFTERFORM_OT_export_garment,
    AFTERFORM_PT_garment,
)


def register():
    for cls in _CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(_CLASSES):
        bpy.utils.unregister_class(cls)
