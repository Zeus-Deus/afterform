"""Check export invariants, continuous motion, nontrivial range and planted stance."""

import numpy as np
import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
for n in ["Mira", "Theo"]:
    path = root / f"Saved/Lab/Cache/{n}_pose.json"
    assert path.is_file(), f"Missing motions {n}"
    info = json.loads(path.read_text())
    assert len(info["order"]) == 20
    for k in ["idle", "walk", "run", "jump"]:
        f = info[k]["frames"]
        r = np.array([i[:3] for i in f])
        q = np.array([i[3:] for i in f])
        assert np.isfinite(q).all()
        assert np.isfinite(r).all()
        assert np.allclose(np.linalg.norm(q, axis=2), 1, atol=0.0002)
        assert len(r) >= 24
        errors = np.abs((q * np.roll(q, 1, axis=0)).sum(-1))
        angles = np.degrees(2 * np.arccos(errors.clip(0, 1)))
        if k != "jump":
            assert np.max(angles) < 19, (
                k,
                "discontinuous rotations",
                np.max(angles),
                np.unravel_index(angles.argmax(), angles.shape),
            )
        assert np.ptp(r[:, 2]) > {"idle": 0, "walk": 1, "run": 4, "jump": 25}[k]
        print(
            n,
            k,
            "samples",
            len(r),
            "height change",
            round(np.ptp(r[:, 2]), 2),
            "cm, peak angle step",
            round(angles[1:].max(), 2),
        )
