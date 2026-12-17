"""Reopen the delivered glove and independently import the FBX, with no external assets."""

from pathlib import Path
import bpy as b

D = Path(__file__).resolve().parents[2] / "SourceArt/Touch"
n = "SK_StudioGlove"
for suffix in (".blend", ".fbx"):
    file = D / (n + suffix)
    if suffix == ".blend":
        b.ops.wm.open_mainfile(filepath=str(file))
        images = [i for i in b.data.images if i.filepath and i.source == "FILE"]
        assert len(images) == 3 and all(
            i.filepath.startswith("//Glove") and Path(b.path.abspath(i.filepath)).is_file() for i in images
        )
    else:
        b.ops.wm.read_factory_settings(use_empty=True)
        b.ops.import_scene.fbx(filepath=str(file), use_anim=False)
    skin = next(o for o in b.context.scene.objects if o.type == "MESH")
    assert len(skin.parent.data.bones) == 1
    assert len(skin.material_slots) == 1 and len(skin.data.polygons) > 16000
    assert {"Point", "Spread", "Clasp", "Fist"} <= set(skin.data.shape_keys.key_blocks.keys())
    assert all(abs(q.value) < 1e-5 for q in list(skin.data.shape_keys.key_blocks)[1:])
    if suffix == ".fbx":
        assert 0.16 < skin.dimensions.z < 0.29
    print("PASS: standalone studio glove", suffix, len(skin.data.vertices), skin.dimensions.z)
