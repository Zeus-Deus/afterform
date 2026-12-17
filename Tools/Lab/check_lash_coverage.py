"""Reopen the masked eyelash material and verify fine coverage, not just its texture's alpha."""

import unreal as u

E = u.MaterialEditingLibrary
P = u.MaterialProperty
for who in ("Mira", "Theo"):
    m = u.load_asset("/Game/Lab/Materials/M_" + who + "_Eyelashes")
    assert m and m.get_editor_property("blend_mode") == u.BlendMode.BLEND_MASKED
    clip = m.get_editor_property("opacity_mask_clip_value")
    temporal = m.get_editor_property("dither_opacity_mask")
    print("AF lash", who, "clip", clip, "temporal coverage", temporal)
    assert temporal, "Lash coverage still switches directly between opaque and empty"
    assert abs(clip - 0.5) < 1e-4, "Zero alpha must kill the fragment, even during temporal sampling"
    color = E.get_material_property_input_node(m, P.MP_BASE_COLOR)
    opacity = E.get_material_property_input_node(m, P.MP_OPACITY_MASK)
    assert isinstance(color, u.MaterialExpressionTextureSample)
    assert color.get_editor_property("texture").get_name() == who + "_Eyelashes"
    assert (
        isinstance(opacity, u.MaterialExpressionCustom)
        and opacity.get_editor_property("description") == "Lash coverage"
    )
    assert [i for i in E.get_inputs_for_material_expression(m, opacity) if i] == [color]
    for key in ("DetailEyes", "FieldBase", "FieldShortBase", "FieldRaceBase", "FieldSwimBase"):
        test = u.load_asset("/Game/Lab/Materials/M_" + who + "_" + key)
        assert not test.get_editor_property("dither_opacity_mask"), "Only lashes should get optical coverage"
    print("AF PASS:", who, "fine lash coverage, eye and garment masks separate")
