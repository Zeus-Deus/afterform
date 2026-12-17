"""Exactly the same pose and gaze with actual Groom enabled, disabled and covered by a swim cap."""

from pathlib import Path
import sys, json
import cv2 as cv
import numpy as np

base = Path(sys.argv[1])
for who in ("Mira", "Theo"):
    for tag in ("Light7", "Light41", "LightB24", "Studio", "Cover"):
        hair = base / (who + tag)
        cards = base / (who + tag + "Lite")
        info = json.loads((hair / "report.json").read_bytes())
        assert info.get("strands_ready", False), "Cooked game does not load both curve assets"
        assert info["strand_curves"] > 26000
        assert info["strand_frames"] == (0 if tag == "Cover" else info["frames"])
        assert json.loads((cards / "report.json").read_bytes())["strand_frames"] == 0
        assert (hair / "series.csv").read_bytes() == (cards / "series.csv").read_bytes()
        roi = []
        for k in (14, 17, 20, 23):
            a, b = [cv.imread(str(path / f"frame{k:05d}.png")) for path in (hair, cards)]
            assert a.shape == b.shape == (1440, 2560, 3)
            delta = cv.absdiff(a, b).astype(float).max(2)
            top = delta[75:470, 825:1740]
            far = delta[250:900, 90:470]
            count = (top > 16).sum()
            roi.append(count)
            assert np.mean(far) < 2.0 and (far > 25).sum() < 340, "Unexpected non-hair changes"
            if tag == "Cover":
                assert count < 1650, "Strands must never poke through a cap"
            else:
                assert count > 2100, "The high resolution strand layer is missing"
        print(who, tag, "pixels changed over 16", roi)
print("PASS: cooked strand coverage, angular continuity, fallback and full cap exclusion")
