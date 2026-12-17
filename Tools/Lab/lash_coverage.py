"""Temporal area coverage for fine lash and brow strands. The eye and skin masks stay untouched."""

import unreal as u

E = u.MaterialEditingLibrary
P = u.MaterialProperty
CODE = """
// UE adds the dither threshold about the mask clip. A clip of 0.5 gives
// the sampled value its direct meaning as area, including exact zero.
// Feather near the root and retain the hand-painted taper at the tips.
float alpha = saturate((FibreAlpha-.035)*1.58);
return alpha;
"""


def apply(mat):
    is_brow = mat.get_name().endswith("_DetailEyebrows")
    assert is_brow or mat.get_name().endswith("_Eyelashes")
    title = "Brow coverage" if is_brow else "Lash coverage"
    base = E.get_material_property_input_node(mat, P.MP_BASE_COLOR)
    old = E.get_material_property_input_node(mat, P.MP_OPACITY_MASK)
    assert isinstance(base, u.MaterialExpressionTextureSample)
    if old == base:
        node = E.create_material_expression(mat, u.MaterialExpressionCustom, -220, 447)
        node.set_editor_property("description", title)
        node.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
        pin = u.CustomInput()
        pin.set_editor_property("input_name", "FibreAlpha")
        node.set_editor_property("inputs", [pin])
        assert E.connect_material_expressions(base, "A", node, "FibreAlpha")
        assert E.connect_material_property(node, "", P.MP_OPACITY_MASK)
    else:
        node = old
        assert (
            isinstance(node, u.MaterialExpressionCustom) and node.get_editor_property("description") == title
        )
    # The base face carries the diffuse arch. Give fine brow hairs partial
    # coverage at the edges instead of turning every strand into solid ink.
    code = "return saturate((FibreAlpha-.022)*1.32);" if is_brow else CODE
    node.set_editor_property("code", code)
    mat.set_editor_property("opacity_mask_clip_value", 0.5)
    mat.set_editor_property("dither_opacity_mask", True)
    assert mat.get_editor_property("two_sided")
