"""Exercise the pick-list installer locally, including repeat/undo and refusing to replace edits."""

from pathlib import Path
import subprocess, sys, json, tempfile, os

R = Path(__file__).resolve().parents[2]
installer = R / "Tools/Shore/install.py"
assert installer.exists(), "No guided plugin setup for a different project"
with tempfile.TemporaryDirectory(prefix="Shore Consumer ", dir=os.getenv("TMPDIR")) as tmp:
    base = Path(tmp)
    u = base / "Consumer.uproject"
    d = {
        "FileVersion": 3,
        "EngineAssociation": "5.9",
        "Description": "A different project",
        "Plugins": [{"Name": "Existing", "Enabled": True}],
    }
    u.write_text(json.dumps(d))
    original = u.read_bytes()

    def run(*argv, ok=True):
        c = subprocess.run([sys.executable, str(installer), str(u), *argv], text=True, capture_output=True)
        assert (c.returncode == 0) == ok, (argv, c.stdout, c.stderr)
        return c.stdout + c.stderr

    core = {"Name": "AfterformCore", "Enabled": True}
    for refs in ([core, dict(core, Name="afterformcore")], [dict(core, Enabled="false")], [dict(core, Enabled=1)]):
        malformed = json.dumps(dict(d, Plugins=refs)).encode()
        u.write_bytes(malformed)
        assert "exactly one enabled" in run("hair", "--apply", ok=False)
        assert u.read_bytes() == malformed and set(base.iterdir()) == {u}
    u.write_bytes(original)

    plan = run("hair", "environment")
    assert "AfterformCore" in plan and not (base / "Plugins").exists() and u.read_bytes() == original
    run("hair", "environment", "--apply")
    desired = {"AfterformHair", "AfterformCore", "AfterformEnvironment"}
    assert {a.name for a in (base / "Plugins").iterdir()} == desired
    cfg = json.loads(u.read_text())
    assert cfg["Description"] == d["Description"] and {
        x["Name"] for x in cfg["Plugins"] if x["Enabled"]
    } == desired | {"Existing"}
    assert not list(base.rglob("Binaries")) and not list(base.rglob("Intermediate"))
    run("hair", "environment", "--apply")
    assert json.loads(u.read_text()) == cfg
    run("--undo", "--apply")
    assert u.read_bytes() == original and not list((base / "Plugins").glob("Afterform*"))
    run("dynamics", "--apply")
    assert (base / "Plugins/AfterformDynamics").is_dir() and not (base / "Plugins/AfterformCore").exists()
    flag = next(base.rglob("AfterformDynamics.uplugin"))
    flag.write_text("custom local edits")
    run("--undo", "--apply", ok=False)
    assert flag.read_text() == "custom local edits"
with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as tmp:
    base = Path(tmp)
    u = base / "Other.uproject"
    u.write_bytes(original)
    dest = base / "Plugins/AfterformHair"
    dest.mkdir(parents=True)
    (dest / "private.txt").write_text("must stay")
    run("hair", "--apply", ok=False)
    assert (
        u.read_bytes() == original
        and (dest / "private.txt").read_text() == "must stay"
        and not (base / "Plugins/AfterformCore").exists()
    )
print("PASS install preview, explicit application, feature isolation, exact undo and conflict refusal")
