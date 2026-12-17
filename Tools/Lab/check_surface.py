"""UE pipeline check. The original Wardrobe assets lack vertex cloth lift and the new eye lobe."""

import unreal as u

E = u.MaterialEditingLibrary
P = u.MaterialProperty
for who in ("Mira", "Theo"):
    for key in ("", "Short", "Race", "Swim"):
        mat = u.load_asset("/Game/Lab/Materials/M_" + who + "_Field" + key + "Base")
        root = E.get_material_property_input_node(mat, P.MP_WORLD_POSITION_OFFSET)
        assert root, mat

        def visit(expr, seen):
            if expr in seen:
                return
            seen.add(expr)
            if isinstance(expr, u.MaterialExpressionCustom):
                yield expr.get_editor_property("description")
            for k in E.get_inputs_for_material_expression(mat, expr):
                if k:
                    yield from visit(k, seen)

        names = list(visit(root, set()))
        assert "Textile thickness" in names and "Local compliant field" in names, (who, key, names)
        response = E.get_material_property_input_node(mat, P.MP_NORMAL)
        assert "KnitTension" in response.get_editor_property("code"), "No live creasing of stretched fabric"
        assert "FoldAmount" in response.get_editor_property("code")
    mat = u.load_asset("/Game/Lab/Materials/M_" + who + "_DetailEyes")
    root = E.get_material_property_input_node(mat, P.MP_EMISSIVE_COLOR)
    assert root and "window" in root.get_editor_property("code").lower()
    assert "length(SunWS)" in root.get_editor_property(
        "code"
    ) and "length(FillWS)" in root.get_editor_property("code"), (
        "The eye reflections must respond to light intensity as well as angle"
    )
print("AF PASS relief, contact field and wet eye reflections on both athletes")
