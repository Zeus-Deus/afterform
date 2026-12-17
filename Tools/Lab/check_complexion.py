"""Check both authored skin profiles and the fine normal response independently from the garment field."""

import unreal as u

E = u.MaterialEditingLibrary
P = u.MaterialProperty
profiles = []
for who in ("Mira", "Theo"):
    group = set()
    for key in ("", "Short", "Race", "Swim"):
        m = u.load_asset("/Game/Lab/Materials/M_" + who + "_Field" + key + "Base")
        sp = m.get_editor_property("subsurface_profile")
        assert sp and m.get_editor_property("shading_model") == u.MaterialShadingModel.MSM_SUBSURFACE_PROFILE
        group.add(sp.get_path_name())
        settings = sp.get_editor_property("settings")
        print(
            "AF skin "
            + who
            + " "
            + key
            + " "
            + sp.get_path_name()
            + " "
            + str(settings.get_editor_property("surface_albedo"))
        )
        n = E.get_material_property_input_node(m, P.MP_NORMAL)
        code = n.get_editor_property("code")
        assert "KnitTension" in code and "WetFinish" in code and "float3 derivative" in code
        assert "PoreScale" in code and "OilZone" in code, "A uniform pore multiplier is still used on skin"
        assert code.index("PoreScale") < code.index("KnitTension") < code.index("BEGIN / water finish")
        assert len(E.get_inputs_for_material_expression(m, n)) == 12
        assert 0.6 < settings.get_editor_property("mean_free_path_distance") < 1.21
        assert 0.98 < settings.get_editor_property("mean_free_path_color").r <= 1.0
        assert 0.51 < settings.get_editor_property("roughness0") < 0.91
        assert 1.0 < settings.get_editor_property("roughness1") < 1.35
        assert (
            E.get_material_property_input_node(m, P.MP_OPACITY).get_editor_property("texture").get_name()
            == who + "_" + key + "Optics"
        )
        assert (
            E.get_material_property_input_node(m, P.MP_OPACITY_MASK).get_editor_property("texture").get_name()
            == who + "_" + key + "Base"
        )
    assert len(group) == 1
    profiles.append((sp.get_path_name(), settings.get_editor_property("surface_albedo").r))
assert profiles[0][0] != profiles[1][0] and profiles[0][1] > profiles[1][1] + 0.09
print("AF PASS independent skin profiles for all eight materials; fine grain, knit and wet branches")
