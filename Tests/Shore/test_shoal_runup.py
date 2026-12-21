"""Paired high, day, Float, 30 Hz, start tick 92, empty mooring. Test only the rock coating."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("wet", type=Path)
parser.add_argument("bare", type=Path, help="same launch with -AFNoRunup")
parser.add_argument(
    "--still-pair",
    type=Path,
    nargs=2,
    metavar=("STILL", "CONTROL"),
    help="the same Float shot over still water",
)
a = parser.parse_args()
if not __debug__:
    parser.error("Assertions must be enabled")


def trace(folder, mark, mode):
    report = json.loads((folder / "report.json").read_bytes())
    assert report["quality"] == report["optics"] == "high" and report["view"] == "float"
    assert report["mode"] == mode and report["start"] == 92 and report["rate"] == 30
    assert report["light"] == "day" and report["bed"] == "survey" and report["pass"] == 0
    assert report["marker"] == report["impacts"] == report["deferred"] == 0
    assert report["mirror"] == 1 and report["uploads"] <= report["mirror_views"] <= report["uploads"] + 2
    assert report["runup"] == (465 if mark else 0), (
        "expected the surveyed face list or its explicit off control"
    )
    rows = list(csv.DictReader((folder / "water.csv").read_text(encoding="utf-8-sig").splitlines()))
    assert len(rows) == report["frames"] == len(list(folder.glob("frame*.png")))
    assert report["uploads"] == len(rows) + 1 and report["ticks"] == 92 + 2 * len(rows)
    for i, r in enumerate(rows):
        assert int(r["frame"]) == i and int(r["tick"]) == 94 + 2 * i and int(r["uploads"]) == i + 2
        assert np.isfinite([float(v) for v in r.values()]).all()
    return [{k: v for k, v in row.items() if k != "solver_ms"} for row in rows]


def difference(pair, mode):
    x, y = pair
    rows = trace(x, True, mode)
    assert rows == trace(y, False, mode), "a visual film must not feed back into the water"
    assert len(rows) == (32 if mode == "swell" else 4)
    for i in range(len(rows)):
        views = []
        for f in pair:
            with Image.open(f / f"frame{i:05d}.png") as image:
                assert image.size == (1280, 720)
                views.append(np.asarray(image.convert("RGB"), dtype=np.int16))
        yield (views[0] - views[1]).mean(2)


# The far sky and the nearest open water cannot hold a rock-borne coating.
# Look separately at diffuse darkening and grazing highlights in the measured
# waterline crop, not a whole-image average dominated by unaffected water.
dark = []
gloss = []
outside = []
motion = []
prior = None
for d in difference((a.wet, a.bare), "swell"):
    band = d[83:241, 670:1166]
    dark.append(int((band < -6).sum()))
    gloss.append(int((band > 6).sum()))
    outside.append(int((np.abs(d[:56, :352]) > 6).sum() + (np.abs(d[580:]) > 6).sum()))
    if prior is not None:
        motion.append(float(np.abs(band - prior).mean()))
    prior = band.copy()
print(
    "Median affected pixels: dark, bright; max remote change; median motion",
    np.median(dark),
    np.median(gloss),
    max(outside),
    np.median(motion),
    flush=True,
)
assert max(outside) < 45, "unmatched camera or coating escaped the bank"
assert np.median(dark) > 350 and np.median(gloss) > 65, "no legible dark rock with sparse glints"
assert np.median(gloss) < np.median(dark) * 1.5, "chalky wet edge instead of sparse glints"
assert np.median(motion) > 0.012, "static tide stripe"
if a.still_pair:
    for d in difference(a.still_pair, "still"):
        assert (np.abs(d) > 6).sum() < 60, "coating has appeared on a still-water control"
print(
    "PASS paired rock contact, identical water traces, localized changes"
    + (" and no still-water stripe" if a.still_pair else "")
)
