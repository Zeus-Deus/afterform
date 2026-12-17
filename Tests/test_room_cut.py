"""No cold room should be missing a backdrop or whole athlete for the first frame after a cut."""

from pathlib import Path
import sys, json, math, cv2 as cv
import numpy as np

for directory in sys.argv[1:]:
    p = Path(directory)
    q = json.loads((p / "report.json").read_bytes())
    assert q["locations"] == 15 and q["frames"] >= 137
    failed = []
    # First three new rooms, then switching actor and returning to each room.
    for i in [math.ceil(1.5 * k * (15 if q["frames"] == 180 else 30)) for k in range(1, 8)]:
        if i + 2 >= q["frames"]:
            continue
        imgs = [cv.imread(str(p / f"frame{k:05d}.png")) for k in (i, i + 1, i + 2)]
        assert all(g is not None for g in imgs)
        imgs = [cv.resize(a, (480, 270), interpolation=cv.INTER_AREA) for a in imgs]
        # Between controls and figure, so a lit subject alone cannot satisfy the backdrop test.
        means = [np.mean(np.hstack((a[42:222, 126:173], a[42:222, 302:372]))) for a in imgs]
        subject = [np.mean(a[31:226, 226:254]) for a in imgs]
        # A visible floor can pass the mean even if the actor proxy was delayed.
        step = float(cv.absdiff(imgs[0], imgs[1])[60:226, 226:254].mean())
        print(
            p.name,
            i,
            "room",
            np.round(means, 1),
            "athlete",
            np.round(subject, 1),
            "cut delta",
            round(step, 2),
        )
        if not (
            means[0] > 0.46 * means[-1]
            and means[0] > 13
            and subject[0] > 0.50 * subject[-1]
            and subject[0] > 14
            and step < 24.0
        ):
            failed.append(i)
    assert not failed, ("Missing room or subject at scene cuts", failed)
print("PASS: first frame of all new rooms and returns includes both environment and player")
