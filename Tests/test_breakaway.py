"""Reject straight continuous top cover, too many thick edges and heavy temple uniformity."""

from pathlib import Path
import numpy as np

C = Path(__file__).resolve().parents[1] / "Saved/Lab/Cache"
for who in ("Mira", "Theo"):
    d = np.load(C / (who + "_groom.npz"))
    p = d["p"]
    zone = d["zone"]
    height = d["height"]
    width = d["radius"][:, 5] * 20
    top = zone == 1
    temple = zone == 2
    free = top & (width < 0.084) & (height > (0.42 if who == "Mira" else 0.70))
    median = np.median(width[temple])
    central = np.median(width[top])
    print(
        who,
        int(free.sum()),
        "fine raised fibres",
        round(median, 4),
        "mm side diameter",
        round(central, 4),
        "mm on top",
    )
    assert 52 < free.sum() < 1450, "Very few light individual fibres escape the clumps"
    assert 0.047 < median < central * 0.89, "Side and crown are equally heavy"
    assert 0.070 < central < 0.110, "Crown is empty or overbuilt"
    assert (width[free] < 0.084).all() and (height[free] < 1.38).all()
    root_distance = np.linalg.norm(p[free, -1] - p[free, 0], axis=1)
    assert np.median(root_distance) > 1.3 and np.percentile(root_distance, 95) < 14.0
print("PASS: sparse, lifted tips, lighter temples and natural width taper")
