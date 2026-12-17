"""Build a portable frame inspector from the verified PNGs and the one underlying 120 Hz trace."""

from base64 import b64encode
import csv
import io
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image

home = Path(__file__).resolve().parents[2]
source, plan, target = [Path(p).resolve() for p in sys.argv[1:4]]
subprocess.run([sys.executable, str(home / "Tests/test_side_profile.py"), str(source), str(plan)], check=True)
assert target.suffix == ".html" and not target.is_relative_to(source)
shots = json.loads((source / "Side.json").read_bytes())["stills"]
trace = source / "Trace.csv"
rows = list(csv.DictReader(trace.open()))
first, last = (shots[k]["row"] for k in (0, -1))
release = next(j for j in range(first, last + 1) if rows[j]["held"] == "0")
quiet = 1 + max(j for j in range(release, last + 1) if float(rows[j]["distance_cm"]) >= 0.1)
close = next(j for j in range(quiet, last + 1) if rows[j]["tool"] == "none")
assert close - quiet >= 12 and first + 49 == release
assert all(r["tool"] == "grab" and r["held"] == "0" for r in rows[release:close])
assert len({r["anchor_tri"] for r in rows[first:close]}) == 1
assert len({r["firmness"] for r in rows[first : last + 1]}) == 1
assert len({r["kit"] for r in rows[first : last + 1]}) == 1
signals = [float(r["surface_mm"]) for r in rows[first : last + 1]]
assert len(signals) == 97 and max(map(abs, signals)) < 45
frames = []
for j, state in enumerate(shots):
    p = source / f"Side-{j:02d}.png"
    with Image.open(p) as frame:
        crop = frame.convert("RGB").crop((382, 62, 994, 674))
    buf = io.BytesIO()
    crop.save(buf, format="WEBP", lossless=True, method=4)
    frames.append("data:image/webp;base64," + b64encode(buf.getvalue()).decode("ascii"))
# A reference, not a reconstruction: take the last frame's shirt boundary directly in image space.
r, g, b = np.asarray(crop, dtype=float).transpose(2, 0, 1)
mask = (b > 1.65 * r) & (g > 1.45 * r) & (g > 43) & (g > b * 0.69)
xs = np.arange(668, 801) - 382
edge = np.where(mask[294 - 62 : 392 - 62, xs], xs, 0).max(axis=1)
assert np.min(edge) > 288 and np.max(edge) < 415
outline = " ".join(f"{x + 1},{y + 232}" for y, x in enumerate(edge))
frames_data = dict(
    first=first,
    release=release - first,
    end=quiet - first,
    signal=signals,
    ms=round(1000 * (quiet - release) / 120),
    shots=frames,
    force=round(100 * float(rows[first]["force"])),
    firmness=round(100 * float(rows[first]["firmness"])),
)
page = (home / "Tools/Release/SideStudy.html.in").read_text()
for key, value in {
    "DATA": json.dumps(frames_data, separators=(",", ":")),
    "CSV": b64encode(trace.read_bytes()).decode("ascii"),
    "EDGE": outline,
}.items():
    token = "@@" + key + "@@"
    assert page.count(token) == 1
    page = page.replace(token, value)
assert "@@" not in page
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(page)
print(
    "Built offline side study:",
    len(frames),
    "frames,",
    len(rows),
    "samples including lead-in,",
    target.stat().st_size,
    "bytes",
    hashlib.sha256(target.read_bytes()).hexdigest(),
)
