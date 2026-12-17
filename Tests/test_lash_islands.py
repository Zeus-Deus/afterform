"""A disconnected one or two-pixel tuft on a lash card becomes a floating speck when the eyelid closes."""

from pathlib import Path
import numpy as np
import cv2 as cv

root = Path(__file__).resolve().parents[1]
for who in ("Mira", "Theo"):
    data = cv.imread(str(root / "SourceArt/Lab/Maps" / (who + "_Eyelashes.png")), cv.IMREAD_UNCHANGED)
    a = data[:, :, 3]
    assert a.shape == (512, 512)
    for level in (1, 2):
        q = cv.resize(a, (512 // level, 512 // level), interpolation=cv.INTER_AREA) > 71
        n, l, st, c = cv.connectedComponentsWithStats(q.astype("uint8"), 8)
        size = st[1:, cv.CC_STAT_AREA] * level**2
        specks = size[size < 14]
        count = len(specks)
        print(
            who,
            "mip",
            level,
            "isolated marks",
            count,
            "pixels",
            int(specks.sum()),
            "largest",
            int(size.max()),
        )
        if level == 1:
            assert count < 19, "Too many detached dark flecks on the resting or blinking eyelid"
            assert size.max() < 8500, "Coalesced lashes form an opaque block"
        else:
            assert specks.sum() < 1250, "Lashes break into a dotted line at mid-range"
        assert min(int(q[: len(q) // 2].sum()), int(q[len(q) // 2 :].sum())) * level**2 > 2600
print("PASS: upper and lower lash cards retain coverage without loose flecks")
