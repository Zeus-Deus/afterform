"""Attach the one-take window recording with no absolute filenames or private profile settings."""

from pathlib import Path
import hashlib
import csv
import json
import shutil
import subprocess
import sys

import cv2 as cv

root = Path(__file__).resolve().parents[2]
case, film, run = [Path(p).resolve() for p in sys.argv[1:4]]
assert case.is_dir() and film.is_file() and run.is_dir()
assert case.is_relative_to(root / "Saved/Lab") and not (case / "local.auth").exists()
report = root / "Docs/Validation/Live.json"
series = root / "Docs/Examples/Live.csv"
public = root / "Dist"
public.mkdir(exist_ok=True)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


for test, arg in [("proof", run), ("film", film)]:
    subprocess.run(
        [sys.executable, str(root / f"Tests/test_live_{test}.py"), str(case), str(arg)], check=True
    )
raw = json.loads((case / "Events.json").read_bytes())
(src,) = (case / "instance/Saved/Measurements").glob("*.csv")
with src.open() as stream:
    rows = list(csv.DictReader(stream))
assert len(rows[0]) == 71 and all(r["tool"] in ("none", "grab") and r["athlete"] == "Mira" for r in rows)
assert b"/home/" not in src.read_bytes() and b"\\Users\\" not in src.read_bytes()
ids = sorted({int(r["contact_id"]) for r in rows if r["tool"] == "grab"})
assert len(ids) == 2
summary = []
for which in ids:
    group = [r for r in rows if int(r["contact_id"]) == which]
    release = next(k for k, r in enumerate(group) if r["held"] == "0")
    settled = next(
        k for k in range(release, len(group)) if all(float(r["distance_cm"]) < 0.1 for r in group[k:])
    )
    dt = float(group[settled]["seconds"]) - float(group[release]["seconds"])
    summary.append(
        dict(
            id=which,
            firmness=round(100 * float(group[0]["firmness"])),
            peak_mm=round(max(float(r["distance_cm"]) for r in group) * 10, 4),
            below_mm_ms=round(1000 * dt),
            trace_samples=len(group),
        )
    )
clip = cv.VideoCapture(str(film))
frames = int(clip.get(cv.CAP_PROP_FRAME_COUNT))
clip.release()
info = {k: raw[k] for k in ("build", "capture", "markers", "fps", "source")}
info.update(
    film=sha(film),
    series=sha(src),
    samples=len(rows),
    frame_count=frames,
    contacts=summary,
    held_samples=sum(1 for r in rows if int(r["contact_id"]) == ids[0] and r["held"] == "1"),
)
assert info["build"] == json.loads((run / "Run.json").read_bytes())["build"]
for s, dest in [(src, series), (src, public / "Afterform-Live.csv"), (film, public / "Afterform-Live.mp4")]:
    if s.resolve() != dest.resolve():
        shutil.copyfile(s, dest)
    assert sha(s) == sha(dest)
report.write_text(json.dumps(info, indent=2) + "\n")
subprocess.run(
    [
        sys.executable,
        str(root / "Tests/test_live_evidence.py"),
        str(public / "Afterform-Live.mp4"),
        str(run / "Run.json"),
    ],
    check=True,
)
print("PASS: exported live video and matching CSV,", frames, "frames and", len(rows), "samples")
