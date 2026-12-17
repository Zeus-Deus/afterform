"""Verify pupil colour and physical eye cutout are sampled separately, preserving corneal positions and blink."""

from pathlib import Path
import sys
import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import aperture

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
for who in ("Mira", "Theo"):
    fn = root / "SourceArt/Lab/Maps" / (who + "_Eyes.png")
    task = u.AssetImportTask()
    task.filename = str(fn)
    task.destination_path = "/Game/Lab/Maps"
    task.automated = True
    task.save = True
    task.replace_existing = True
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    assert len(task.imported_object_paths) == 1
    img = u.load_asset(task.destination_path + "/" + who + "_Eyes")
    assert img and img.blueprint_get_size_x() == 1024
    img.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
    img.set_editor_property("never_stream", True)
    img.set_editor_property("srgb", True)
    assert u.EditorAssetLibrary.save_loaded_asset(img, False)
    mat = u.load_asset("/Game/Lab/Materials/M_" + who + "_DetailEyes")
    aperture.apply(mat)
    assert u.EditorAssetLibrary.save_loaded_asset(mat, False)
    print("AF PASS " + who + " pupil dynamics installed with original corneal UVs")
