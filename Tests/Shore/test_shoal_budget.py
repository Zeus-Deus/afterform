"""Same high physics, daylight Drift lens, tick 170, three presentation budgets.

Compare the contact zone, open channel and visible gravel, not every glint. A cheap
reflection need not trace the same rays but should still see a shadowed bank.
"""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image

parser = argparse.ArgumentParser(description=__doc__)
for name in ("low", "medium", "high"):
    parser.add_argument(name, type=Path)
args = parser.parse_args()
if not __debug__:
    parser.error("Assertions must be enabled")


def physical(folder, optics):
    info = json.loads((folder / "report.json").read_bytes())
    assert info["view"] == "drift" and info["start"] == 170 and info["quality"] == "high"
    assert info["pass"] == 0 and info["rate"] == 30 and info["mode"] == "swell"
    assert info["light"] == "day" and info["marker"] == 0 and info["bed"] == "survey"
    assert info["impacts"] == info["deferred"] == 0
    assert info["optics"] == optics and info["linked"] == 0
    assert info["mirror"] == int(optics == "high")
    rows = list(csv.DictReader((folder / "water.csv").read_text().splitlines()))
    assert len(rows) == info["frames"] == len(list(folder.glob("frame*.png"))) >= 12
    for i, row in enumerate(rows):
        assert int(row["frame"]) == i and int(row["tick"]) == 170 + 2 * (i + 1)
        assert int(row["uploads"]) == i + 2 and int(row["deferred"]) == 0
    assert info["uploads"] == int(rows[-1]["uploads"]) == len(rows) + 1
    views = info["mirror_views"]
    assert type(views) is int and (
        info["uploads"] <= views <= info["uploads"] + 2 if info["mirror"] else views == 0
    ), (optics, "mirror views vs uploads", views, info["uploads"])
    return [{k: v for k, v in row.items() if k not in ("solver_ms", "uploads", "deferred")} for row in rows]


assert physical(args.low, "low") == physical(args.medium, "medium") == physical(args.high, "high"), (
    "drawing must not change the water"
)


def read(folder, i):
    with Image.open(folder / f"frame{i:05d}.png") as im:
        assert im.size == (1280, 720)
        return np.asarray(im.convert("RGB"), dtype=np.float32).mean(2)


matched = np.asarray([[read(d, i) for d in (args.low, args.medium, args.high)] for i in (0, 2, 4, 6, 8, 11)])
for label, box, limit in (
    ("open sea", np.s_[244:295, 510:681], 6),
    ("near bed", np.s_[510:682, 255:1118], 7),
    ("right flank", np.s_[311:365, 970:1220], 26),
    ("right foot", np.s_[256:308, 832:1054], 24),
    ("left shore", np.s_[286:368, 102:322], 19),
):
    frames = matched[:, :, box[0], box[1]]
    light = frames.mean((0, 2, 3))
    contrast = frames.std((0, 2, 3))
    print(label, "levels", np.round(light, 1), "contrast", np.round(contrast, 1))
    if label == "right flank":
        # Isolated survey rays used to create abrupt segment ends on the medium preset.
        hard = (np.abs(np.diff(frames, axis=2)) > 74).mean((0, 2, 3))
        print("abrupt vertical edges", np.round(hard, 4))
        glints = (frames > 165).mean((0, 2, 3))
        edges = (np.abs(np.diff(frames, axis=2)) > 28).mean((0, 2, 3))
        print("highlights", np.round(glints, 4), "ripple edges", np.round(edges, 4))
        # Compare corresponding pixels, not hashes: temporal jitter alone changes the PNGs.
        # On two captures, median same-budget MAE was <8 levels here, cross-budget >17.
        for i, j in ((0, 1), (0, 2), (1, 2)):
            delta = np.abs(frames[:, i] - frames[:, j]).mean((1, 2))
            assert np.median(delta) > 12, ("indistinguishable optical budgets", i, j, delta)
        # A swap is distinct too. The wider five-probe cone admits more sky on this bank;
        # the actual mirrored rocks resolve more ripple edges than either approximation.
        assert light[0] > light[1] + 6, ("expected brighter low reflection", light)
        assert edges[2] > max(edges[:2]) + 0.02, ("missing high reflection detail", edges)
        assert min(glints) > 0.012 and min(edges) > 0.032 and edges[1] > 0.055, "lost reflected ripples"
        assert abs(light[1] - light[2]) < 12, "medium reflection is too dark"
        assert hard[1] < 0.022 and hard[1] < hard[2] + 0.01, "hard ray cutoff across the medium bank"
    assert max(abs(light - light[-1])) < limit, (label, "missing bank reflection or wrong exposure")
    assert min(contrast) > 12, (label, "lost texture")
    if label.startswith("right"):
        bright = (frames > 170).mean((0, 2, 3))
        assert max(bright) < 0.33 and max(bright) - min(bright) < 0.23, (label, "sky filling a rock face")
        assert 60 < min(light) <= max(light) < 144
    if label == "open sea":
        assert min(light) > 164, "open channel was darkened with the rocks"
print("PASS: identical physical traces; optically distinct water keeps its rock contact and open sky")
