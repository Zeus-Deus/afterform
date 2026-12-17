"""Author a small soft, unlit occlusion receiver. Drive with the live sole positions and their height over the floor."""

import unreal as u

T = u.AssetToolsHelpers.get_asset_tools()
A = u.EditorAssetLibrary
E = u.MaterialEditingLibrary
P = u.MaterialProperty
name = "M_SoleOcclusion"
root = "/Game/Hall/Stage"
path = root + "/" + name
if not A.does_asset_exist(path):
    m = T.create_asset(name, root, u.Material, u.MaterialFactoryNew())
    assert m
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)

    def add(c, x, y):
        return E.create_material_expression(m, c, x, y)

    uv = add(u.MaterialExpressionTextureCoordinate, -930, 190)
    density = add(u.MaterialExpressionScalarParameter, -930, 408)
    density.set_editor_property("parameter_name", "Density")
    density.set_editor_property("default_value", 0.0)
    expr = add(u.MaterialExpressionCustom, -430, 270)
    expr.set_editor_property("description", "Contact penumbra")
    expr.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    pins = []
    for label in ("UV", "Density"):
        t = u.CustomInput()
        t.set_editor_property("input_name", label)
        pins.append(t)
    expr.set_editor_property("inputs", pins)
    expr.set_editor_property(
        "code",
        "float2 V = 2.0 * UV - 1.0; float a=dot(V,V); return Density*saturate(0.7*exp2(-9.0*a)+0.30*exp2(-4.3*a))*(1.0-smoothstep(0.67,1.0,a));",
    )
    assert E.connect_material_expressions(uv, "", expr, "UV")
    assert E.connect_material_expressions(density, "", expr, "Density")
    assert E.connect_material_property(expr, "", P.MP_OPACITY)
    low = add(u.MaterialExpressionConstant3Vector, -430, 63)
    low.set_editor_property("constant", u.LinearColor(0.001, 0.0016, 0.0024, 1))
    assert E.connect_material_property(low, "", P.MP_EMISSIVE_COLOR)
    assert A.save_loaded_asset(m, False)
print("AF PASS contact receiver", u.load_asset(path).get_name())
