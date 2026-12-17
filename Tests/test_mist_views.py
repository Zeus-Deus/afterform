"""A matching pair for each athlete: a surface finish changes reflected light, never the pose or input."""

from pathlib import Path
import sys, json
import cv2 as cv
import numpy as np

root = Path(sys.argv[1])
for who in ("Mira", "Theo"):
    dry, wet = [root / (who + "Pool" + tag) for tag in ("Dry", "Wet")]
    assert (dry / "series.csv").read_bytes() == (wet / "series.csv").read_bytes(), (
        "Wet is a visual setting, not added force"
    )
    visible = []
    for folder, state in ((dry, False), (wet, True)):
        info = json.loads((folder / "report.json").read_bytes())
        assert info.get("wet_finish") is state, "Missing wet/dry control"
        assert info["bindings_ok"] and info["width"] == 1920 and info["height"] == 1080
    for k in (6, 13, 19, 23):
        a, b = [cv.imread(str(path / f"frame{k:05d}.png")) for path in (dry, wet)]
        assert a.shape == b.shape == (1080, 1920, 3)
        delta = cv.absdiff(a, b).astype(float).max(2)
        core = delta[144:888, 664:1256]
        far = delta[63:975, 50:340]
        v = np.count_nonzero(core > 15)
        visible.append(v)
        assert v > 1450 and core.mean() > 2.2 * far.mean() and far.mean() < 2.45, "No localized wet finish"
        assert np.mean(np.all(b[144:888, 664:1256] > 249, axis=2)) < 0.04, "Clipped flat highlights"
        trend = b[144:888, 664:1256].astype(float).mean(2) - a[144:888, 664:1256].astype(float).mean(2)
        assert (trend > 12).sum() > 98 and (trend < -9).sum() > 1600, (
            "Only a dark filter, no visible reflections"
        )
    print(who, "pixels changed at fixed lens, light and pose", visible)
print("PASS: wet fabric, glints, same motion samples, stable room")
