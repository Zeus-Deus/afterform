"""The release needs a reproducible installation and the new authoring and lighting features."""

from pathlib import Path
import json, sys

root = Path(__file__).resolve().parents[1]
version = "0.6.1"
assert ("ProjectVersion=" + version) in (root / "Config/DefaultGame.ini").read_text(), (
    "Unmarked follow-up to 0.5.0"
)
meta = json.loads((root / "Plugins/AfterformDynamics/AfterformDynamics.uplugin").read_bytes())
assert meta["VersionName"] == "0.6.0" and meta["Version"] == 5
for path in ("Docs/Manual.md", "Tools/Release/READ-ME.txt", "Tools/Release/Inspector.html.in"):
    text = (root / path).read_text()
    assert all(k in text for k in (version, "F6", "Window", "Dusk", "Rim")), path
    assert "0.5.0" not in text
for path in (
    "Tools/Lab/brow_motion.py",
    "Tools/Lab/complexion.py",
    "Tools/Lab/scalp.py",
    "Tools/Lab/cornea.py",
    "Tools/Lab/check_lash_coverage.py",
    "Tools/Lab/check_brow_coverage.py",
    "Tools/Lab/check_cornea.py",
    "Content/Lab/Materials/SP_ComplexionMira.uasset",
    "Content/Lab/Materials/SP_ComplexionTheo.uasset",
):
    assert (root / path).is_file(), path
plan = (root / "Tools/Release/takes.py").read_text()
for tag in ("BareLens", "StillBrow", "Window", "Dusk", "Rim"):
    assert tag in plan, tag
for name in ("light_looks", "brow_take", "eye_render"):
    assert name in (root / "Tools/Release/capture.sh").read_text()
print("PASS: 0.6.1 wardrobe and unchanged 0.6.0 plugin; lighting and facial studies available to rebuild")
