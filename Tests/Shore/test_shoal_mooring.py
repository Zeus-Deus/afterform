"""Float at dawn, high detail, 1280x720, start 90 at 30 Hz. Only the marker response may change."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("active", type=Path)
parser.add_argument("bare", type=Path, help="Same shot with -AFNoCollar")
parser.add_argument("--upright", type=Path, help="Same shot with -AFNoTrim instead")
parser.add_argument("--repeat", type=Path, help="Second live-effect launch to check temporal alignment")
parser.add_argument(
    "--still-pair", type=Path, nargs=2, help="Four frames at rest and matching disabled response"
)
a = parser.parse_args()
if not __debug__:
    parser.error("Assertions must be enabled")


def trace(folder, mode):
    info = json.loads((folder / "report.json").read_bytes())
    assert info["view"] == "float" and info["quality"] == info["optics"] == "high"
    assert info["light"] == "dawn" and info["pass"] == 0 and info["start"] == 90 and info["rate"] == 30
    assert info["mode"] == mode and info["marker"] == info["mirror"] == 1 and info["bed"] == "survey"
    assert info["impacts"] == info["deferred"] == info["lab_assets"] == 0
    rows = list(csv.DictReader((folder / "water.csv").read_text(encoding="utf-8-sig").splitlines()))
    assert (
        len(rows) == info["frames"] == len(list(folder.glob("frame*.png"))) == (32 if mode == "swell" else 4)
    )
    assert info["ticks"] == 90 + 2 * len(rows) and info["uploads"] == len(rows) + 1
    assert info["uploads"] <= info["mirror_views"] <= info["uploads"] + 2
    for i, r in enumerate(rows):
        assert (
            int(r["frame"]) == i
            and int(r["tick"]) == 92 + 2 * i
            and np.isfinite([float(v) for v in r.values()]).all()
        )
    return [{k: v for k, v in r.items() if k != "solver_ms"} for r in rows]


def load(folder, i):
    with Image.open(folder / f"frame{i:05d}.png") as im:
        assert im.size == (1280, 720)
        return np.asarray(im.convert("RGB"), dtype=np.int16)


def compare(pair, mode):
    a, b = pair
    rows = trace(a, mode)
    assert rows == trace(b, mode), "the display moved the water or its clock"
    for i in range(len(rows)):
        x, y = load(a, i), load(b, i)
        # Locate top of the central float by its red paint. Do not follow its reflection.
        r, g, blue = y[192:480, 580:704].transpose(2, 0, 1)
        counts = ((r > 120) & (r > 1.8 * g) & (r > 1.8 * blue)).sum(1)
        top = int(np.argmax(counts > 34)) + 192
        assert counts.max() > 75 and 205 < top < 385, ("missing buoy", i, top)
        d = np.abs(x - y).mean(2)
        assert (d[530:, :380] > 10).sum() < 90, "contact escaped into the far corner"
        # Compare the varnished band separately from the water below the paint.
        yield d[top + 58 : top + 121, 509:775], d[top + 48 : top + 92, 574:710], d[top : top + 117, 505:780]


if a.repeat:
    # The same scene at the same tick must resolve the same wavelets, not just
    # the same CSV. A different amount of preroll may precede the last 32 frames.
    assert a.active.resolve() != a.repeat.resolve(), "Use two independent captures"
    assert trace(a.active, "swell") == trace(a.repeat, "swell")
    controls = [json.loads((d / "report.json").read_bytes()) for d in (a.active, a.repeat)]
    assert all(c.get("film_views") == c["frames"] for c in controls), "missing frame-aligned film view"
    warm = [c["warm"] for c in controls]
    assert min(warm) >= 32 and warm[0] != warm[1], "vary the warm-up on the repeat launch"
    errors = []
    for i in range(32):
        d = np.abs(load(a.active, i) - load(a.repeat, i)).mean(2)
        errors.append((float(d.mean()), float(np.mean(d > 10))))
    worst = np.max(errors, axis=0)
    print("Repeat launch: maximum mean channel error and fraction above 10", worst, flush=True)
    assert worst[0] < 0.6 and worst[1] < 0.001, "unmatched presentation history on repeat launch"

wet = [int((line > 10).sum()) for line, _, _ in compare((a.active, a.bare), "swell")]
print(
    "Changing contact pixels, moving / slack current:", np.median(wet[:10]), np.median(wet[-6:]), flush=True
)
assert 80 < np.median(wet[:10]) < 5400, "no local moving water at the tether or excessive coating"
assert np.median(wet[-6:]) < 0.28 * np.median(wet[:10]), "persistent painted ring at slack current"
if a.upright:
    tilt = [int((stripe > 18).sum()) for _, stripe, _ in compare((a.active, a.upright), "swell")]
    print("Paint responding to drag, early / late:", np.median(tilt[:10]), np.median(tilt[-6:]), flush=True)
    assert np.median(tilt[:10]) > 320 and np.median(tilt[-6:]) < 0.65 * np.median(tilt[:10]), (
        "missing or static trim"
    )
if a.still_pair:
    assert all((area > 8).sum() < 60 for _, _, area in compare(a.still_pair, "still")), (
        "spurious action at rest"
    )
print("PASS: localized mooring response, slack-water fade and matching fixed-step trajectories")
