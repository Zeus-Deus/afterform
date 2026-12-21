"""Matched GPU evidence on the 1280x720 high Wash shot at 30Hz, start tick 203, no buoy."""

import argparse
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image

cli = argparse.ArgumentParser(description=__doc__)
for name in ("beauty", "no_foam", "air"):
    cli.add_argument(name, type=Path)
a = cli.parse_args()
if not __debug__:
    cli.error("Assertions must be enabled")
paths = [a.beauty, a.no_foam, a.air]


def sequence(folder, channel):
    info = json.loads((folder / "report.json").read_bytes())
    assert info["view"] == "wash" and info["start"] == 203 and info["quality"] == "high"
    assert info["pass"] == channel and info["rate"] == 30 and info["mode"] == "swell"
    assert info["light"] == "day" and info["marker"] == 0 and info["bed"] == "survey"
    assert info["mirror"] == int(not channel) and info["impacts"] == info["deferred"] == 0
    rows = list(csv.DictReader((folder / "water.csv").read_text().splitlines()))
    assert len(rows) == len(list(folder.glob("frame*.png"))) == info["frames"] >= 24
    return [
        {k: v for k, v in row.items() if k not in ("solver_ms", "uploads", "deferred")} for row in rows[:24]
    ]


assert sequence(a.beauty, 0) == sequence(a.no_foam, 0) == sequence(a.air, 3), (
    "different water in optical controls"
)


def read(folder, i):
    with Image.open(folder / f"frame{i:05d}.png") as im:
        assert im.size == (1280, 720)
        return np.asarray(im.convert("RGB"), dtype=np.float32)


reach = []
front = []
dry = []
contrast = []
rough = []
for i in (3, 7, 12, 16, 20, 23):
    full, base, field = (read(path, i) for path in paths)
    delta = np.abs(full - base).mean(2)

    def seen(y, x, field=field, delta=delta):
        ch = field[y, x]
        mask = (ch[..., 0] > 28) & (ch[..., 1] > 25)
        assert mask.sum() > 2800, "missing trace field"
        return float((delta[y, x][mask] > 16).mean())

    # The gap to camera right is beyond the simulated side bank. Projected columns
    # (x=3–9 m, y=22–35 m) must not repeat a dry wall cell into the horizon.
    if i <= 12:
        channel = field[179:185, 915:970]
        assert (channel[..., 1] > 110).mean() > 0.92 and (channel[..., 2] > 100).mean() > 0.92, (
            "dry or shallow simulation border extruded into open sea"
        )
        hue = full[169:176, 915:970].mean((0, 1))
        assert hue[2] > hue[1] and hue[1] - hue[0] < 72, "saturated strip at far shore"
    reach.append(seen(slice(245, 440), slice(815, 1090)))
    front.append(seen(slice(486, 697), slice(135, 488)))
    y, x = slice(510, 681), slice(857, 1200)
    dry.append(float((delta[y, x] > 18).mean()))
    assert float((field[y, x].max(2) < 16).mean()) > 0.99
    if i <= 12:
        grit = full[y, x].mean(2)
        dx, dy = (float(np.abs(np.diff(grit, axis=axis)).mean()) for axis in (1, 0))
        contrast.append(float(grit.std()))
        rough.append(dy / max(0.001, dx))
print("Localized wash: thin film / front / dry fractions", *(np.round(v, 3) for v in (reach, front, dry)))
print("Ground: directional step ratios and contrast", np.round(rough, 3), np.round(contrast, 2))
assert max(dry) < 0.001 and 0.12 < np.mean(front) < 0.62, "foam leaked or overtook the near wash"
assert 0.11 < np.mean(reach) < 0.55 and min(reach) > 0.035, "weak or saturated foam on wet rock margins"
assert np.mean(rough) < 1.9 and 16 < min(contrast) <= max(contrast) < 65, "streaked or featureless dry bed"
print("PASS: identical physical fields, localized wash on the observed margin and dry textured sand")
