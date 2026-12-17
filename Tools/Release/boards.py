"""Clothing, hand and lighting reference boards. Only crops of UE gameplay, never a proxy render."""

from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageFont, ImageDraw
import json, os

R = Path(__file__).resolve().parents[2]
T = Path(os.environ.get("AF_MOVIE_TAKES", R / "Saved/ReleaseQA/Saved/Takes"))
D = R / "Dist"
D.mkdir(exist_ok=True)
bg = "#0c161b"
white = "#f3f8f6"
mint = "#78e6cf"
warm = "#ffbd83"
quiet = "#a6bdc2"
line = "#2b4047"


@lru_cache(maxsize=32)
def font(size, bold=560):
    f = ImageFont.truetype(str(R / "SourceArt/Interface/Inter.ttf"), size)
    f.set_variation_by_axes([18, bold])
    return f


def label(d, x, y, msg, size=20, color=white, bold=585, anchor="lm"):
    d.text((x, y), msg, font=font(size, bold), fill=color, anchor=anchor)


def header(image, title, note):
    d = ImageDraw.Draw(image)
    w = image.width
    for k in range(3):
        d.line((41 + 12 * k, 66, 54 + 12 * k, 38 - 2 * k), mint, 6)
    label(d, 103, 51, "AFTERFORM", 28, white, 744)
    label(d, 326, 52, "/", 24, quiet, 430)
    label(d, 368, 52, title, 26, white, 550)
    label(d, w - 40, 53, note, 19, quiet, 580, "rm")
    d.line((38, 100, w - 38, 100), line, 2)
    return d


def get(name, idx):
    with Image.open(T / name / f"frame{idx:05d}.png") as im:
        return im.convert("RGB")


def copyto(im, src, rect, dest):
    x, y, w, h = dest
    im.paste(src.crop(rect).resize((w, h), Image.Resampling.LANCZOS), (x, y))


def wardrobe():
    im = Image.new("RGB", (1840, 1726), bg)
    d = header(im, "Wardrobe", "EIGHT FITTED KITS     /     UE 5.9")
    for k, (room, mode) in enumerate(
        [("TRACK", "Lumen"), ("DAYLIGHT", "HDR"), ("POOL DECK", "Lumen"), ("PORTRAIT", "HDR")]
    ):
        x = 38 + 444 * k
        label(d, x, 137, room, 18, quiet, 685)
        for j, who in enumerate(("Mira", "Theo")):
            slot = k + 4 * j
            idx = slot * 45 + 25
            name = "KitsClean" + mode
            src = get(name, idx)
            y = 169 + 757 * j
            copyto(im, src, (640, 8, 1280, 1051), (x, y, 432, 704))
            kit = [
                ["Training", "Shorts & crop top", "One-piece", "Two-piece"],
                ["Training", "Shorts & singlet", "Jammers & vest", "Briefs & vest"],
            ][j][k]
            label(d, x, y + 729, who, 21, mint if not j else warm, 665)
            label(d, x + 430, y + 729, kit, 21, white, 580, "rm")
    label(
        d,
        40,
        1697,
        "Switch with L. Use Support to adjust restraint independently of the outfit.",
        18,
        quiet,
        470,
    )
    label(d, 1802, 1697, "AFTERFORM   /   0.6.0", 16, quiet, 640, "rm")
    im.save(D / "Afterform-Wardrobe.jpg", quality=95, subsampling=0)


