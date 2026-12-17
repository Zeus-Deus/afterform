"""Authority checks for optional swim gear without driving the physical display."""

from pathlib import Path
import bpy as b

base = Path(__file__).resolve().parents[2]
for n in ("Mira", "Theo"):
    path = base / f"SourceArt/Pool/SM_{n}Cap.blend"
    b.ops.wm.open_mainfile(filepath=str(path))
    obj = b.data.objects["SM_" + n + "Cap"]
    assert len(obj.data.polygons) == 10640 and len(obj.material_slots) == 1
    links = [img for img in b.data.images if img.filepath and img.source == "FILE"]
    assert (
        len(links) == 1
        and links[0].filepath == "//" + n + "Cap.png"
        and Path(b.path.abspath(links[0].filepath)).is_file()
    )
    b.ops.wm.read_factory_settings(use_empty=True)
    b.ops.import_scene.fbx(filepath=str(path.with_suffix(".fbx")), use_anim=False)
    prop = next(o for o in b.context.scene.objects if o.type == "MESH")
    assert (
        0.14 < prop.dimensions.x < 0.19
        and 0.18 < prop.dimensions.y < 0.24
        and 0.115 < prop.dimensions.z < 0.18
    )
    print("PASS: editable cap and FBX scale", n, tuple(round(q, 4) for q in prop.dimensions))
