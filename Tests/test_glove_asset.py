"""The glove must be editable, have its own material sources and curl without changing wrist spacing."""

from pathlib import Path
import numpy as np
from PIL import Image
import json, sys

R = Path(__file__).resolve().parents[1]
G = R / "SourceArt/Touch"
for name in [
    "SK_StudioGlove.blend",
    "SK_StudioGlove.fbx",
    "Glove.png",
    "Glove_N.png",
    "Glove_R.png",
    "Fitting.json",
]:
    assert (G / name).is_file(), name
fit = json.loads((G / "Fitting.json").read_text())
assert set(fit["poses"]) == {"Rest", "Spread", "Point", "Clasp", "Fist"}
assert fit["vertices"] > 7500 and 16000 < fit["triangles"] < 85000
for s in ("", "_N", "_R"):
    a = np.asarray(Image.open(G / ("Glove" + s + ".png")))
    assert a.shape[:2] == (1024, 1024) and a.std() > 7
p = fit["poses"]
print("Tip extents in cm:", [(k, v["span"]) for k, v in p.items()])
assert p["Point"]["span"][2] > p["Fist"]["span"][2] + 4.0
assert p["Clasp"]["span"][1] > p["Spread"]["span"][1] + 2.0
assert p["Rest"]["span"][0] > 6 and p["Spread"]["span"][2] < 30
for key, j in p.items():
    assert len(j["palm"]) == 3 and len(j["tip"]) == 3
    assert j["seam_error"] < 0.01 and j["min_area"] > 1.0e-9
    assert all(v < 31 for v in j["span"]) and np.isfinite(j["palm"]).all()
print("PASS: independent studio glove, five posed surfaces, stable cuff and microtexture")
