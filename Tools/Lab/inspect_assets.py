import unreal as u

for n in ["Mira", "Theo"]:
    m = u.load_asset("/Game/Lab/SK_" + n)
    assert m and m.get_editor_property("skeleton")
    names = [str(x) for x in m.get_all_morph_target_names()]
    print("AF IMPORT " + n + " " + str(names) + " " + str(m.get_bounds()))
    assert len(names) >= 34 and "TissueBellyZ" in names and "Chest" in names and "Arms" in names
    assert {"LidArc", "LookUp", "Exhale", "Brace", "BrowL", "BrowR"} <= set(names) and len(names) == (
        47 if n == "Mira" else 45
    ), "Facial keys did not import"
    mc = u.SkeletalMeshComponent()
    mc.set_skeletal_mesh_asset(m)
    assert mc.get_num_bones() == 20
    assert len(m.get_editor_property("materials")) == 6
    for k in range(mc.get_num_materials()):
        mat = mc.get_material(k)
        print("AF MAT " + str(k) + " " + str(mat.get_path_name()))
        assert mat.get_name().startswith("M_" + n)
    assert mc.get_material(0).get_name().endswith("_FieldBase")
    for i, new in [(1, "Eyes"), (2, "Eyebrows"), (4, "Hair")]:
        assert mc.get_material(i).get_name().endswith("_Detail" + new)
    for i in [0, 1, 6, 9, 13, 16]:
        b = mc.get_bone_name(i)
        assert b
        print("AF BONE " + str(i) + " " + str(b) + " " + str(mc.get_socket_transform(b)))
    assert mc.get_bone_index("pelvis") != -1
    for k in names:
        mc.set_morph_target(k, 0.7)
        assert abs(mc.get_morph_target(k) - 0.7) < 1e-4
        mc.set_morph_target(k, -0.4)
        assert abs(mc.get_morph_target(k) + 0.4) < 1e-4
        mc.clear_morph_targets()
    print("AF PASS " + n)
