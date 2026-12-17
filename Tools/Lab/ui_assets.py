from pathlib import Path
import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ui = root / "SourceArt/Interface"
a = u.EditorAssetLibrary
for p in ui.glob("*.png"):
    t = u.AssetImportTask()
    t.filename = str(p)
    t.destination_path = "/Game/Lab/UI"
    t.automated = True
    t.save = True
    t.replace_existing = True
    t.replace_existing_settings = True
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    tex = u.load_asset("/Game/Lab/UI/" + p.stem)
    assert tex
    tex.set_editor_property("srgb", True)
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SIMPLE_AVERAGE)
    tex.set_editor_property("filter", u.TextureFilter.TF_TRILINEAR)
    tex.set_editor_property("never_stream", True)
    a.save_loaded_asset(tex, False)
    print("AF UI " + str(tex))
