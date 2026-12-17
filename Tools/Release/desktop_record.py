"""Collect only public, assertion-verified run facts. Never ship per-install config or authentication files."""

from pathlib import Path
from PIL import Image
import csv, json, sys, hashlib

group = Path(sys.argv[1]).resolve()
root = Path(__file__).resolve().parents[2]
assert group.is_dir() and group.is_relative_to(root / "Saved/Lab")
checks, sessions = {}, []
for log in sorted(group.glob("*.log")):
    lines = log.read_text().splitlines()
    if log.stem.startswith("check-"):
        assert any(line.startswith("PASS:") for line in lines), log
        checks[log.stem[6:]] = True
    else:
        assert lines.count("Return 0") == 1 and not any("Traceback" in t for t in lines), log
        sessions.append(log.stem)
assert set(checks) == set(
    "desktop first_touch glove_live grip headshot orbit_grip pointer pool_gear relight repeat repeats_short default_hand sight step mist_live strands_live looks_live moving_lights".split()
)
assert len(sessions) == 28 and not list(group.glob("*/local.auth"))
launch = {}
for mode in ("standard", "compact", "fullscreen"):
    sample = group / mode / "download.png"
    with Image.open(sample) as im:
        launch[mode] = list(im.size)
    files = list((group / mode / "Writable Folder/Afterform/Saved/Measurements").glob("*.csv"))
    assert len(files) == 1 and ",grab," in files[0].read_text()
assert launch["compact"] == [1280, 720] and launch["standard"] == launch["fullscreen"] == [1600, 900]
shots = list(group.glob("*/instance/Saved/Stills/*.png"))
assert len(shots) == 8
for shot in shots:
    with Image.open(shot) as im:
        assert im.format == "PNG" and im.size == (1440, 810)
records = {}
for src, name in [
    ("Full", "MouseInput"),
    ("Depth", "Depth"),
    ("Orbit", "Orbit"),
    ("Repeat", "GripRepeat"),
    ("Impulses", "Impulses"),
]:
    data = sorted((group / src / "instance/Saved/Measurements").glob("*.csv"))
    assert len(data) == 1
    table = list(csv.DictReader(data[0].open()))
    assert 100 < len(table) <= 2400
    ids = sorted({int(r["contact_id"]) for r in table if r["tool"] != "none"})
    contacts = []
    for i in ids:
        v = [r for r in table if int(r["contact_id"]) == i]
        assert len({r["tool"] for r in v}) == 1
        contacts.append(
            dict(
                id=i,
                tool=v[0]["tool"],
                repeat_of=int(v[0]["repeat_of"]),
                triangle=int(v[0]["anchor_tri"]),
                held_samples=sum(int(r["held"]) for r in v),
                peak_mm=round(10 * max(float(r["distance_cm"]) for r in v), 4),
            )
        )
    records[name] = dict(
        rows=len(table), contacts=contacts, sha256=hashlib.sha256(data[0].read_bytes()).hexdigest()
    )
assert [len(v["contacts"]) for v in records.values()] == [5, 4, 1, 4, 8]
stepped = sorted((group / "Freeze/instance/Saved/Measurements").glob("*.csv"))
assert len(stepped) == 7
ends = [list(csv.DictReader(p.open()))[-1] for p in stepped]
times = [float(q["seconds"]) for q in ends]
steps = [round(120 * (b - a)) for a, b in zip(times, times[1:])]
assert steps[:5] == [0, 4, 4, 4, 24]
review = dict(
    delta_ticks=steps,
    surface_mm=[float(q["surface_mm"]) for q in ends],
    sha256=[hashlib.sha256(f.read_bytes()).hexdigest() for f in stepped],
)
info = dict(
    frame_review=review,
    platform="Linux x86-64, private X server, pointer and keyboard events",
    sessions=sessions,
    checks=checks,
    screen_sizes=launch,
    stills_checked=len(shots),
    recordings=records,
)
out = root / "Docs/Validation/Desktop.json"
out.write_text(json.dumps(info, indent=2) + "\n")
print(
    "PASS: validated",
    len(checks),
    "input scenarios over",
    len(sessions),
    "launches,",
    sum(len(t["contacts"]) for t in records.values()),
    "contact events in five exports,",
    len(shots),
    "PNG exports",
)
