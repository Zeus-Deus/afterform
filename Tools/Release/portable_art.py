"""Run with UE Editor Python in a *disposable copy* prior to archiving the source.

Interchange stores translator node IDs containing workstation paths in imported textures.
Use a standard UAssetImportData for texture reimport. Never change pixel or sampler data.
"""

from pathlib import Path
import unreal as u
import os

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
assert os.environ.get("AF_ART_COPY") == str(root), "Select the staging tree explicitly"
count = 0
for folder in ("Hall", "Lab"):
    for path in u.EditorAssetLibrary.list_assets("/Game/" + folder, recursive=True, include_folder=False):
        physical = root / "Content" / (path.split(".")[0][6:] + ".uasset")
        if not physical.is_file():
            continue
        before = physical.read_bytes()
        if b"Factory_/" not in before:
            continue
        asset = u.load_asset(path)
        if not isinstance(asset, u.Texture):
            continue
        info = asset.get_editor_property("asset_import_data")
        source = Path(info.get_first_filename()).resolve()
        assert source.is_relative_to(root / "SourceArt") and source.is_file(), (source, root)
        assert u.AfterformArtTools.use_portable_source(asset), path
        assert Path(asset.get_editor_property("asset_import_data").get_first_filename()).resolve() == source
        assert u.EditorAssetLibrary.save_loaded_asset(asset, False)
        count += 1
        after = physical.read_bytes()
        assert b"Factory_/" not in after, str(physical)
        assert str(root).encode() not in after
        if os.getenv("AF_TEST_ONE"):
            break
    if os.getenv("AF_TEST_ONE"):
        break
print("AF staged textures", count)
