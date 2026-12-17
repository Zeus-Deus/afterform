"""Short, tapered hair at an adult athlete's hairline must not all follow the long, combed locks."""

from pathlib import Path
import numpy as np

R = Path(__file__).resolve().parents[1]
for who in ("Mira", "Theo"):
    data = np.load(R / "Saved/Lab/Cache" / (who + "_groom.npz"))
    p = data["p"]
    zone = data["zone"]
    width = data["radius"][:, 5] * 20
    fringe = (zone == 4) & (p[:, 0, 1] < -9.0) & (np.abs(p[:, 0, 0]) < 5.5)
    length = np.linalg.norm(np.diff(p, axis=1), axis=2).sum(1)
    sweep = p[:, -1] - p[:, 0]
    fine = fringe & (length < 1.6) & (sweep[:, 2] < 0.6)
    print(
        who,
        "fine roots",
        int(fine.sum()),
        "of",
        int(fringe.sum()),
        "short sweep",
        int((fine & (abs(sweep[:, 0]) > 0.40)).sum()),
    )
    assert fine.sum() > 135 and (fine & (abs(sweep[:, 0]) > 0.4)).sum() > 87, (
        "Edge follicles continue the same vertical rake"
    )
    assert np.median(width[fine]) < 0.060 and np.max(width[fine]) < 0.082
    assert (sweep[fine, 2] < -0.75).mean() < 0.02, "Too many short loose strands pointing at the eyebrows"
    assert np.median(width[zone == 0]) < np.median(width[zone == 1]) * 0.94, (
        "Front band as heavy as the crown"
    )
print("PASS: short, fine, irregularly swept roots and graduated front density")
