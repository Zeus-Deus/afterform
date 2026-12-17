"""Check genuinely identical hand commands in both finishes and visible changes during all five tools."""

from pathlib import Path
import sys, json, csv
import numpy as np
import cv2 as cv

D = Path(sys.argv[1])
dry, wet = D / "Glove", D / "GloveWet"
assert (wet / "report.json").exists(), "Missing the wet all-gesture comparison"
assert (dry / "series.csv").read_bytes() == (wet / "series.csv").read_bytes()
for folder, on in ((dry, False), (wet, True)):
    info = json.loads((folder / "report.json").read_bytes())
    assert info["glove_tools"] == 31 and info["wet_finish"] is on
    assert info["frames"] == 475 and info["bindings_ok"] and info["contacts"] == 5
for j, name in enumerate(("Tap", "Slap", "Push", "Grab", "Punch")):
    changes = []
    for i in [31, 36, 47]:
        k = j * 90 + i
        a, b = [cv.imread(str(g / f"frame{k:05d}.png")) for g in (dry, wet)]
        d = cv.absdiff(a, b).astype(float).max(2)
        mid = d[131:744, 556:1141]
        panel = d[100:431, 38:278]
        changes.append(int((mid > 13).sum()))
        assert panel.mean() < 0.8
    print(name, changes)
    assert min(changes) > 1100, "No visible moisture during a gesture"
print("PASS: optical detail remains visible during all five gestures with identical input, anchor and offset")
