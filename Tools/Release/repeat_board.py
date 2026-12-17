"""Read and validate the player-generated measurements. This script uses no rendered lookalikes."""

from pathlib import Path
import sys, json, csv
import numpy as np
from PIL import Image, ImageDraw
from boards import header, label, copyto, white, mint, warm, quiet, line, bg

T = Path(sys.argv[1])
out = Path(sys.argv[2])
rows = list(csv.DictReader((T / "series.csv").open()))
assert len(rows) == 764
contact = [[(i, r) for i, r in enumerate(rows) if r["contact_id"] == str(k)] for k in (1, 2)]
commands = [
    [(r["anchor_tri"], r["force"], r["grip_cm"], r["drag_cm"]) for _, r in block if r["held"] == "1"]
    for block in contact
]
assert commands[0] == commands[1] and len(commands[0]) == 104
assert len({r["anchor_tri"] for block in contact for _, r in block}) == 1
assert {r["repeat_of"] for _, r in contact[1]} == {"1"}
assert all(
    r["tool"] == "push" and r["contact_region"] == "2" and r["athlete"] == "Mira"
    for block in contact
    for _, r in block
)
images = []
signals = []
info = []
display_offsets = []
for j, block in enumerate(contact):
    start = block[0][0]
    assert start % 4 == 0
    trace = rows[start - 6 : start + 200]
    assert len(trace) == 206
    signals.append([float(r["distance_cm"]) * 10 for r in trace])
    peak = max(signals[-1])
    firm = round(100 * float(block[0][1]["firmness"]))
    k = start // 4 + 24
    images.append(Image.open(T / f"frame{k:05d}.png").convert("RGB"))
    # Time zero is the first held solver sample, exactly as on the graph.
    display_offsets.append(4 * k + 3 - start)
    info.append((firm, peak, float(rows[4 * k + 3]["distance_cm"]) * 10))
assert info[0][0] < info[1][0] and info[0][1] > info[1][1]
assert display_offsets[0] == display_offsets[1]
frame_tick, release_tick = display_offsets[0], len(commands[0])
for j, block in enumerate(contact):
    start = block[0][0]
    assert block[release_tick][1]["held"] == "0" and block[release_tick - 1][1]["held"] == "1"
    assert signals[j][frame_tick + 6] == info[j][2]
    assert np.allclose(np.diff([float(r["seconds"]) for _, r in block]), 1 / 120, atol=0.000002)
returns = json.loads((T / "report.json").read_bytes())["returns_ms"]
assert len(returns) == 2 and all(value >= 0 for value in returns)
im = Image.new("RGB", (1744, 1120), bg)
d = header(im, "Repeat the same push", "MIRA    /    DAYLIGHT    /    UE 5.9")
for j, (title, image, (firm, peak, now), c) in enumerate(
    zip(("First", "Repeat"), images, info, (mint, warm))
):
    x = 39 + 837 * j
    label(d, x + 8, 144, f"{title}   /   Firmness {firm}", 25, c, 650)
    label(d, x + 806, 144, f"{peak:.1f} mm peak", 24, c, 620, "rm")
    copyto(im, image, (450, 241, 1404, 882), (x, 184, 827, 556))
    label(d, x + 8, 766, f"Shown here · {now:.1f} mm", 19, quiet, 490)
    label(d, x + 806, 766, f"Settled below 1 mm · {returns[j]} ms after release", 19, c, 594, "rm")
lo = 95
hi = 1698
floor = 1003
coord = lambda i: lo + (hi - lo) * (i + 6) / 205
for v in [0, 10, 20, 30]:
    y = floor - v * 5.2
    d.line((lo, y, hi, y), line, 2 if v == 0 else 1)
    label(d, lo - 15, y, f"{v}", 16, quiet, 555, "rm")
cursor = round(coord(frame_tick))
d.line((cursor, 838, cursor, floor), quiet, 2)
label(d, cursor - 10, 820, f"Frame · {round(frame_tick * 1000 / 120)} ms", 17, white, 650, "rm")
for j, tag in [(0, "Contact"), (release_tick, f"Release · {round(release_tick * 1000 / 120)} ms")]:
    x = coord(j)
    label(d, x if not j else x + 10, 820, tag, 17, white, 600, "mm" if not j else "lm")
    for y in range(844, 1004, 9):
        d.line((x, y, x, y + 4), quiet, 1)
for i in range(7):
    x = coord(30 * i)
    d.line((x, floor, x, floor + 5), quiet, 1)
    label(d, x, 1025, f"{i * 0.25:g} s", 16, quiet, 490, "mm")
for values, c in zip(signals, (mint, warm)):
    pts = [(coord(i - 6), floor - 5.2 * v) for i, v in enumerate(values)]
    d.line(pts, c, 4, joint="curve")
    x, y = pts[int(np.argmax(values))]
    d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=c)
    x, y = cursor, round(pts[frame_tick + 6][1])
    d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=white, outline=c, width=3)
label(d, hi, 820, f"Same point · {len(commands[0])} matched samples", 17, quiet, 570, "rm")
label(
    d,
    38,
    1074,
    "Press K, then hold the left mouse button. Release, change Firmness and press Enter.",
    21,
    white,
    545,
)
label(d, 1703, 1074, "TRAVEL (mm)   /   TIME (s)     ·     120 Hz", 17, quiet, 620, "rm")
im.save(out, quality=97, subsampling=0)
print(
    "Same anchor, equal inputs:", len(commands[0]), "held steps. Firmness, peak and displayed sample:", info
)
