"""Probe interpolated triangles, not just vertices. The base is more finely tessellated
than the braided hair shell. A positive radial vertex clearance can still hide a whole face.
"""

from pathlib import Path
import sys
import numpy as np

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "Tools/Lab"))
from fittings import rays

root = R / "Saved/Lab/Cache"
for name in ("Mira", "Theo"):
    original = np.load(root / (name + "_extras.npz"))
    fit = np.load(root / (name + "_tailor.npz"))
    p = fit["p"]
    g = original["f"]
    m = original["materials"]
    skin, hair = [rays(p, g[m == j]) for j in (0, 4)]
    x, h = np.meshgrid(np.linspace(-4.75, 4.75, 301), np.linspace(3.55, 9.85, 231))
    z = h + (158.837 if name == "Mira" else 172.235)
    s = skin(x, z, 1)
    y = hair(x, z, 1)
    front = (y < -7) & (s < -5)
    start = np.where(front, z, 999.0).min(0)
    raise0 = z - start[None, :]
    d = s - y
    for a in [0, 0.5, 1.0, 1.5]:
        sel = front & (raise0 >= a) & (raise0 < a + 0.5)
        frac = float((d[sel] <= 0.001).mean())
        print(
            name,
            a,
            "cm above the edge; clipped fraction %.5f" % frac,
            "median mm %.2f" % (10.0 * np.median(d[sel])),
        )
        assert sel.sum() > 3500 and frac < 0.015, "Forehead triangles pierce the hair and leave a flat band"
        assert np.median(d[sel]) > 0.026 and np.percentile(d[sel], 98) < 2.05
print("PASS: interpolated close-up hairline clear of the forehead surface")
