"""Import the rest-space curve layer and a per-fibre, root-to-tip Unreal Hair material.
Run in a copy of this project: bash Tools/ue.sh Lab/import_strands.
No external DCC plug-in needed to reopen or edit either groom in UE 5.9.
"""

from pathlib import Path
import unreal as u
import os

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
D = "/Game/Lab/Groom"
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
E = u.MaterialEditingLibrary
P = u.MaterialProperty


def assign(o, k, v):
    o.set_editor_property(k, v)
    return o


def hair_material(who):
    key = "M_Strand" + who
    dst = D + "/" + key
    if A.does_asset_exist(dst):
        material = u.load_asset(dst)
        E.delete_all_material_expressions(material)
    else:
        material = T.create_asset(key, D, u.Material, u.MaterialFactoryNew())
    assert material
    assign(material, "used_with_hair_strands", True)
    assign(material, "shading_model", u.MaterialShadingModel.MSM_HAIR)
    assign(material, "blend_mode", u.BlendMode.BLEND_OPAQUE)
    attr = E.create_material_expression(material, u.MaterialExpressionHairAttributes, -810, -130)
    element = E.create_material_expression(material, u.MaterialExpressionCustom, -380, -250)
    assign(element, "description", "Chestnut fibre pigment and follicle falloff")
    assign(element, "output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins = [assign(u.CustomInput(), "input_name", name) for name in ("Along", "FibreSeed")]
    assign(element, "inputs", pins)
    rgb = "float3(.058,.024,.013)" if who == "Mira" else "float3(.037,.016,.009)"
    code = """// U is arclength along this strand, seed is stable per strand.
float fade = lerp(.62,1.14,smoothstep(.03,.89,Along));
float dark = lerp(.61,1.23,FibreSeed);
float copper = smoothstep(.895,.99,FibreSeed);
return PIGMENT * fade * dark * lerp(float3(1.,1.,1.),float3(1.33,1.27,1.16),copper);"""
    assign(element, "code", code.replace("PIGMENT", rgb))
    for key, pin in [("U", "Along"), ("Seed", "FibreSeed")]:
        assert E.connect_material_expressions(attr, key, element, pin), key
    assert E.connect_material_property(element, "", P.MP_BASE_COLOR)
    # The long tied strands share a tangent over most of the crown. With the broad
    # rear softbox, the neutral R lobe can dominate and erase the warm pigment.
    # Scale the reflected lobe, not the room light or the transmitted pigment.
    # In UE's Hair shading model Metallic is scatter, and CustomData0 is
    # Backlit. Backlit defaults to 1, which blows out the transmitted lobe
    # near the tie under the low studio reflector.
    for i, (prop, value) in enumerate(
        (
            (P.MP_ROUGHNESS, 0.497 if who == "Mira" else 0.46),
            (P.MP_SPECULAR, 0.048 if who == "Mira" else 0.155),
            (P.MP_METALLIC, 0.038),
            (P.MP_CUSTOM_DATA0, 0.48 if who == "Mira" else 0.66),
        )
    ):
        n = E.create_material_expression(material, u.MaterialExpressionConstant, -219, 35 + i * 140)
        assign(n, "r", value)
        assert E.connect_material_property(n, "", prop)
    assert A.save_loaded_asset(material, False)
    return material


def load(who):
    key = "GR_" + who
    path = D + "/" + key
    filename = root / "SourceArt/Groom" / (key + ".abc")
    if not A.does_asset_exist(path) or os.getenv("AF_CURVES"):
        assert filename.stat().st_size > 100_000
        task = u.AssetImportTask()
        task.filename = str(filename)
        task.destination_path = D
        task.automated = True
        task.save = True
        task.replace_existing = True
        task.replace_existing_settings = True
        factory = u.HairStrandsFactory()
        assert any(str(ext).lower().startswith("abc;") for ext in factory.formats), (
            "Enable AlembicHairImporter before importing"
        )
        task.factory = factory
        opt = u.GroomImportOptions()
        cs = opt.conversion_settings
        cs.rotation = u.Vector(0, 0, 0)
        cs.scale = u.Vector(1, 1, 1)
        opt.conversion_settings = cs
        task.options = opt
        T.import_asset_tasks([task])
        assert task.imported_object_paths
    asset = u.load_asset(path)
    assert isinstance(asset, u.GroomAsset), asset
    (group,) = asset.get_editor_property("hair_groups_info")
    count = group.get_editor_property("num_curves")
    vertices = group.get_editor_property("num_curve_vertices")
    print(
        "AF GROOM %s curves=%d points=%d guide count=%d length=%f"
        % (
            who,
            count,
            vertices,
            group.get_editor_property("num_guides"),
            group.get_editor_property("max_curve_length"),
        )
    )
    assert count > 26000 and vertices >= count * 16
    mat = hair_material(who)
    slot = u.HairGroupsMaterial()
    slot.set_editor_property("material", mat)
    slot.set_editor_property("slot_name", "Crown")
    asset.hair_groups_materials = [slot]
    groups = list(asset.hair_groups_rendering)
    assert len(groups) == 1
    geo = groups[0].get_editor_property("geometry_settings")
    print("AF WIDTH " + str(geo.get_editor_property("hair_width")))
    sh = groups[0].get_editor_property("shadow_settings")
    sh.set_editor_property("hair_shadow_density", 0.71)
    groups[0].set_editor_property("shadow_settings", sh)
    asset.hair_groups_rendering = groups
    assert A.save_loaded_asset(asset, False)
    assert Path(asset.get_editor_property("asset_import_data").get_first_filename()).resolve() == filename
    print("AF PASS curves, fitted axes, material and import path: " + who)


for who in ("Mira", "Theo"):
    if not os.getenv("AF_ACTOR") or os.getenv("AF_ACTOR") == who:
        load(who)
