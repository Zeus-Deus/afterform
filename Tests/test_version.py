"""The release needs a reproducible installation and the new authoring and lighting features."""

from pathlib import Path
import json, sys

root = Path(__file__).resolve().parents[1]
version = "0.12.0"
assert ("ProjectVersion=" + version) in (root / "Config/DefaultGame.ini").read_text(), (
    "Project version does not match the reviewed kit"
)
# UE stages engine plugin settings even when none of their cloud tools are used.
settings = (root / "Config/DefaultGame.ini").read_text().split("[/Script/UnrealEd.ProjectPackagingSettings]", 1)[1]
packaging = settings.split("\n[", 1)[0].splitlines()
for section in ("/Script/MetaHumanSDKEditor.MetaHumanCloudServicesSettings",
                "/Script/MetaHumanSDKEditor.MetaHumanSDKSettings", "StudioTelemetry.Provider.Horde"):
    if "+IniSectionDenylist=" + section not in packaging:
        raise SystemExit("Missing editor service packaging filter: " + section)
if 'Tests/test_shipping_config.py "$src"' not in (root / "Tools/Release/stage.sh").read_text():
    raise SystemExit("The release must check the cooked player configuration")
meta = json.loads((root / "Plugins/AfterformDynamics/AfterformDynamics.uplugin").read_bytes())
assert meta["VersionName"] == version and meta["Version"] == 7
for path in ("Docs/Manual.md", "Tools/Release/READ-ME.txt", "Tools/Release/Inspector.html.in"):
    text = (root / path).read_text()
    # The original Movement Lab inspector replays 0.6.x evidence, not the new sample.
    expected = "0.6.1" if path.endswith("Inspector.html.in") else version
    assert all(k in text for k in (expected, "F6", "Window", "Dusk", "Rim")), path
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
print("PASS: 0.12.0 project, kit and retained Movement Lab guide")
