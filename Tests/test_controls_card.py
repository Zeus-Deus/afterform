"""Check every photograph, shortcut and command in the single-screen keyboard reference."""

import csv
import json
from pathlib import Path
import runpy
import sys
import tempfile

import cv2 as cv
import numpy as np

root = Path(__file__).resolve().parents[1]
takes = Path(sys.argv[1]).resolve()
published = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None
script = root / "Tools/Release/controls_card.py"
assert script.is_file(), "No single-screen keyboard reference"
sys.path.insert(0, str(script.parent))
import boards

labels = []
original = boards.label


def check(d, x, y, msg, size=20, color=boards.white, bold=585, anchor="lm"):
    bounds = d.textbbox((x, y), msg, font=boards.font(size, bold), anchor=anchor)
    a, b, c, e = bounds
    assert a >= 24 and b > 6 and c <= 1896 and e <= 1346, (msg, bounds)
    for (p, q, r, s), other in labels:
        assert min(c, r) < max(a, p) or min(e, s) < max(b, q), (msg, other)
    labels.append((bounds, msg))
    return original(d, x, y, msg, size, color, bold, anchor)


boards.label = check
with tempfile.TemporaryDirectory(dir=root / "Saved/Lab") as td:
    card = Path(td) / "Keys.jpg"
    sys.argv = [str(script), str(takes), str(card)]
    runpy.run_path(str(script), run_name="__main__")
    if published is not None:
        assert published.read_bytes() == card.read_bytes()
    image = cv.imread(str(card))
assert image.shape == (1360, 1920, 3)
text = " ".join(s for _, s in labels)
for word in [
    "WASD",
    "ZQSD",
    "Space",
    "Shift",
    "Wheel up",
    "Wheel down",
    "Ctrl",
    "F2",
    "F3",
    "F4",
    "F5",
    "F6",
    "F8",
    "F9",
    "Enter",
    "1/30",
    "1 mm",
    "Tab",
    "Esc",
    "20 s",
    "Left-drag",
    "Right-drag",
    "Middle-drag",
    "firmness",
]:
    assert word in text, word
records = list(csv.DictReader((takes / "Glove/series.csv").open()))
ends = json.loads((takes / "GuideTiles/timeline.json").read_bytes())
shots = [("G", "Grab", 318), ("K", "Push", 218), ("J", "Tap", 34), ("U", "Slap", 125), ("I", "Punch", 395)]
for n, (key, tool, frame) in enumerate(shots):
    assert records[ends[frame]]["tool"] == tool.lower()
    title = sorted(
        (b[0], s) for b, s in labels if 371 * n + 30 <= b[0] < 371 * (n + 1) + 30 and 397 < b[1] < 450
    )
    assert [s for _, s in title] == [key, tool], (tool, title)
    x = 39 + 371 * n
    actual = image[126:388, x : x + 356]
    src = cv.imread(str(takes / "Glove" / f"frame{frame:05d}.png"))
    patch = cv.matchTemplate(src, actual, cv.TM_SQDIFF_NORMED)
    delta, _, (x0, y0), _ = cv.minMaxLoc(patch)
    assert delta < 0.002 and 380 < x0 < 920 and 140 < y0 < 550, (key, delta, x0, y0)
    handless = cv.imread(str(takes / "TouchTools" / f"frame{frame:05d}.png"))
    diff = cv.absdiff(handless, src).max(2)[y0 : y0 + 262, x0 : x0 + 356]
    assert (diff > 36).sum() > 930, (tool, (diff > 36).sum())
print("PASS: five genuine glove details, tool keys, shared screen, multiline fit and keyboard variants")
