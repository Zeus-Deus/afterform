"""Run in Blender: the seat shapes keep their size in metre and centimetre scenes and match on body and clothing.

blender -b --factory-startup --python-exit-code 1 --python Tests/test_add_seat.py
"""
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Tools" / "Tissue"))
import add_seat  # noqa: E402

NAMES = {a + s + b for s in "LR" for a, ends in (("Seat", "XYZ"), ("Leg", "XYZ")) for b in ends}
NAMES |= {f"Seat{s}{k}" for s in "LR" for k in ("Crease", "Stretch")}


def build(cm):
    """A block of points around both hips and a rig, facing -Y. cm is one Blender unit in centimetres."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.scale_length = cm / 100
    data = bpy.data.armatures.new("rig")
    rig = bpy.data.objects.new("rig", data)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, x in (("thigh_l", 10), ("thigh_r", -10)):
        bone = data.edit_bones.new(name)
        bone.head, bone.tail = (x / cm, 0, 84 / cm), (x / cm, 0, 44 / cm)
    bpy.ops.object.mode_set(mode="OBJECT")
    p = np.mgrid[-20:21:2, -8:17:2, 54:101:2].reshape(3, -1).T.astype(float)
    out = []
    for name in ("body", "clothes"):
        mesh = bpy.data.meshes.new(name)
        ob = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        if name == "clothes":  # a turned and scaled object must not turn or scale the shapes
            ob.rotation_euler, ob.scale = (0, 0, 0.7), (2, 2, 2)
        bpy.context.view_layer.update()
        back = ob.matrix_world.inverted()
        mesh.from_pydata([back @ Vector(q / cm) for q in p], [], [])
        out.append(ob)
    add_seat.add_seat(out, rig)
    return out


def moves(ob, cm):
    turn = np.array(ob.matrix_world)[:3, :3]
    keys = ob.data.shape_keys.key_blocks
    read = lambda k: np.array([v.co for v in k.data]) @ turn.T * cm  # noqa: E731
    return {k.name: read(k) - read(keys[0]) for k in keys[1:]}


metres, centimetres = ({o.name: moves(o, cm) for o in build(cm)} for cm in (100, 1))
for found in (metres, centimetres):
    assert set(found["body"]) == NAMES
for name in NAMES:
    for ob in ("body", "clothes"):
        np.testing.assert_allclose(metres[ob][name], centimetres["body"][name], atol=2e-3, err_msg=name)
full = metres["body"]
assert 3 < full["SeatLX"][:, 0].max() <= 4.001 and full["SeatLY"][:, 1].min() < -3 and full["SeatLZ"][:, 2].max() > 3
print("PASS seat shapes: 16 keys, same size in metres and centimetres, same on body and clothes")
