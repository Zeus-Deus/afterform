"""Four lighting setups should be reproducible with the seven visible dials alone.
The camera, athlete, simulation and Lumen/HDR setting may not change between setups.
"""

from pathlib import Path
import sys, json, csv
import cv2 as cv
import numpy as np

root = Path(sys.argv[1])
for who in ("Mira", "Theo"):
    takes = [root / (who + key) for key in ("Studio", "Window", "Dusk", "Rim")]
    assert all((p / "report.json").is_file() for p in takes), "Missing the matched studio lighting choices"
    fields = ["light_yaw", "light_pitch", "key_gain", "fill_gain", "rim_gain", "warmth", "exposure_ev"]
    signals = []
    looks = []
    shapes = []
    frames = []
    for i, src in enumerate(takes):
        data = json.loads((src / "report.json").read_bytes())
        assert data.get("light_look") == i and data["frames"] == 24 and data["lighting"] == "HDR"
        assert data["strands_ready"] and data["strand_frames"] == data["frames"]
        assert data["brow_ready"] and data["corneal_lens"]
        signals.append(
            [data[k] for k in ("eye_azimuth", "eye_elevation", "lid_arc", "expression_peak", "brow_peak")]
        )
        rows = list(csv.DictReader((src / "series.csv").open()))
        assert len(rows) == 96 and all(d["scene"] == "3" and d["lumen"] == "0" for d in rows)
        looks.append([float(rows[-1][f]) for f in fields])
        shapes.append([[v for k, v in row.items() if k not in fields] for row in rows])
        assert all([float(r[f]) for f in fields] == looks[-1] for r in rows)
        photo = cv.imread(str(src / "frame00020.png"))
        assert photo.shape == (1440, 2560, 3)
        face = photo[458:767, 1137:1437].astype("f")
        g = cv.cvtColor(face, cv.COLOR_BGR2GRAY)
        assert 49 < np.median(g) < 211 and (g > 245).mean() < 0.015 and np.std(g) > 11.0, (
            "Underexposed or clipped skin"
        )
        frames.append(face)
    assert all(np.allclose(signals[0], x, atol=0.0002) for x in signals[1:])
    assert all(q == shapes[0] for q in shapes[1:]), "The lighting controls affected motion"
    print(who, "direction, pitch, key, fill, rim, warmth, EV", np.round(looks, 3).tolist())
    assert np.allclose(looks[0], [0.0, 0.0, 1.0, 1.0, 1.0, 0.0, 0.0])
    assert np.ptp(np.array(looks)[:, 0]) > 125 and looks[2][5] > 0.4 and looks[3][4] > 1.45
    for i, f in enumerate(frames):
        diffs = [round(float(np.mean(abs(f - other))), 2) for other in frames[:i]]
        if diffs:
            print("Compared to preceding frames", diffs)
            assert min(diffs) > 5.0, "Presets only change the buttons"
    mean = lambda m: float(np.mean(m[:, :, 2] - m[:, :, 0]))
    assert mean(frames[2]) > mean(frames[1]) + 6.0, "No warmth separation in Dusk"
print("PASS: forward, lateral, low warm and backlit key, same framing and simulation on both athletes")
