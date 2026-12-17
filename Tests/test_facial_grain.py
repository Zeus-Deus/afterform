"""Compare calibrated skin to the preceding authoring maps, entirely in fitted mesh space.
This comparison needs the path to the uncalibrated Maps folder; no runtime dependency.
"""

from pathlib import Path
import sys
import cv2 as cv
import numpy as np

root = Path(__file__).resolve().parents[1]
cache = root / "Saved/Lab/Cache"
old = Path(sys.argv[1])
new = root / "SourceArt/Lab/Maps"


def pixels(src, prefix, key):
    p = cv.imread(str(src / (prefix + key + ".png")), cv.IMREAD_UNCHANGED)
    assert p is not None
    return p


for who in ("Mira", "Theo"):
    a = np.load(cache / (who + "_atlas.npz"))
    p = np.load(cache / (who + "_contact.npz"))["position"]
    x, y, z = p[a["tris"]].mean(1).T
    z -= 158.837 if who == "Mira" else 172.235
    col, row = (a["uvt"].mean(1) * [2048, -2048] + [0, 2048]).astype(int).T
    face = (y < -9.4) & (abs(x) < 5.4) & (z > -7.8) & (z < 5.4)
    regions = [face & (z > 2.2) & (z < 3.6) & (abs(x) < 4.0), face & (abs(x) > 3.4) & (z > -4.7) & (z < -1.6)]
    reference = {}
    for outfit in ("", "Short", "Race", "Swim"):
        prefix = who + "_" + outfit
        optics = pixels(old, prefix, "Optics")
        skin = optics[:, :, 1] > 20
        for key in ("Base", "N", "Rough", "Optics"):
            src, dst = [pixels(folder, prefix, key) for folder in (old, new)]
            assert np.array_equal(src[~skin], dst[~skin]), "Touched technical fabrics or their hems"
            assert np.array_equal(src[row[z < -12], col[z < -12]], dst[row[z < -12], col[z < -12]]), (
                "Change below the face"
            )
            if key in ("Base", "Optics"):
                assert np.array_equal(src[:, :, 3], dst[:, :, 3]), "Changed coverage or textile relief"
            if key == "Optics":
                assert np.array_equal(src[:, :, 1:], dst[:, :, 1:]), (
                    "Changed the existing AO, scattering or relief"
                )
            if key not in reference:
                reference[key] = dst[row[face], col[face]]
            assert np.array_equal(reference[key], dst[row[face], col[face]]), "Kit change recolours skin"
            if key == "Base":
                modified = np.max(cv.absdiff(src, dst), axis=2) > 1
                assert 17000 < modified.sum() < 151000, "No registered facial grain adjustment"
                for region in regions:

                    def sample(tex):
                        g = cv.cvtColor(tex, cv.COLOR_BGRA2GRAY).astype("f")
                        hf = g - cv.GaussianBlur(g, (0, 0), 1.25)
                        return np.std(hf[row[region], col[region]]), tex[row[region], col[region], :3].mean(0)

                    x0, t0 = sample(src)
                    x1, t1 = sample(dst)
                    if not outfit:
                        print(who, "grain ratio", round(x1 / x0, 3), "tone change", np.round(t1 - t0, 2))
                    assert 0.55 < x1 / x0 < 0.96, "Remove coarse pigment spikes, not fine surface variation"
                    assert max(abs(t1 - t0)) < 4.2, "Unexpected colour shift"
    print("PASS:", who, "matched albedo detail across all four kits, fabric, geometry and coverage identical")
