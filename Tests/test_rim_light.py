"""A back reflector should not become a second front light when the key is rotated.
Require reduced facial fill while retaining an illuminated edge above the shoulders.
"""

from pathlib import Path
import sys
import cv2 as cv
import numpy as np

root = Path(sys.argv[1])
for who in ("Mira", "Theo"):
    for k in (14, 20, 23):
        a, b = [cv.imread(str(root / (who + name) / f"frame{k:05d}.png"), 0) for name in ("Studio", "Rim")]
        medians = [np.median(im[570:712, 1160:1401]) for im in (a, b)]
        edges = [np.percentile(im[332:600, 1052:1517], 97) for im in (a, b)]
        print(who, k, "reference / rim, cheeks", medians, "edge p97", np.round(edges, 2).tolist())
        assert 49 < medians[1] < medians[0] - 0.093 * medians[0], "Rim floods the front of the face"
        assert edges[1] > medians[1] + 24.0, "Insufficient separation at the side of the head"
        assert medians[1] > 0.47 * medians[0], "Bring the fill back onto the shadowed cheek"
print("PASS: directional rim and readable shadow on both athletes")
