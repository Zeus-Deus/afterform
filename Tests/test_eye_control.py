"""Measure bilateral lens changes against temporal drift in an independent unmodified launch."""

from pathlib import Path
import sys
import json
import cv2 as cv
import numpy as np

root, control = map(lambda s: Path(s).resolve(), sys.argv[1:3])
for who in ("Mira", "Theo"):
    a, b, c = root / (who + "Light7"), root / (who + "BareLens"), control / (who + "Light7")
    assert a != c and not (a / "report.json").samefile(c / "report.json"), (
        "Control must be an independent launch"
    )
    assert (
        (a / "series.csv").read_bytes() == (b / "series.csv").read_bytes() == (c / "series.csv").read_bytes()
    )
    enabled, disabled, again = [json.loads((d / "report.json").read_bytes()) for d in (a, b, c)]
    assert enabled["corneal_lens"] and again["corneal_lens"] and not disabled["corneal_lens"]
    for key in (
        "width",
        "height",
        "frames",
        "lighting",
        "light_look",
        "eye_azimuth",
        "eye_elevation",
        "brow_split",
        "pupil_scale",
        "lid_arc",
        "expression_peak",
    ):
        assert enabled[key] == disabled[key] == again[key], (who, key)
    results = []
    for k in (8, 12, 16, 20, 23):
        x, y, z = [cv.imread(str(path / f"frame{k:05d}.png")) for path in (a, b, c)]
        assert x.shape == y.shape == z.shape == (1440, 2560, 3)

        def score(v):
            delta = cv.absdiff(x, v).max(axis=2)
            return [int((delta[516:585, k - 77 : k + 77] > 9).sum()) for k in (1205, 1386)]

        results.append((score(y), score(z)))
    lens, noise = np.median(results, axis=0)
    print(who, "on/off and on/on median eye changes:", lens, noise)
    assert (lens > 175).all() and (noise < 175).all() and (lens > 2.5 * noise).all()
print("PASS: bilateral lens response exceeds unchanged repeat-render drift")
