"""Show compact, labeled detail pairs. Only matched source PNGs from the Linux player are used."""

from pathlib import Path
import sys, json, csv
from PIL import Image, ImageDraw
from boards import header, label, mint, quiet, bg, white, warm, line

D = Path(sys.argv[1])
out = Path(sys.argv[2])
im = Image.new("RGB", (1748, 1490), bg)
d = header(im, "Pupils in changing light", "F8   /   PORTRAIT      F2   /   LIGHTS")
for i, who in enumerate(("Mira", "Theo")):
    rows = []
    yy = 201 + 590 * i
    for j, key in enumerate(("Shade", "Bright")):
        shot = D / (who + key)
        control = D / (who + key + "Static")
        pic = Image.open(shot / "frame00020.png").convert("RGB")
        assert (
            pic.size == (2560, 1440)
            and (shot / "series.csv").read_bytes() == (control / "series.csv").read_bytes()
        )
        report = json.loads((shot / "report.json").read_bytes())
        rows.append(list(csv.DictReader((shot / "series.csv").open())))
        assert report["lighting"] == "Lumen" and report["strands_ready"]
        assert report["pupil_scale"] > 1.085 if not j else report["pupil_scale"] < 0.915
        x = 40 + j * 840
        if i == 0:
            label(d, x, 146, "Shade" if not j else "Bright key", 25, white if not j else mint, 590)
        n = rows[-1][83]
        assert n["athlete"] == who
        if i == 0:
            label(
                d,
                x + 820,
                146,
                "KEY POWER   " + format(float(n["key_gain"]), ".2f") + "×",
                18,
                quiet,
                588,
                "rm",
            )
        rect = (892, 277, 1712, 769)
        im.paste(pic.crop(rect), (x, yy))
        label(d, x, yy + 36 + 492, who + "   /   " + ("Shade" if not j else "Bright"), 22, white, 596)
        label(
            d,
            x + 820,
            yy + 36 + 492,
            "Pupil scale at end   " + format(report["pupil_scale"], ".2f") + "×",
            18,
            mint,
            576,
            "rm",
        )
    assert {k for a, b in zip(*rows) for k in a if a[k] != b[k]} == {"key_gain"}
d.line((40, 1380, 1708, 1380), line, 2)
label(
    d,
    40,
    1430,
    "The iris stays the same size. Watch the pupil narrow as the key light brightens.",
    23,
    white,
    562,
)
label(d, 1708, 1430, "SAME CAMERA AND EXPOSURE", 17, quiet, 631, "rm")
im.save(out, quality=97, subsampling=0)
print("PASS: pupil pair at matched exposure, pose and focus; labeled end-of-take scale")
