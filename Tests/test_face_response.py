"""Sample the actual triangle UVs, not padded background. Face should reflect light with
varying roughness and glint strength, without making the entire face equally shiny.
"""

from pathlib import Path
import numpy as np
from PIL import Image

R = Path(__file__).resolve().parents[1]
C = R / "Saved/Lab/Cache"
out = R / "SourceArt/Lab/Maps"
for n in ("Mira", "Theo"):
    a = np.load(C / (n + "_atlas.npz"))
    data = np.load(C / (n + "_contact.npz"))
    v = data["position"]
    x, y, z = v[a["tris"]].mean(1).T
    ix, iy = (a["uvt"].mean(1) * [2048, -2048] + [0, 2048]).astype(int).T
    z = z - (158.837 if n == "Mira" else 172.235)
    front = y < -9.0
    face = (abs(x) < 6.4) & (z > -8.5) & (z < 5.4) & front
    fore = face & (z > 2.2) & (z < 3.6) & (abs(x) < 4.0)
    nose = face & (abs(x) < 0.76) & (z > -3.1) & (z < 0.05)
    cheek = face & (abs(x) > 3.4) & (abs(x) < 5.4) & (z > -4.7) & (z < -1.6)
    for k in ("", "Short", "Race", "Swim"):
        optics = np.array(Image.open(out / (n + "_" + k + "Optics.png")))[iy, ix].astype(float)
        rough = np.array(Image.open(out / (n + "_" + k + "Rough.png")))[iy, ix].astype(float)
        skin = optics[:, 1] > 30
        ordered = [nose, fore, cheek]
        stats = np.array(
            [
                [np.median(rough[a & skin]), np.median(optics[a & skin, 2]), np.median(optics[a & skin, 1])]
                for a in ordered
            ]
        )
        print(
            n,
            k or "training",
            "Rough/spec/scatter on bridge, forehead and cheek:",
            stats.astype(int).tolist(),
        )
        assert min((a & skin).sum() for a in ordered) > 95
        assert stats[2, 0] > stats[1, 0] + 9 and stats[1, 0] > stats[0, 0] + 10, (
            "Flat cheeks, temples and forehead"
        )
        assert stats[0, 1] > stats[1, 1] + 8 and stats[1, 1] > stats[2, 1] + 5
        assert 90 < stats[0, 0] < 122 and stats[2, 0] < 160
        assert np.all((stats[:, 2] > 85) & (stats[:, 2] < 167))
        assert np.ptp(optics[fore & skin, 2]) >= 13, "No breakup in specular level"
        assert np.all(optics[cheek | fore | nose, 3] == 0)
print("PASS: face highlight distribution and localized scatter, no fabric relief on face")
