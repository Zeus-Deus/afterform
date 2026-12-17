"""Matched in-engine 3D glove versus compact cursor. Both takes must be from the same build."""

from pathlib import Path
import sys, csv, json, subprocess
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
import cv2 as cv
from boards import label, white, quiet, mint, warm, line, bg

T = Path(sys.argv[1])
out = Path(sys.argv[2])
out.parent.mkdir(parents=True, exist_ok=True)
compact = T / ("TouchTools" if (T / "TouchTools").is_dir() else "Compact")
left = T / "Glove"
info = json.loads((left / "report.json").read_text())
assert info["glove_tools"] == 31
assert (left / "series.csv").read_bytes() == (compact / "series.csv").read_bytes()
rows = list(csv.DictReader((left / "series.csv").open()))
assert len(rows) == 1307
# Each captured image shows the final 120 Hz integration step in its frame.
end = []
units = 0
for k in range(450):
    j, i = divmod(k, 90)
    units += 7 if j in (0, 1, 4) and i < 76 else 20
    end.append(units // 5 - 1)
clips = [
    ("Tap", "J", "Upper arm", "Click once", 0),
    ("Slap", "U", "Abdomen", "Click or swipe sideways", 3),
    ("Push", "K", "Thigh", "Hold, then release", 1),
    ("Grab", "G", "Upper arm", "Drag while walking", 2),
    ("Punch", "I", "Abdomen", "Click for an inward pulse", 4),
]
cv.setNumThreads(1)


def take(k):
    j, t = divmod(k, 90)
    title, key, body, how, tool = clips[j]
    who = "Mira" if j < 2 else "Theo"
    accent = mint if j < 2 else warm
    im = Image.new("RGB", (1600, 900), bg)
    d = ImageDraw.Draw(im)
    for i, folder in enumerate((left, compact)):
        a = cv.imread(str(folder / f"frame{k:05d}.png"))
        assert a.shape == (900, 1600, 3)
        view = cv.resize(a[4:820, 368:1304], (798, 696), interpolation=cv.INTER_AREA)
        im.paste(Image.fromarray(cv.cvtColor(view, cv.COLOR_BGR2RGB)), (802 * i, 74))
        x = 24 + 802 * i
        text = "3D GLOVE" if not i else "COMPACT CURSOR"
        d.line((x, 20, x, 55), mint if not i else white, 3)
        label(d, x + 18, 37, text, 22, mint if not i else white, 703)
        if i:
            label(d, 1570, 37, "MATCHED INPUT", 16, quiet, 625, "rm")
    r = rows[end[k]]
    assert r["tool"] in ("none", title.lower())
    for i in range(3):
        d.line((29 + 10 * i, 852, 40 + 10 * i, 824), accent, 5)
    label(d, 87, 826, title + "  /  " + key, 29, white, 682)
    label(d, 87, 864, who + "   ·   " + body, 19, quiet, 490)
    d.line((338, 805, 338, 876), line, 2)
    label(d, 369, 828, how, 25, white, 590)
    label(d, 369, 864, "F3   /   Switch hand view", 19, quiet, 488)
    label(d, 873, 828, "Travel   %.1f mm" % (float(r["distance_cm"]) * 10), 24, white, 615)
    label(d, 873, 864, "Peak   %.1f mm" % info["local_peaks"][tool], 19, quiet, 510)
    label(d, 1565, 827, "AFTERFORM", 23, accent, 755, "rm")
    label(
        d,
        1565,
        864,
        ("0.35× speed" if j in (0, 1, 4) and t < 76 else "1× speed") + "   /   UE 5.9",
        18,
        quiet,
        555,
        "rm",
    )
    d.rectangle((0, 896, round(1600 * (t + 1) / 90), 899), accent)
    return im


args = [
    "ffmpeg",
    "-hide_banner",
    "-v",
    "error",
    "-y",
    "-f",
    "rawvideo",
    "-pix_fmt",
    "rgb24",
    "-s",
    "1600x900",
    "-r",
    "30",
    "-i",
    "-",
    "-c:v",
    "libx264",
    "-preset",
    "medium",
    "-crf",
    "17",
    "-threads",
    "5",
    "-vf",
    "scale=out_color_matrix=bt709,format=yuv420p",
    "-colorspace",
    "bt709",
    "-color_primaries",
    "bt709",
    "-color_trc",
    "bt709",
    "-movflags",
    "+faststart",
    str(out),
]
proc = subprocess.Popen(args, stdin=subprocess.PIPE)
try:
    with ThreadPoolExecutor(max_workers=3) as workers:
        for start in range(0, 450, 9):
            for i, img in enumerate(workers.map(take, range(start, start + 9))):
                proc.stdin.write(img.tobytes())
finally:
    proc.stdin.close()
    err = proc.wait()
assert err == 0
print("Matched contact view:", out, out.stat().st_size, "bytes")
