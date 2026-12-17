"""Install light-dependent pupil UVs without changing eye coverage or moving the cornea."""

import unreal as u
import lens
import cornea

E = u.MaterialEditingLibrary
P = u.MaterialProperty
IRIS = """
// Atlas coordinates of the two independently painted eyes. The outside
// of the iris and the white are fixed. The same deformation is applied
// to the paired pupils, driven by light and not by camera exposure.
float2 q = EyeUV * 1024.;
float2 da=q-float2(300.5,719.5);
float2 db=q-float2(724.5,303.5);
float2 d=dot(da,da)<dot(db,db)?da:db;
float radius=length(d);
float influence=1.-smoothstep(41.,93.,radius);
return EyeUV+(d/1024.)*influence*(rcp(clamp(PupilScale,.73,1.29))-1.);
"""


def apply(mat):
    sample = cornea.base_sample(mat)
    outer = E.get_material_property_input_node(mat, P.MP_OPACITY_MASK)
    assert isinstance(sample, u.MaterialExpressionTextureSample)

    def make(kind, x, y):
        return E.create_material_expression(mat, kind, x, y)

    def addpins(node, pairs, fresh=False):
        pins = [] if fresh else list(node.get_editor_property("inputs"))
        for key, p in pairs:
            pin = u.CustomInput()
            pin.set_editor_property("input_name", key)
            pins.append(pin)
        node.set_editor_property("inputs", pins)
        for key, p in pairs:
            assert E.connect_material_expressions(p, "", node, key)

    if sample == outer:
        tex = make(u.MaterialExpressionTextureSample, -512, -634)
        tex.set_editor_property("texture", outer.get_editor_property("texture"))
        tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
        uv = make(u.MaterialExpressionTextureCoordinate, -1520, -700)
        scale = make(u.MaterialExpressionScalarParameter, -1537, -515)
        scale.set_editor_property("parameter_name", "PupilScale")
        scale.set_editor_property("default_value", 1.0)
        pupil = make(u.MaterialExpressionCustom, -1025, -732)
        pupil.set_editor_property("description", "Iris aperture")
        pupil.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT2)
        addpins(pupil, [("EyeUV", uv), ("PupilScale", scale)], True)
        assert E.connect_material_expressions(pupil, "", tex, "UVs")
        assert E.connect_material_property(tex, "RGB", P.MP_BASE_COLOR)
    else:
        (pupil,) = [v for v in E.get_inputs_for_material_expression(mat, sample) if v]
        assert pupil.get_editor_property("description") == "Iris aperture"
    pupil.set_editor_property("code", IRIS)
    reflection = E.get_material_property_input_node(mat, P.MP_EMISSIVE_COLOR)
    assert reflection.get_editor_property("description") == "Curved corneal reflection"
    if len(reflection.get_editor_property("inputs")) == 6:
        up = make(u.MaterialExpressionVectorParameter, -1160, 1040)
        up.set_editor_property("parameter_name", "HeadUpWS")
        up.set_editor_property("default_value", u.LinearColor(0, 0, 1, 0))
        close = make(u.MaterialExpressionScalarParameter, -1160, 1260)
        close.set_editor_property("parameter_name", "LidClosure")
        close.set_editor_property("default_value", 0.0)
        addpins(reflection, [("HeadUpWS", up), ("LidClosure", close)])
    assert len(reflection.get_editor_property("inputs")) == 8
    reflection.set_editor_property("code", lens.CODE)
    cornea.apply(mat)
