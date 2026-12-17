"""Fresh Blender process: verify source artwork, relative links, neutral mesh and wardrobe drivers."""

from pathlib import Path
import bpy as b

base = Path(__file__).resolve().parents[2]
for n in ("Mira", "Theo"):
    path = base / f"SourceArt/Lab/SK_{n}.blend"
    assert path.is_file(), path
    b.ops.wm.open_mainfile(filepath=str(path))
    rig = next(o for o in b.context.scene.objects if o.type == "ARMATURE")
    hero = b.data.objects["SK_" + n]
    assert len(rig.data.bones) == 20 and len(hero.data.materials) == 6
    textures = [x for x in b.data.images if x.source == "FILE" and x.filepath]
    for t in textures:
        assert t.filepath.startswith("//Maps/") and Path(b.path.abspath(t.filepath)).is_file(), t.filepath
    assert len(textures) >= 17
    count = 5 if n == "Mira" else 4
    for kit in [*range(count), 0]:
        rig["Outfit"] = kit
        rig.update_tag()
        b.context.scene.frame_set(kit + 1)
        b.context.view_layer.update()
        keys = hero.data.shape_keys.key_blocks
        assert keys.get("Exhale") and keys.get("Brace") and keys.get("BrowL") and keys.get("BrowR")
        assert abs(keys["LidArc"].value - 0.94) < 0.001
        assert (
            abs(keys["Summer"].value - float(kit > 0)) < 0.001
            and abs(keys["SockFit"].value - float(kit < 2)) < 0.001
        )
        assert (
            abs(
                hero.data.materials[5].node_tree.nodes["Footwear"].inputs["Alpha"].default_value
                - float(kit < 2)
            )
            < 0.001
        )
        for i in range(1, count):
            assert (
                abs(
                    hero.data.materials[0].node_tree.nodes[f"Style_{i}_Base"].inputs[0].default_value
                    - float(kit == i)
                )
                < 0.001
            )
    print("PASS portable", n, len(textures), "relative textures, authored materials,", count, "kit drivers")
