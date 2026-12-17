"""Refresh only the masked eye layers. Do not disturb geometry, motion, or the ocular shader."""

from pathlib import Path
import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
tools = u.AssetToolsHelpers.get_asset_tools()
for who in ("Mira", "Theo"):
    for key in ("Eyelashes", "Eyebrows"):
        name = who + "_" + key
        path = root / "SourceArt/Lab/Maps" / (name + ".png")
        task = u.AssetImportTask()
        task.filename = str(path)
        task.automated = True
        task.save = True
        task.replace_existing = True
        task.destination_path = "/Game/Lab/Maps"
        tools.import_asset_tasks([task])
        assert len(task.imported_object_paths) == 1
        image = u.load_asset(task.destination_path + "/" + name)
        assert image and image.blueprint_get_size_x() == 512 and image.blueprint_get_size_y() == 512
        image.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        image.set_editor_property("srgb", True)
        image.set_editor_property("never_stream", True)
        assert u.EditorAssetLibrary.save_loaded_asset(image, False)
        assert Path(image.get_editor_property("asset_import_data").get_first_filename()).resolve() == path
        print("AF PASS:", name, "reimported at 512, sRGB, BC7")
