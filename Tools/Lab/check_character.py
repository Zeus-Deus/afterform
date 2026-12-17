"""FBX roundtrip acceptance. Run inside a clean Blender process."""

from pathlib import Path
import bpy as b, sys, numpy as np

base = Path(__file__).resolve().parents[2]
for name in ["Mira", "Theo"]:
    f = base / f"SourceArt/Lab/SK_{name}.fbx"
    assert f.is_file(), f"Missing athlete: {name}"
    b.ops.wm.read_factory_settings(use_empty=True)
    b.ops.import_scene.fbx(filepath=str(f))
    (rig,) = [o for o in b.context.scene.objects if o.type == "ARMATURE"]
    meshes = [o for o in b.context.scene.objects if o.type == "MESH"]
    body = max(meshes, key=lambda o: len(o.data.shape_keys.key_blocks) if o.data.shape_keys else 0)
    keys = set(body.data.shape_keys.key_blocks.keys())
    assert all(abs(k.value) < 1e-5 for k in list(body.data.shape_keys.key_blocks)[1:]), (
        "Unexpected morph weights on load"
    )
    assert 1.55 < body.dimensions.z < 2.1, body.dimensions
    assert {
        "Blink",
        "LidArc",
        "Look",
        "Smile",
        "Exhale",
        "Brace",
        "BrowL",
        "BrowR",
        "Chest",
        "Arms",
        "Legs",
        "Hips",
        "Abdomen",
        "Shoulders",
        "TissueChestLZ",
        "TissueBellyZ",
        "TissueHipRZ",
        "TissueLegLZ",
        "TissueArmRZ",
    } <= keys, keys
    assert {"root", "pelvis", "spine", "chest", "head", "thigh_l", "calf_r", "upperarm_l", "hand_r"} <= set(
        rig.data.bones.keys()
    )
    for key in body.data.shape_keys.key_blocks:
        d = np.empty(3 * len(key.data), dtype=np.float32)
        key.data.foreach_get("co", d)
        assert np.isfinite(d).all()
    print(
        "PASS",
        name,
        "height",
        body.dimensions.z,
        "m",
        len(rig.data.bones),
        "bones",
        len(keys) - 1,
        "morphs",
        sum(len(o.data.vertices) for o in meshes),
        "vertices",
    )
