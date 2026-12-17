"""Read CC0 character data from MPFB in an isolated Blender profile. No global user config changes."""

from pathlib import Path
import sys, os, math, json
import numpy as np
import bpy as b
from mathutils import Vector
from bl_ext.user_default.mpfb.services.humanservice import HumanService as H
from bl_ext.user_default.mpfb.services.targetservice import TargetService as T
from bl_ext.user_default.mpfb.services.locationservice import LocationService

ROOT = Path(__file__).resolve().parents[2]
cache = ROOT / "Saved/Lab/Cache"
dest = ROOT / "SourceArt/Lab"
DATA = Path(LocationService.get_user_data())


def create(name):
    isf = name == "Mira"
    for ob in list(b.data.objects):
        b.data.objects.remove(ob, do_unlink=True)
    macro = T.get_default_macro_info_dict()
    macro.update(
        dict(
            gender=0.0 if isf else 1.0,
            age=0.56 if isf else 0.59,
            muscle=0.61 if isf else 0.70,
            weight=0.49 if isf else 0.52,
            height=0.5 if isf else 0.56,
            proportions=0.68,
            cupsize=0.58 if isf else 0.5,
            firmness=0.62,
        )
    )
    macro["race"] = dict(
        asian=0.12 if isf else 0.04, caucasian=0.8 if isf else 0.73, african=0.08 if isf else 0.23
    )
    body = H.create_human(macro_detail_dict=macro)
    body.name = "Base"
    opts = (
        {
            "head-oval": 0.18,
            "chin-prominent-incr": 0.2,
            "nose-point-width-decr": 0.15,
            "l-cheek-bones-incr": 0.25,
            "r-cheek-bones-incr": 0.25,
            "l-eye-height2-decr": 0.12,
            "r-eye-height2-decr": 0.12,
            "mouth-scale-horiz-incr": 0.12,
        }
        if isf
        else {
            "head-rectangular": 0.26,
            "chin-width-incr": 0.23,
            "chin-prominent-incr": 0.16,
            "nose-point-width-decr": 0.12,
            "l-eye-height2-decr": 0.2,
            "r-eye-height2-decr": 0.2,
            "eyebrows-trans-down": 0.16,
        }
    )
    for n, v in opts.items():
        path = T.target_full_path(n)
        if path:
            T.load_target(body, path, weight=v)
    rig = H.add_builtin_rig(body, "default")
    rig.name = "MPFB"
    b.context.view_layer.update()
    parts = [
        ("eyes", "high-poly", "Eyes"),
        ("eyebrows", "eyebrow006" if isf else "eyebrow010", "Eyebrows"),
        ("eyelashes", "eyelashes02" if isf else "eyelashes01", "Eyelashes"),
        ("hair", "ponytail01" if isf else "short02", "Hair"),
        ("clothes", "shoes05", "Clothes"),
    ]
    oblist = {"Base": body}
    for folder, item, kind in parts:
        obj = H.add_mhclo_asset(
            str(DATA / folder / item / (item + ".mhclo")),
            body,
            asset_type=kind,
            subdiv_levels=0,
            material_type="NONE",
        )
        obj.name = kind
        oblist[kind] = obj
    b.context.view_layer.update()
    return body, rig, oblist


if __name__ == "__main__":
    body, rig, obs = create("Mira")
    for name, obj in obs.items():
        print(
            "AFobj",
            name,
            len(obj.data.vertices),
            len(obj.data.polygons),
            tuple(obj.dimensions),
            [(m.type, m.name) for m in obj.modifiers],
            tuple(obj.location),
            tuple(obj.scale),
            tuple(obj.rotation_euler),
        )
    print("AFGroups", list(body.vertex_groups.keys())[:90])
    print("AFrig", rig.matrix_world)
    for bone in rig.data.bones:
        if not bone.name.endswith(".R") and not bone.name.startswith(
            (
                "finger",
                "toe",
                "special",
                "metacarpal",
                "tarsal",
                "orbicularis",
                "levator",
                "oris",
                "temporalis",
                "jaw",
                "oculi",
            )
        ):
            print(
                "AFbone",
                bone.name,
                bone.parent and bone.parent.name,
                " ".join("%.3f" % v for v in (rig.matrix_world @ bone.head_local)),
                " ".join("%.3f" % v for v in (rig.matrix_world @ bone.tail_local)),
            )
