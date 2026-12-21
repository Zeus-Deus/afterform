"""Matched high/impact/30 fps takes. Beads must rise on the first drop, not only after shader warm-up."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("treatment", type=Path)
parser.add_argument("control", type=Path)
parser.add_argument("--dawn-pair", type=Path, nargs=2, metavar=("SPRAY", "CLEAR"))
a = parser.parse_args()
if not __debug__:
    parser.error("Assertions must be enabled")


def take(folder, flag, light="day"):
    report = json.loads((folder / "report.json").read_bytes())
    assert report["view"] == "impact" and report["rate"] == 30 and report["quality"] == "high"
    assert report["mode"] == "still" and report["marker"] == 0 and report["spray"] == flag
    assert report["impacts"] == 1 and report["deferred"] == 0 and report["light"] == light
    rows = list(csv.DictReader((folder / "water.csv").read_text().splitlines()))
    assert (
        len(rows) == report["frames"]
        and report["uploads"] >= len(rows)
        and len(rows) == len(list(folder.glob("frame*.png")))
    )
    return rows


t = take(a.treatment, 1)
c = take(a.control, 0)
first = next(i for i, row in enumerate(t) if int(row["impact_count"]))
assert first >= 4 and min(len(t), len(c)) > first + 26
for i in range(first + 27):
    assert all(
        t[i][k] == c[i][k]
        for k in (
            "frame",
            "tick",
            "time_s",
            "marker_z_m",
            "peak_cm",
            "impact_count",
            "volume_m3",
            "exchange_m3",
        )
    )
    assert int(c[i]["drops"]) == 0 and int(c[i]["reentry"]) == 0
    if i < first:
        assert int(t[i]["drops"]) == 0
assert int(t[first]["drops"]) >= 100 and t[first + 26]["reentry"] == t[first]["drops"]


def picture(d, i):
    with Image.open(d / f"frame{i:05d}.png") as im:
        return np.asarray(im.convert("RGB"), dtype=np.int16)


if a.dawn_pair:
    warm, off = a.dawn_pair
    morning, baseline = take(warm, 1, "dawn"), take(off, 0, "dawn")
    for i in [first + 2, first + 4, first + 7]:
        for left, right in ((morning, t), (baseline, c)):
            assert all(
                left[i][k] == right[i][k] for k in ("tick", "drops", "peak_cm", "impact_count", "volume_m3")
            )
        casts = []
        for wet, dry in ((a.treatment, a.control), (warm, off)):
            image = picture(wet, i)
            solid = np.abs(image - picture(dry, i)).mean(2) > 55
            assert solid.sum() > 900, "missing lit splash"
            casts.append(float(np.median((image[..., 0] - image[..., 2])[solid])))
        print("Spray red minus blue, day and dawn:", casts, flush=True)
        assert casts[0] < -4 and 4 < casts[1] < 52 and casts[1] - casts[0] > 18, (
            "spray should warm at sunrise without a strong copper cast"
        )

fraction = []
for i in range(first - 3, first + 27):
    image, reference = picture(a.treatment, i), picture(a.control, i)
    assert image.shape == reference.shape and image.shape[1] >= 960
    delta = np.abs(image - reference).mean(2)
    h, w = delta.shape
    centre = delta[h // 8 : h * 5 // 8, w // 3 : w * 2 // 3]
    fraction.append(float((centre > 22).mean()))
    # The long outgoing arc reaches the far left at +14 frames. The distant cliff cannot be hit.
    rock = delta[h // 20 : h // 6, -w // 10 :]
    assert (rock > 25).mean() < 0.001, "unmatched controls"
    if i < first:
        assert (delta > 25).mean() < 0.001, "pre-impact mismatch"
print("changed upper-centre fraction, drop through +9", np.round(fraction[3:13], 4), flush=True)
assert max(fraction[:3]) < 0.001, "visible spray before drop"
assert fraction[5] > 0.003 and fraction[7] > 0.02, "late or invisible first impact"
# First breakup should erode over several frames rather than losing all of the
# connected rim at once. Require much less coverage after 0.3 s than at the apex.
peak = max(fraction[3:11])
assert 0.14 * peak < fraction[11] < 0.6 * peak and fraction[12] < 0.3 * peak, (
    "abrupt film breakup or lingering sheet"
)
assert max(fraction[-3:]) < 0.002, "stale spray after landing"
print(
    "PASS: prompt airborne response, same primary wake, no stale curtain, return count",
    t[first + 26]["reentry"],
)
