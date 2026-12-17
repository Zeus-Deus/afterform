"""Inspect the live pupil drive separately from the animated cornea. Pupil remapping must not touch the aperture mask."""

import unreal as u

E = u.MaterialEditingLibrary
P = u.MaterialProperty
for who in ("Mira", "Theo"):
    m = u.load_asset("/Game/Lab/Materials/M_" + who + "_DetailEyes")
    sample = E.get_material_property_input_node(m, P.MP_BASE_COLOR)
    assert sample.get_editor_property("description") == "Iris bed and lid contact"
    pins = [str(x.get_editor_property("input_name")) for x in sample.get_editor_property("inputs")]
    sample = E.get_inputs_for_material_expression(m, sample)[pins.index("Pigment")]
    outer = E.get_material_property_input_node(m, P.MP_OPACITY_MASK)
    emission = E.get_material_property_input_node(m, P.MP_EMISSIVE_COLOR)
    assert sample != outer, "The pupil colour and physical eye cutout still use the same sample"
    assert outer.get_editor_property("texture") == sample.get_editor_property("texture")
    assert not any(E.get_inputs_for_material_expression(m, outer)), "Outer cornea may not warp with pupil"
    (pupil,) = [v for v in E.get_inputs_for_material_expression(m, sample) if v]
    assert pupil.get_editor_property("description") == "Iris aperture"
    assert "PupilScale" in pupil.get_editor_property("code")
    assert len(E.get_inputs_for_material_expression(m, pupil)) == 2
    assert "SunWS" in emission.get_editor_property("code") and "GlobeL" in emission.get_editor_property(
        "code"
    )
    assert "window" in emission.get_editor_property("code") and "LidShade" in emission.get_editor_property(
        "code"
    )
    print("AF PASS " + who + " independent iris focus, intact outer shell and moving lower lid light")
