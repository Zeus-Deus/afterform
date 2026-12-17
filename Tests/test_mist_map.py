"""A moisture map must carry sparse, varied bead slopes, cover the whole athlete in rest space,
not spill across the sensitive eye openings, and not touch any garment opacity masks."""

from pathlib import Path
import numpy as np
from PIL import Image
import cv2 as cv

root = Path(__file__).resolve().parents[1]
for who in ("Mira", "Theo"):
    src = root / "SourceArt/Pool" / (who + "Mist.png")
    assert src.exists(), "No fitted moisture atlas for " + who
    wet = np.array(Image.open(src))
    assert wet.shape == (4096, 4096, 4)
    a = np.load(root / "Saved/Lab/Cache" / (who + "_atlas.npz"))
    head = np.load(root / "Saved/Lab/Cache" / (who + "_contact.npz"))["position"]
    xyz = head[a["tris"]].mean(1)
    x, y, z = xyz.T
    uv = a["uvt"].mean(1)
    xx, yy = (uv * [4096, -4096] + [0, 4096]).astype(int).T
    xy = wet[yy, xx].astype(float) / 255
    slopes = (xy[:, :2] - 0.5) * 2
    drops = xy[:, 2]
    glaze = xy[:, 3]
    assert np.percentile(np.abs(slopes), 99) > 0.10 and np.max(np.linalg.norm(slopes, axis=1)) < 0.94
    eye = 158.837 if who == "Mira" else 172.235
    lid = (abs(z - eye) < 0.79) & (abs(abs(x) - 3.11) < 1.65) & (y < -10.15)
    assert len(glaze[lid]) > 100 and glaze[lid].max() < 0.22, "Wet material inside the eyelid mask"
    for tag, mask in [
        ("forehead", (z > eye + 1.5) & (z < eye + 3.9) & (abs(x) < 5.4) & (y < -9.3)),
        ("arm", (abs(x) > 21) & (z > 77) & (z < 137)),
        ("torso", (z > 97) & (z < 131) & (abs(x) < 14)),
        ("shin", (z > 30) & (z < 50)),
    ]:
        pct = np.mean(drops[mask] > 0.25)
        span = np.percentile(glaze[mask], (5, 50, 95))
        print(who, tag, "bead coverage", round(float(pct), 4), "film", np.round(span, 2))
        assert 0.002 < pct < 0.17 and span[1] > 0.22 and span[-1] - span[0] > 0.08, tag
    n, labels, st, _ = cv.connectedComponentsWithStats((wet[:, :, 2] > 110).astype("uint8"), 8)
    areas = st[1:, 4]
    print(who, "disconnected beads", n - 1, "areas q20 q95", np.percentile(areas, [20, 95]))
    assert 4000 < n < 180000 and np.percentile(areas, 95) > np.percentile(areas, 20) * 2
    for kit in ("", "Short", "Race", "Swim"):
        color = np.array(Image.open(root / "SourceArt/Lab/Maps" / (who + "_" + kit + "Base.png")))
        assert np.all(color[yy[z > 27] // 2, xx[z > 27] // 2, 3] == 255), "Coverage must not change"
print("PASS: independent UV-bound beads, varying film, protected eyes and opaque kit boundaries")
