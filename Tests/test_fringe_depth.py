"""Use a front ray to measure the first centimetre of the short cut, including lower layers.
Large air gaps show up as a second hairline or a row of floating dark leaves in the real capture.
"""

from pathlib import Path
import sys
import numpy as np

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "Tools/Lab"))
from fittings import rays, hair_edge

C = R / "Saved/Lab/Cache"
n = "Theo"
e = np.load(C / (n + "_extras.npz"))
fit = np.load(C / (n + "_tailor.npz"))
f = e["f"]
m = e["materials"]
p = fit["p"]
skin, head = [rays(p, f[m == j]) for j in (0, 4)]
x, d = np.meshgrid(np.linspace(-4.75, 4.75, 250), np.linspace(0.12, 0.95, 68))
z = hair_edge(x) + d
h = head(x, z, 1)
s = skin(x, z, 1)
active = (h < -7.5) & (s < -7.5)
assert active.mean() > 0.79
h0 = (s - h)[active]
print("fringe lift mm", np.round(10 * np.percentile(h0, [0, 25, 50, 80, 95, 99, 100]), 2))
assert np.percentile(h0, 98) < 0.64, "A dark fringe floats above an already shaded hairline"
assert np.median(h0) < 0.24 and np.percentile(h0, 5) > -0.065
print("PASS: leading layers seated against the scalp")
