import os

import unreal as u

root = u.Paths.convert_relative_path_to_full(u.Paths.project_dir())
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
t = u.AssetImportTask()
t.filename = os.path.join(root, "SourceArt", "SK_Torso.fbx")
t.destination_path = "/Game/Study"
t.automated = True
t.save = True
t.replace_existing = True
t.replace_existing_settings = True
ui = u.FbxImportUI()
ui.set_editor_property("automated_import_should_detect_type", False)
ui.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
ui.import_as_skeletal = True
ui.import_mesh = True
ui.import_animations = False
ui.import_materials = False
ui.import_textures = False
ui.create_physics_asset = False
d = ui.skeletal_mesh_import_data
d.set_editor_property("import_morph_targets", True)
assert d.get_editor_property("import_morph_targets")
d.import_mesh_lods = False
d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
d.vertex_color_import_option = u.VertexColorImportOption.REPLACE
t.options = ui
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
print("AF Imported " + str(t.imported_object_paths))
m = u.load_asset("/Game/Study/SK_Torso")
print(
    "AF " + str(m.get_all_morph_target_names()) + " " + str(m.get_bounds()) + " " + str(m.has_vertex_colors)
)
assert len(m.get_all_morph_target_names()) == 3
sk = m.get_editor_property("skeleton")
assert sk is not None
assert u.EditorAssetLibrary.save_loaded_asset(sk, False)
print("AF Skeleton " + str(sk.get_path_name()))
