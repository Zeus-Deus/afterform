"""A groom must be delivered as actual editable curves, an interchange file, and an Unreal asset."""

from pathlib import Path
import sys, json

R = Path(__file__).resolve().parents[1]
plugins = {q["Name"]: q for q in json.loads((R / "Afterform.uproject").read_bytes())["Plugins"]}
assert plugins.get("HairStrands", {}).get("Enabled") and plugins.get("AlembicHairImporter", {}).get(
    "Enabled"
), "No strand renderer and interchange importer in this build"
assert "HairStrandsCore" in (R / "Source/Afterform/Afterform.Build.cs").read_text()
for who in ("Mira", "Theo"):
    for suffix in ("abc", "blend"):
        f = R / "SourceArt/Groom" / ("GR_" + who + "." + suffix)
        assert f.is_file() and f.stat().st_size > 100_000, f
    if "--before-import" not in sys.argv:
        asset = R / "Content/Lab/Groom" / ("GR_" + who + ".uasset")
        assert asset.stat().st_size > 100_000 and (asset.parent / ("M_Strand" + who + ".uasset")).is_file()
print("PASS: strand renderer, editable and exchange grooms for both athletes")
