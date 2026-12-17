"""Make the actual subtitles and the final vertical-channel labels readable, not just present."""

from pathlib import Path
import sys
import os
import numpy as np

root = Path(__file__).resolve().parents[1]
os.environ["AF_MOVIE_TAKES"] = str(Path(sys.argv[1]).resolve())
sys.path.insert(0, str(root / "Tools/Release"))
import tour
from tour_contrast import check_ink

sampled = []
for title, first, stop in tour.ranges:
    k = (first + stop) // 2
    rgb = np.asarray(tour.frame(k))
    check_ink(rgb, k, tour.ranges[-1][1])
    sampled.append(k)
assert len(sampled) == 14
print("PASS: actual subtitle contrast, chapter samples:", sampled)
