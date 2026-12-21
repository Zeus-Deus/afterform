"""Generate every isolated source fixture without invoking UE. Detect leaked headers before UHT."""

import json
import re
import sys
import tempfile
from pathlib import Path

if not __debug__:
    raise SystemExit("Assertions must be enabled")

sys.path.insert(0, str(Path(__file__).parent))
import cloth_consumer
import consumer

with tempfile.TemporaryDirectory() as tmp:
    # An intact source tree exposes exactly its descriptor, not the entire source root.
    # A missing/dangling marker must not be reclassified as a source tree by bubblewrap.
    mount = "/kit/Afterform.uproject"
    fixture_root = Path(tmp) / "author"
    fixture_root.mkdir()
    assert mount not in consumer.installer_mounts(fixture_root)
    project_marker = fixture_root / "Afterform.uproject"
    project_marker.write_text("{}")
    mounts = consumer.installer_mounts(fixture_root)
    assert mount in mounts and project_marker in mounts and fixture_root not in mounts
    project_marker.rename(fixture_root / "moved.uproject")
    project_marker.symlink_to(fixture_root / "moved.uproject")
    assert mount not in consumer.installer_mounts(fixture_root)
    for key in [*consumer.LAYERS, "engine-water", "cloth"]:
        project = Path(tmp) / key / "Tide"
        if key == "cloth":
            cloth_consumer.prepare(project)
            modules = cloth_consumer.EXPECTED
            fixture = "Cape"
        else:
            layer = "environment" if key == "engine-water" else key
            fixture, _, modules = consumer.LAYERS[layer]
            adapter = consumer.ROOT / "Examples/Water/EngineWater" if key == "engine-water" else None
            consumer.create_project(project, layer, adapter)
        # A missing reference alone does not turn off transitive UE defaults.
        refs = json.loads((project / "Tide.uproject").read_text())["Plugins"]
        water = [r["Enabled"] for r in refs if r["Name"] == "Water"]
        assert water == [key == "engine-water"], (key, "must opt in or out of Epic Water", water)
        folder = project / "Source/Tide"
        source = Path(__file__).with_name("ConsumerFixtures") / (fixture + ".cpp")
        expected = {"Tide.cpp", "Tide.Build.cs"}
        if source.with_suffix(".h").exists():
            expected.add(source.with_suffix(".h").name)
        if key == "engine-water":
            expected.update(("CoveWaterBridge.cpp", "CoveWaterBridge.h"))
        assert {p.name for p in folder.iterdir()} == expected, (
            key + " has an unrelated generated source/header"
        )
        assert (folder / "Tide.cpp").read_bytes() == source.read_bytes()
        if fixture == "Tide":
            assert "FLOW SWAP PASS" in source.read_text(), (
                "Consumer never verifies replacing its game-owned source"
            )
        rules = (folder / "Tide.Build.cs").read_text()
        assert set(re.findall(r'"(Afterform\w+)"', rules)) == set(modules), key
        assert ('"Water"' in rules) == (key == "engine-water")
print("PASS: isolated headers, sources and dependencies for every fixture including the Blender cape")
