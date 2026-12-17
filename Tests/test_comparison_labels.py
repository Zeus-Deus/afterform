"""Validate displayed comparison timings against the two independent traces, with no guessed times."""

from pathlib import Path
import sys, csv, json, os, runpy, tempfile

root = Path(__file__).resolve().parents[1]
trial = Path(sys.argv[1]).resolve()
rows = list(csv.DictReader((trial / "series.csv").open()))
from_csv = []
for i in ("1", "2"):
    r = [x for x in rows if x["contact_id"] == i]
    start = next(k for k in range(1, len(r)) if r[k]["held"] == "0" and r[k - 1]["held"] == "1")
    final = max(k for k in range(start, len(r)) if float(r[k]["distance_cm"]) >= 0.1) + 1
    assert len(r) - final >= 12
    from_csv.append(round((final - start) * 1000 / 120))
assert from_csv == json.loads((trial / "report.json").read_bytes())["returns_ms"]
sys.path.insert(0, str(root / "Tools/Release"))
import boards
from PIL import Image

seen, printed = [], []
orig = boards.label


def check(d, x, y, txt, *args, **kwargs):
    if "below 1 mm" in txt.lower():
        seen.append((x, y, txt))
    size, _, weight, anchor = (list(args) + [20, None, 585, "lm"][len(args) :])[:4]
    box = d.textbbox((x, y), txt, font=boards.font(size, weight), anchor=anchor)
    assert 0 < box[0] < box[2] < 1744 and 0 < box[1] < box[3] < 1120, (box, txt)
    for other, caption in printed:
        if max(box[0], other[0]) < min(box[2], other[2]) and max(box[1], other[1]) < min(box[3], other[3]):
            raise AssertionError(("Caption overlap", caption, txt))
    printed.append((box, txt))
    return orig(d, x, y, txt, *args, **kwargs)


boards.label = check
with tempfile.TemporaryDirectory(dir=root / "Saved/Lab") as td:
    out = Path(td) / "Trial.jpg"
    sys.argv = ["repeat_board.py", str(trial), str(out)]
    runpy.run_path(str(root / "Tools/Release/repeat_board.py"), run_name="__main__")
    assert len(seen) == 2, "Time to settle missing from the measured comparison"
    assert seen[0][0] < seen[1][0] and seen[0][1] == seen[1][1]
    assert all(f"{ms} ms" in entry[-1] for ms, entry in zip(from_csv, seen))
    text = " ".join(v for _, v in printed).lower()
    assert all("settled below 1 mm" in x[2].lower() for x in seen), "Distinguish settling from first crossing"
    assert "press k" in text and "left mouse" in text and "enter" in text, "K selects Push, not the hold"
    src = [k for k, r in enumerate(rows) if r["contact_id"] == "1" and r["held"] == "1"]
    sample = 4 * (src[0] // 4 + 24) + 3 - src[0]
    assert f"frame · {round(sample * 1000 / 120)} ms" in text, "Missing the displayed frame time"
    assert f"release · {round(len(src) * 1000 / 120)} ms" in text
    assert f"{len(src)} matched samples" in text
    with Image.open(out) as im:
        assert im.size == (1744, 1120)
        # The illustrated frame is a real 120 Hz sample, not the adjacent release or peak.
        from PIL import ImageStat

        x = round(95 + (1698 - 95) * (sample + 6) / 205)
        for start in [src[0], next(i for i, v in enumerate(rows) if v["contact_id"] == "2")]:
            value = float(rows[start + sample]["distance_cm"]) * 10
            y = round(1003 - 5.2 * value)
            assert min(ImageStat.Stat(im.crop((x - 2, y - 2, x + 3, y + 3))).mean) > 210, (
                "Missing frame marker"
            )
        assert min(im.getpixel((x, 954))) > 105, "No frame cursor on the shared graph"
print("PASS: comparison plate labels match the recorded solver,", from_csv, "ms")
