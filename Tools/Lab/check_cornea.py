"""Reopen each eye. The optical bed can refract; the silhouette and pupil mechanics must not."""

import unreal as u

E = u.MaterialEditingLibrary
P = u.MaterialProperty


def inputs(m, node):
    pins = [str(x.get_editor_property("input_name")) for x in node.get_editor_property("inputs")]
    children = list(E.get_inputs_for_material_expression(m, node))
    assert all(children) and len(children) == len(set(pins)) == len(pins)
    return dict(zip(pins, children))


for who in ("Mira", "Theo"):
    mat = u.load_asset("/Game/Lab/Materials/M_" + who + "_DetailEyes")
    silhouette = E.get_material_property_input_node(mat, P.MP_OPACITY_MASK)
    assert isinstance(silhouette, u.MaterialExpressionTextureSample) and not any(
        E.get_inputs_for_material_expression(mat, silhouette)
    )
    tint = E.get_material_property_input_node(mat, P.MP_BASE_COLOR)
    assert (
        isinstance(tint, u.MaterialExpressionCustom)
        and tint.get_editor_property("description") == "Iris bed and lid contact"
    ), "Recessed iris still has only flat pigment"
    t = inputs(mat, tint)
    assert "LidClosure" in t and "SunWS" in t and "EyeAxisWS" in t
    sample = t["Pigment"]
    assert sample != silhouette and sample.get_editor_property("texture") == silhouette.get_editor_property(
        "texture"
    )
    (iris,) = [p for p in E.get_inputs_for_material_expression(mat, sample) if p]
    assert iris.get_editor_property("description") == "Iris aperture"
    p = inputs(mat, iris)
    assert set(p) == {"EyeUV", "PupilScale"}
    ray = p["EyeUV"]
    assert ray.get_editor_property("description") == "Refracted iris coordinates"
    q = inputs(mat, ray)
    assert {"EyeAxisWS", "Atlas", "ViewWS", "HeadUpWS"} <= set(q) and "refract(" in ray.get_editor_property(
        "code"
    )
    assert isinstance(q["Atlas"], u.MaterialExpressionTextureCoordinate)
    assert (
        q["EyeAxisWS"] == t["EyeAxisWS"]
        and str(q["EyeAxisWS"].get_editor_property("parameter_name")) == "EyeAxisWS"
    )
    emission = E.get_material_property_input_node(mat, P.MP_EMISSIVE_COLOR)
    assert "LidShade" in emission.get_editor_property("code") and "meniscus" in emission.get_editor_property(
        "code"
    )
    assert "GlobeL" in inputs(mat, emission) and "GlobeR" in inputs(mat, emission)
    assert not E.get_material_property_input_node(mat, P.MP_WORLD_POSITION_OFFSET)
    print("AF PASS " + who + " recessed iris, glancing ray, lid shadow and full corneal mask")
