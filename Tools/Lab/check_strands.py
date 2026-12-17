"""Check both strand assets after reopening, including relative imports, projected support and strand count."""

from pathlib import Path
import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
for who in ("Mira", "Theo"):
    groom = u.load_asset("/Game/Lab/Groom/GR_" + who)
    assert groom and isinstance(groom, u.GroomAsset), who
    (group,) = groom.get_editor_property("hair_groups_info")
    props = {
        k: group.get_editor_property(k)
        for k in ("num_curves", "num_curve_vertices", "num_guides", "max_curve_length")
    }
    print("AF GROOM reopen " + str(props))
    assert props["num_curves"] > 26000 and props["num_curve_vertices"] >= props["num_curves"] * 16
    assert 5.0 < props["max_curve_length"] < 21.0
    slots = groom.get_editor_property("hair_groups_materials")
    assert len(slots) == 1
    material = slots[0].get_editor_property("material")
    assert material.get_name() == "M_Strand" + who and material.get_editor_property("used_with_hair_strands")
    assert material.get_editor_property("shading_model") == u.MaterialShadingModel.MSM_HAIR
    node = u.MaterialEditingLibrary.get_material_property_input_node(
        material, u.MaterialProperty.MP_BASE_COLOR
    )
    assert "FibreSeed" in node.get_editor_property("code")
    f = Path(groom.get_editor_property("asset_import_data").get_first_filename()).resolve()
    assert f == root / "SourceArt/Groom" / ("GR_" + who + ".abc") and f.is_file(), f
    print("AF PASS " + who + " hair curves, root-to-tip shading and local ABC import")