def contact():
    import csv

    compact = "Compact" if (T / "Compact").is_dir() else "TouchTools"
    r = json.loads((T / "Glove/report.json").read_text())
    assert r["glove_tools"] == 31
    assert (T / "Glove/series.csv").read_bytes() == (T / compact / "series.csv").read_bytes()
    samples = list(csv.DictReader((T / "Glove/series.csv").open()))
    ends = json.loads((T / "GuideTiles/timeline.json").read_text())
    assert len(ends) == 475 and ends[-1] + 1 == len(samples)
    im = Image.new("RGB", (1504, 2685), bg)
    d = header(im, "Hand controls", "IN-GAME CAPTURE     /     UE 5.9")
    label(d, 39, 134, "TOOL    /    KEY", 17, quiet, 650)
    label(d, 350, 134, "3D glove", 22, mint, 650)
    label(d, 918, 134, "Compact cursor", 22, white, 650)
    data = [
        (34, "Tap", "J", "Upper arm", 0, "Click once.", "Watch the return."),
        (125, "Slap", "U", "Abdomen", 3, "Click or make a", "short sideways swipe."),
        (218, "Push", "K", "Thigh", 1, "Hold to press in.", "Release to let go."),
        (318, "Grab", "G", "Upper arm", 2, "Drag. Scroll up to pull", "or down to press."),
        (395, "Punch", "I", "Abdomen", 4, "Click for a short", "inward pulse."),
    ]
    for j, (i, tool, key, reg, k, first, second) in enumerate(data):
        y = 172 + 490 * j
        accent = mint if j < 2 else warm
        d.line((38, y - 17, 1466, y - 17), line, 2)
        label(d, 39, y + 40, tool, 32, white, 680)
        d.rounded_rectangle((241, y + 16, 289, y + 64), 9, fill="#203339")
        label(d, 265, y + 40, key, 23, accent, 720, "mm")
        label(d, 39, y + 104, ("Mira" if j < 2 else "Theo") + " · " + reg, 20, accent, 556)
        label(d, 39, y + 160, first, 21, white, 480)
        label(d, 39, y + 191, second, 21, white, 480)
        value = samples[ends[i]]
        assert value["tool"] == tool.lower()
        label(d, 39, y + 273, "THIS FRAME", 15, quiet, 640)
        label(d, 39, y + 306, ("%.1f mm" % (10 * float(value["distance_cm"]))), 24, white, 560)
        label(d, 39, y + 370, "PEAK TRAVEL", 15, quiet, 640)
        label(d, 39, y + 406, ("%.1f mm" % r["local_peaks"][k]), 27, accent, 640)
        for which, x in [("Glove", 350), (compact, 918)]:
            a = get(which, i)
            copyto(im, a, (368, 49, 1304, 809), (x, y, 548, 445))
    d.line((38, 2601, 1466, 2601), line, 2)
    label(d, 39, 2643, "F3   /   Switch hand view", 21, mint, 637)
    label(
        d,
        1466,
        2643,
        "Same input in each pair. The readouts are animation offsets, not forces.",
        19,
        quiet,
        482,
        "rm",
    )
    im.save(D / "Afterform-Hand.jpg", quality=97, subsampling=0)


def portraits():
    import csv

    im = Image.new("RGB", (1864, 1226), bg)
    d = header(im, "The portrait camera", "DAYLIGHT    /    UE 5.9   +   LUMEN")
    for j, who in enumerate(("Mira", "Theo")):
        k = 20
        take = who + "Detail"
        root = T / take
        rows = list(csv.DictReader((root / "series.csv").open()))
        row = rows[4 * k + 3]
        assert (
            row["athlete"] == who
            and row["scene"] == "1"
            and row["lumen"] == "1"
            and float(row["blink"]) < 0.025
        )
        x = 38 + 899 * j
        src = get(take, k)
        assert src.size == (2560, 1440)
        copyto(im, src, (688, 41, 1872, 1415), (x, 129, 885, 1027))
        label(d, x, 1190, who, 21, mint if not j else warm, 660)
        label(
            d,
            x + 884,
            1190,
            "F8    /    Frame the face" if not j else "F9    /    Save a clean PNG",
            18,
            quiet,
            530,
            "rm",
        )
    im.save(D / "Afterform-Portraits.jpg", quality=97, subsampling=0)


def light():
    im = Image.new("RGB", (1620, 1560), bg)
    d = header(im, "Lighting", "DAYLIGHT GYM     /     UE 5.9")
    for i, mode in enumerate(("HDR", "Lumen")):
        x = 37 + i * 781
        label(
            d,
            x,
            142,
            "HDR probe + studio lights" if not i else "Lumen GI + reflections",
            25,
            white if not i else mint,
            640,
        )
        for j, n in enumerate(["Mira", "Theo"]):
            y = 184 + 656 * j
            src = get(n + "Face" + mode, 52)
            copyto(im, src, (413, 100, 1507, 1017), (x, y, 766, 642))
    label(
        d,
        39,
        1518,
        "Press Y to switch lighting. Each pair uses the same athlete, pose, lens and capture time.",
        20,
        quiet,
        495,
    )
    im.save(D / "Afterform-Lighting.jpg", quality=95, subsampling=0)


if __name__ == "__main__":
    wardrobe()
    contact()
    portraits()
    light()
