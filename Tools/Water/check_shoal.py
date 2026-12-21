"""Reopen the material after import. A detached expression does not count as a working input."""

from pathlib import Path

import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
D = "/Game/Hall/Shoal/"
A = u.EditorAssetLibrary
E = u.MaterialEditingLibrary
assert A.does_asset_exist(D + "M_Shoal"), "No live Shoal material"
for n in ("CapeRock", "Basalt"):
    assert A.does_asset_exist(D + "SM_" + n), "Missing rock geometry"
    mesh = u.load_asset(D + "SM_" + n)
    assert mesh.get_material(0) == u.load_asset(D + "M_" + n)
    assert mesh.get_num_triangles(0) > 8000
    b = mesh.get_bounds()
    print("SHOAL BOUNDS " + n + " " + str(b))
    assert abs(2 * b.box_extent.x - (374.8 if n == "CapeRock" else 183.0)) < 2.1
    assert abs(2 * b.box_extent.y - (403.9 if n == "CapeRock" else 127.2)) < 2.1
    assert abs(b.origin.y - (16.8 if n == "CapeRock" else -11.3)) < 1.6
    assert abs(b.origin.x - (22.8 if n == "CapeRock" else 3.3)) < 1.6
for name in ("Haze", "Marker", "CapeRock", "Basalt", "Burst"):
    assert A.does_asset_exist(D + "M_" + name), name
    material = u.load_asset(D + "M_" + name)
    emissive = E.get_material_property_input_node(material, u.MaterialProperty.MP_EMISSIVE_COLOR)
    assert emissive
    if name in ("CapeRock", "Basalt"):
        code = "".join(
            (root / ("Tools/Water/" + file + ".ush")).read_text(encoding="utf-8")
            for file in ("Cove", "Stack")
        )
        assert (
            isinstance(emissive, u.MaterialExpressionCustom)
            and emissive.get_editor_property("code").strip() == code.strip()
        ), "stale high-water response"
        assert "highWater" in code and any(
            isinstance(pin, u.MaterialExpressionTextureObjectParameter)
            and str(pin.get_editor_property("parameter_name")) == "Field"
            for pin in E.get_inputs_for_material_expression(material, emissive)
        ), "rock wetting must read the live survey"
    if name == "Marker":
        assert isinstance(
            emissive, u.MaterialExpressionCustom
        ) and "cove.paintSpace" in emissive.get_editor_property("code")
        assert any(
            isinstance(pin, u.MaterialExpressionVectorParameter)
            and str(pin.get_editor_property("parameter_name")) == "Mooring"
            for pin in E.get_inputs_for_material_expression(material, emissive)
        ), "static buoy stripe"
    if name == "Burst":
        pins = list(E.get_inputs_for_material_expression(material, emissive))
        assert any(
            isinstance(pin, u.MaterialExpressionVectorParameter)
            and str(pin.get_editor_property("parameter_name")) == "Solar"
            for pin in pins
        ), "Airborne water ignores the light"
        opacity = E.get_material_property_input_node(material, u.MaterialProperty.MP_OPACITY)
        assert isinstance(opacity, u.MaterialExpressionCustom) and "State.r" in opacity.get_editor_property(
            "code"
        )
mat = u.load_asset(D + "M_Shoal")
assert E.get_material_property_input_node(mat, u.MaterialProperty.MP_WORLD_POSITION_OFFSET), (
    "No 3D water displacement"
)
color = E.get_material_property_input_node(mat, u.MaterialProperty.MP_EMISSIVE_COLOR)
assert isinstance(color, u.MaterialExpressionCustom) and mat.get_editor_property("two_sided")
source = (root / "Tools/Water/Shoal.ush").read_text(encoding="utf-8")
library = (root / "Tools/Water/Cove.ush").read_text(encoding="utf-8")
assert color.get_editor_property("code").strip() == (library + source).strip()
inputs = list(E.get_inputs_for_material_expression(mat, color))
assert len(inputs) == 18 and all(inputs), "Missing projection or reflection sampler"
expected = {"Field", "Horizon", "Shingle", "Mineral", "Swell", "Ledge", "Shelf", "Contour", "RockView"}
vector = {"Eye", "Across", "Look", "Options", "Layout", "Solar", "Mirror", "Mooring"}
for pin in inputs:
    if isinstance(pin, u.MaterialExpressionTextureCoordinate):
        continue
    name = str(pin.get_editor_property("parameter_name"))
    if isinstance(pin, u.MaterialExpressionVectorParameter):
        vector.remove(name)
        continue
    assert isinstance(pin, u.MaterialExpressionTextureObjectParameter), name
    expected.remove(name)
    t = pin.get_editor_property("texture")
    n = name if name not in ("Field", "RockView") else "Swell"
    color_map = n in ("Shingle", "Ledge")
    assert t.get_name() == n and t.get_editor_property("srgb") == color_map
    assert pin.get_editor_property("sampler_type") == (
        u.MaterialSamplerType.SAMPLERTYPE_COLOR
        if color_map
        else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    )
    record = t.get_editor_property("asset_import_data")
    assert (
        Path(record.get_first_filename()).resolve() == (root / "SourceArt/Shoal" / (n + ".png")).resolve()
    ), n
    if n in ("Shelf", "Contour"):
        assert t.get_editor_property("mip_gen_settings") == u.TextureMipGenSettings.TMGS_NO_MIPMAPS
        assert (
            t.get_editor_property("compression_settings")
            == u.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP
        )
assert not expected and not vector
for name in ("ShelfDawn", "Sunrise"):
    alt = u.load_asset(D + name)
    assert alt and not alt.get_editor_property("srgb")
    assert alt.blueprint_get_size_x() == (4096 if name == "Sunrise" else 2048)
u.log(
    "SHOAL PASS exact optical shader, wet contact, live field, vertex displacement, scanned rock geometry and uniforms"
)
