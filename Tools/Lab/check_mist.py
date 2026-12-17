"""Prove moisture touches only the four optical outputs, not the garment mask or geometry."""

import unreal as u

E = u.MaterialEditingLibrary
P = u.MaterialProperty
for who in ("Mira", "Theo"):
    for key in (("", "Short", "Race", "Swim", "Halter") if who == "Mira" else ("", "Short", "Race", "Swim")):
        m = u.load_asset("/Game/Lab/Materials/M_" + who + "_Field" + key + "Base")

        def inputs(prop):
            v = E.get_material_property_input_node(m, prop)
            seen = set()
            todo = [v]
            while todo:
                x = todo.pop()
                if x and x not in seen:
                    seen.add(x)
                    todo.extend(E.get_inputs_for_material_expression(m, x))
            return seen

        def moisture(nodes):
            return [
                x
                for x in nodes
                if isinstance(x, u.MaterialExpressionScalarParameter)
                and str(x.get_editor_property("parameter_name")) == "WetFinish"
            ]

        for channel in (P.MP_NORMAL, P.MP_BASE_COLOR, P.MP_ROUGHNESS, P.MP_SPECULAR):
            nodes = inputs(channel)
            pins = moisture(nodes)
            assert len(pins) == 1 and pins[0].get_editor_property("default_value") == 0.0, (
                "No independent optical wet/dry control"
            )
            films = [
                x.get_editor_property("texture")
                for x in nodes
                if isinstance(x, u.MaterialExpressionTextureSample)
                and x.get_editor_property("texture").get_name().endswith("Mist")
            ]
            assert len(films) == 1 and films[0].get_name() == who + "Mist"
            assert not films[0].get_editor_property("srgb") and films[0].blueprint_get_size_x() == 4096
        for channel in (P.MP_WORLD_POSITION_OFFSET, P.MP_OPACITY_MASK, P.MP_OPACITY):
            net = inputs(channel)
            assert net and not moisture(net), "Material changed coverage, scattering mask or position"
        edge = E.get_material_property_input_node(m, P.MP_OPACITY_MASK)
        assert edge.get_editor_property("texture").get_name() == who + "_" + key + "Base"
        assert abs(m.get_editor_property("opacity_mask_clip_value") - 0.48) < 0.001
        print('AF PASS: ' + who + ' ' + (key or 'Training') + ' film, bead normals, roughness and dry opacity')
