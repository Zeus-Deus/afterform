"""Check release versioning and author-friendly distribution without a big runtime."""

from pathlib import Path
import sys, json, zipfile

root = Path(__file__).resolve().parents[2]
assert "ProjectVersion=0.8.0" in (root / "Config/DefaultGame.ini").read_text()
modules = ["Afterform" + k for k in ("Core", "Dynamics", "Hair", "Cloth", "Interaction", "Environment", "Extensions")]
for key in modules:
    p = root / "Plugins" / key
    d = json.loads((p / (key + ".uplugin")).read_text())
    assert d["VersionName"] == "0.8.0", key
assert "0.8.0" in (root / "Tools/Release/READ-ME.txt").read_text()
assert "--waterline" in (root / "Tools/Release/Play.sh").read_text()
assert "AfterformCloth" in (root / "README.md").read_text()
assert len((root / "README.md").read_text().split()) < 260
assert all(
    (root / "Docs" / (k + ".md")).exists() for k in ("Waterline", "Garments", "Integration", "Credits")
)
if len(sys.argv) > 1:
    with zipfile.ZipFile(sys.argv[1]) as z:
        names = [Path(n) for n in z.namelist()]
        assert len(set(names)) == len(names)
        files = {str(x.relative_to("Afterform-Kit")) for x in names}
        for key in modules:
            folder = "Plugins/" + key + "/"
            assert {folder + key + ".uplugin", folder + "Source/" + key + "/" + key + ".Build.cs"} <= files, (
                key
            )
        assert {
            "Docs/Integration.md",
            "Docs/Extensions.md",
            "Docs/Garments.md",
            "Tools/Afterform/extensions.py",
            "Tools/Shore/install.py",
            "Tools/Shore/export_garment.py",
            "Tools/Shore/pattern.py",
        } <= files
        assert all(
            not set(p.parts).intersection(
                {
                    "PlayRelay",
                    "Binaries",
                    "Saved",
                    "Intermediate",
                    "Content",
                    "SourceArt",
                    ".git",
                    ".playrelay",
                    "__pycache__",
                }
            )
            for p in names
        )
        assert all(not p.is_absolute() and ".." not in p.parts for p in names)
        for suffix in ("blend", "afw", "afu"):
            name = "Examples/TideCape." + suffix
            assert name in files, name
            src = root / ("SourceArt/Shore" if suffix == "blend" else "Content/Motion") / Path(name).name
            assert z.read("Afterform-Kit/" + name) == src.read_bytes()
        assert "Tests/Shore/test_artist_cape.py" in files
        for extra in (
            "Examples/Crew.blend",
            "Examples/Extensions/animal_fur.json",
            "Examples/Extensions/seat_pressure.json",
            "Tests/Shore/test_starter.py",
            "Tools/Shore/closed_example.py",
        ):
            assert extra in files, extra
        for rel in (
            "Tools/Shore/make_addon.py",
            "Tools/Shore/blender_addon.py",
            "Tests/Shore/test_blender_addon.py",
            "Afterform-Blender.zip",
        ):
            assert rel in files, rel
        import io

        with zipfile.ZipFile(io.BytesIO(z.read("Afterform-Kit/Afterform-Blender.zip"))) as addon:
            assert len(addon.namelist()) == 3 and addon.testzip() is None
            for name in ("__init__", "pattern", "export_garment"):
                src = "blender_addon" if name == "__init__" else name
                assert addon.read(f"afterform_garment/{name}.py") == z.read(
                    f"Afterform-Kit/Tools/Shore/{src}.py"
                )
        assert z.testzip() is None
print("PASS release identity, all seven runtime modules and short setup guide")
