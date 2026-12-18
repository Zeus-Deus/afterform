"""An unrelated local file must never be smuggled into a source or plugin download."""

import importlib.util, tempfile, os
from pathlib import Path

R = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("release", R / "Tools/Release/archive.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
assert hasattr(m, "module_files") and hasattr(m, "reviewed_paths"), (
    "kit does not yet isolate the six reviewed plugins"
)
with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as tmp:
    base = Path(tmp)
    p = base / "Plugins/AfterformCore"
    (p / "Source").mkdir(parents=True)
    for name in ("AfterformCore.uplugin", "Source/example.cpp", "Source/NOT-REVIEWED.cpp", ".env.local"):
        (p / name).write_text("fixture")
    m.BASE = base
    scope = {"Plugins/AfterformCore/AfterformCore.uplugin", "Plugins/AfterformCore/Source/example.cpp"}
    assert {s for s, p in m.module_files(scope)} == scope
    (p / "Source/example.cpp").unlink()
    (p / "Source/example.cpp").symlink_to(p / "Source/NOT-REVIEWED.cpp")
    try:
        list(m.module_files(scope))
    except (ValueError, AssertionError):
        pass
    else:
        raise AssertionError("unsafe symlink in kit")
    import json
    import shutil

    proj = base / "release"
    proj.mkdir()
    u = base / "Afterform.uproject"
    sample = {
        "Plugins": [
            {"Name": "AfterformCore", "Enabled": True},
            {
                "Name": "PlayRelay",
                "Enabled": True,
                "Optional": True,
                "TargetConfigurationDenyList": ["Test", "Shipping"],
            },
        ]
    }
    u.write_text(json.dumps(sample))
    shutil.copyfile(u, proj / u.name)
    m.STAGE = proj
    assert hasattr(m, "stage_descriptor"), "Portable staging must remove the optional adapter"
    m.stage_descriptor()
    assert json.loads((proj / u.name).read_text())["Plugins"] == sample["Plugins"][:1]
    assert json.loads(u.read_text()) == sample, "changed the author's local project"
    (proj / u.name).unlink()
    (proj / u.name).symlink_to(u)
    try:
        m.stage_descriptor()
    except (ValueError, AssertionError):
        pass
    else:
        raise AssertionError("never follow a redirected descriptor")
with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as tmp:
    staged = Path(tmp) / "README.md"
    staged.write_bytes((R / "README.md").read_bytes())
    stage = Path(tmp)
    setattr(m, "STAGE", stage)
    import hashlib
    manifest = {"version": 1, "files": {"README.md": hashlib.sha256(staged.read_bytes()).hexdigest()}}
    (stage / ".afterform-stage-manifest.json").write_text(json.dumps(manifest))
    assert m.staged_manifest_matches("README.md", staged)
    staged.write_bytes(staged.read_bytes() + b"\nmutated")
    assert not m.staged_manifest_matches("README.md", staged)
print("PASS only reviewed source files; unrelated files, optional adapter and symlink substitutions excluded")
