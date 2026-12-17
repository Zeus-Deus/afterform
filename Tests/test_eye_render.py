"""Hold pose, light and pupil size fixed. Check that the lens affects both eyes and no surrounding skin."""

from pathlib import Path
import sys
import cv2 as cv
import numpy as np
import json

D = Path(sys.argv[1])
for who in ("Mira", "Theo"):
    a, b = D / (who + "Light7"), D / (who + "BareLens")
    assert (b / "report.json").is_file(), "No same-build reference without the lens correction"
    qa, qb = [json.loads((x / "report.json").read_bytes()) for x in (a, b)]
    assert qa["corneal_lens"] and not qb["corneal_lens"]
    assert (a / "series.csv").read_bytes() == (b / "series.csv").read_bytes()
    assert qa["pupil_scale"] == qb["pupil_scale"] and qa["eye_azimuth"] == qb["eye_azimuth"]
    signals = []
    for i in [8, 12, 16, 20, 23]:
        left, right = [cv.imread(str(x / f"frame{i:05d}.png")) for x in (a, b)]
        d = cv.absdiff(left, right).max(2)
        assert d.shape == (1440, 2560)
        luma = cv.cvtColor(left, cv.COLOR_BGR2GRAY)
        other = d.copy()
        score = []
        for x in [1205, 1386]:
            area = np.s_[516:585, x - 77 : x + 77]
            field = luma[area]
            score.append(int((d[area] > 9).sum()))
            assert np.percentile(field, 0.5) < 45 and np.max(field) > 175, "Missing pupil or glint"
            other[area] = 0
        # Exclude the silhouette. At the ears, jaw and loose hair, small
        # differences in temporal history produce clusters even between two
        # unmodified launches. Test nearby *skin* and the whole frame separately.
        skin = other[425:762, 1130:1440]
        far = int((skin > 21).sum())
        assert (skin > 12).sum() < 130 and skin.mean() < 1.6
        assert (other[410:815, 1014:1546] > 21).sum() < 235, "Large changes beyond the eyes"
        print(who, i, score, "nearby skin", far)
        signals.append(score)
        assert min(score) > 82 and max(score) < 2700, "No visible, confined iris or lid effect"
        assert far < 18 and float(np.mean(other)) < 1.6, "Eye shader should not recolour nearby skin"
    assert min(np.median(signals, axis=0)) > 175, (
        "No sustained optical difference above independent-render drift"
    )
print("PASS: bilateral eye optics in the real renderer, no change to gaze, pupil-scale drive or body")
