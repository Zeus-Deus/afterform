"""Use two waves, a shared explicit clock, and a dielectric water surface.
The static pool floor visible through the top colour must not scroll with the waves.
"""

import unreal as u

E = u.MaterialEditingLibrary
P = u.MaterialProperty
CODE = """
// Add the short reflected wave to the long ripple in tangent slope space.
float2 slope = .85*LongWave.xy/max(.35,LongWave.z) + .43*ShortWave.xy/max(.35,ShortWave.z);
return normalize(float3(slope,1.));
"""


def apply(water):
    n = E.get_material_property_input_node(water, P.MP_NORMAL)
    if isinstance(n, u.MaterialExpressionCustom):
        assert n.get_editor_property("description") == "Crossing swells"
        n.set_editor_property("code", CODE)
        return
    assert isinstance(n, u.MaterialExpressionTextureSample)
    (flow,) = [v for v in E.get_inputs_for_material_expression(water, n) if v]
    assert isinstance(flow, u.MaterialExpressionPanner)

    def add(kind, x, y):
        return E.create_material_expression(water, kind, x, y)

    def link(a, b, name, output=""):
        assert E.connect_material_expressions(a, output, b, name), (str(a), name)

    clock = add(u.MaterialExpressionScalarParameter, -1720, 540)
    clock.set_editor_property("parameter_name", "PoolTime")
    clock.set_editor_property("default_value", 0.0)
    link(clock, flow, "Time")
    uv = add(u.MaterialExpressionTextureCoordinate, -1690, 803)
    uv.set_editor_property("u_tiling", 1.72)
    uv.set_editor_property("v_tiling", 1.56)
    second = add(u.MaterialExpressionPanner, -1070, 864)
    second.set_editor_property("speed_x", -0.029)
    second.set_editor_property("speed_y", 0.022)
    link(uv, second, "Coordinate")
    link(clock, second, "Time")
    tex = add(u.MaterialExpressionTextureSample, -660, 975)
    tex.set_editor_property("texture", n.get_editor_property("texture"))
    tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    link(second, tex, "UVs")
    layered = add(u.MaterialExpressionCustom, -310, 345)
    layered.set_editor_property("description", "Crossing swells")
    pins = []
    for key in ("LongWave", "ShortWave"):
        pin = u.CustomInput()
        pin.set_editor_property("input_name", key)
        pins.append(pin)
    layered.set_editor_property("inputs", pins)
    layered.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    layered.set_editor_property("code", CODE)
    link(n, layered, "LongWave", "RGB")
    link(tex, layered, "ShortWave", "RGB")
    assert E.connect_material_property(layered, "", P.MP_NORMAL)
    E.get_material_property_input_node(water, P.MP_METALLIC).set_editor_property("r", 0.0)
    # Water/air F0 around .02, in UE Specular units.
    reflect = add(u.MaterialExpressionConstant, -318, 163)
    reflect.set_editor_property("r", 0.255)
    assert E.connect_material_property(reflect, "", P.MP_SPECULAR)
