"""Check game-owned dependencies and declarations before building either host."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODS = {
    "DockGear": ("AfterformCore", "AfterformExtensions"),
    "MillRace": ("AfterformCore", "AfterformEnvironment"),
}


def verify():
    if not __debug__:
        raise SystemExit("Assertions must be enabled")
    for plugin, needs in MODS.items():
        folder = ROOT / "Plugins" / plugin
        descriptor = folder / (plugin + ".uplugin")
        assert descriptor.is_file(), f"Missing independent plugin: {plugin}"
        data = json.loads(descriptor.read_bytes())
        assert data["EnabledByDefault"] is False and data["CanContainContent"] is False
        assert data["Modules"] == [{"Name": plugin, "Type": "Runtime", "LoadingPhase": "Default"}]
        assert data["Plugins"] == [{"Name": name, "Enabled": True} for name in needs]
        rules = (folder / "Source" / plugin / (plugin + ".Build.cs")).read_text()
        assert all('"' + dep + '"' in rules for dep in needs)
        assert not any('"' + dep + '"' in rules for dep in ("Water", "PlayRelay", "UnrealEd", *MODS))
    info = json.loads((ROOT / ".afterform/extensions/dock_gear.json").read_bytes())
    assert info == {
        "id": "dock_gear",
        "version": 1,
        "capabilities": ["materials"],
        "providers": ["dock.weathering"],
    }
    print("PASS distinct optional project dependencies; data-only descriptor")


if __name__ == "__main__":
    verify()
