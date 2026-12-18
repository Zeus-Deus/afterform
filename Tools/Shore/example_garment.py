"""Make an editable, rigged TideCape.blend and its exported patterns in a new folder.

blender -b --factory-startup --python-exit-code 1 -P Tools/Shore/example_garment.py -- Saved/Shore/ArtistTest/Cape
"""

from math import cos, exp, sin, tau
from pathlib import Path
import sys

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from export_garment import export_object


# Metres, facing -Y. The two front columns are physically open; the back is welded.
COLUMNS, ROWS = 48, 18
STRIDE = COLUMNS + 1


def make_rig():
    arm = bpy.data.armatures.new("CapeRig")
    rig = bpy.data.objects.new(arm.name, arm)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    rig.show_in_front = True
    arm.display_type = "STICK"
    bpy.ops.object.mode_set(mode="EDIT")
    spine = arm.edit_bones.new("spine")
    spine.head, spine.tail = (0, 0, 0.90), (0, 0, 1.24)
    chest = arm.edit_bones.new("chest")
    chest.head, chest.tail = spine.tail, (0, 0, 1.56)
    chest.parent = spine
    chest.use_connect = True
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.select_set(False)
    return rig


def point(row, col):
    t, angle = row / ROWS, tau * col / COLUMNS
    # Rounded shoulders, progressively deeper folds and a longer tail behind.
    shoulder = 1 - exp(-10 * t)
    fold = t * (0.014 * cos(10 * angle) + 0.008 * cos(6 * angle))
    x = (0.10 + 0.155 * shoulder + 0.11 * t + fold) * sin(angle)
    # This independent two-bone garment is also fitted to the example wearer's
    # reference pose. Leave extra ease at the front for the base training suit.
    y = -(0.088 + 0.060 * shoulder + 0.085 * t + fold) * cos(angle) - 0.028 - 0.018 * shoulder
    z = 1.496 - 0.022 * cos(angle) * (1 - t) - t * (0.55 - 0.10 * cos(angle))
    if col in (0, COLUMNS):
        x = 0.0006 if col == 0 else -0.0006
    return x, y, z


def make_cape(rig):
    points = [point(r, c) for r in range(ROWS + 1) for c in range(STRIDE)]
    faces = []
    for r in range(ROWS):
        for c in range(COLUMNS):
            i = r * STRIDE + c
            faces.append((i, i + STRIDE, i + STRIDE + 1, i + 1))
    mesh = bpy.data.meshes.new("TideCape")
    mesh.from_pydata(points, [], faces)
    mesh.update()
    cape = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.collection.objects.link(cape)
    cape.parent = rig
    cape.modifiers.new("Follow rig", "ARMATURE").object = rig
    wool = bpy.data.materials.new("Deep teal wool")
    wool.diffuse_color = (0.025, 0.19, 0.21, 1)
    wool.roughness = 0.88
    mesh.materials.append(wool)

    # Left/right pattern pieces share a row of vertices down the centre back.
    uv = mesh.uv_layers.new(name="Cloth")
    for face in mesh.polygons:
        face.use_smooth = True
        island = int(face.index % COLUMNS >= COLUMNS // 2)
        for loop in face.loop_indices:
            row, col = divmod(mesh.loops[loop].vertex_index, STRIDE)
            uv.data[loop].uv = (0.02 + 0.92 * col / COLUMNS + 0.04 * island, 0.98 - 0.96 * row / ROWS)
    for edge in mesh.edges:
        edge.use_seam = all(i % STRIDE == COLUMNS // 2 for i in edge.vertices)

    spine, chest, pins, left, right = [
        cape.vertex_groups.new(name=name) for name in ("spine", "chest", "AF_Pin", "AF_SeamA", "AF_SeamB")
    ]
    for row in range(ROWS + 1):
        start = row * STRIDE
        band = list(range(start, start + STRIDE))
        weight = min(1.0, max(0.0, (row - 5) / 8))
        spine.add(band, weight, "REPLACE")
        chest.add(band, 1 - weight, "REPLACE")
        # Full pins around the neck and shoulders, feathered down to free fabric.
        # Leave the centre-front closure movable right up to the collar.
        if row < 5:
            pins.add(band[3:-3], (1.0, 1.0, 0.65, 0.3, 0.1)[row], "REPLACE")
        left.add([band[0]], 1.0, "REPLACE")
        right.add([band[-1]], 1.0, "REPLACE")
    # Paint response slots and clearance independently from the UV map.
    mesh.attributes.new("AF_Region", "INT", "POINT")
    mesh.attributes.new("AF_Gap", "FLOAT", "POINT")
    mesh.attributes.new("AF_Travel", "FLOAT", "POINT")
    for i, (x, y, z) in enumerate(points):
        front = y < -0.09 and abs(x) < 0.15
        zone = (0 if x > 0 else 1) if z > 1.16 else 2
        mesh.attributes["AF_Region"].data[i].value = zone if front and z < 1.37 else -1
        mesh.attributes["AF_Gap"].data[i].value = 1.3 + 2.4 * min(1.0, (i // STRIDE) / ROWS)
        mesh.attributes["AF_Travel"].data[i].value = 16.0
    cape.vertex_groups.active_index = pins.index
    bpy.context.view_layer.objects.active = cape
    cape.select_set(True)
    bpy.context.view_layer.update()
    return cape


def generate(folder):
    if not bpy.app.background or bpy.data.filepath:
        raise ValueError("Run in a fresh background Blender, without an input .blend")
    folder.mkdir(parents=True, exist_ok=True)
    source = folder / "TideCape.blend"
    if any(source.with_suffix(ext).exists() for ext in (".blend", ".afw", ".afu")):
        raise ValueError("Choose a new folder to avoid overwriting your cape")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    cape = make_cape(make_rig())
    # Even factory-startup saves the last file-browser location in fixed-width
    # fields. Clear the complete buffer before saving a distributable example.
    for screen in bpy.data.screens:
        for area in screen.areas:
            for space in area.spaces:
                params = getattr(space, "params", None)
                if space.type == "FILE_BROWSER" and params is not None:
                    params.directory = b"/" * 127
                    params.directory = b"//"
    bpy.ops.wm.save_as_mainfile(filepath=str(source), check_existing=False, relative_remap=False)
    export_object(cape, source.with_suffix(".afw"))


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    if len(args) != 1:
        raise ValueError("Expected -- output-directory")
    generate(Path(args[0]).resolve())
