"""Validate frame-to-trace identity before publishing or sharing the guide."""

from pathlib import Path
import sys, hashlib, base64, re, json, csv, io
from PIL import Image

R = Path(__file__).resolve().parents[1]
site = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else R / "Docs/Start.html"
txt = site.read_text()
known = set()
unique = 0
for sample, field, file, count in [
    ("sample", "toolsFilm", "Contact", 475),
    ("sample", "gloveFilm", "Contact", 475),
    ("depthSample", "depthFilm", "DepthSide", 180),
    ("repeatSample", "repeatFilm", "Repeat", 191),
]:
    r = re.search('id="' + sample + '">(.*?)</script>', txt, re.S)
    assert r, sample
    target = (R / "Docs/Examples" / (file + ".csv")).read_text()
    assert r.group(1).strip() == target.strip()
    payload = json.JSONDecoder().raw_decode(txt.split(field + "=", 1)[1])[0]
    assert len(payload) == count
    series = list(csv.DictReader(io.StringIO(target)))
    assert len(series) > count
    for i, src in enumerate(payload):
        tag, s = src.split(",", 1)
        assert tag == "data:image/webp;base64"
        raw = base64.b64decode(s, validate=True)
        p = Image.open(io.BytesIO(raw))
        p.load()
        assert p.width > 230 and p.height > 230
        if field in ("toolsFilm", "gloveFilm"):
            assert abs(p.width / p.height - 936 / 810) < 0.005
        else:
            assert p.width == p.height
        known.add(hashlib.sha256(raw).digest())
    print(file, len(series), "samples and", len(payload), "decoded real images")
    unique += len(payload)
print("Distinct frames:", len(known), "of", unique)
assert len(known) > 0.91 * unique
print("PASS: all examples match the supplied CSVs and decode as self-contained images")
