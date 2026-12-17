"""One independent gloved pointer mesh, using only existing Unreal runtime modules."""

from pathlib import Path
import unreal as u

R = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
S = R / "SourceArt/Touch"
dest = "/Game/Lab/Touch"
T = u.AssetToolsHelpers.get_asset_tools()
A = u.EditorAssetLibrary
E = u.MaterialEditingLibrary
P = u.MaterialProperty
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")


def take(file, opt=None):
    tx = u.AssetImportTask()
    tx.filename = str(file)
    tx.automated = True
    tx.save = True
    tx.destination_path = dest
    tx.replace_existing = True
    tx.replace_existing_settings = True
    if opt:
        tx.options = opt
    T.import_asset_tasks([tx])
    asset = u.load_asset(dest + "/" + file.stem)
    assert asset, file
    return asset


material_name = "M_StudioGlove"
make = not A.does_asset_exist(dest + "/" + material_name)
mat = (
    T.create_asset(material_name, dest, u.Material, u.MaterialFactoryNew())
    if make
    else u.load_asset(dest + "/" + material_name)
)
assert mat
# A NullRHI import does not automatically request vertex-factory variants.
# Cook the skinned and morph variants even if the commandlet never draws them.
mat.set_editor_property("used_with_skeletal_mesh", True)
mat.set_editor_property("used_with_morph_targets", True)
for suffix, port, y, settings, sampler in [
    ("", P.MP_BASE_COLOR, -340, u.TextureCompressionSettings.TC_BC7, u.MaterialSamplerType.SAMPLERTYPE_COLOR),
    (
        "_N",
        P.MP_NORMAL,
        40,
        u.TextureCompressionSettings.TC_NORMALMAP,
        u.MaterialSamplerType.SAMPLERTYPE_NORMAL,
    ),
    (
        "_R",
        P.MP_ROUGHNESS,
        408,
        u.TextureCompressionSettings.TC_MASKS,
        u.MaterialSamplerType.SAMPLERTYPE_MASKS,
    ),
]:
    tex = take(S / ("Glove" + suffix + ".png"))
    tex.set_editor_property("srgb", not suffix)
    tex.set_editor_property("compression_settings", settings)
    tex.set_editor_property("never_stream", True)
    assert A.save_loaded_asset(tex, False)
    node = (
        E.create_material_expression(mat, u.MaterialExpressionTextureSample, -611, y)
        if make
        else E.get_material_property_input_node(mat, port)
    )
    node.set_editor_property("texture", tex)
    node.set_editor_property("sampler_type", sampler)
    if make:
        assert E.connect_material_property(node, "R" if suffix == "_R" else "RGB", port)
if make:
    spec = E.create_material_expression(mat, u.MaterialExpressionConstant, -320, 60)
    spec.set_editor_property("r", 0.299)
    assert E.connect_material_property(spec, "", P.MP_SPECULAR)
assert A.save_loaded_asset(mat, False)
opt = u.FbxImportUI()
opt.set_editor_property("automated_import_should_detect_type", False)
opt.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
opt.import_as_skeletal = True
opt.import_mesh = True
opt.import_animations = False
opt.import_materials = False
opt.import_textures = False
opt.create_physics_asset = False
if A.does_asset_exist(dest + "/SK_StudioGlove_Skeleton"):
    opt.skeleton = u.load_asset(dest + "/SK_StudioGlove_Skeleton")
settings = opt.skeletal_mesh_import_data
settings.set_editor_property("import_morph_targets", True)
settings.set_editor_property("morph_threshold_position", 0.001)
settings.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
mesh = take(S / "SK_StudioGlove.fbx", opt)
slots = mesh.get_editor_property("materials")
assert len(slots) == 1
slot = slots[0]
slot.set_editor_property("material_interface", mat)
mesh.set_editor_property("materials", [slot])
assert A.save_loaded_asset(mesh.get_editor_property("skeleton"), False)
assert A.save_loaded_asset(mesh, False)
print("AF glove", mesh.get_all_morph_target_names(), mesh.get_bounds())
