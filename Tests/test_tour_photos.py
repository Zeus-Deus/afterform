"""One fixed-pose photo comparison under the three F6 alternatives.
The track names are explicit: this is not the environment-HDR / Lumen switch.
"""

from pathlib import Path
import sys, os
from PIL import Image, ImageDraw

root = Path(__file__).resolve().parents[1]
shots = Path(sys.argv[1]).resolve()
os.environ["AF_MOVIE_TAKES"] = str(shots)
sys.path.insert(0, str(root / "Tools/Release"))
import tour

assert "Photo lighting" in tour.chapters, "No walkthrough of the F6 bank"
start, stop = [p[1:] for p in tour.ranges if p[0] == "Photo lighting"][0]
assert stop - start == 108
for k in range(108):
    seen = []

    def recorded(name, frame):
        seen.append((name, frame))
        return Empty()

    class Empty:
        def __getitem__(self, key):
            assert key == (slice(77, 1069), slice(784, 1776))
            return self

    tour.take = recorded
    tour.pic = lambda _, wh: Image.new("RGB", (16, 16))
    tags = []
    notes = []
    tour.tag = lambda d, x, text, *args: tags.append(text)
    tour.foot = lambda d, title, text, *args: notes.append((title, text))
    tour.frame(start + k)
    tag = ("Window", "Dusk", "Rim")[k // 36]
    frame = 6 + (k % 36) // 2
    assert seen == [("Mira" + tag, frame), ("Theo" + tag, frame)], (k, seen)
    assert tag in notes[0][0] and "F6" in notes[0][0] and "F2" in notes[0][1]
    assert len(tags) == 2
print("PASS: all 108 photo frames use matched poses and honest F6 and F2 cues")
