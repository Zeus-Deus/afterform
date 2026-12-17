"""Check that rolled edges and a second seam rise from the same opaque kit rather than a new decal.
Sample real UV triangle interiors as well as the raster. No coverage changes allowed on rest or swim outfits.
"""

from pathlib import Path
import sys, numpy as np, cv2 as cv
from PIL import Image

root = Path(__file__).resolve().parents[1]
orig = Path(sys.argv[1]) if len(sys.argv) > 1 else None
for who in ("Mira", "Theo"):
    atlas = np.load(root / "Saved/Lab/Cache" / (who + "_atlas.npz"))
    pos = np.load(root / "Saved/Lab/Cache" / (who + "_contact.npz"))["position"]
    eligible = pos[atlas["tris"]].mean(1)[:, 2] > 35
    uv = atlas["uvt"].mean(1) * [2048, -2048] + [0, 2048]
    x, y = uv[eligible].astype("i").T
    for kit in ("", "Short", "Race", "Swim"):
        key = who + "_" + kit

        def get(ch, base=root / "SourceArt/Lab/Maps"):
            return np.array(Image.open(base / (key + ch + ".png")))

        optics, normal, base = get("Optics"), get("N"), get("Base")
        skin = optics[:, :, 1] > 0
        inside = ~skin & (optics[:, :, 3] > 0) & (base[:, :, 3] == 255)
        dst = cv.GaussianBlur(cv.distanceTransform((~skin).astype("uint8"), cv.DIST_L2, 5), (5, 5), 0.94)
        rim = inside & (dst >= 1.8) & (dst < 5.4)
        seam = inside & (dst > 6.8) & (dst < 9.5)
        body = inside & (dst > 20.0)
        height = optics[:, :, 3].astype("f") * (3.3 / 255.0)
        a, b, c = [np.median(height[g]) for g in (rim, seam, body)]
        count = rim[y, x].sum()
        print(key, "outer trim / lockstitch / main knit, mm", np.round([a, b, c], 3), int(count))
        assert count > 82 and a > c + 0.85 and b > c + 0.18, "Insufficient secondary seam relief"
        assert height.max() < 3.25 and not np.any(height[skin] > 0)
        assert np.all(base[y, x, 3] == 255)
        if orig:
            old = get("Optics", orig)
            assert np.array_equal(old[:, :, 1], optics[:, :, 1])
            assert np.array_equal((old[:, :, 3] > 0), optics[:, :, 3] > 0)
            for k, raw in [("Base", base), ("N", normal), ("Optics", optics), ("Rough", get("Rough"))]:
                former = get(k, orig)
                assert np.array_equal(former[skin], raw[skin]), (key, k, "changed exposed skin")
                assert np.array_equal(former[dst > 46], raw[dst > 46]), (key, k, "stray edit")
                if k == "Base":
                    assert np.array_equal(former[:, :, 3], raw[:, :, 3])
                if k == "N":
                    d = np.linalg.norm(raw[:, :, :2].astype(float) - former[:, :, :2], axis=2)
                    assert np.percentile(d[seam], 60) > 5 and d[inside].max() < 132
print("PASS: eight raised hems, defined seam relief, opaque coverage and bounded textile lift")
