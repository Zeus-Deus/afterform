"""Probe the target installation for its supported graph enums and pins."""

import unreal as u

E = u.MaterialEditingLibrary
for k in [
    "TranslucencyLightingMode",
    "RefractionMode",
    "MaterialShadingModel",
    "MaterialExpressionSingleLayerWaterMaterialOutput",
    "MaterialExpressionDepthFade",
    "MaterialExpressionScreenPosition",
    "MaterialExpressionSceneDepth",
    "MaterialExpressionVertexInterpolator",
    "MaterialExpressionFresnel",
    "MaterialExpressionPixelDepth",
]:
    a = getattr(u, k, None)
    print("AF Shore API", k, a and str([n for n in dir(a) if n == n.upper()])[:580])
m = u.load_asset("/Game/Hall/Shore/M_Vest")
for n in [
    "translucency_lighting_mode",
    "refraction_method",
    "refraction_mode",
    "translucency_pass",
    "screen_space_reflections",
    "use_translucency_vertex_fog",
    "disable_depth_test",
    "enable_responsive_aa",
    "two_sided",
    "use_material_attributes",
]:
    try:
        print("AF Shore MAT", n, str(m.get_editor_property(n)))
    except Exception:
        print("AF Shore unsupported", n)
for name in ["DepthFade", "SingleLayerWaterMaterialOutput", "Fresnel", "ScreenPosition"]:
    c = getattr(u, "MaterialExpression" + name, None)
    if c:
        a = E.create_material_expression(m, c, 0, 0)
        print("AF Shore inputs", name, [str(n) for n in E.get_material_expression_input_names(a)])
