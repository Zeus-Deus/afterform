"""Read the walkthrough cues against the gesture actually on screen. Mouse and key have different jobs."""

from pathlib import Path
import sys
import csv
import os
from PIL import Image, ImageDraw

root = Path(__file__).resolve().parents[1]
shots = Path(sys.argv[1]).resolve()
os.environ["AF_MOVIE_TAKES"] = str(shots)
sys.path.insert(0, str(root / "Tools/Release"))
import tour

with (shots / "ObserveHD" / "series.csv").open() as stream:
    data = list(csv.DictReader(stream))
assert {r["tool"] for r in data if r["tool"] != "none"} == {"tap", "slap", "push", "punch", "grab"}
assert len(tour.cues) == 5
pairs = []
foot = tour.foot
full = tour.full


def inspect_foot(d, label, cue, value, *args):
    pairs.append((label, cue, value))
    foot(d, label, cue, value, *args)


tour.foot = inspect_foot
im = Image.new("RGB", (1920, 1080))
d = ImageDraw.Draw(im)
for i, (name, key) in enumerate([("Grab", "G"), ("Tap", "J"), ("Push", "K"), ("Slap", "U"), ("Punch", "I")]):
    source = []
    tour.full = lambda _, take, k: source.append((take, k))
    tour.hands(im, d, i * 90 + 58)
    label, cue, reading = pairs[-1]
    assert tuple(label.split()) == (name, "/", key)
    group = [r for r in data if r["tool"] == name.lower()]
    assert len(set(r["contact_id"] for r in group)) == 1
    number = sorted({int(r["contact_id"]) for r in data if r["tool"] != "none"}).index(
        int(group[0]["contact_id"])
    )
    assert source == [("ObserveHD", 90 * number + 58)], (name, source, number)
    expected = max(float(r["distance_cm"]) for r in group) * 10
    assert reading.split() == ["PEAK", f"{expected:.1f}", "mm"], (name, reading)
    if name in ("Grab", "Push"):
        assert "left" in cue.lower() and ("mouse" in cue.lower() or "drag" in cue.lower()), (
            name,
            "Specify the mouse action, not just the tool key",
            cue,
        )

tour.retest_view(im, d, 29)
name, how, hint = pairs[-1]
assert hint.lower().split() == ["push", "/", "k"] and "left mouse" in how.lower(), (name, how, hint)
tour.side = lambda *args: None
tour.retest_view(im, d, 173)
name, how, hint = pairs[-1]
assert "below 1 mm" in how.lower(), "No explanation of the new return times in the walkthrough"
for group in tour.hits:
    t = tour.retest
    begin = next(i for i in group if t[i]["held"] == "0")
    end = 1 + max(i for i in group if float(t[i]["distance_cm"]) >= .1)
    ms = round((end - begin) * 1000 / 120)
    assert str(ms) in hint and "ms" in hint
tour.full = full
for who in ("Mira", "Theo"):
    # The wet/dry comparison should enlarge the face and upper seams, with the same crop in both panels.
    offset = 0 if who == "Mira" else 52
    orig = tour.pic
    crops = []

    def dimensions(a, dims):
        crops.append(a.shape)
        return orig(a, dims)

    tour.pic = dimensions
    tour.pool(im, d, offset + 30)
    assert len(crops) == 2 and crops[0] == crops[1] and 550 <= crops[0][0] <= 630, (who, crops)
    assert abs(crops[0][1] / crops[0][0] - 958 / 972) < 0.002
    tour.pic = orig
print("PASS: all five mouse cues, independent source measurements, repeat key and matched pool framing")
