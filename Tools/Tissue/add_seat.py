"""Add the soft seat shapes to a character in Blender, ready for UAfterformComponent::AddSeat.

Select the body and any tight clothing, with the armature active, facing -Y in the bind pose, then run this in
Blender's text editor. Or call it from your own export script:

    import add_seat
    add_seat.add_seat([body, leggings], armature)

Every mesh gets the same 16 shape keys: SeatL, SeatR, LegL and LegR with X, Y and Z, and a Crease and a Stretch for
each side. Works in metres or centimetres, whatever the scene is set to. Import with morph targets on and normals set to Compute, or folds move without changing their shading.
"""
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seat_shapes  # noqa: E402

SPAN = 4.0  # cm at a key value of 1; the component expects the same


def unit():
    """Centimetres in one Blender unit."""
    return bpy.context.scene.unit_settings.scale_length * 100


def points(ob):
    """Bind pose in cm, X lateral, Y forward, Z up."""
    keys = ob.data.shape_keys
    source = keys.key_blocks[0].data if keys else ob.data.vertices
    co = np.empty(len(source) * 3, "f")
    source.foreach_get("co", co)
    m = np.array(ob.matrix_world)
    world = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    return world * (1, -1, 1) * unit()


def add_seat(meshes, armature, thighs=("thigh_l", "thigh_r"), depth=1.2):
    """Depth is how deep the crease gets in cm. Returns the height found for the crease on each side."""
    missing = [n for n in thighs if n not in armature.data.bones]
    if missing:
        raise ValueError("Bones not found: " + ", ".join(missing))
    rest = {ob: points(ob) for ob in meshes}
    outer = np.concatenate(list(rest.values()))
    folds = []
    for bone, tag in zip(thighs, "LR"):
        hip = np.array(armature.matrix_world @ armature.data.bones[bone].head_local) * (1, -1, 1) * unit()
        side = 1 if hip[0] > 0 else -1
        fold = seat_shapes.fold_height(outer, hip)
        folds.append(fold)
        for ob, p in rest.items():
            s = seat_shapes.seat(p, hip, side, fold, depth)
            moves = {f"Seat{tag}Crease": s["Crease"], f"Seat{tag}Stretch": s["Stretch"]}
            for part, weight in (("Seat", s["Seat"]), ("Leg", s["Thigh"])):
                for k, axis in enumerate("XYZ"):
                    moves[part + tag + axis] = np.outer(weight * SPAN, np.eye(3)[k])
            back = np.linalg.inv(np.array(ob.matrix_world)[:3, :3]).T
            if not ob.data.shape_keys:
                ob.shape_key_add(name="Basis", from_mix=False)
            base = np.empty(len(p) * 3, "f")
            ob.data.shape_keys.key_blocks[0].data.foreach_get("co", base)
            for name, move in moves.items():
                key = ob.data.shape_keys.key_blocks.get(name) or ob.shape_key_add(name=name, from_mix=False)
                local = (move * (1, -1, 1) / unit()) @ back
                key.data.foreach_set("co", (base + local.ravel()).astype("f"))
                key.slider_min, key.value = -1, 0
    return folds


if __name__ == "__main__":
    rig = bpy.context.object
    if rig is None or rig.type != "ARMATURE":
        raise SystemExit("Select the meshes, then the armature last")
    chosen = [o for o in bpy.context.selected_objects if o.type == "MESH"]
    print("Crease height from the hip joint, cm:", add_seat(chosen, rig))
