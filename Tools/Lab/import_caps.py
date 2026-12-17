"""Import the caps without mutating skeletons or requiring a gameplay attachment socket."""

from pathlib import Path
import unreal as u

R = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
S = R / "SourceArt/Pool"
dest = "/Game/Lab/Pool"
T = u.AssetToolsHelpers.get_asset_tools()
A = u.EditorAssetLibrary
E = u.MaterialEditingLibrary
P = u.MaterialProperty
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")


def take(file, options=None):
    task = u.AssetImportTask()
    task.filename = str(file)
    task.automated = True
    task.save = True
    task.destination_path = dest
    task.replace_existing = True
    task.replace_existing_settings = True
    if options:
        task.options = options
    T.import_asset_tasks([task])
    asset = u.load_asset(dest + "/" + file.stem)
    assert asset, file
    return asset


for name in ["Mira", "Theo"]:
    tex = take(S / (name + "Cap.png"))
    tex.set_editor_property("srgb", True)
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
    tex.set_editor_property("never_stream", True)
    assert A.save_loaded_asset(tex, False)
    matname = "M_" + name + "Cap"
    if A.does_asset_exist(dest + "/" + matname):
        mat = u.load_asset(dest + "/" + matname)
        rough = E.get_material_property_input_node(mat, P.MP_ROUGHNESS)
        rough.set_editor_property("r", 0.385)
        assert A.save_loaded_asset(mat, False)
    else:
        mat = T.create_asset(matname, dest, u.Material, u.MaterialFactoryNew())
        assert mat
        lookup = E.create_material_expression(mat, u.MaterialExpressionTextureSample, -646, -220)
        lookup.set_editor_property("texture", tex)
        lookup.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
        assert E.connect_material_property(lookup, "", P.MP_BASE_COLOR)
        for field, y, amount in [(P.MP_SPECULAR, 44, 0.39), (P.MP_ROUGHNESS, 152, 0.385)]:
            v = E.create_material_expression(mat, u.MaterialExpressionConstant, -390, y)
            v.set_editor_property("r", amount)
            assert E.connect_material_property(v, "", field)
        assert A.save_loaded_asset(mat, False)
    imp = u.FbxImportUI()
    imp.set_editor_property("automated_import_should_detect_type", False)
    imp.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    imp.import_as_skeletal = False
    imp.import_mesh = True
    imp.import_materials = False
    imp.import_textures = False
    d = imp.static_mesh_import_data
    d.set_editor_property("combine_meshes", True)
    d.set_editor_property("generate_lightmap_u_vs", False)
    d.set_editor_property("auto_generate_collision", False)
    d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    mesh = take(S / ("SM_" + name + "Cap.fbx"), imp)
    mesh.set_material(0, mat)
    assert A.save_loaded_asset(mesh, False)
    print("AF fitted cap " + name + " " + str(mesh.get_bounds()))
