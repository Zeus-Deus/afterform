"""Independent upper-face pose: same live clock, same mouth and gaze, alternate brow motion only."""

from pathlib import Path
import sys, json
import cv2 as cv
import numpy as np

root = Path(sys.argv[1])
for who in ("Mira", "Theo"):
    paths = [root / (who + "Recover" + suffix) for suffix in ("", "StillBrow")]
    assert all((p / "report.json").is_file() for p in paths), "No paired brow recording"
    normal, reference = [json.loads((p / "report.json").read_bytes()) for p in paths]
    assert normal["frames"] == reference["frames"] and normal["frames"] >= 92
    assert normal.get("brow_ready", False) and normal["brow_peak"] > 0.32 and reference["brow_peak"] == 0.0
    assert normal["brow_split"] > 0.08 and reference["brow_split"] == 0.0
    assert (paths[0] / "series.csv").read_bytes() == (paths[1] / "series.csv").read_bytes()
    for key in ("expression_peak", "eye_elevation", "eye_azimuth", "lid_arc", "pupil_scale"):
        assert normal[key] == reference[key], "Changed lower-face, blink or gaze rather than the brow"
    counts = []
    for i in range(4, 93, 4):
        x, y = (cv.imread(str(path / f"frame{i:05d}.png"), 0) for path in paths)
        assert x.shape == y.shape == (1080, 1920)
        change = cv.absdiff(x, y)
        counts.append([int((change[301:401, cut : cut + 139] > 12).sum()) for cut in (823, 962)])
        assert np.mean(change[482:709, 799:1133]) < 2.6 and np.mean(change[170:711, 57:504]) < 1.6
    print(who, "brow pixels, range per side", np.percentile(counts, [5, 95], axis=0).round(1))
    assert np.min(np.max(counts, axis=0)) > 210 and np.ptp(np.sum(counts, axis=1)) > 475
print("PASS: independent arch motion, no change to lower face, gaze, lighting or simulation")
