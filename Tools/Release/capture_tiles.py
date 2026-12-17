"""Downsample real frames for the offline viewer. Match the fixed-step simulation in AFInspect.

Usage: python Tools/Release/capture_tiles.py /path/to/TouchTools
No footage is interpolated. The time marker selects the nearest captured frame.
"""

import csv
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from sys import argv
from PIL import Image

R = Path(__file__).resolve().parents[2]
D = Path(argv[1]).absolute() if len(argv) > 1 else R / "Saved/ReleaseQA/Saved/Takes/TouchTools"
glove = D.parent / "Glove"
assert (D / "series.csv").read_bytes() == (glove / "series.csv").read_bytes()
out = D.parent / "GuideTiles"
out.mkdir(parents=True, exist_ok=True)
meta = json.loads((D / "report.json").read_text())
count = meta["frames"]
assert count == 475 and meta["width"] == 1600 and meta["height"] == 900
rows = list(csv.DictReader((D / "series.csv").open()))
indices = []
# 30 fps, 120 Hz, slow = 35%. Work in fifths of a sample so no roundoff accumulates.
fifths = 0
for k in range(count):
    shot, local = divmod(k, 90)
    fifths += 7 if shot in (0, 1, 4) and local < 76 else 20
    indices.append(fifths // 5 - 1)
    if local in (30, 32, 34) and shot < 5:
        assert rows[indices[-1]]["tool"] == ["tap", "slap", "push", "grab", "punch"][shot]
assert indices[-1] == len(rows) - 1


def convert(job):
    src, prefix, k = job
    dest = out / f"{prefix}{k:03d}.webp"
    with Image.open(src / f"frame{k:05d}.png") as frame:
        assert frame.size == (1600, 900)
        # Omit the full UI from the thumbnails, but retain the hand and region tag.
        image = frame.crop((368, 8, 1304, 818)).convert("RGB")
        image.thumbnail((405, 405), Image.Resampling.LANCZOS)
        image.save(dest, method=4, quality=82, format="WEBP")
    return dest.stat().st_size


with ThreadPoolExecutor(max_workers=6) as pool:
    sizes = list(
        pool.map(
            convert, ((src, prefix, k) for src, prefix in [(D, ""), (glove, "glove")] for k in range(count))
        )
    )
(out / "timeline.json").write_text(json.dumps(indices, separators=(",", ":")))
print(
    "PASS synchronized",
    len(sizes),
    "real frames in two 30fps passes to",
    len(rows),
    "measurements;",
    sum(sizes),
    "bytes",
)
