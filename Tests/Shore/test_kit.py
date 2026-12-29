"""Check release versioning and author-friendly distribution without a big runtime."""

import hashlib
import json
import sys
import zipfile
from pathlib import Path

if not __debug__:
    raise SystemExit("Assertions must be enabled")

root = Path(__file__).resolve().parents[2]
assert "ProjectVersion=0.11.0" in (root / "Config/DefaultGame.ini").read_text()
modules = ["Afterform" + k for k in ("Core", "Dynamics", "Hair", "Cloth", "Interaction", "Environment", "Extensions", "Motion", "Face")]
for key in modules:
    p = root / "Plugins" / key
    d = json.loads((p / (key + ".uplugin")).read_text())
    assert d["VersionName"] == "0.11.0", key
assert "0.11.0" in (root / "Tools/Release/READ-ME.txt").read_text()
assert "--waterline" in (root / "Tools/Release/Play.sh").read_text()
assert "AfterformCloth" in (root / "README.md").read_text()
assert len((root / "README.md").read_text().split()) < 260
assert all(
    (root / "Docs" / (k + ".md")).exists() for k in ("Waterline", "Garments", "Integration", "Credits")
)
if len(sys.argv) > 1:
    with zipfile.ZipFile(sys.argv[1]) as z:
        # Check raw ZIP names before path libraries collapse slashes or dot components.
        for member in z.namelist():
            parts = member.removesuffix("/").split("/")
            assert not ({"", ".", ".."} & set(parts)) and "\\" not in member and ":" not in member, (
                "Non-canonical archive member", member
            )
        names = [Path(n) for n in z.namelist()]
        assert len(set(names)) == len(names)
        files = {x.relative_to("Afterform-Kit").as_posix() for x in names}
        assert not any(p.suffix.lower() == ".uproject" for p in names), "Project descriptor in standalone kit"
        index = "Plugins/Afterform-SHA256.json"
        assert index in files, index
        inventory = {key: {} for key in modules}
        for name in files:
            if not name.startswith("Plugins/") or name == index:
                continue
            module, _, member = name.removeprefix("Plugins/").partition("/")
            assert module in inventory and member, ("Unexpected plugin member", name)
            inventory[module][member] = hashlib.sha256(z.read("Afterform-Kit/" + name)).hexdigest()
        assert json.loads(z.read("Afterform-Kit/" + index)) == inventory, "Kit SHA256 inventory mismatch"
        for key in modules:
            folder = "Plugins/" + key + "/"
            archive = json.loads(z.read("Afterform-Kit/" + folder + key + ".uplugin"))
            assert archive["VersionName"] == "0.11.0", ("Version mismatch", key)
            assert {folder + key + ".uplugin", folder + "Source/" + key + "/" + key + ".Build.cs"} <= files, (
                key
            )
        assert {
            "Tests/Shore/WaterMetric.cpp",
            "Tests/Shore/WaterTrail.cpp",
            "Tests/Shore/WaterStroke.cpp",
            "Examples/Water/FoamTrail.h",
            "Tests/Shore/WaterSpray.cpp",
            "Docs/Integration.md",
            "Docs/Hydro.md",
            "Docs/Shallows.md",
            "Docs/Updates.md",
            "Docs/Notices/WaterRuntime.txt",
            "Docs/Notices/ICT-FaceKit.txt",
            "Tools/Face/make_head.py",
            "Tools/Face/add_shapes.py",
            "Tools/Face/find_face.py",
            "Tests/Shore/test_add_shapes.py",
            "Examples/Water/Shoal.h",
            "Examples/Water/Counterflow.cpp",
            "Examples/Water/EngineWater/CoveWaterBridge.cpp",
            "Examples/Water/Web/Module.cpp",
            "Examples/Water/Web/Game.js",
            "Examples/Water/Web/Ballast.html.in",
            "Examples/Water/Web/Ballast.js",
            "Examples/Water/Web/Harbour.js",
            "Examples/Water/Web/FrameClock.js",
            "Examples/Water/Web/AfterformWater.d.mts",
            "Examples/Water/Web/Example.mjs",
            "Examples/Water/Web/README.md",
            "Tests/Shore/test_water_bundle.py",
            "Tests/Shore/test_water_clock.py",
            "Tests/Shore/test_ballast.py",
            "Tests/Shore/test_water_game.py",
            "Tools/Water/build_web.py",
            "Tests/Shore/test_hydro.py",
            "Tests/Shore/test_update_layers.py",
            "Tests/Shore/test_update_release.py",
            "Examples/Extensions/estuary.json",
            "Docs/Extensions.md",
            "Docs/Garments.md",
            "Tools/Afterform/extensions.py",
            "Tools/Shore/install.py",
            "Tools/Tissue/add_seat.py",
            "Tools/Tissue/seat_shapes.py",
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
        if len(sys.argv) > 2:
            # Rebuilding from a portable source extraction must not silently change a
            # checked example, even when the editor or Blender rewrites file metadata.
            with zipfile.ZipFile(sys.argv[2]) as remade:
                assert z.namelist() == remade.namelist(), "Rebuilt kit inventory changed"
                differences = [n for n in z.namelist() if z.read(n) != remade.read(n)]
                assert not differences, ("Rebuilt kit content changed", differences)
            assert Path(sys.argv[1]).read_bytes() == Path(sys.argv[2]).read_bytes(), "Kit ZIP changed"
            print("PASS kit reproduced byte for byte from the extracted source")
print("PASS release identity, all nine runtime modules and short setup guide")
