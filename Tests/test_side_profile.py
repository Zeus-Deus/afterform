"""Verify unobstructed stills and synchronized sensor samples from an installed player's F5/F9 study."""

from pathlib import Path
import hashlib, csv, sys, json
import cv2 as cv
import numpy as np

root, recipe = [Path(s).resolve() for s in sys.argv[1:3]]
index = root / "Side.json"
assert index.is_file(), "No paused clean-profile sequence"
record = json.loads(index.read_bytes())
assert record["build"] == json.loads(recipe.read_bytes())["build"]
assert len(record["build"]) == 7
assert [f["tick"] for f in record["stills"]] == list(range(0, 100, 4))
assert not (root / "local.auth").exists()


def sha(file):
    with file.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


series = root / "Trace.csv"
assert sha(series) == record["series"]
rows = list(csv.DictReader(series.open()))
assert len(rows) < 2400 and len(rows[0]) == 71
assert {r["athlete"] for r in rows} == {"Mira"}
assert all(r["kit"] == "0" for r in rows)
assert {r["tool"] for r in rows} == {"none", "grab"}
assert np.allclose(np.diff([float(r["seconds"]) for r in rows]), 1 / 120, atol=0.000002)
first = record["stills"][0]["row"]
assert first > 0 and record["stills"][-1]["row"] == len(rows) - 1
assert len({r["anchor_tri"] for r in rows[first:] if r["tool"] == "grab"}) == 1
# Every paused export must be an exact prefix of the final trace; images
# alone cannot prove timing. Motion is measured independently in pixels too.
lines = series.read_bytes().splitlines(keepends=True)
stills, travel, outline = [], [], []
for j, state in enumerate(record["stills"]):
    i = state["row"]
    assert hashlib.sha256(b"".join(lines[: i + 2])).hexdigest() == state["export"]
    assert i == first + 4 * j
    r = rows[i]
    path = root / f"Side-{j:02d}.png"
    assert sha(path) == state["image"]
    img = cv.imread(str(path))
    assert img.shape == (810, 1440, 3)
    stills.append(img)
    # Front edge of the teal training shirt, away from the neutral backdrop.
    b, g, red = cv.split(img[368:389, 651:838].astype(float))
    is_shirt = (b > red * 1.65) & (g > red * 1.45) & (g > 43) & (g > b * 0.69)
    right = np.where(is_shirt, np.arange(651, 838), 0).max(1)
    assert np.min(right) > 660 and np.max(right) < 833
    outline.append(float(np.median(right)))
    travel.append(round(float(r["surface_mm"]), 3))
    if j <= 12:
        assert r["tool"] == "grab" and r["contact_region"] == "2" and r["held"] == "1"
        assert abs(float(r["drag_cm"])) < 0.01
        assert float(r["grip_cm"]) * (1 if j == 0 else -1) > 3.9
    else:
        assert r["held"] == "0"
    assert float(r["firmness"]) == float(rows[first]["firmness"])
    assert abs(float(r["speed_cm_s"])) < 0.01
assert outline[0] - outline[12] > 20 and outline[14] - outline[12] > 6
assert outline[12] < outline[-1] < outline[0]
assert np.corrcoef(travel, outline)[0, 1] > 0.89, "Visible edge must follow the held and released trace"
print("Measured silhouette, pull / press / rebound / settled (px):", [outline[j] for j in (0, 12, 14, 24)])
assert travel[0] > 25 and travel[12] < -25
assert travel[14] > 4 and abs(travel[-1]) < 0.02
assert rows[first + 48]["held"] == "1" and rows[first + 49]["held"] == "0"
assert all(r["held"] == "0" for r in rows[first + 49 :])
for j in (0, 12, 14):
    diff = cv.absdiff(stills[j], stills[-1])
    center = diff[205:612, 466:1080]
    left, right = diff[110:680, :150], diff[110:680, 1290:]
    print(
        j,
        travel[j],
        "mm, body, left and right background MAE",
        np.round([center.mean(), left.mean(), right.mean()], 3),
    )
    assert max(left.mean(), right.mean()) < 2.8 and center.mean() > 2.0 * max(left.mean(), right.mean())
assert len({s["image"] for s in record["stills"]}) >= 18
print("PASS: 25 independently saved positions, one active grip, inward press, 12 release frames at 30 Hz")
print("Normal offset mm:", travel)
