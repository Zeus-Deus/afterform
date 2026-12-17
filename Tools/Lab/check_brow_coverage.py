"""Reopen the eyebrow shader and check its cutout remains texture-driven at every scale."""

import unreal as u

E = u.MaterialEditingLibrary
P = u.MaterialProperty
for who in ("Mira", "Theo"):
    m = u.load_asset("/Game/Lab/Materials/M_" + who + "_DetailEyebrows")
    assert m and m.get_editor_property("blend_mode") == u.BlendMode.BLEND_MASKED
    assert m.get_editor_property("dither_opacity_mask"), "Eyebrow still uses a harsh binary cutout"
    assert abs(m.get_editor_property("opacity_mask_clip_value") - 0.5) < 0.0001
    tint = E.get_material_property_input_node(m, P.MP_BASE_COLOR)
    layer = E.get_material_property_input_node(m, P.MP_OPACITY_MASK)
    assert isinstance(tint, u.MaterialExpressionTextureSample)
    assert tint.get_editor_property("texture").get_name() == who + "_Eyebrows"
    assert (
        isinstance(layer, u.MaterialExpressionCustom)
        and layer.get_editor_property("description") == "Brow coverage"
    )
    assert "FibreAlpha" in layer.get_editor_property("code")
    assert list(E.get_inputs_for_material_expression(m, layer)) == [tint]
    assert not E.get_material_property_input_node(m, P.MP_WORLD_POSITION_OFFSET)
    print("AF PASS: " + who + " soft brow coverage carried by the fitted mesh")
