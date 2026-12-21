"""Verify ALL delivered texture sources resolve in a new project with their own relative import records."""

from pathlib import Path

import unreal as u

root = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
assets = []
for folder in ("Hall", "Lab"):
    for path in u.EditorAssetLibrary.list_assets("/Game/" + folder, recursive=True, include_folder=False):
        item = u.load_asset(path)
        assert item is not None, path
        if not isinstance(item, u.Texture):
            continue
        source = item.get_editor_property("asset_import_data")
        if source is None or not source.get_first_filename():
            continue
        f = Path(source.get_first_filename()).resolve()
        assert f.is_relative_to(root / "SourceArt") and f.is_file(), (f, path)
        assets.append(f)
expected = {
    p.resolve()
    for p in (root / "SourceArt").rglob("*")
    if p.suffix in (".png", ".hdr") and "FaceDetail" not in p.parts
}
# This is a separate, Blender-only colour mask referenced by Mira-Halter.blend.
# UE imports the baked Base/N/Rough/Optics maps, not this mask.
artist_only = root / "SourceArt/Lab/Maps/Mira_Halter_Fabric.png"
assert artist_only.is_file() and artist_only in expected
expected.remove(artist_only)
survey = {
    root / "SourceArt/Shoal" / (n + ".png")
    for n in (
        "Shelf",
        "Swell",
        "Ledge",
        "Horizon",
        "Sunrise",
        "ShelfDawn",
        "Contour",
        "Shingle",
        "Mineral",
        "CapeRockColor",
        "CapeRockDetail",
        "BasaltColor",
        "BasaltDetail",
    )
}
assert survey <= expected and len(expected - survey) == 88
assert set(assets) == expected and len(assets) == len(expected), (
    len(assets),
    expected - set(assets),
    set(assets) - expected,
)
print("AF PASS " + str(len(assets)) + " texture imports locate original source artwork in this checkout")
