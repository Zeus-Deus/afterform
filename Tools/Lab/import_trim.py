"""Reimport the four garment maps for one actor at a time, keeping materials and sampler modes."""

from pathlib import Path
import os, unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
who = os.environ["AF_ACTOR"]
assert who in ("Mira", "Theo")
D = "/Game/Lab/Maps"
T = u.AssetToolsHelpers.get_asset_tools()
for kit in ("", "Short", "Race", "Swim"):
    for key, mode in [
        ("N", "TC_NORMALMAP"),
        ("Optics", "TC_MASKS"),
        ("Rough", "TC_GRAYSCALE"),
        ("Base", "TC_BC7"),
    ]:
        name = who + "_" + kit + key
        path = root / "SourceArt/Lab/Maps" / (name + ".png")
        task = u.AssetImportTask()
        task.filename = str(path)
        task.destination_path = D
        task.automated = True
        task.save = True
        task.replace_existing = True
        task.replace_existing_settings = True
        T.import_asset_tasks([task])
        assert len(task.imported_object_paths) == 1
        image = u.load_asset(D + "/" + name)
        assert image and image.blueprint_get_size_x() == 2048 and image.blueprint_get_size_y() == 2048
        image.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, mode))
        image.set_editor_property("srgb", key == "Base")
        image.set_editor_property("never_stream", True)
        assert u.EditorAssetLibrary.save_loaded_asset(image, False)
        print("AF PASS " + name + " from the garment atlas")
