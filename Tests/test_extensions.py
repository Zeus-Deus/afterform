"""Validate the project-owned Afterform extension contract and safe discovery."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "Plugins/AfterformExtensions"
meta = json.loads((PLUGIN / "AfterformExtensions.uplugin").read_text())
assert meta["EnabledByDefault"] is False
assert meta["Modules"] == [{"Name": "AfterformExtensions", "Type": "Runtime", "LoadingPhase": "Default"}]
rule = (PLUGIN / "Source/AfterformExtensions/AfterformExtensions.Build.cs").read_text()
assert '"AfterformCore"' not in rule and '"PlayRelay"' not in rule
assert "no automatic tick" in (PLUGIN / "README.md").read_text()

SPEC = importlib.util.spec_from_file_location("afterform_extensions", ROOT / "Tools/Afterform/extensions.py")
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def write(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value) + "\n")


base_manifest = {
    "id": "animal_fur",
    "version": 1,
    "capabilities": ["guides", "contact"],
    "providers": ["quadruped_fur", "tail_contact"],
}

with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as tmp:
    folder = Path(tmp) / ".afterform/extensions"
    folder.mkdir(parents=True)
    write(folder / "animal.json", base_manifest)
    write(
        folder / "seat.json",
        {"id": "seat_response", "version": 2, "capabilities": ["tissue"], "providers": ["seat_pressure"]},
    )
    found = MODULE.read_manifests(folder)
    assert [item["id"] for item in found] == ["animal_fur", "seat_response"]
    assert MODULE.validate_manifest(base_manifest) == base_manifest
    water = {**base_manifest, "id": "estuary", "capabilities": ["water", "materials"], "providers": ["survey_current"]}
    assert MODULE.validate_manifest(water) == water

    write(folder / "bad.json", {**base_manifest, "id": "../escape"})
    try:
        MODULE.read_manifests(folder)
    except MODULE.ExtensionContractError as exc:
        assert "id" in str(exc)
    else:
        raise AssertionError("bad manifest ID was accepted")
    (folder / "bad.json").unlink()

    write(folder / "duplicate.json", {**base_manifest, "id": "other", "providers": ["seat_pressure"]})
    try:
        MODULE.read_manifests(folder)
    except MODULE.ExtensionContractError as exc:
        assert "provider" in str(exc)
    else:
        raise AssertionError("duplicate provider was accepted")
    (folder / "duplicate.json").unlink()

    write(folder / "unknown.json", {**base_manifest, "id": "unknown", "capabilities": ["commands"]})
    try:
        MODULE.read_manifests(folder)
    except MODULE.ExtensionContractError as exc:
        assert "capabilit" in str(exc)
    else:
        raise AssertionError("unknown capability was accepted")
    (folder / "unknown.json").unlink()

    nested = folder / "nested"
    nested.mkdir()
    write(nested / "hidden.json", base_manifest)
    try:
        MODULE.read_manifests(folder)
    except MODULE.ExtensionContractError as exc:
        assert "directory" in str(exc)
    else:
        raise AssertionError("nested extension manifest was accepted")
    (nested / "hidden.json").unlink()
    nested.rmdir()

    link = folder / "redirect.json"
    link.symlink_to(folder / "animal.json")
    try:
        MODULE.read_manifests(folder)
    except MODULE.ExtensionContractError as exc:
        assert "symlink" in str(exc)
    else:
        raise AssertionError("extension symlink was followed")

    root_link = Path(tmp) / "dangling-root"
    root_link.symlink_to(Path(tmp) / "missing-root")
    try:
        MODULE.read_manifests(root_link)
    except MODULE.ExtensionContractError as exc:
        assert "directory" in str(exc)
    else:
        raise AssertionError("dangling extension root symlink was accepted")

examples = MODULE.read_manifests(ROOT / "Examples/Extensions")
assert [item["id"] for item in examples] == ["animal_fur", "estuary", "seat_pressure"]

with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as tmp:
    project = Path(tmp) / "Project.uproject"
    project.write_text(json.dumps({"EngineAssociation": "5.9", "Plugins": []}) + "\n")
    installer = ROOT / "Tools/Shore/install.py"
    result = subprocess.run(
        [sys.executable, str(installer), str(project), "extensions", "--apply"],
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert (project.parent / "Plugins/AfterformExtensions").is_dir()
    assert not (project.parent / "Plugins/AfterformCore").exists()

print("PASS versioned project extension manifests, provider uniqueness and safe discovery")
