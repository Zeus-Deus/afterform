"""Check transitive feature dependencies and editor/runtime separation."""

import json, re
from pathlib import Path

root = Path(__file__).resolve().parents[2]
project = json.loads((root / "Afterform.uproject").read_text())
enabled = {p["Name"]: p for p in project["Plugins"] if p.get("Enabled")}
if "PlayRelay" in enabled:
    relay = enabled["PlayRelay"]
    assert relay.get("Optional") is True, "a clean clone must build without the local adapter"
    assert {"Shipping", "Test"} <= set(relay.get("TargetConfigurationDenyList", []))
for short in ("Core", "Hair", "Cloth", "Interaction", "Environment", "Dynamics", "Extensions", "Motion", "Face"):
    name = "Afterform" + short
    base = root / "Plugins" / name
    assert name in enabled and (base / (name + ".uplugin")).is_file(), "Missing opt-in " + name
    desc = json.loads((base / (name + ".uplugin")).read_text())
    assert desc["Modules"][0]["Name"] == name and desc["Modules"][0]["Type"] == "Runtime"
    expected = set() if short in ("Core", "Dynamics", "Extensions") else {"AfterformCore"}
    deps = {v["Name"] for v in desc.get("Plugins", []) if v.get("Enabled")}
    rule = (base / "Source" / name / (name + ".Build.cs")).read_text()
    libs = set(re.findall(r'"([A-Za-z0-9_]+)"', rule))
    assert {d for d in deps if d.startswith("Afterform")} == expected, (short, deps)
    assert {d for d in libs if d.startswith("Afterform")} == expected, (short, libs)
    assert not libs.intersection(
        {"UnrealEd", "PlayRelay", "PythonScriptPlugin", "CUDA", "HairStrandsCore"}
    ), libs
    if short in ("Core", "Dynamics", "Interaction", "Environment", "Motion", "Face"):
        assert not libs.intersection({"ProceduralMeshComponent", "ChaosCloth", "Niagara"})
    if short != "Dynamics":
        assert desc["EnabledByDefault"] is False
print("PASS independent optional plugins; no cross-feature, authoring, relay or vendor dependency")
