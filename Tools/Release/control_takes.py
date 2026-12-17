"""Optional rendering controls, separate from the release reels.

Usage: python Tools/Release/control_takes.py /path/to/Afterform-Linux /path/to/Run /new/control/folder
The first run must already contain the photos and wet/dry wardrobe. Never substitute
an older screenshot set or use the same rendered frames for a repeatability check.
"""

from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys

project = Path(__file__).resolve().parents[2]
game, original, control = [Path(p).resolve() for p in sys.argv[1:4]]
source = original / "Saved/Takes"
target = control / "Saved/Takes"
assert source.is_dir() and not control.exists() and not control.is_relative_to(original)
plan = json.loads((original / "Run.json").read_bytes())
names = ("MiraLight7", "TheoLight7", "KitsCleanLumen")
selected = {t["name"]: t for t in plan["takes"] if t["name"] in names}
assert set(selected) == set(names)


def digest(file):
    with file.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def check_build():
    assert len(plan["build"]) == 7
    for path, expected in plan["build"].items():
        file = (game / path).resolve()
        assert file.is_relative_to(game) and digest(file) == expected, path


check_build()
for name in (*names, "MiraBareLens", "TheoBareLens", "KitsWetLumen"):
    base = source / name
    hashes = json.loads((base / "checked.json").read_bytes())
    for key, expected in hashes.items():
        path = (base / key).resolve()
        assert path.is_relative_to(base) and digest(path) == expected, path
control.mkdir(parents=True)
record = {"build": plan["build"], "takes": []}
for name in names:
    shot = selected[name]
    env = dict(
        os.environ,
        BUILD_ROOT=str(game),
        OUTPUT_ROOT=str(control),
        **{k.upper(): str(shot[k]) for k in ("rate", "width", "height", "warm")},
    )
    for key in ("DISPLAY", "WAYLAND_DISPLAY", "PYTHONPATH"):
        env.pop(key, None)
    print("Independent render:", name, flush=True)
    subprocess.run(
        ["bash", "Tools/ship_take.sh", name, str(shot["frames"]), *shot["params"]],
        cwd=project,
        env=env,
        check=True,
        timeout=1400,
    )
    base = target / name
    assert (base / "series.csv").read_bytes() == (source / name / "series.csv").read_bytes(), name
    assert len(list(base.glob("frame*.png"))) == shot["frames"]
    stats = json.loads((base / "report.json").read_bytes())
    assert stats["bindings_ok"] and stats["frames"] == shot["frames"] and stats["corneal_lens"]
    files = [base / "report.json", base / "series.csv", *sorted(base.glob("frame*.png"))]
    record["takes"].append({"settings": shot, "sha256": {f.name: digest(f) for f in files}})
check_build()
for script, arg in [("eye_control", target), ("finish_control", target / "KitsCleanLumen")]:
    subprocess.run(
        [sys.executable, "Tests/test_" + script + ".py", str(source), str(arg)], cwd=project, check=True
    )
(control / "Controls.json").write_text(json.dumps(record, indent=2) + "\n")
print("PASS: independent repeats, matching traces and player, controls kept outside release captures")
