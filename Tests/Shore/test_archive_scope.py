"""An unrelated local file must never be smuggled into a source or plugin download."""

import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

if not __debug__:
    raise SystemExit("Assertions must be enabled")

R = Path(__file__).resolve().parents[2]
# Packaging and validation rely on checks that Python can compile out. Neither
# must write anything or print a success when assertions have been removed.
with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as tmp:
    for rel in (
        "Tools/Release/archive.py",
        "Tests/test_release.py",
        "Tests/test_distribution.py",
        "Tests/Shore/test_kit.py",
        "Tests/Shore/test_consumer_inputs.py",
        "Tests/Shore/test_water_bench.py",
        "Tests/Shore/test_hydro.py",
        "Tests/Shore/test_capture_exit.py",
        "Tests/Shore/test_relay.py",
    ):
        copy = Path(tmp) / rel
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes((R / rel).read_bytes())
        result = subprocess.run(
            [sys.executable, "-IBO", copy, "unverified"], cwd=tmp, capture_output=True, timeout=10, check=False
        )
        assert result.returncode and b"Assertions must be enabled" in result.stderr, rel
        assert not (Path(tmp) / "Dist").exists(), rel

# Empty stages and redirected or absent art cannot certify privacy.
with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as tmp:
    report_root = Path(tmp) / "Stage"

    def verify_art(expected):
        check = subprocess.run(
            [sys.executable, "-IB", R / "Tests/test_distribution.py", report_root],
            capture_output=True, timeout=10, check=False,
        )
        assert (check.returncode == 0) == expected, (report_root, check.stdout[-160:])

    verify_art(False)
    (report_root / "Content").mkdir(parents=True)
    (report_root / "SourceArt").mkdir()
    verify_art(False)
    (report_root / "Content/M.uasset").write_bytes(b"map")
    artist = report_root / "SourceArt/A.png"
    artist.write_bytes(b"image")
    verify_art(True)
    artist.write_bytes("/home/example/scene.blend".encode("utf-16le"))
    verify_art(False)
    artist.unlink()
    artist.symlink_to(report_root / "Content/M.uasset")
    verify_art(False)

# Release staging builds the project under a new path. UBT shares a mutex with other projects.
assert "-WaitMutex" in (R / "Tools/build.sh").read_text(), "parallel UE builds must queue, not fail"

spec = importlib.util.spec_from_file_location("release", R / "Tools/Release/archive.py")
assert spec and spec.loader
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
assert hasattr(m, "module_files") and hasattr(m, "reviewed_paths"), (
    "kit does not yet isolate the reviewed plugins"
)
modules = {"Afterform" + name for name in ("Core", "Dynamics", "Hair", "Cloth", "Interaction", "Environment", "Extensions", "Motion", "Face")}
assert m.MODULES == modules, "archive scope must contain exactly the stock modules"
with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as tmp:
    base = Path(tmp)
    # A rejected new archive must not replace the last usable download.
    m.DIST = base
    name = "Afterform-0.10.0-Plugins"
    previous = base / (name + ".zip")
    previous.write_bytes(b"last working archive")
    try:
        m.pack(name, "Afterform-Kit", [])
    except (subprocess.CalledProcessError, ValueError):
        pass
    else:
        raise AssertionError("accepted an empty plugin archive")
    assert previous.read_bytes() == b"last working archive", "failed validation replaced the download"
    assert list(base.iterdir()) == [previous], "leaked a partial download"
    m.BASE = base
    descriptors = {f"Plugins/{name}/{name}.uplugin" for name in modules}
    scope = descriptors | {"Plugins/AfterformWaterAdapter/AfterformWaterAdapter.uplugin"}
    for rel in scope:
        (base / rel).parent.mkdir(parents=True)
        (base / rel).write_text("fixture")
    assert {rel for rel, _ in m.module_files(scope)} == descriptors
    p = base / "Plugins/AfterformCore"
    (p / "Source").mkdir()
    for name in ("Source/example.cpp", "Source/NOT-REVIEWED.cpp", ".env.local"):
        (p / name).write_text("fixture")
    scope.add("Plugins/AfterformCore/Source/example.cpp")
    assert {rel for rel, _ in m.module_files(scope)} == descriptors | {"Plugins/AfterformCore/Source/example.cpp"}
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
    m.STAGE = stage
    import hashlib
    manifest = {"version": 1, "files": {"README.md": hashlib.sha256(staged.read_bytes()).hexdigest()}}
    (stage / ".afterform-stage-manifest.json").write_text(json.dumps(manifest))
    assert m.staged_manifest_matches("README.md", staged)
    staged.write_bytes(staged.read_bytes() + b"\nmutated")
    assert not m.staged_manifest_matches("README.md", staged)
# Check path policy in an extracted source distribution where Git is unavailable, including nested files.
with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as tmp:
    m.BASE = Path(tmp)
    inventory = m.BASE / "Tools/Release/files.txt"
    inventory.parent.mkdir(parents=True)
    runtime = "Examples/Water/Web/Runtime.js"
    web = (m.BASE / runtime).parent
    web.mkdir(parents=True)
    (m.BASE / runtime).write_text("reviewed fixture")
    inventory.write_text(runtime + "\n")
    assert m.reviewed_paths() == {runtime}
    for folder in (web, inventory.parent):
        moved = m.BASE / "Saved" / ("Unreviewed" + folder.name)
        moved.parent.mkdir(exist_ok=True)
        folder.rename(moved)
        if folder == web:
            (moved / "Runtime.js").write_text("unreviewed fixture")
        folder.symlink_to(moved, target_is_directory=True)
        try:
            m.reviewed_paths()
        except ValueError:
            pass
        else:
            raise AssertionError("accepted redirected directory: " + str(folder))
        folder.unlink()
        moved.rename(folder)
    for rel in (".env.development", "Config/credentials.json", "Source/dev.private.key", "Examples/id_ed25519", "Tests/.netrc", "Docs/private.p12", "Docs/personal.pem", "Tools/backup.uasset.bak"):
        f=m.BASE/rel
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_text("harmless fixture")
        inventory.write_text(rel+"\n")
        try:
            m.reviewed_paths()
        except ValueError:
            pass
        else:
            raise AssertionError("unexpected private file in inventory: "+rel)
print("PASS only reviewed source files; unrelated files, private names, optional adapter and symlink substitutions excluded")
