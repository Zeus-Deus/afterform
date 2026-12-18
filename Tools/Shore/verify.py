"""Run from UE's Python commandlet; this reopens saved assets from disk."""

import unreal as u
import os
from pathlib import Path

R = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
e = u.MaterialEditingLibrary
p = u.MaterialProperty
section = os.getenv("AF_CHECK", "all")
if section in ("all", "fabric"):
    for key in ("Vest", "Cape", "Zip", "Cord", "Carbon", "Fibres", "Scalp", "Accent", "Indicator"):
        m = u.load_asset("/Game/Hall/Shore/M_" + key)
        assert m is not None, "Missing garment, fastener or guide material: " + key
        assert e.get_material_property_input_node(m, p.MP_BASE_COLOR), key
        if key in ["Vest", "Scalp", "Fibres"]:
            assert e.get_material_property_input_node(m, p.MP_OPACITY_MASK)
            assert m.get_editor_property("blend_mode") == u.BlendMode.BLEND_MASKED
        if key == "Scalp":
            assert "GatherHeight" in {str(k) for k in e.get_scalar_parameter_names(m)}, (
                "hair shell still intersects the elastic"
            )
        if key == "Vest":
            assert m.get_editor_property("two_sided")
            assert {"Shell", "WeaveWet", "Transmission"}.issubset(
                {str(k) for k in e.get_scalar_parameter_names(m)}
            )
    soft = u.load_asset("/Game/Hall/Shore/M_Voile")
    assert soft and soft.get_editor_property("blend_mode") == u.BlendMode.BLEND_TRANSLUCENT
    assert e.get_material_property_input_node(soft, p.MP_OPACITY) is not None
    print("PASS layers, smooth and masked fabric, opacity, knit and trim")
if section in ("all", "plugins"):
    for key in [
        "AfterformBudgetLibrary",
        "AfterformBudgetComponent",
        "AfterformWaterComponent",
        "AfterformGarmentComponent",
        "AfterformGuideComponent",
        "AfterformTouchLibrary",
    ]:
        assert hasattr(u, key), "Missing developer surface " + key
    assert (
        u.AfterformBudgetLibrary.choose_quality(3900.0, u.AfterformQuality.HERO) == u.AfterformQuality.DORMANT
    )
    for member in [
        "fit",
        "hold_vertex",
        "pick_fabric",
        "set_zip_open",
        "pull_tie",
        "pull_seam",
        "seam_point",
        "set_waterline",
        "set_uniform_moisture",
        "set_quality_level",
        "get_cord_points",
        "hold_cord_end",
        "release_cord_end",
        "move_zip_to",
        "zip_location",
        "release_vertex",
        "reset_seam",
    ]:
        assert hasattr(u.AfterformGarmentComponent, member), member
    costume = u.AfterformGarmentComponent()
    for key in (
        "fastener_material",
        "cord_material",
        "tape_material",
        "release_travel_cm",
        "tie_row",
        "opening_allowance_cm",
        "manual_clock",
    ):
        costume.get_editor_property(key)
    assert not costume.get_editor_property("manual_clock")
    assert hasattr(u.AfterformBudgetComponent, "plan_frame")
    for member in ("disturb_surface", "foam_at"):
        assert hasattr(u.AfterformWaterComponent, member), member
    print("PASS core, garment, hair, environment and contact Blueprint types")
