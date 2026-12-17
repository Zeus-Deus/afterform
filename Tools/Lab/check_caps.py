"""Verify shipped, editable skins for the two optional pool caps; head transforms are applied in UE."""

import unreal as u

for who in ("Mira", "Theo"):
    path = "/Game/Lab/Pool/SM_" + who + "Cap"
    assert u.EditorAssetLibrary.does_asset_exist(path), "Missing race cap: " + path
    asset = u.load_asset(path)
    box = asset.get_bounds()
    assert 6.5 < box.box_extent.x < 11.0 and 8.5 < box.box_extent.y < 15.0
    assert abs(box.origin.x) < 0.55 and 3.0 < box.origin.y < 8.0
    assert abs(box.origin.z - (162.0 if who == "Mira" else 175.5)) < 4.2, (who, box)
    assert asset.get_material(0).get_name() == "M_" + who + "Cap"
    source = u.load_asset("/Game/Lab/Pool/" + who + "Cap")
    assert source.blueprint_get_size_x() == 1024
    print("AF PASS " + who + " fitted cap " + str(box))
